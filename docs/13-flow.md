# 13 — Flow

*After this chapter you can represent a stream of values that arrive over time, transform it, handle its errors, and avoid slow consumers stalling fast producers.*

---

## What it is

A `suspend` function returns one value, later. A `Flow<T>` returns any number of them, over time. It's the asynchronous counterpart of `Sequence` (chapter 09), with the same operators:

```kotlin
fun countdown(from: Int): Flow<Int> = flow {
    for (i in from downTo 1) {
        emit(i)
        delay(5.milliseconds)
    }
}

countdown(3).collect { println(it) }
// prints:
// 3
// 2
// 1
```

The imports are `kotlinx.coroutines.flow.*`. `collect` is a suspending function that returns when the flow ends. It runs in your coroutine, one value at a time, so there's nothing to unsubscribe: cancel the coroutine and the flow stops.

### Flows are cold

The `flow { }` block does nothing until collected, and runs again for each collector:

```kotlin
val f = flow {
    println("start")
    emit(1)
}

println("nothing yet")
f.collect { println("first $it") }
f.collect { println("second $it") }
// prints:
// nothing yet
// start
// first 1
// start
// second 1
```

> **Coming from Go/Python/JS:** Not a channel, which is a pipe that exists independently of who reads it. A flow is a recipe, closer to an async generator. Hot streams, which exist whether anyone listens or not, are chapter 14.

---

## Creating flows

```kotlin
flowOf(1, 2, 3)
listOf("a", "b").asFlow()
```

`callbackFlow` wraps an API that calls you repeatedly. `awaitClose` is mandatory, and is where you unregister:

```kotlin
import kotlinx.coroutines.channels.awaitClose

class Sensor {
    private val listeners = mutableListOf<(Int) -> Unit>()
    fun register(l: (Int) -> Unit) { listeners += l; listOf(20, 21, 23).forEach(l) }
    fun unregister(l: (Int) -> Unit) { listeners -= l; println("unregistered") }
}

fun Sensor.readings(): Flow<Int> = callbackFlow {
    val listener: (Int) -> Unit = { trySend(it) }
    register(listener)
    awaitClose { unregister(listener) }
}

Sensor().readings().take(2).toList()
// => [20, 21]
// prints: unregistered
```

`take(2)` cancelled the flow after two values, and that ran `awaitClose`.

---

## Transforming

The operators you know from collections are here, and their lambdas can suspend:

```kotlin
val names = flowOf("ada", "bob", "", "cy")

names
    .filter { it.isNotEmpty() }
    .map { delay(1.milliseconds); it.uppercase() }
    .toList()
// => [ADA, BOB, CY]
```

Intermediate operators return a new flow and do nothing by themselves. Terminal ones suspend and run it:

| Terminal | Gives |
|---|---|
| `collect { }` | nothing, runs the block for each value |
| `toList()`, `toSet()` | everything |
| `first()`, `firstOrNull()` | the first value, then cancels |
| `reduce`, `fold`, `count` | one value |
| `launchIn(scope)` | a `Job`, collecting in the background |

```kotlin
countdown(5).first { it < 4 }                       // => 3
countdown(3).fold(0) { acc, x -> acc + x }          // => 6
```

`transform` is the general form: emit as many values as you like for each input.

```kotlin
flowOf(1, 2).transform { emit("$it"); emit("$it!") }.toList()    // => [1, 1!, 2, 2!]
```

---

## Combining

```kotlin
val nums = flowOf(1, 2, 3)
val letters = flowOf("a", "b")

nums.zip(letters) { n, l -> "$n$l" }.toList()        // => [1a, 2b]
```

`zip` pairs values up by position. `combine` emits whenever *either* side changes, with the latest of both. It's the right one for state, such as a list plus a filter:

```kotlin
val filter = flow { emit(""); delay(30.milliseconds); emit("b") }
val rows = flow { emit(listOf("ab", "cd")); delay(60.milliseconds); emit(listOf("ab", "cd", "be")) }

combine(rows, filter) { r, f -> r.filter { f in it } }.toList()
// => [[ab, cd], [ab], [ab, be]]
```

