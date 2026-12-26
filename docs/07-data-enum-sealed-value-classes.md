# 07 — Data, enum, sealed and value classes

*After this chapter you can model a domain so that invalid states don't compile, using the four kinds of class made for holding data.*

---

## Data classes

`data` generates `equals`, `hashCode`, `toString`, `copy` and destructuring from the primary constructor's properties:

```kotlin
data class User(val id: Int, val name: String, val email: String? = null)

val ada = User(1, "Ada")
ada                                 // => User(id=1, name=Ada, email=null)
ada == User(1, "Ada")               // => true
ada.copy(email = "ada@example.com") // => User(id=1, name=Ada, email=ada@example.com)
```

`copy` is how you "change" immutable data: it makes a new object with some properties replaced.

> **Coming from Java/C#:** It's a `record` with `copy` and default arguments.

> ⚠️ **Gotcha:** Only constructor properties count. One declared in the body is ignored by `equals`, `toString` and `copy`:
>
> ```kotlin
> data class Page(val url: String) {
>     var visits = 0
> }
>
> val p1 = Page("/").apply { visits = 5 }
> p1 == Page("/")        // => true
> p1.copy().visits       // => 0
> ```

> ⚠️ **Gotcha:** `copy` is shallow. If a property is a mutable list, the copy shares it. Use `val` properties of immutable types throughout, and the problem disappears.

---

## Destructuring

There are two ways to take an object apart, and the difference matters.

**By name**, with `val` inside the parentheses: each variable is matched to the property of that name. Order is irrelevant, and `=` renames: <!-- Kotlin 2.5+ -->

```kotlin
(val name, val userId = id) = ada
name        // => "Ada"
userId      // => 1
```

**By position**, with `val` outside: the first variable gets the first constructor property, whatever it's called:

```kotlin
val (id, who) = ada
who         // => "Ada"
```

Square brackets also mean "by position", and say so: `val [id, who] = ada`.

> ⚠️ **Gotcha:** Positional destructuring of a data class breaks silently when someone reorders or inserts a property:
>
> ```kotlin
> data class Login(val username: String, val email: String)
>
> val (email, username) = Login("ada", "ada@example.com")
> email     // => "ada"
> ```
>
> Use it for things that really are positional, such as `Pair`, map entries and lists. For data classes, destructure by name. JetBrains plans to make plain parentheses match by name in a future version, so avoiding positional `val (a, b)` on data classes also saves a migration.

---

## Enum classes

A fixed set of constants, each of which can carry data and behaviour:

```kotlin
enum class Priority(val weight: Int) {
    LOW(1), NORMAL(5), HIGH(10);

    fun atLeast(other: Priority) = weight >= other.weight
}

Priority.HIGH.atLeast(Priority.NORMAL)    // => true
Priority.entries                          // => [LOW, NORMAL, HIGH]
Priority.valueOf("LOW").weight            // => 1
Priority.valueOf("URGENT")                // Throws: IllegalArgumentException
Priority.entries.find { it.name == "URGENT" }    // => null
Priority.LOW < Priority.HIGH              // => true   declaration order
```

`entries` replaces the older `values()`, which allocated a new array each time.

Never store `ordinal` in a file or database: inserting a constant shifts it. Store `name`, or an explicit code.

---

## Sealed types

An enum has one instance per case. A sealed type is a closed set of *types*, each with its own data. This is how you say "one of these, and nothing else":

```kotlin
sealed interface Payment {
    data class Card(val last4: String, val expired: Boolean) : Payment
    data class Transfer(val iban: String) : Payment
    data object Cash : Payment
}

fun label(p: Payment): String = when (p) {
    is Payment.Card -> "card ending ${p.last4}"
    is Payment.Transfer -> "transfer to ${p.iban}"
    Payment.Cash -> "cash"
}

label(Payment.Card("4242", expired = false))    // => "card ending 4242"
label(Payment.Cash)                             // => "cash"
```

All direct subtypes must be in the same package and module, so the compiler knows the full list and checks that `when` covers it (chapter 04).

