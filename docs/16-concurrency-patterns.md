# 16 — Concurrency patterns

*After this chapter you have working versions of the patterns that come up in every project: limiting concurrency, retrying, racing, rate limiting, deduplicating, and shutting down cleanly.*

---

## Limit concurrency

`map { async { } }` over a thousand URLs starts a thousand requests. A `Semaphore` allows a fixed number at a time:

```kotlin
suspend fun <T, R> List<T>.mapConcurrently(limit: Int, transform: suspend (T) -> R): List<R> {
    val permits = Semaphore(limit)
    return coroutineScope {
        map { item -> async { permits.withPermit { transform(item) } } }.awaitAll()
    }
}

var running = 0
var peak = 0
val squares = (1..20).toList().mapConcurrently(limit = 4) {
    running++
    peak = maxOf(peak, running)
    delay(5)
    running--
    it * it
}
squares.take(4)      // => [1, 4, 9, 16]
peak                 // => 4
```

Results keep the input order, and the first failure cancels the rest. (The counters are safe only because this example runs on one thread.)

If only a dispatcher's threads need limiting, for a database with ten connections say, `Dispatchers.IO.limitedParallelism(10)` is simpler. It limits blocking calls, not suspended ones.

---

## Retry with backoff

```kotlin
suspend fun <T> retrying(
    attempts: Int = 3,
    initialDelay: Duration = 100.milliseconds,
    maxDelay: Duration = 10.seconds,
    retryOn: (Exception) -> Boolean,
    block: suspend () -> T,
): T {
    var wait = initialDelay
    repeat(attempts - 1) {
        try {
            return block()
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            if (!retryOn(e)) throw e
        }
        delay(wait * (0.5 + Math.random() / 2))      // jitter
        wait = minOf(wait * 2, maxDelay)
    }
    return block()                                   // the last attempt's error propagates
}

var calls = 0
retrying(initialDelay = 5.milliseconds, retryOn = { it is java.io.IOException }) {
    if (++calls < 3) throw java.io.IOException("flaky")
    "ok after $calls"
}
// => "ok after 3"
```

The jitter stops a thousand clients from retrying at the same instant. Only retry what can succeed the second time (a timeout, a 503), and only operations that are safe to repeat.

---

## A timeout for each attempt

`withTimeout` around `retrying` limits the total. Inside, it limits one attempt. You often want both:

```kotlin
var tries = 0
val answer = withTimeoutOrNull(1.seconds) {
    retrying(initialDelay = 1.milliseconds, retryOn = { it is java.io.IOException }) {
        withTimeoutOrNull(20.milliseconds) {
            if (++tries < 2) delay(5.seconds)
            "answer on try $tries"
        } ?: throw java.io.IOException("attempt timed out")
    }
}
answer      // => "answer on try 2"
```

Turning the inner timeout into an `IOException` matters. `TimeoutCancellationException` is a `CancellationException`, so `retrying` would rethrow it instead of trying again.

---

## Race: first answer wins

```kotlin
suspend fun <T> race(vararg blocks: suspend () -> T): T = coroutineScope {
    val winner = CompletableDeferred<T>()
    val racers = blocks.map { launch { winner.complete(it()) } }
    winner.await().also { racers.forEach { r -> r.cancel() } }
}

race({ delay(500); "slow" }, { delay(10); "fast" })     // => "fast"
```

A failure in any racer fails the whole race. To wait for the first *success*, catch errors inside each block, and complete exceptionally once all have failed.

---

## Worker pool

When work arrives over time, rather than as a list, use a channel and a fixed set of workers:

```kotlin
class Worker(scope: CoroutineScope, size: Int, private val handle: suspend (String) -> Unit) {
    private val queue = Channel<String>(capacity = 100)
    private val pool = List(size) {
        scope.launch {
            for (task in queue) {
                try {
                    handle(task)
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    println("$task failed: ${e.message}")
                }
            }
        }
    }

    suspend fun submit(task: String) = queue.send(task)

    suspend fun drain() {
        queue.close()
        pool.joinAll()
    }
}

coroutineScope {
    val w = Worker(this, size = 2) { if (it == "b") error("bad task") else println("$it done") }
    listOf("a", "b", "c").forEach { w.submit(it) }
    w.drain()
}
// prints:
// a done
// b failed: bad task
// c done
```

