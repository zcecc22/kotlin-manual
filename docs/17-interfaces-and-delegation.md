# 17 — Interfaces and delegation

*After this chapter you can design small interfaces, implement them with lambdas, reuse behaviour without inheritance, and use or write delegated properties.*

---

## Interfaces

An interface can declare functions and properties, and give default implementations. It can't hold state:

```kotlin
interface Repository<T> {
    val size: Int
    fun find(id: Int): T?
    fun require(id: Int): T = find(id) ?: throw NoSuchElementException("no item $id")
    val isEmpty: Boolean get() = size == 0
}

class MemoryRepository(private val rows: Map<Int, String>) : Repository<String> {
    override val size get() = rows.size
    override fun find(id: Int) = rows[id]
}

val repo = MemoryRepository(mapOf(1 to "Ada"))
repo.require(1)      // => "Ada"
repo.require(9)      // Throws: NoSuchElementException: no item 9
repo.isEmpty         // => false
```

If two interfaces supply a default for the same function, you must override it and choose: `super<A>.greet()`.

> **Coming from Go/Python/JS:** Satisfaction is explicit, not structural as in Go or TypeScript. A class implements an interface only if it says so. The habit to keep from Go is the size: one to three functions, defined by whoever consumes them.

---

## `fun interface`: an interface you can write as a lambda

An interface with one abstract function can be marked `fun`, and then a lambda will do:

```kotlin
fun interface Validator {
    fun validate(input: String): Boolean
}

val notBlank = Validator { it.isNotBlank() }
val short = Validator { it.length <= 5 }

fun List<Validator>.accepts(s: String) = all { it.validate(s) }

listOf(notBlank, short).accepts("Ada")        // => true
listOf(notBlank, short).accepts("Lovelace")   // => false
```

Java interfaces with a single method, such as `Runnable` and `Comparator`, accept lambdas without any marking.

**Function type or `fun interface`?** `(String) -> Boolean` needs no declaration and fits most parameters. Declare an interface when the name helps the reader, when it carries KDoc, or when it also has default functions.

---

## Class delegation: `by`

Composition usually costs you a page of forwarding methods. `by` has the compiler write them:

```kotlin
class LoggingList<T>(private val inner: MutableList<T> = mutableListOf()) : MutableList<T> by inner {
    override fun add(element: T): Boolean {
        println("adding $element")
        return inner.add(element)
    }
}

val list = LoggingList<Int>()
list.add(1)
list.addAll(listOf(2, 3))
list.size      // => 3
// prints: adding 1
```

Everything in `MutableList` goes to `inner`, except what you override.

> ⚠️ **Gotcha:** Look at the output: `addAll` logged nothing. It was forwarded to `inner`, which knows nothing of your `add`. Delegation isn't inheritance, and the delegate never calls back into the wrapper. That's usually an advantage, because you don't depend on how the base class happens to call itself, but it surprises people.

This is the decorator pattern in one line, and the best reason to have an interface: caching, logging or access control wrap any implementation.

---

## Delegated properties

A property can hand its getter and setter to another object. The ones you'll use come with the standard library.

**`lazy`** computes on first access, once, thread-safely:

```kotlin
class Report(private val rows: List<Int>) {
    val summary by lazy {
        println("computing")
        "${rows.size} rows, total ${rows.sum()}"
    }
}

val report = Report(listOf(1, 2, 3))
println("created")
println(report.summary)
println(report.summary)
// prints:
// created
// computing
// 3 rows, total 6
// 3 rows, total 6
```

If the property never leaves one thread, `lazy(LazyThreadSafetyMode.NONE)` saves the locking.

**`observable`** and **`vetoable`** run code on every change:

```kotlin
import kotlin.properties.Delegates

class Settings {
    var theme: String by Delegates.observable("dark") { _, old, new -> println("$old -> $new") }
    var volume: Int by Delegates.vetoable(5) { _, _, new -> new in 0..10 }
}

val settings = Settings()
settings.theme = "light"
settings.volume = 99
settings.volume       // => 5
// prints: dark -> light
```

**A map** can back properties, which is handy for loosely typed data:

```kotlin
class Options(map: Map<String, Any?>) {
    val host: String by map
    val port: Int by map
}

val o = Options(mapOf("host" to "db", "port" to 5432))
"${o.host}:${o.port}"      // => "db:5432"
```

### Writing your own

A delegate is any object with an operator `getValue`, plus `setValue` for a `var`. It's told which property it's serving:

```kotlin
import kotlin.properties.ReadOnlyProperty

fun env(default: String) = ReadOnlyProperty<Any?, String> { _, property ->
    System.getenv(property.name) ?: default
}

object Config {
    val DATABASE_HOST by env("localhost")
}

Config.DATABASE_HOST      // => "localhost"
```

Write one when the same getter logic repeats across many properties. For one or two, a custom getter is easier to follow.

---

## Interface, abstract class or function?

| You need | Use |
|---|---|
| One operation passed in | a function type |
| A named role, several implementations | `interface` |
| Shared state or constructor logic between a few types | `abstract class` |
| To reuse an implementation with changes | an interface and `by` |
| A closed set of alternatives | `sealed interface` (chapter 07) |

Don't create an interface for a class with one implementation "for testing". Extract it when the second implementation shows up. A test fake counts as one, when the real class talks to the outside world.

---

## Rules of thumb

- Small interfaces, named for a role: `Clock`, `UserStore`.
- `by` instead of extending a class to reuse it.
- `by lazy` for expensive values that may not be needed.
- `fun interface` when a lambda deserves a name, a plain function type otherwise.
- Remember that a delegate never calls your overrides.
