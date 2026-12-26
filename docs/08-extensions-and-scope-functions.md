# 08 — Extensions and scope functions

*After this chapter you can add functions to types you don't own, and pick the right one of `let`, `run`, `with`, `apply` and `also`, or none of them.*

---

## Extension functions

A function can be declared so that it's called like a method of an existing type:

```kotlin
fun String.initials(): String =
    split(" ").mapNotNull { it.firstOrNull()?.uppercase() }.joinToString("")

"ada king lovelace".initials()     // => "AKL"
```

The type before the dot is the *receiver*, and `this` is the object the function was called on. Nothing is added to `String`: the compiler produces a static function that takes the string as its first argument.

Extensions can be properties too, computed on every read since there's nowhere to store anything:

```kotlin
val String.wordCount: Int
    get() = split(Regex("\\s+")).count { it.isNotEmpty() }

"to be or not".wordCount     // => 4
```

Most of the standard library is extensions. That's how `java.util.List` gets `map` and `filter`, and why the IDE finds functions when you type a dot.

> **Coming from Java/C#:** Same feature as C#'s extension methods. In Java this would be `StringUtils.initials(s)`, which nobody discovers.

### They're resolved statically

The function is chosen by the *declared* type, at compile time. There's no overriding:

```kotlin
open class Shape
class Circle : Shape()

fun Shape.label() = "shape"
fun Circle.label() = "circle"

val s: Shape = Circle()
s.label()            // => "shape"
Circle().label()     // => "circle"
```

> ⚠️ **Gotcha:** If a class has a member with the same signature, the member always wins. Your extension is never called:
>
> ```kotlin
> class Box { fun size() = 1 }
> fun Box.size() = 99       // Warning: extension is shadowed by member
>
> Box().size()     // => 1
> ```
>
> So a library that adds a member later can silently take over from your extension.

An extension sees only public members, and must be imported like any other top-level function: `import shop.text.initials`.

### Nullable receivers

An extension on a nullable type can be called on `null`, because it's just an argument:

```kotlin
fun String?.orDash(): String = if (isNullOrBlank()) "-" else this

val missing: String? = null
missing.orDash()     // => "-"
"x".orDash()         // => "x"
```

---

## When to write one

- To add a domain operation to a type you don't own: `Instant.isWeekend()`.
- To keep a class small. Its members are what needs private state, and everything else can be an extension next to it.
- To convert at a boundary: `fun UserRow.toUser(): User`.

Don't put extensions on `Any` or `String` that make sense in one file only. They show up in completion for everybody. Make those `private`.

---

## The five scope functions

Each runs a block with an object at hand. They differ in two things: how the block refers to the object, and what the call returns.

| | Object is `this` | Object is `it` |
|---|---|---|
| **Returns the object** | `apply` | `also` |
| **Returns the block's result** | `run`, `with(x)` | `let` |

They add no capability. They only save a variable or a repetition.

**`apply`: configure, then hand back.** The main use is for Java-style objects with setters:

```kotlin
val builder = StringBuilder().apply {
    append("a")
    append("b")
    setLength(1)
}
builder.toString()     // => "a"
```

**`also`: do something on the side**, without disturbing the expression:

```kotlin
val numbers = mutableListOf(3, 1, 2)
    .also { println("before: $it") }
    .apply { sort() }
numbers
// => [1, 2, 3]
// prints: before: [3, 1, 2]
```

**`let`: transform**, mostly after a safe call (chapter 03):

```kotlin
val input: String? = " 42 "
input?.trim()?.let { it.toInt() * 2 }     // => 84
```

**`with` and `run`: many calls on one object**, returning something else:

```kotlin
data class Rect(val w: Int, val h: Int)

with(Rect(3, 4)) { w * h }       // => 12
```

`run` is the same as an extension, for use after `?.`. Without a receiver, `run { ... }` is just a block that returns a value.

---

## Not overusing them

Scope functions are easy to write and hard to read once they nest. This is real-world style, and it's bad:

```kotlin
data class User(val name: String?, val email: String?)

// Bad: which `it`? what's returned? what if the name is null?
fun sendBad(user: User?) =
    user?.let {
        it.email?.let { e ->
            it.name?.run { "to $e: hi $this" }
        }
    } ?: "skipped"

// Good
fun send(user: User?): String {
    val email = user?.email ?: return "skipped"
    val name = user.name ?: return "skipped"
    return "to $email: hi $name"
}

send(User("Ada", "ada@example.com"))        // => "to ada@example.com: hi Ada"
send(User(null, "ada@example.com"))         // => "skipped"
```

> ⚠️ **Gotcha:** `x?.let { a() } ?: b()` is not `if`/`else`. If `x` isn't `null` but `a()` returns `null`, then `b()` runs as well:
>
> ```kotlin
> fun save(s: String): String? { println("saving $s"); return null }
>
> "data".let { save(it) } ?: println("nothing to save")
> // prints:
> // saving data
> // nothing to save
> ```
>
> Use a real `if (x != null) ... else ...` when both branches do work.

---

## `takeIf` and `takeUnless`

These turn a value into `null` when a condition fails, which combines well with `?:`:

```kotlin
"8080".toInt().takeIf { it in 1024..65535 } ?: 0     // => 8080
"80".toInt().takeIf { it in 1024..65535 } ?: 0       // => 0
```

---

## Rules of thumb

- An extension is a top-level function with nicer syntax: no overriding, no private access.
- Members for what needs private state, extensions for the rest.
- `apply` to configure, `also` for side effects, `let` after `?.`, `with` for many calls on one object.
- Never nest scope functions. Never use two in one expression if a `val` would do.
- `if`/`else` when both branches matter, not `?.let { } ?:`.
- If you hesitate over which one to use, use a plain variable.