Errors are caught per task, or the first bad one would take the pool down. The bounded queue gives you backpressure: when it's full, `submit` waits.

---

## Rate limit

To space calls out by a minimum interval:

```kotlin
class RateLimiter(private val interval: Duration) {
    private val mutex = Mutex()
    private var nextSlot = kotlin.time.TimeSource.Monotonic.markNow()

    suspend fun acquire() {
        val wait = mutex.withLock {
            val now = kotlin.time.TimeSource.Monotonic.markNow()
            val slot = maxOf(now, nextSlot)
            nextSlot = slot + interval
            slot - now
        }
        delay(wait)
    }
}

val limiter = RateLimiter(20.milliseconds)
val took = kotlin.time.measureTime { repeat(4) { limiter.acquire() } }
took >= 60.milliseconds      // => true
```

The lock protects only the bookkeeping. The waiting happens outside it. Note the monotonic clock: the wall clock can jump (chapter 30).

---

## Deduplicate in-flight requests

Ten screens ask for the same user at once, and one request should go out:

```kotlin
class SingleFlight<K : Any, V>(private val scope: CoroutineScope, private val load: suspend (K) -> V) {
    private val mutex = Mutex()
    private val inFlight = mutableMapOf<K, Deferred<V>>()

    suspend fun get(key: K): V {
        val deferred = mutex.withLock {
            inFlight.getOrPut(key) {
                scope.async {
                    try { load(key) } finally {
                        withContext(NonCancellable) { mutex.withLock { inFlight.remove(key) } }
                    }
                }
            }
        }
        return deferred.await()
    }
}

val sfScope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
val loads = java.util.concurrent.atomic.AtomicInteger()
val flight = SingleFlight<Int, String>(sfScope) { loads.incrementAndGet(); delay(30); "user$it" }

coroutineScope { (1..10).map { async { flight.get(7) } }.awaitAll() }.distinct()     // => [user7]
loads.get()                                                                          // => 1
sfScope.cancel()
```

The load runs in its own scope, not the caller's. If the first caller is cancelled, the other nine still get their answer.

---

## Periodic work

```kotlin
fun CoroutineScope.every(period: Duration, block: suspend () -> Unit): Job = launch {
    while (isActive) {
        block()
        delay(period)
    }
}

var ticks = 0
val job = every(10.milliseconds) { ticks++ }
delay(55.milliseconds)
job.cancelAndJoin()
ticks in 3..6      // => true
```

The period is a pause between runs, so runs never overlap. An exception in `block` ends the loop: catch inside it if it should go on.

---

## Clean shutdown

A server should stop accepting work, finish what's running, then release its resources, all within a deadline:

```kotlin
class Service {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    fun handle(id: Int): Job = scope.launch { delay(20); println("request $id finished") }

    suspend fun shutdown(deadline: Duration) {
        val running = scope.coroutineContext.job.children.toList()
        val finished = withTimeoutOrNull(deadline) { running.joinAll() } != null
        scope.cancel()
        println(if (finished) "clean" else "forced")
    }
}

val svc = Service()
svc.handle(1)
svc.shutdown(1.seconds)
// prints:
// request 1 finished
// clean
```

In `main`, trigger it from a JVM shutdown hook, which runs on SIGTERM:

```kotlin
fun installShutdownHook(svc: Service) {
    Runtime.getRuntime().addShutdownHook(Thread { runBlocking { svc.shutdown(10.seconds) } })
}
```

Kubernetes and systemd send SIGTERM and kill the process some seconds later. Keep the deadline below theirs.

---

## Rules of thumb

- Every fan-out over input of unknown size has a limit.
- Retry only transient errors and repeatable operations, with backoff and jitter.
- Every remote call has a timeout. Decide if it's per attempt, in total, or both.
- Catch errors per task in long-lived workers, and always let `CancellationException` through.
- Work shared by several callers runs in a scope of its own.
- Write each of these once, in one file, with tests. Then stop writing them inline.
