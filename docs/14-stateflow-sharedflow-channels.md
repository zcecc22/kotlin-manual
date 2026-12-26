# 14 — StateFlow, SharedFlow and channels

*After this chapter you can publish state and events to several listeners, turn a cold flow into a shared one, and hand work between coroutines through a channel.*

---

## Hot and cold

The flows of chapter 13 are cold: each collector starts its own run. A **hot** flow exists by itself and broadcasts to whoever is listening. There are two:

| | Holds | A new collector gets | Typical use |
|---|---|---|---|
| `StateFlow` | exactly one current value | the current value, then changes | state |
| `SharedFlow` | a configurable replay buffer | the replayed values, then new ones | events |

Collecting a hot flow never completes. `toList()` on one waits for ever.

---

## `StateFlow`

```kotlin
class DownloadManager {
    val progress: StateFlow<Int>
        field = MutableStateFlow(0)

    suspend fun download() {
        for (p in listOf(30, 60, 100)) {
            delay(10.milliseconds)
            progress.value = p
        }
    }
}

val manager = DownloadManager()
val watcher = launch { manager.progress.collect { println("$it%") } }
manager.download()
delay(10.milliseconds)
watcher.cancel()
manager.progress.value     // => 100
// prints:
// 0%
// 30%
// 60%
// 100%
```

The explicit backing field (chapter 06) keeps the mutable side private. Older code writes `private val _progress = MutableStateFlow(0)` and `val progress = _progress.asStateFlow()`.

Two properties follow from "it holds one current value":

**It's conflated.** A slow collector skips intermediate values and gets the latest. Never count events with it.

**Equal values aren't emitted.** Setting the same value again does nothing:

```kotlin
val state = MutableStateFlow(listOf(1))
val seen = launch { state.collect { println("saw $it") } }
yield()
state.value = listOf(1)       // equal, so nobody is told
yield()
state.value = listOf(1, 2)
yield()
seen.cancel()
// prints:
// saw [1]
// saw [1, 2]
```

> ⚠️ **Gotcha:** Changing an object that's already inside isn't an update. With a `MutableList` as the value, `state.value.add(x)` tells nobody, and assigning the same list back compares equal and is dropped too. The value of a `StateFlow` must be immutable, and changes make a new one.

### Update atomically

Reading and then writing is a race when two coroutines do it. `update` retries until its result is based on the current value:

```kotlin
data class Cart(val items: List<String> = emptyList(), val open: Boolean = false)

val cart = MutableStateFlow(Cart())

coroutineScope {
    repeat(1000) { i -> launch(Dispatchers.Default) { cart.update { it.copy(items = it.items + "item$i") } } }
}
cart.value.items.size      // => 1000
```

With `cart.value = cart.value.copy(...)` in there, some of the items would be lost. The lambda may run more than once, so it must have no side effects.

---

## `SharedFlow`

For things that happen, rather than things that are:

```kotlin
class Bus {
    val events: SharedFlow<String>
        field = MutableSharedFlow()

    suspend fun publish(e: String) = events.emit(e)
}

val bus = Bus()
bus.publish("lost: nobody is listening")
val l1 = launch { bus.events.collect { println("one: $it") } }
val l2 = launch { bus.events.collect { println("two: $it") } }
yield()
bus.publish("saved")
yield()
l1.cancel(); l2.cancel()
// prints:
// one: saved
// two: saved
```

`MutableSharedFlow(replay = 1)` gives late collectors the last event. `emit` suspends until every collector has room. `tryEmit` doesn't suspend, and returns `false` if there's none.

> ⚠️ **Gotcha:** An event emitted while nobody is collecting is gone. If losing it would be a bug, it's not an event but state, and belongs in a `StateFlow` until something has dealt with it.

---

## Turning a cold flow hot

If three parts of a program collect the same database query, the query runs three times. `stateIn` and `shareIn` run it once and share the result:

```kotlin
fun temperatures(): Flow<Int> = flow {
    println("connecting")
    var t = 20
    while (true) { emit(t++); delay(10.milliseconds) }
}

val scope = CoroutineScope(Dispatchers.Default)
val current: StateFlow<Int> = temperatures().stateIn(
    scope = scope,
    started = SharingStarted.WhileSubscribed(5_000),
    initialValue = 0,
)

current.first { it >= 21 } >= 21       // => true
current.first { it >= 22 } >= 22       // => true
scope.cancel()
// prints: connecting
```

It connected once for two collectors. `started` decides when the source runs:

| Policy | Runs |
|---|---|
| `Eagerly` | at once, for the life of the scope |
| `Lazily` | from the first collector, for the life of the scope |
| `WhileSubscribed(ms)` | while there are collectors, plus a grace period |

`WhileSubscribed(5_000)` is the usual choice in UI code. The grace period keeps the source alive while a screen is being rebuilt.

---

## Channels

A `Channel` is a queue between coroutines. Each value goes to **one** receiver:

```kotlin
val jobs = Channel<Int>(capacity = 2)

val producer = launch {
    for (i in 1..4) {
        jobs.send(i)          // suspends when the buffer is full
    }
    jobs.close()              // no more values
}

val workers = List(2) { id ->
    launch { for (job in jobs) { println("job $job"); delay(5.milliseconds) } }
}
workers.joinAll()
// prints:
// job 1
// job 2
// job 3
// job 4
```

Iterating ends when the channel is closed and empty. Forget `close()` and the receivers wait for ever.

| Capacity | `send` |
|---|---|
| `RENDEZVOUS` (0, default) | waits for a receiver |
| a number | waits when that many are queued |
| `UNLIMITED` | never waits, and may use up memory |
| `CONFLATED` | never waits, and replaces the unread value |

> **Coming from Go/Python/JS:** Go's channels, nearly one for one: `select { }` exists too. But Go uses them for everything, since that's all it has. In Kotlin a channel is a low-level tool. Results come back through `async`, and streams are flows.

`receiveAsFlow()` turns a channel into a flow, which is handy for events that must be handled exactly once: unlike a `SharedFlow`, a channel keeps a value until somebody takes it.

---

## Choosing

| You need | Use |
|---|---|
| One result | `suspend fun` |
| A stream each caller runs for themselves | `Flow` |
| A current value that several watch | `StateFlow` |
| Broadcast events, loss acceptable | `SharedFlow` |
| Each item handled by one consumer | `Channel` |

---

## Rules of thumb

- State is a `StateFlow` of an immutable type, changed with `update`.
- Expose `StateFlow` and `SharedFlow`, never the mutable versions.
- If losing an event would be a bug, make it state.
- `stateIn` with `WhileSubscribed(5_000)` for UI state derived from a cold flow.
- Close channels from the sending side.
- Reach for a channel last, after `async` and `Flow`.
