# 12 — Structured concurrency and cancellation

*After this chapter you can say who waits for a coroutine, what happens when it fails, and how it stops, which is most of what goes wrong with concurrent code.*

---

## Every coroutine has a parent

`launch` and `async` are extensions on `CoroutineScope`. A coroutine can't be started without a scope, and the scope gives it three guarantees:

1. A parent doesn't finish before its children.
2. Cancelling a parent cancels its children.
3. A child that fails cancels its parent, and so its siblings.

```kotlin
suspend fun work() = coroutineScope {
    launch { delay(20.milliseconds); println("slow child") }
    launch { println("fast child") }
    println("body done")
}

work()
println("work returned")
// prints:
// body done
// fast child
// slow child
// work returned
```

`work` returned only when both children had finished. A caller of a `suspend` function can therefore rely on nothing being left behind.

> **Coming from Go/Python/JS:** A goroutine that nobody waits for is a leak, and an ignored promise is a lost error. Here neither can happen by accident. It's `errgroup` or Python's `TaskGroup`, built in as the default.

---

## Two rules for signatures

- A **`suspend` function** does its work and returns when it's done. If it needs concurrency, it uses `coroutineScope` internally.
- A function that **starts something that outlives the call** isn't `suspend`, and takes the scope as its receiver:

```kotlin
fun CoroutineScope.startHeartbeat(): Job = launch {
    while (true) {
        println("beat")
        delay(10.milliseconds)
    }
}

val beat = startHeartbeat()
delay(25.milliseconds)
beat.cancelAndJoin()
// prints:
// beat
// beat
// beat
```

The extension makes it visible at the call site that something will keep running, and who owns it.

---

## Scopes you own

An object with a lifecycle creates its own scope and cancels it at the end:

```kotlin
class Poller : AutoCloseable {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    fun start() {
        scope.launch {
            while (isActive) delay(100.milliseconds)
        }
    }

    override fun close() = scope.cancel()
}
```

Frameworks often provide the scope: Android has one per screen, a server one per request.

> ⚠️ **Gotcha:** `GlobalScope` has no parent and no end. Whatever you launch there runs until it finishes or the process dies, and its errors reach nobody. The compiler makes you opt in to use it. If something really must outlive a screen or request, launch it in an application-wide scope that you created and named.

> ⚠️ **Gotcha:** Don't pass a `Job` to a builder, as in `launch(Job()) { }` or `withContext(SupervisorJob()) { }`. It replaces the parent, and the coroutine is no longer waited for or cancelled. Since `kotlinx.coroutines` 1.11 the compiler warns about it for `launch` and `async`, though not for `withContext`.

---

## Failure

When a child fails, the scope cancels the other children, waits for them, and throws the exception to its caller:

```kotlin
suspend fun loadPage(): String = coroutineScope {
    val body = async { delay(1.seconds); "body" }
    val ads = async<String> { delay(10.milliseconds); error("ads are down") }
    body.await() + ads.await()
}

try {
    println(loadPage())
} catch (e: IllegalStateException) {
    println("failed: ${e.message}")
}
// prints: failed: ads are down
```

It failed after 10 ms, not after a second. The other request was cancelled, because its result was no longer needed.

> ⚠️ **Gotcha:** Catching the exception *inside* the scope doesn't stop that. The failed child has already cancelled the scope, whatever you do with `await`:
>
> ```kotlin
> suspend fun wrong(): String = coroutineScope {
>     val ads = async<String> { error("ads are down") }
>     try { ads.await() } catch (e: IllegalStateException) { "no ads" }
> }
>
> wrong()      // Throws: IllegalStateException: ads are down
> ```
>
> Put the `try` around the work inside the `async`, or around the whole `coroutineScope`.

### When children are independent

`supervisorScope` lets siblings survive each other's failures. Each `async` reports its own at `await`:

```kotlin
suspend fun loadPageLeniently(): String = supervisorScope {
    val body = async { "body" }
    val ads = async<String> { error("ads are down") }
    val adText = try { ads.await() } catch (e: IllegalStateException) { "no ads" }
    "${body.await()}, $adText"
}

loadPageLeniently()      // => "body, no ads"
```

A `SupervisorJob()` in a scope you own does the same for everything launched there. It's what you want for a screen or a server: one failed request mustn't stop the rest.

