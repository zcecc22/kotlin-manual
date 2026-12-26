# 15 — Shared state and threads

*After this chapter you can recognise a data race in coroutine code, fix it with the right tool, and decide between coroutines and virtual threads.*

---

## Coroutines don't prevent data races

On `Dispatchers.Default`, coroutines run in parallel on several threads. `count++` is a read, an addition and a write, and two threads can interleave them:

```kotlin
class Racy { var count = 0 }

suspend fun hammer(action: suspend () -> Unit) = coroutineScope {
    repeat(100) {
        launch(Dispatchers.Default) { repeat(1_000) { action() } }
    }
}

val racy = Racy()
hammer { racy.count++ }
println(racy.count)
// prints (one run, it varies): 58317
```

The answer should be 100000. Nothing warned about it, and on a quiet machine with small numbers it may even come out right.

> ⚠️ **Gotcha:** `suspend` makes this subtler, not safer. Even on **one** thread, another coroutine can run at every suspension point. `if (cache == null) cache = load()` with a suspending `load` starts two loads if two coroutines get there, single-threaded or not.

---

## First choice: don't share

Return values instead of mutating a shared variable. `async` and `awaitAll` hand results back safely:

```kotlin
suspend fun countAll(parts: List<List<Int>>): Int = coroutineScope {
    parts.map { part -> async(Dispatchers.Default) { part.count { it > 0 } } }.awaitAll().sum()
}

countAll(listOf(listOf(1, -1), listOf(2, 3)))      // => 3
```

Immutable data can be shared freely. For a value that several coroutines observe and change, `MutableStateFlow.update` (chapter 14) is already atomic.

---

## Atomics

For a single number, flag or reference:

```kotlin
val hits = AtomicInteger()
hammer { hits.incrementAndGet() }
hits.get()       // => 100000
```

`AtomicReference.updateAndGet { }` applies a function in the same way. An atomic protects one variable. Two atomics that have to agree with each other need a lock.

`@Volatile` on a property makes a write visible to other threads at once, but doesn't make `x++` atomic. It suits a flag with one writer.

---

## `Mutex`

A `Mutex` is a lock that suspends instead of blocking. Use it when the critical section contains a suspending call:

```kotlin
class TokenCache(private val fetch: suspend () -> String) {
    private val mutex = Mutex()
    private var token: String? = null

    suspend fun get(): String = mutex.withLock {
        token ?: fetch().also { token = it }
    }
}

val fetches = AtomicInteger()
val cache = TokenCache { fetches.incrementAndGet(); delay(20); "secret" }

coroutineScope { repeat(50) { launch { cache.get() } } }
fetches.get()       // => 1
```

Fifty callers, one fetch: the rest waited and found the token. Without the mutex there would be fifty.

> ⚠️ **Gotcha:** `Mutex` isn't reentrant. Calling a function that locks it while you hold it waits for ever. Split off a private function that assumes the lock is held.

Keep the locked section short, and never hold a lock during a slow call unless, as here, making others wait is the point.

---

## `synchronized` and locks

In code that doesn't suspend, the JVM's own locks are fine and faster:

```kotlin
class Registry {
    private val lock = Any()
    private val items = mutableMapOf<String, Int>()

    fun put(k: String, v: Int) = synchronized(lock) { items[k] = v }
    fun snapshot(): Map<String, Int> = synchronized(lock) { items.toMap() }
}
```

`ReentrantLock` has a `withLock { }` extension in `kotlin.concurrent`.

A suspending call inside `synchronized` doesn't compile, which is good: the coroutine might resume on another thread, which doesn't hold the lock.

```kotlin
suspend fun bad(lock: Any) = synchronized(lock) {
    delay(10)     // Does not compile: the 'delay' suspension point is inside a critical section
}
```

---

## Confinement

If one thread owns the data, no lock is needed. `limitedParallelism(1)` gives a view of a dispatcher that runs one coroutine at a time:

```kotlin
class Ledger {
    private val confined = Dispatchers.Default.limitedParallelism(1)
    private val entries = mutableListOf<Int>()

    suspend fun add(x: Int) = withContext(confined) { entries.add(x) }
    suspend fun total(): Int = withContext(confined) { entries.sum() }
}

val ledger = Ledger()
coroutineScope { repeat(500) { launch(Dispatchers.Default) { ledger.add(2) } } }
ledger.total()       // => 1000
```

UI code is confined already: everything that touches the screen runs on the main thread. The rule about suspension points still applies there.

---

## Concurrent collections

The JDK's are the right answer for shared maps and queues:

```kotlin
val counts = ConcurrentHashMap<String, Int>()
hammer { counts.merge("k", 1, Int::plus) }
counts["k"]        // => 100000
```

> ⚠️ **Gotcha:** Kotlin's `getOrPut` on a `ConcurrentHashMap` is safe but may run its lambda more than once under contention, keeping one result. `computeIfAbsent` runs it exactly once per key.

---

## Threads

You rarely start one, but it's a one-liner:

```kotlin
val t = thread(name = "worker") { println("on ${Thread.currentThread().name}") }
t.join()
// prints: on worker
```

### Virtual threads

Since Java 21 the JVM has threads that cost about as much as a coroutine. Blocking one doesn't block an operating system thread:

```kotlin
Executors.newVirtualThreadPerTaskExecutor().use { pool ->
    val futures = (1..1_000).map { i -> pool.submit(Callable { Thread.sleep(10); i }) }
    futures.sumOf { it.get() }
}
// => 500500
```

How they compare, for server code (Android has only coroutines):

| | Coroutines | Virtual threads |
|---|---|---|
| Function signatures | `suspend` spreads | unchanged |
| Blocking Java libraries | need `Dispatchers.IO` | just work |
| Cancellation | structured, automatic | interruption, by hand |
| Streams, UI, timeouts | built in | build your own |

They combine well. A dispatcher on virtual threads lets coroutines call blocking code without a thread limit:

```kotlin
val virtual = Executors.newVirtualThreadPerTaskExecutor().asCoroutineDispatcher()
virtual.use { d ->
    coroutineScope { (1..500).map { async(d) { Thread.sleep(20); 1 } }.awaitAll().sum() }
}
// => 500
```

---

## Rules of thumb

- Don't share mutable state. Return values, and share immutable data.
- One variable: an atomic, or `StateFlow.update`.
- Several variables that belong together: a lock. `Mutex` if you suspend inside, `synchronized` if not.
- Assume anything can change across a suspending call.
- `Mutex` isn't reentrant.
- A race that a test can't reproduce is still a race. Reason about it, don't sample it.
