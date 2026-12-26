# 03 — Null safety

*After this chapter you can read and write nullable types, unwrap them without `if` pyramids, and know the places where a `NullPointerException` can still happen.*

---

## Nullability is part of the type

`String` can't be `null`. `String?` can. They are different types, and the compiler won't let you use the second as the first:

```kotlin
val name: String = null       // Does not compile: null cannot be a value of a non-null type 'String'
val nickname: String? = null
nickname.length               // Does not compile: unsafe call on receiver of nullable type 'String?'
```

`T` is a subtype of `T?`, so passing a definite value where a nullable one is expected always works.

> **Coming from Java/C#:** This isn't an annotation or a linter. Code that could dereference `null` doesn't compile. `Optional` has no role in Kotlin, because `T?` does the job without a wrapper object.

> **Coming from Go/Python/JS:** Think of `T?` as the only way to say "might be missing". There are no zero values and no `undefined`. A `String` is always a real string.

---

## The four tools

```kotlin
data class Address(val city: String?)
data class User(val name: String, val address: Address?)

val ada = User("Ada", Address("London"))
val bob = User("Bob", null)
```

**Safe call `?.`** evaluates to `null` if the receiver is `null`. Chains stop at the first `null`:

```kotlin
ada.address?.city             // => "London"
bob.address?.city             // => null
bob.address?.city?.length     // => null
```

**Elvis `?:`** supplies a value for the `null` case:

```kotlin
bob.address?.city ?: "unknown"     // => "unknown"
```

The right-hand side can be `return` or `throw`, which is the usual way to write a guard clause:

```kotlin
fun cityLabel(user: User): String {
    val city = user.address?.city ?: return "no city"
    return city.uppercase()        // city is a String here, not a String?
}

cityLabel(ada)     // => "LONDON"
cityLabel(bob)     // => "no city"
```

**A plain `null` check** smart-casts, just like `is`:

```kotlin
fun shout(s: String?): String {
    if (s == null) return ""
    return s.uppercase() + "!"
}
```

**`?.let { }`** runs a block only for a non-null value:

```kotlin
ada.address?.city?.let { println("lives in $it") }    // prints: lives in London
bob.address?.city?.let { println("lives in $it") }
```

And there's a fifth you should avoid. `!!` asserts that a value isn't `null`, and throws if you're wrong:

```kotlin
bob.address!!.city     // Throws: NullPointerException
```

> ⚠️ **Gotcha:** `!!` throws an exception that says nothing about what was missing. If `null` really is impossible, say why with `requireNotNull` or `checkNotNull`, which take a message and return the non-null value:
>
> ```kotlin
> requireNotNull(bob.address) { "user ${bob.name} has no address" }
> // Throws: IllegalArgumentException: user Bob has no address
> ```

---

## Smart casts and `var`

The compiler smart-casts only when nothing could have changed the value since the check:

```kotlin
class Session {
    var token: String? = null

    fun header(): String {
        if (token != null) {
            return "Bearer " + token.trim()    // Does not compile: smart cast to 'String' is impossible
        }
        return ""
    }
}
```

Another thread could set `token` to `null` between the two reads. Read it once into a local:

```kotlin
class SafeSession {
    var token: String? = null

    fun header(): String {
        val t = token ?: return ""
        return "Bearer " + t.trim()
    }
}
```

This pattern is so common that a `val` copy followed by `?: return` should become automatic.

---

## Nullable collections and collections of nullables

The `?` goes on whatever can be missing. These are three different types:

| Type | The list | Its elements |
|---|---|---|
| `List<String>?` | may be `null` | never `null` |
| `List<String?>` | never `null` | may be `null` |
| `List<String?>?` | may be `null` | may be `null` |

```kotlin
val raw = listOf("1", "x", "3")
raw.map { it.toIntOrNull() }           // => [1, null, 3]
raw.mapNotNull { it.toIntOrNull() }    // => [1, 3]
listOf("a", null, "b").filterNotNull() // => [a, b]

val missing: List<String>? = null
missing.orEmpty()                      // => []
```

Prefer an empty list to a nullable one. It's rare that "no list" and "empty list" mean different things, and when they do, say so with a type (chapter 07).

---

## `lateinit`

Sometimes a value can't be set in the constructor, because a framework or a test's setup method provides it later. `lateinit var` keeps the type non-null and moves the check to the first read:

```kotlin
class Repo { fun find() = "row" }

class Service {
    lateinit var repo: Repo
    fun load() = repo.find()
}

Service().load()
// Throws: UninitializedPropertyAccessException: lateinit property repo has not been initialized
Service().apply { repo = Repo() }.load()   // => "row"
```

It works for non-primitive `var`s only. If you control construction, use a constructor parameter instead. If the value can be computed on demand, use `by lazy` (chapter 17).

---

## Where `null` still gets in

**Java code.** Java types carry no nullability, so the compiler gives you a *platform type*, shown as `String!` in error messages and the IDE. It lets you treat the value as either, and doesn't check:

```kotlin
val home = System.getProperty("no.such.property")    // String!
home.length                                          // Throws: NullPointerException
```

Annotate the type yourself at the boundary, and everything after it is checked:

```kotlin
val safeHome: String? = System.getProperty("no.such.property")
safeHome?.length      // => null
```

Many Java libraries carry `@Nullable`/`@NotNull` annotations, which Kotlin honours (chapter 20).

**Initialisation order.** A constructor that calls an overridable function, or reads a property declared further down, can see a field before it's set:

```kotlin
open class Base {
    init { describe() }
    open fun describe() {}
}

class Derived : Base() {
    private val label = "ready"
    override fun describe() { println("label is $label") }
}

Derived()    // prints: label is null
```

`label` is a non-null `String`, and it printed `null`. Never call an `open` function from a constructor.

**Maps.** `map[key]` returns `V?`, because the key may be absent. That's not a leak but the type telling the truth. `getValue` throws instead, with the key in the message:

```kotlin
val ages = mapOf("Ada" to 36)
ages["Bob"]              // => null
ages["Bob"] ?: 0         // => 0
ages.getValue("Bob")     // Throws: NoSuchElementException: Key Bob is missing in the map.
```

---

## Rules of thumb

- Make a type nullable only when "missing" is a real case. Then handle it once, near the edge.
- `?: return` and `?: throw` at the top of a function beat nested `?.let`.
- Copy a nullable `var` property into a local `val` before testing it.
- Avoid `!!`. When `null` is impossible, use `requireNotNull` or `checkNotNull` with a message.
- Give Java return values an explicit Kotlin type.
- Return an empty collection, not `null`.