`data object` is a plain `object` with a readable `toString`. Use it for the cases that carry no data.

> **Coming from Go/Python/JS:** This is TypeScript's discriminated union or Rust's `enum`. Go has no equivalent, and the closest habit is an interface with an unexported method.

### Making invalid states unrepresentable

This class allows eight combinations, of which three make sense:

```kotlin
data class LooseState(
    val loading: Boolean,
    val error: String?,
    val rows: List<String>?,
)
```

What does `loading = true` with an `error` mean? Every reader has to guess. The sealed version has no such states:

```kotlin
sealed interface LoadState {
    data object Loading : LoadState
    data class Failed(val message: String) : LoadState
    data class Ready(val rows: List<String>) : LoadState
}

fun render(s: LoadState) = when (s) {
    LoadState.Loading -> "spinner"
    is LoadState.Failed -> "error: ${s.message}"
    is LoadState.Ready -> if (s.rows.isEmpty()) "nothing here" else s.rows.joinToString()
}

render(LoadState.Failed("timeout"))      // => "error: timeout"
render(LoadState.Ready(emptyList()))     // => "nothing here"
```

And inside the `Ready` branch, `rows` is simply there. No `!!`, no "this can't be null here" comment. Whenever a class has several nullable properties that are "only set if", it wants to be a sealed type.

Use `sealed interface` by default. Use `sealed class` when all cases share stored state or a constructor.

---

## Value classes

A value class wraps one value in a new type that costs nothing at runtime in most uses:

```kotlin
@JvmInline
value class UserId(val value: String)

@JvmInline
value class OrderId(val value: String)

fun cancelOrder(order: OrderId, by: UserId) = "order ${order.value} cancelled by ${by.value}"

cancelOrder(OrderId("o-7"), UserId("u-1"))    // => "order o-7 cancelled by u-1"
cancelOrder(UserId("u-1"), OrderId("o-7"))    // Does not compile: argument type mismatch
```

With two `String` parameters that last mistake compiles and ships. The compiler passes the raw `String` around and uses the wrapper only for checking.

They can validate and have members, which makes them good for units and identifiers:

```kotlin
@JvmInline
value class Percent(val value: Int) {
    init { require(value in 0..100) { "not a percentage: $value" } }
    operator fun plus(o: Percent) = Percent(value + o.value)
}

Percent(60) + Percent(30)     // => Percent(value=90)
Percent(60) + Percent(50)     // Throws: IllegalArgumentException: not a percentage: 110
```

The wrapper does get allocated when the value is used as a nullable, a generic argument (`List<UserId>`) or an interface. That's rarely a reason not to use one. `kotlin.time.Duration` and `Result` in the standard library are value classes.

<!-- Kotlin 2.5, experimental --> Kotlin 2.5 has an experimental flag for value classes with several properties. Until it's stable, use a data class for those.

---

## `typealias` is only a nickname

```kotlin
typealias Headers = Map<String, List<String>>

fun count(h: Headers) = h.size
count(mapOf("Accept" to listOf("*/*")))    // => 1
```

An alias creates no new type. It shortens a long one, and gives no protection against mixing things up. For that, use a value class.

---

## Choosing

| You have | Use |
|---|---|
| Several values that travel together | `data class` |
| A fixed set of constants | `enum class` |
| A fixed set of cases with different data | `sealed interface` |
| One value that needs its own type | `value class` |
| Identity, lifecycle, mutable state | plain `class` |
| Two values, once, inside a function | `Pair` with `a to b` |

`Pair` and `Triple` are fine locally. In a public signature, `first` and `second` tell the reader nothing, so write a data class.

---

## Rules of thumb

- Data classes hold `val`s of immutable types, and change through `copy`.
- Destructure data classes by name, `Pair` and map entries by position.
- Several nullable or boolean properties that depend on each other are a sealed type.
- No `else` in a `when` over your own sealed type.
- Wrap identifiers in value classes as soon as two of them share a type.
- Never persist an enum's `ordinal`.
