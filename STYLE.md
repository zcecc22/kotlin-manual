# Kotlin Style Guide

Rules, not preferences. Each one is decidable: given a piece of code, you can say whether it follows the rule.

The ordering is by how often it comes up in review. If you only internalise the first four sections you will write code that looks like it belongs.

---

## 1. Formatting

Set `kotlin.code.style=official` in `gradle.properties` and let the IDE or a formatter do the rest (chapter 23). What the formatter won't decide for you:

**Four spaces, no tabs, no semicolons.** Lines up to 120 characters.

**Trailing commas in multi-line lists.** They make diffs smaller and reordering painless.

```kotlin
// Good
data class User(
    val id: Int,
    val name: String,
    val email: String?,
)
```

**A call or declaration that doesn't fit on a line gets one argument per line.** Not two, not "as many as fit".

**Break before `.` and `?.` in long chains,** one call per line. Two calls may stay on one line.

```kotlin
// Good
val names = orders
    .filter { it.paid }
    .map { it.customer }
    .distinct()

// Bad
val names = orders.filter { it.paid }.map { it.customer }.distinct().sortedBy { it.length }.take(10)
```

**Braces for every multi-line branch.** A one-line `if (x) return` needs none. An `if`/`else` where one branch has braces has them on both.

**One blank line between functions,** none after an opening brace.

---

## 2. Naming

| Kind | Style | Example |
|---|---|---|
| Class, interface, object | `UpperCamelCase` | `OrderStore`, `HttpClient` |
| Function, property, parameter | `lowerCamelCase` | `sendInvoice`, `isActive` |
| `const val`, deeply immutable top-level `val` | `UPPER_SNAKE_CASE` | `MAX_RETRIES` |
| Enum constant | `UPPER_SNAKE_CASE` | `IN_PROGRESS` |
| Package | lower case, no underscores | `shop.orders` |
| Test function | a sentence in backticks | `` `rejects empty carts` `` |

**Acronyms are words:** `HttpUrl`, `parseJson`, `userId`. Two-letter ones may stay upper case in class names: `IOException`.

**No `get` prefix.** A cheap value is a property: `user.fullName`. A function that does work says which: `load`, `fetch`, `compute`, `find`.

**`find` may return `null`. `get` and `require` throw.** `xOrNull` when both exist.

**Booleans read as statements:** `isEmpty`, `hasAccess`, `canRetry`. Never negated: `isEnabled`, not `isNotEnabled`.

**A function that returns a changed copy is a participle, one that changes in place is a verb:** `sorted()` and `sort()`.

**No `I` prefix, no `Impl` suffix.** Name an implementation for what's special about it: `SqlOrderStore`, `FakeOrderStore`.

**No `Manager`, `Helper`, `Util`.** They describe nothing.

---

## 3. Declarations

**`val` unless reassigned.** The IDE underlines a `var` that needn't be one.

**Public functions and properties declare their type.** Locals and private ones may infer it.

```kotlin
// Good
fun activeUsers(): List<User> = users.filter { it.isActive }

// Bad — the public type is an implementation detail
fun activeUsers() = users.filter { it.isActive }
```

**Expression body if the function is a single expression.** Block body as soon as there's a second statement. No `run { }` to squeeze one into the other.

**Default arguments, not overloads.**

**Name every argument that is a `Boolean`, a `null` or a bare number,** and all arguments when two neighbours have the same type.

```kotlin
// Good
resize(width = 100, height = 50, keepRatio = true)

// Bad
resize(100, 50, true)
```

**Top-level functions, not `object Utils`.** A companion object holds factories and constants for its class, nothing else.

**Narrowest visibility that works.** `private` first, then `internal`, then public.

**Order inside a class:** properties, `init`, functions, companion object. Put related functions next to each other rather than sorting them by visibility.

---

## 4. Null

**No `!!`.** Not "sparingly": none. Use `?:`, `requireNotNull(x) { "why" }`, or change the type (chapter 03).

**Handle `null` once, at the top:**

```kotlin
// Good
fun send(order: Order?) {
    val email = order?.customer?.email ?: return
    mailer.send(email)
}

// Bad
fun send(order: Order?) {
    order?.let { o ->
        o.customer?.let { c ->
            c.email?.let { mailer.send(it) }
        }
    }
}
```

**Never return a nullable collection.** Return an empty one.

**Values from Java get an explicit Kotlin type** at the point where they enter.

**No `lateinit` where a constructor parameter would work.**

---

## 5. Types and data

**Data is a `data class` with `val`s only.** Changes go through `copy`.

**Alternatives are a `sealed interface`,** not a class with flags and nullable fields (chapter 07).

```kotlin
// Good
sealed interface Upload {
    data class Running(val percent: Int) : Upload
    data class Failed(val reason: String) : Upload
    data object Done : Upload
}

// Bad
class Upload(val percent: Int?, val error: String?, val done: Boolean)
```

**No `else` in a `when` over your own enum or sealed type.**

**Identifiers of different things have different types:** `value class UserId(val value: String)`.

**Destructure data classes by name:** `(val id, val name) = user`. Positional destructuring only for `Pair`, map entries and the like.

**No `Pair` or `Triple` in a public signature.**

**Read-only collection types in signatures.** `MutableList` only as a local or a private property.

