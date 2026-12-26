# 19 — Receivers, DSLs and context parameters

*After this chapter you can read and write builder-style APIs such as Gradle's and Compose's, and use context parameters for dependencies that would otherwise be passed through every call.*

---

## Lambdas with receiver

An extension function has a `this` that isn't its class. A lambda can have one too. The type is written `A.() -> R`:

```kotlin
val shout: String.() -> String = { uppercase() + "!" }

"hey".shout()       // => "HEY!"
shout("hey")        // => "HEY!"
```

A function that accepts one can decide which object the block works on:

```kotlin
fun buildText(block: StringBuilder.() -> Unit): String {
    val sb = StringBuilder()
    sb.block()
    return sb.toString()
}

buildText {
    append("a")         // this.append, on the StringBuilder
    append("b")
}
// => "ab"
```

You've used this already: `apply` takes `T.() -> Unit`, `buildList` takes `MutableList<E>.() -> Unit`, and `launch` takes `suspend CoroutineScope.() -> Unit`. There's no special builder syntax in the language, only this and the trailing lambda.

---

## A small DSL

Nested builders give declarative code that's still type-checked and completed by the IDE:

```kotlin
@DslMarker
annotation class HtmlDsl

@HtmlDsl
class Element(private val name: String) {
    private val children = mutableListOf<String>()

    operator fun String.unaryPlus() { children += this }

    fun child(name: String, block: Element.() -> Unit) {
        children += Element(name).apply(block).render()
    }

    fun render(): String = "<$name>${children.joinToString("")}</$name>"
}

fun ul(block: Element.() -> Unit): String = Element("ul").apply(block).render()
fun Element.li(block: Element.() -> Unit) = child("li", block)

val fruit = listOf("fig", "kiwi")
ul {
    for (f in fruit) {
        li { +f }
    }
}
// => "<ul><li>fig</li><li>kiwi</li></ul>"
```

Ordinary loops and conditions work inside, because it's ordinary code. That's the advantage over a template language.

### `@DslMarker`

In a nested block, the outer receiver is still reachable. Without the marker, `li` inside an `li` would quietly add to the outer list. The annotation makes the compiler refuse an implicit call to an outer receiver:

```kotlin
@HtmlDsl class Outer { fun only() = 1; fun inner(b: Inner.() -> Unit) = Inner().b() }
@HtmlDsl class Inner { fun leaf() = 2 }

fun Outer.build() = inner {
    leaf()
    only()      // Does not compile: 'fun only(): Int' cannot be called in this context with an implicit receiver. Use an explicit receiver if necessary
}
```

If you really mean the outer one, say so with a label: `this@build.only()`.

---

## When a DSL is worth it

Good candidates are nested, declarative and written often: UI trees, build files, routes, test data. For anything else, named arguments are simpler:

```kotlin
data class Server(val host: String, val port: Int = 443, val tls: Boolean = true)

Server(host = "db", tls = false)      // => Server(host=db, port=443, tls=false)
```

That's as readable as `server { host = "db"; tls = false }`, it's checked for missing values at compile time, and nobody has to maintain it.

---

## `infix`

A member or extension with one parameter can be marked `infix` and called without the dot and parentheses:

```kotlin
infix fun Int.pow(n: Int): Long = (1..n).fold(1L) { acc, _ -> acc * this }

2 pow 10            // => 1024
"a" to 1            // => (a, 1)   `to` is an infix function
```

Use it where the result reads as an operator, which is seldom.

---

## Context parameters

Some values are needed everywhere and interesting nowhere: a logger, a transaction, a clock. Passing them through every function is noise, and a global is untestable. A context parameter is passed implicitly, but declared and checked: <!-- Kotlin 2.4+ -->

```kotlin
interface Logger { fun log(s: String) }

context(logger: Logger)
fun transfer(from: String, to: String, amount: Int) {
    logger.log("$from -> $to: $amount")
}

context(_: Logger)
fun payday() {
    transfer("company", "ada", 100)      // the Logger is passed on
    transfer("company", "bob", 100)
}

val console = object : Logger { override fun log(s: String) = println(s) }

context(console) {
    payday()
}
// prints:
// company -> ada: 100
// company -> bob: 100
```

`context(value) { }` provides the value for a block. Inside, any function that declares a matching context parameter can be called. Without a provider it doesn't compile:

```kotlin
transfer("a", "b", 1)     // Does not compile: no context argument for 'logger: Logger' found
```

Matching is by type, and two candidates of the same type at the same level are an error. So use a specific type (`AuditLog`), never `String` or `Int`.

### Parameter, receiver or context?

| Declared as | Use when the value is |
|---|---|
| Parameter | what the function works on |
| Extension receiver | the main subject, so `x.f()` reads well |
| Context parameter | part of the surroundings, the same for many calls |

> ⚠️ **Gotcha:** It's easy to overdo. A function with four context parameters has four hidden dependencies, and the call site shows none of them. If something matters for understanding a call, pass it visibly. For the dependencies of a class, a constructor parameter is still right, and constructors can't have context parameters anyway.

> **Coming from Java/C#:** This isn't dependency injection by a container. It's resolved at compile time, from the enclosing scope, and it costs one ordinary argument.

---

## Rules of thumb

- `T.() -> Unit` for blocks that configure or build a `T`.
- Put `@DslMarker` on every nested builder.
- Try a constructor with named arguments before designing a DSL.
- Context parameters for cross-cutting things only, one or two at most, each with its own type.
- `infix` and operators only where the symbol is obvious.
