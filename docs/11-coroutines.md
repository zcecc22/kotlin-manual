# 11 — Coroutines

*After this chapter you can write asynchronous code that reads like blocking code, run things concurrently, and choose the threads they run on.*

---

## The idea

A coroutine is a computation that can pause without holding a thread. While it waits for a timer or a response, its thread runs something else. A `suspend` function is one that may pause:

```kotlin
suspend fun fetchUser(id: Int): String {
    delay(50.milliseconds)          // pauses the coroutine, not the thread
    return "user$id"
}
```

The compiler turns such a function into a state machine that can stop at each suspending call and pick up there later. You don't see that. You write ordinary sequential code, with ordinary loops and `try`/`catch`.

A `suspend` function can only be called from another `suspend` function or from a coroutine:

```kotlin
fun notSuspending() {
    fetchUser(1)     // Does not compile: suspend function 'suspend fun fetchUser(id: Int): String' can only be called from a coroutine or another suspend function
}
```

The `suspend` keyword is in the language. Nearly everything else (`launch`, `async`, `delay`, `Flow`) is in the library `kotlinx.coroutines`:

```kotlin
// build.gradle.kts
dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0")
}
```

The examples in this tier assume `import kotlinx.coroutines.*`.

> **Coming from Go/Python/JS:** Like `async`/`await`, `suspend` splits functions into two kinds. Unlike it, you don't write `await`: calling a suspending function waits for the result, and running it concurrently is what needs extra syntax. Compared to goroutines, a coroutine always has a parent that waits for it and can cancel it.

> **Coming from Java/C#:** A virtual thread solves the same problem in the JVM, without `suspend` in signatures. Coroutines add structured cancellation, streams (`Flow`) and the same model on Android, which has no virtual threads. Chapter 15 compares them.

---

## Starting one

`runBlocking` bridges from ordinary code: it starts a coroutine and blocks the thread until it's finished. Use it in `main` and nowhere else that matters:

```kotlin
fun main() = runBlocking {
    println(fetchUser(1))
}
// prints: user1
```

You can also write `suspend fun main()`, and skip `runBlocking`.

Inside a coroutine there are two builders:

| Builder | Returns | For |
|---|---|---|
| `launch { }` | a `Job` | work done for its effect |
| `async { }` | a `Deferred<T>` | work that has a result, fetched with `await()` |

```kotlin
fun main() = runBlocking {
    val job = launch {
        delay(20.milliseconds)
        println("child done")
    }
    println("started")
    job.join()                 // wait for it
    println("after join")
}
// prints:
// started
// child done
// after join
```

---

## Sequential by default, concurrent on request

Two suspending calls in a row run one after the other. That's usually what you want, since the second often needs the first's result:

```kotlin
import kotlin.time.measureTime

suspend fun sequential(): List<String> = listOf(fetchUser(1), fetchUser(2))

suspend fun concurrent(): List<String> = coroutineScope {
    val a = async { fetchUser(1) }
    val b = async { fetchUser(2) }
    listOf(a.await(), b.await())
}

fun main() = runBlocking {
    println(measureTime { val _ = sequential() } >= 100.milliseconds)
    println(measureTime { println(concurrent()) } < 100.milliseconds)
}
// prints:
// true
// [user1, user2]
// true
```

`coroutineScope { }` opens a scope in which you can start children, and returns only when they've all finished. Chapter 12 is about what that guarantees.

For a whole list, map to `async` and wait for all:

```kotlin
suspend fun fetchAll(ids: List<Int>): List<String> = coroutineScope {
    ids.map { async { fetchUser(it) } }.awaitAll()
}

fetchAll(listOf(1, 2, 3))     // => [user1, user2, user3]
```

> ⚠️ **Gotcha:** `async { x() }.await()` on one line is just a slow way to write `x()`. The concurrency comes from starting the second one *before* awaiting the first.

Coroutines are cheap: an object on the heap, not a thread with its stack. Starting a hundred thousand is unremarkable:

```kotlin
val n = 100_000
val sum = coroutineScope {
    (1..n).map { async { delay(10.milliseconds); 1 } }.awaitAll().sum()
}
sum      // => 100000
```

The things they talk to are seldom so relaxed. Chapter 16 shows how to limit concurrency.

---

## Dispatchers: which thread

A dispatcher decides which threads a coroutine runs on:

| Dispatcher | Threads | For |
|---|---|---|
| `Dispatchers.Default` | one per CPU core, at least two | computation |
| `Dispatchers.IO` | up to 64 by default | blocking calls: files, JDBC |
| `Dispatchers.Main` | the UI thread | Android and desktop UI |
| `Dispatchers.Unconfined` | whichever resumes it | almost never |

`launch` and `async` inherit the dispatcher of their scope. In `runBlocking` that's the calling thread, so without a dispatcher everything above ran on one thread, taking turns.

`withContext` switches for a block, and returns its result:

```kotlin
import java.io.File

suspend fun readConfig(path: String): String = withContext(Dispatchers.IO) {
    File(path).readText()        // blocks an IO thread, not the caller's
}
```

> ⚠️ **Gotcha:** A `suspend` modifier doesn't make a function non-blocking. `suspend fun f() { Thread.sleep(1000) }` holds its thread for a second, and nothing else on that dispatcher thread can run. The convention is **main-safety**: every `suspend` function you write must be safe to call from any thread, and is itself responsible for moving blocking work to `Dispatchers.IO` and heavy computation to `Dispatchers.Default`.

So callers never write `withContext` around someone else's function. If they need to, that function is wrong.

---

## Making a callback API suspend

`suspendCancellableCoroutine` pauses the coroutine and hands you a continuation to resume, once, when the callback fires:

```kotlin
import kotlin.concurrent.thread
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

interface Request { fun cancel() }

fun loadLegacy(key: String, onResult: (String) -> Unit, onError: (Exception) -> Unit): Request {
    val t = thread {
        if (key == "bad") onError(IllegalStateException("no such key")) else onResult("value of $key")
    }
    return object : Request { override fun cancel() = t.interrupt() }
}

suspend fun load(key: String): String = suspendCancellableCoroutine { cont ->
    val request = loadLegacy(
        key,
        onResult = { cont.resume(it) },
        onError = { cont.resumeWithException(it) },
    )
    cont.invokeOnCancellation { request.cancel() }
}

load("a")       // => "value of a"
load("bad")     // Throws: IllegalStateException: no such key
```

Never resume twice. It throws `IllegalStateException`. For a callback that fires repeatedly, use `callbackFlow` (chapter 13).

---

## `delay`, not `sleep`

`delay` pauses the coroutine. `Thread.sleep` blocks the thread. In a coroutine you always want the first, and the same goes for `Mutex` over `synchronized` around suspending code (chapter 15).

Durations have a type, so units can't be confused: `50.milliseconds`, `2.seconds`, `1.5.hours`, from `kotlin.time.Duration.Companion`.

---

## Rules of thumb

- Suspending functions look sequential and are. Concurrency is always explicit: `async` or `launch`.
- `async` for results, `launch` for effects.
- Every `suspend` function is main-safe: it moves its own blocking work off the caller's thread.
- `runBlocking` in `main` and in bridges to blocking code only. Never inside a coroutine.
- `delay`, never `Thread.sleep`.
- A function should be `suspend` only if it calls something that suspends. The IDE flags the others.
