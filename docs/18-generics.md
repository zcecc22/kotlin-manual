# 18 — Generics and variance

*After this chapter you can write generic functions and classes, read `in` and `out`, and use `reified` to get around erasure.*

---

## The basics

```kotlin
class Stack<T> {
    private val items = ArrayDeque<T>()
    fun push(x: T) = items.addLast(x)
    fun pop(): T? = items.removeLastOrNull()
}

fun <T> List<T>.second(): T = this[1]

val stack = Stack<Int>()
stack.push(1)
stack.push(2)
stack.pop()                      // => 2
listOf("a", "b").second()        // => "b"
```

Type arguments are inferred where possible. For a function, the parameters come before the name.

A constraint restricts `T` and gives you its members:

```kotlin
fun <T : Comparable<T>> List<T>.maxOrDefault(default: T): T = maxOrNull() ?: default

listOf(3, 9, 4).maxOrDefault(0)          // => 9
emptyList<Int>().maxOrDefault(0)         // => 0
```

For more than one, use `where T : CharSequence, T : Comparable<T>` after the signature.

> ⚠️ **Gotcha:** An unconstrained `T` includes nullable types, because its implicit bound is `Any?`. `fun <T> first(xs: List<T>): T` may well return `null`. Write `<T : Any>` to rule that out. To say "non-null, whatever T is", write `T & Any`:
>
> ```kotlin
> fun <T> orElse(value: T, default: T & Any): T & Any = value ?: default
>
> orElse<String?>(null, "x")      // => "x"
> ```

---

## Why variance exists

A `String` is an `Any`. Is a list of strings a list of `Any`? It depends on whether you can write to it:

```kotlin
val strings: List<String> = listOf("a")
val anys: List<Any> = strings                  // fine: you can only read

val mutableStrings: MutableList<String> = mutableListOf("a")
val mutableAnys: MutableList<Any> = mutableStrings       // Does not compile: initializer type mismatch: expected 'MutableList<Any>', actual 'MutableList<String>'
```

If the last line compiled, you could call `mutableAnys.add(42)`, and there'd be a number in a list of strings.

So a type that only **produces** `T` can be treated as producing something more general. A type that only **consumes** `T` works the other way round.

---

## `out` and `in` at the declaration

You say which one a class is, once, where you declare it:

```kotlin
interface Source<out T> {
    fun next(): T
}

interface Sink<in T> {
    fun put(item: T)
}

fun readAny(s: Source<Any>): Any = s.next()

val strSource = object : Source<String> { override fun next() = "text" }
readAny(strSource)          // => "text"

val anySink = object : Sink<Any> { override fun put(item: Any) = println("got $item") }
val strSink: Sink<String> = anySink
strSink.put("hello")        // prints: got hello
```

| | Name | `T` appears | Example | Subtyping |
|---|---|---|---|---|
| `out T` | covariant | only in results | `List<out E>`, `Flow<out T>` | `Source<String>` is a `Source<Any>` |
| `in T` | contravariant | only in parameters | `Comparable<in T>` | `Sink<Any>` is a `Sink<String>` |
| `T` | invariant | both | `MutableList<E>` | none |

The compiler enforces it: with `out T`, a function that takes a `T` doesn't compile.

> **Coming from Java/C#:** C# has the same keywords in the same place. Java has no declaration-site variance, so it repeats `? extends T` and `? super T` at each use. Those are Kotlin's `out T` and `in T`.

---

## Variance at the use site

For an invariant class you can say how *you'll* use it. `out` here means "I'll only read from this one":

```kotlin
fun <T> copyAll(from: MutableList<out T>, to: MutableList<in T>) {
    for (x in from) to.add(x)
}

val target = mutableListOf<Any>(0)
copyAll(mutableListOf("a", "b"), target)
target       // => [0, a, b]
```

If you accept `List` rather than `MutableList`, you don't need this. It's one more reason for read-only types in signatures.

### Star projection

`List<*>` is a list of something unknown. You can read elements as `Any?`, and add nothing:

```kotlin
fun describe(x: Any): String = when (x) {
    is List<*> -> "list of ${x.size}"
    is Map<*, *> -> "map of ${x.size}"
    else -> "other"
}

describe(listOf(1, 2))     // => "list of 2"
```

---

## Erasure and `reified`

Type arguments don't exist at runtime. A `List<String>` is only a `List`, so this can't be tested:

```kotlin
fun check1(x: Any) = x is List<String>       // Does not compile: cannot check for instance of erased type 'List<String>'
fun <T> isA(x: Any) = x is T                 // Does not compile: cannot check for instance of erased type 'T'
```

An `inline` function is copied to its call site, where the type is known. So its type parameters can be `reified`, and used like real types:

```kotlin
inline fun <reified T> List<*>.only(): List<T> = filter { it is T }.map { it as T }

inline fun <reified T : Enum<T>> parseEnum(s: String): T? =
    enumValues<T>().find { it.name.equals(s, ignoreCase = true) }

enum class Color { RED, BLUE }

listOf(1, "a", 2.0, "b").only<String>()      // => [a, b]
parseEnum<Color>("blue")                     // => BLUE
```

(`filterIsInstance<String>()` in the standard library is exactly the first one.)

This is how `Json.decodeFromString<User>(text)` knows what to build without being handed a class object.

> ⚠️ **Gotcha:** An unchecked cast succeeds immediately and fails somewhere else:
>
> ```kotlin
> @Suppress("UNCHECKED_CAST")
> val ints = listOf("a") as List<Int>
> ints.size           // => 1
> ints[0] + 1         // Throws: ClassCastException
> ```
>
> When you see an unchecked cast warning, it's telling you that the error will come later, from an innocent line.

---

## When not to

Generics are worth it for containers and for functions that don't care what the type is. If a type parameter shows up only once in a signature, it's probably unnecessary: `fun <T : Shape> draw(s: T)` is `fun draw(s: Shape)`. If you find yourself testing `when (x) { is A -> ... }` on a generic value, you want an interface or a sealed type.

---

## Rules of thumb

- Take `List`, `Collection`, `Iterable` rather than mutable types, and variance rarely comes up.
- `out` if the class only produces `T`, `in` if it only consumes it.
- `<T : Any>` unless `null` is really welcome.
- `inline` + `reified` instead of passing a `KClass`.
- Treat "unchecked cast" as an error, or explain in a comment why it's safe.