`merge(a, b)` interleaves flows of one type as values arrive.

### A flow for each value

When each value leads to another request, decide what happens to the previous one:

| Operator | When a new value arrives |
|---|---|
| `flatMapConcat` | finish the current inner flow first |
| `flatMapMerge` | run up to 16 at once |
| `flatMapLatest` | cancel the current one, start the new |

Search as you type is the classic for `flatMapLatest`, since results for an old query are worthless:

```kotlin
fun search(q: String): Flow<String> = flow {
    delay(20.milliseconds)
    emit("results for $q")
}

@OptIn(ExperimentalCoroutinesApi::class, FlowPreview::class)
fun results(queries: Flow<String>): Flow<String> =
    queries
        .debounce(10.milliseconds)       // wait for a pause in typing
        .distinctUntilChanged()
        .flatMapLatest { search(it) }

val typed = flow {
    emit("k"); emit("ko")
    delay(50.milliseconds)
    emit("kotlin")
}
results(typed).toList()      // => [results for ko, results for kotlin]
```

`debounce` and `flatMapLatest` are still marked as preview or experimental, hence the `@OptIn`. They've been stable in practice for years.

---

## Threads: `flowOn`

A flow runs in the collector's context. To move the work of producing it elsewhere, use `flowOn`, which affects everything **above** it:

```kotlin
fun threadName() = Thread.currentThread().name.substringBefore("-")

flow { emit("emitted on ${threadName()}") }
    .map { "$it, mapped on ${threadName()}" }
    .flowOn(Dispatchers.Default)
    .collect { println("$it, collected on ${threadName()}") }
// prints: emitted on DefaultDispatcher, mapped on DefaultDispatcher, collected on main
```

> ⚠️ **Gotcha:** Calling `withContext` around `emit` inside `flow { }` throws `IllegalStateException: Flow invariant is violated`. The collector must be able to trust that its block runs in its own context. Use `flowOn`.

---

## Errors

An exception in the flow comes out of `collect`, so `try`/`catch` around it works. The `catch` operator handles failures from **above** it, and can emit a replacement:

```kotlin
val flaky = flow {
    emit(1)
    error("connection lost")
}

flaky
    .map { it * 10 }
    .catch { e -> println("caught: ${e.message}"); emit(-1) }
    .onCompletion { println("done") }
    .collect { println(it) }
// prints:
// 10
// caught: connection lost
// -1
// done
```

`catch` doesn't see exceptions from below, so a bug in your `collect` block isn't swallowed. It also lets cancellation through. `retry` resubscribes:

```kotlin
var attempts = 0
val unreliable = flow {
    attempts++
    if (attempts < 3) throw java.io.IOException("attempt $attempts")
    emit("ok after $attempts")
}

unreliable
    .retry(5) { e -> (e is java.io.IOException).also { delay(5.milliseconds) } }
    .first()
// => "ok after 3"
```

---

## Slow collectors

Producer and collector take turns, so a slow collector slows the producer down. That's backpressure, and it's automatic. If it isn't what you want, say what to do instead:

```kotlin
val ticks = flow {
    for (i in 1..5) { emit(i); delay(10.milliseconds) }
}

ticks.conflate().onEach { delay(35.milliseconds) }.toList().let { it.size < 5 && it.last() == 5 }   // => true
```

| Operator | Does |
|---|---|
| `buffer(n)` | run the producer ahead, up to `n` values |
| `conflate()` | keep only the newest unprocessed value |
| `collectLatest { }` | cancel the block when a new value arrives |

`conflate` for progress and positions, where only the current value counts. `collectLatest` for redrawing something expensive.

---

## Rules of thumb

- One value: `suspend fun`. Many values over time: a plain function returning `Flow`, not a `suspend` one.
- Flows are cold. Collecting twice does the work twice.
- `flowOn` for the producer's thread. Never `withContext` around `emit`.
- `combine` for state, `zip` for pairs.
- `flatMapLatest` when a new input makes the old work pointless.
- `catch` only covers what's above it.
- `callbackFlow` with `awaitClose` for listeners.