**`Duration` for lengths of time,** never `timeoutMs: Long`.

---

## 6. Functions and lambdas

**`it` only in a one-line, non-nested lambda.** Otherwise, name the parameter.

**One scope function per expression, and never nested** (chapter 08).

| Use | For |
|---|---|
| `apply` | configuring an object |
| `also` | a side effect in passing |
| `let` | a transformation after `?.` |
| `with` | several calls on one object |

**Function reference if the lambda only forwards its argument:** `map(::parse)`, not `map { parse(it) }`.

**`for` for side effects, collection functions for values.** `forEach` only at the end of a chain.

```kotlin
// Good
for (user in users) notify(user)

// Bad
users.forEach { user -> notify(user) }
```

**A named operation instead of `fold`,** if there is one: `sumOf`, `groupBy`, `associateBy`, `maxByOrNull`.

**No more than one lambda parameter outside the parentheses,** and if there are several, name them all.

**`inline` only for functions with lambda parameters.**

---

## 7. Extensions

**An extension if it needs only public members, a member if it needs private state.**

**No public extensions on `Any`, `String` or `Int`** unless the function would be at home in the standard library. Make file-local ones `private`.

**Conversions are `toX()`** when they create something new, and `asX()` when they return a view of the same data.

---

## 8. Coroutines

**`suspend` functions are main-safe.** Whoever blocks, switches the dispatcher (chapter 11).

**A function either suspends or starts something, not both.** Functions that launch are extensions on `CoroutineScope`. Functions that return a `Flow` aren't `suspend`.

**No `GlobalScope`. No `runBlocking`** outside `main` and bridges to blocking code. **No `Job()` as an argument** to a builder.

**Every scope you create, you cancel.**

**Inject dispatchers.** `Dispatchers.IO` shows up only as a default argument.

**Never swallow `CancellationException`.** So no `runCatching` and no bare `catch (e: Exception)` around suspending calls.

**Expose `StateFlow`, `SharedFlow` and `Flow`,** never the mutable versions:

```kotlin
// Good
val state: StateFlow<State>
    field = MutableStateFlow(State())

// Bad
val state = MutableStateFlow(State())
```

**`MutableStateFlow.update { }`** whenever the new value depends on the old one.

**Every fan-out has a limit, every remote call a timeout** (chapter 16).

---

## 9. Errors

**`require` for arguments, `check` for state, `error` for the impossible,** each with a message that contains the offending value.

**An expected failure is a return value:** `null` if there's one kind, a sealed type if there are several (chapter 10).

**Catch the narrowest type,** around the fewest lines.

**Wrap with the cause:** `throw ConfigException("...", e)`.

**No empty `catch`** without a comment that explains it.

**Messages are lower-case phrases without a full stop,** so they can be embedded: `"port out of range: 99999"`.

**`use` for everything closeable.**

---

## 10. Comments and documentation

**KDoc on every public declaration of a library,** and in applications wherever the signature doesn't say it all. The first sentence stands alone.

**Comment why, not what.**

**No commented-out code.** Git remembers.

**`TODO` has an owner or a ticket,** or it isn't a plan.

**`@Suppress` is at the narrowest scope, with a reason next to it.**

---

## 11. Files and packages

**Packages by feature,** not by layer (chapter 21).

**A file holds one main class, named after it,** or a group of related small declarations, named for what they have in common: `OrderEvents.kt`. A sealed type and its cases always share a file.

**No `Utils.kt`, no `Extensions.kt`.** `Money.kt` holds the money functions, extensions included.

**No wildcard imports,** other than for a DSL or a test.

---

## 12. Tests

**The name is a sentence that's true if the test passes.**

**One behaviour per test.** Several assertions are fine if they describe one outcome.

**Compare whole values** with `assertEquals(expected, actual)`.

**Fakes, not mocks** (chapter 22).

**`runTest` for coroutines, and no real delays.**

---

## 13. Review checklist

- [ ] Formatter run, no warnings, trailing commas in multi-line lists
- [ ] No `!!`, no nullable collections, `null` handled at the top
- [ ] No `var` that could be a `val`, no mutable collection in a signature
- [ ] Public functions have explicit return types
- [ ] Boolean and numeric arguments are named
- [ ] Alternatives are sealed types, and `when` over them has no `else`
- [ ] Data classes are destructured by name
- [ ] Scope functions aren't nested, and `it` isn't used in long lambdas
- [ ] `suspend` functions are main-safe, dispatchers are injected
- [ ] No `CancellationException` swallowed, every scope cancelled somewhere
- [ ] `require` and `check` messages include the bad value
- [ ] Everything closeable is in a `use`

---

## Sources

This guide condenses the official conventions, reordered by frequency, and adds rules where they leave a choice open:

- [Kotlin coding conventions](https://kotlinlang.org/docs/coding-conventions.html)
- [Library authors' guidelines](https://kotlinlang.org/docs/api-guidelines-introduction.html)
- [Android's Kotlin style guide](https://developer.android.com/kotlin/style-guide), for file structure
- [Coroutines best practices](https://developer.android.com/kotlin/coroutines/coroutines-best-practices), which apply beyond Android

Where this manual's chapters found a specific trap, the rule here follows the chapter.