### Exceptions nobody awaits

A `launch` has no result to carry an exception. If it fails with no parent to tell, the exception goes to the thread's uncaught handler, which prints it, or crashes an Android app. A `CoroutineExceptionHandler` on the scope is the last place to log it:

```kotlin
val handler = CoroutineExceptionHandler { _, e -> println("unhandled: ${e.message}") }
val scope = CoroutineScope(SupervisorJob() + handler)

scope.launch { error("boom") }.join()
// prints: unhandled: boom
```

It's for logging, not for recovery. By then the coroutine is gone. To recover, use `try` inside the coroutine.

---

## Cancellation is cooperative

`job.cancel()` sets a flag. The coroutine notices at the next suspension point, where a `CancellationException` is thrown out of the suspending call:

```kotlin
val job = launch {
    try {
        println("working")
        delay(10.seconds)
        println("never printed")
    } finally {
        println("cleaning up")
    }
}
delay(20.milliseconds)
job.cancelAndJoin()
println("cancelled: ${job.isCancelled}")
// prints:
// working
// cleaning up
// cancelled: true
```

`finally` and `use` therefore work as cleanup, just as for any exception.

A loop that computes without suspending never notices. Check yourself:

```kotlin
suspend fun countPrimes(limit: Int): Int = withContext(Dispatchers.Default) {
    (2..limit).count { n ->
        ensureActive()                            // throws if cancelled
        (2..Math.sqrt(n.toDouble()).toInt()).none { n % it == 0 }
    }
}

countPrimes(1000)     // => 168
```

`yield()` does the same and also lets other coroutines on the dispatcher run. Blocking calls don't notice either. `runInterruptible(Dispatchers.IO) { ... }` turns cancellation into a thread interrupt for those that respond to it.

> ⚠️ **Gotcha:** `CancellationException` is an ordinary exception, so a broad `catch` swallows it, and the coroutine carries on after being cancelled:
>
> ```kotlin
> val stubborn = launch {
>     repeat(3) { i ->
>         try {
>             delay(20.milliseconds)
>         } catch (e: Exception) {        // Bad: also catches cancellation
>             println("retry $i")
>         }
>     }
> }
> delay(10.milliseconds)
> stubborn.cancelAndJoin()
> // prints:
> // retry 0
> // retry 1
> // retry 2
> ```
>
> Catch specific types. If you must catch `Exception`, rethrow first: `catch (e: CancellationException) { throw e }`. The same goes for `runCatching`.

### Suspending during cleanup

In a cancelled coroutine, every suspending call throws immediately, including those in `finally`. For cleanup that has to suspend, such as sending a goodbye message, use `NonCancellable`. This is the one accepted use of passing a job:

```kotlin
val j = launch {
    try {
        delay(10.seconds)
    } finally {
        withContext(NonCancellable) {
            delay(5.milliseconds)
            println("said goodbye")
        }
    }
}
delay(10.milliseconds)
j.cancelAndJoin()
// prints: said goodbye
```

---

## Timeouts

`withTimeout` cancels the block and throws. `withTimeoutOrNull` returns `null`:

```kotlin
withTimeoutOrNull(20.milliseconds) { delay(1.seconds); "slow" }     // => null
withTimeoutOrNull(1.seconds) { "fast" }                             // => "fast"
withTimeout(20.milliseconds) { delay(1.seconds) }
// Throws: TimeoutCancellationException: Timed out waiting for 20 ms
```

> ⚠️ **Gotcha:** `TimeoutCancellationException` is a `CancellationException`. Thrown inside a `launch` and not caught, it ends that coroutine quietly, as though it had been cancelled, and nobody hears about the timeout. Prefer `withTimeoutOrNull`, and handle the `null`.

---

## Rules of thumb

- Concurrency inside a function: `coroutineScope`. Inside an object with a lifecycle: a scope it owns and cancels.
- `suspend` functions leave nothing running. Functions that do are extensions on `CoroutineScope`.
- Handle an expected failure inside the child, not at `await`.
- `supervisorScope` or `SupervisorJob` when siblings are independent.
- Never swallow `CancellationException`.
- Long computations call `ensureActive()`.
- No `GlobalScope`, and no `Job()` passed to a builder.
