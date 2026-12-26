# 10 — Errors

*After this chapter you can decide between an exception, a `null` and a typed result, throw the right exception type, and clean up resources reliably.*

---

## Exceptions are unchecked

`throw`, `try`, `catch` and `finally` work as in Java, except that nothing makes you handle or declare anything:

```kotlin
fun readPort(text: String): Int {
    val port = text.toInt()                         // may throw NumberFormatException
    if (port !in 1..65535) throw IllegalArgumentException("port out of range: $port")
    return port
}

readPort("99999")     // Throws: IllegalArgumentException: port out of range: 99999
```

> **Coming from Java/C#:** There are no checked exceptions and no `throws` clause. Calling Java's `Files.readString` compiles without a `try`, and can still throw `IOException`. When a function throws something callers should plan for, say so in its KDoc.

> **Coming from Go/Python/JS:** Compared to Go, an error you forget about isn't lost: it unwinds until somebody catches it. The other side is that a signature doesn't tell you a call can fail, which is the reason for the next sections.

---

## `require`, `check`, `error`

Three functions cover most throwing:

```kotlin
class Door {
    private var open = false

    fun knock(times: Int) {
        require(times > 0) { "times must be positive, was $times" }
        check(!open) { "door is already open" }
        open = true
    }
}

val door = Door()
door.knock(0)     // Throws: IllegalArgumentException: times must be positive, was 0
door.knock(1)
door.knock(1)     // Throws: IllegalStateException: door is already open
error("can't happen")    // Throws: IllegalStateException: can't happen
```

| Function | Throws | Means |
|---|---|---|
| `require(cond) { }` | `IllegalArgumentException` | the caller passed something wrong |
| `check(cond) { }` | `IllegalStateException` | the object isn't in a state for this |
| `error(msg)` | `IllegalStateException` | this line should be unreachable |

These report *bugs*. You don't catch them, you fix the code. The message lambda only runs on failure, so it can be expensive.

---

## Expected failures belong in the return type

A user typing a wrong date isn't a bug, and neither is a missing record. If the caller is supposed to deal with it, put it in the type.

**`null`** when there's just one way to fail, and the reason is obvious:

```kotlin
fun findUser(id: Int): String? = mapOf(1 to "Ada")[id]

findUser(2) ?: "nobody"     // => "nobody"
```

**A sealed result** when the caller needs to know what went wrong:

```kotlin
sealed interface TransferResult {
    data class Done(val newBalance: Int) : TransferResult
    data class Insufficient(val missing: Int) : TransferResult
    data object AccountClosed : TransferResult
}

fun transfer(balance: Int, amount: Int, closed: Boolean = false): TransferResult = when {
    closed -> TransferResult.AccountClosed
    amount > balance -> TransferResult.Insufficient(amount - balance)
    else -> TransferResult.Done(balance - amount)
}

when (val r = transfer(100, 130)) {
    is TransferResult.Done -> println("ok, ${r.newBalance} left")
    is TransferResult.Insufficient -> println("${r.missing} short")
    TransferResult.AccountClosed -> println("closed")
}
// prints: 30 short
```

The compiler now insists that every caller considers every outcome. **An exception** remains right for everything else: broken connections, full disks, corrupted files. They can happen on any line, and are usually handled in one place far up.

---

## Catching

```kotlin
fun loadCount(text: String): Int = try {
    text.trim().toInt()
} catch (e: NumberFormatException) {
    0
}

loadCount(" 7 ")     // => 7
loadCount("x")       // => 0
```

Catch the narrowest type, as close as possible to where you can do something useful. Keep the `try` body small, so you know which line you're guarding.

When you rethrow in your own terms, pass the original as the cause:

```kotlin
class ConfigException(message: String, cause: Throwable? = null) : Exception(message, cause)

fun parseTimeout(text: String): Int = try {
    text.toInt()
} catch (e: NumberFormatException) {
    throw ConfigException("timeout is not a number: '$text'", e)
}

parseTimeout("5s")     // Throws: ConfigException: timeout is not a number: '5s'
```

> ⚠️ **Gotcha:** Never catch `Exception` or `Throwable` around code that suspends unless you rethrow `CancellationException`. Coroutines use it to stop, and swallowing it leaves a coroutine that can't be cancelled (chapter 12).

---

## `Result` and `runCatching`

The standard library has a `Result<T>` that holds a value or an exception:

```kotlin
val r = runCatching { "12a".toInt() }
r.isFailure                                   // => true
r.getOrDefault(0)                             // => 0
runCatching { "12".toInt() }.map { it * 2 }.getOrThrow()    // => 24
r.fold(onSuccess = { "got $it" }, onFailure = { "failed: ${it::class.simpleName}" })
// => "failed: NumberFormatException"
```

It's useful for carrying an outcome across a boundary, such as a callback or a queue. As a general replacement for `try` it's a trap: `runCatching` catches **every** `Throwable`, including your own bugs, `OutOfMemoryError` and coroutine cancellation. Prefer `try` with a specific type.

---

## Cleaning up: `use`

`use` closes any `AutoCloseable` when the block ends, however it ends:

```kotlin
class Connection : AutoCloseable {
    fun query() = "rows"
    override fun close() = println("closed")
}

Connection().use { it.query() }
// => "rows"
// prints: closed
```

> **Coming from Java/C#:** This is try-with-resources or C#'s `using`, as an ordinary function. If both the block and `close` throw, the second exception is attached to the first as suppressed.

For things that aren't closeable, use `try`/`finally`:

```kotlin
val lock = java.util.concurrent.locks.ReentrantLock()
lock.lock()
try {
    println("exclusive")
} finally {
    lock.unlock()
}
// prints: exclusive
```

(For locks in particular, `withLock { }` does that for you. Chapter 15.)

---

## Rules of thumb

- `require` for arguments, `check` for state, `error` for the impossible. Always with a message that includes the bad value.
- Bugs throw. Expected outcomes are `null` or a sealed type.
- Catch specific types, in the smallest `try` that works.
- Always pass the cause when wrapping.
- `use` for everything closeable.
- Don't use `runCatching` as a habit, and never around suspending code.
- A `catch` block that's empty needs a comment explaining why, or it's a bug.
