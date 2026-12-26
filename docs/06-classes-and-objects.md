# 06 — Classes and objects

*After this chapter you can write classes without boilerplate, control how properties are stored and exposed, and use `object` where other languages use `static` or a singleton.*

---

## The primary constructor

Parameters after the class name are the primary constructor. Adding `val` or `var` turns a parameter into a property:

```kotlin
class Account(val id: String, var balance: Long = 0, currency: String) {
    val label = "$id ($currency)"        // currency is only a constructor parameter

    init {
        require(balance >= 0) { "negative opening balance: $balance" }
    }

    fun deposit(amount: Long) {
        balance += amount
    }
}

val acc = Account("A1", currency = "EUR")
acc.deposit(500)
acc.balance       // => 500
acc.label         // => "A1 (EUR)"
Account("A2", balance = -1, currency = "EUR")
// Throws: IllegalArgumentException: negative opening balance: -1
```

There's no `new`. `init` blocks and property initialisers run in the order they appear, as one constructor body.

> **Coming from Java/C#:** Fields, constructor, assignments, getters and setters collapse into the header. Secondary constructors exist (`constructor(...) : this(...)`), but default arguments make them rare.

---

## Properties, not fields

Reading `acc.balance` calls a getter, and assigning calls a setter. Usually both are generated and trivial. You can write your own without changing any caller:

```kotlin
class Temperature(celsius: Double) {
    var celsius: Double = celsius
        set(value) {
            require(value >= -273.15) { "below absolute zero" }
            field = value                 // the backing field
        }

    val fahrenheit: Double                // computed on every read, nothing stored
        get() = celsius * 9 / 5 + 32
}

val t = Temperature(100.0)
t.fahrenheit            // => 212.0
t.celsius = -300.0      // Throws: IllegalArgumentException: below absolute zero
```

> ⚠️ **Gotcha:** `val x = compute()` runs once, at construction. `val x get() = compute()` runs on every read. Dropping or adding `get()` changes the meaning, and both compile.

Make a property readable everywhere and writable only inside the class with `private set`:

```kotlin
class Counter {
    var count = 0
        private set

    fun increment() { count++ }
}

Counter().count = 5     // Does not compile: cannot access 'count': it is private
```

### Exposing a read-only view of mutable state

You often want a mutable type inside and a read-only type outside. Declare the backing field explicitly: <!-- Kotlin 2.4+ -->

```kotlin
class Cart {
    val items: List<String>
        field = mutableListOf()

    fun add(item: String) {
        items.add(item)          // inside the class, items is a MutableList
    }
}

val cart = Cart()
cart.add("pen")
cart.items               // => [pen]
cart.items.add("ink")    // Does not compile: unresolved reference 'add'
```

In older code you'll see the same idea as two properties, `private val _items = mutableListOf<String>()` and `val items: List<String> get() = _items`. That's still needed when the public property has a custom getter.

---

## Visibility

| Modifier | Class member | Top-level declaration |
|---|---|---|
| `public` (default) | everywhere | everywhere |
| `internal` | same Gradle module | same Gradle module |
| `protected` | class and subclasses | not allowed |
| `private` | this class | this file |

> **Coming from Java/C#:** The default is `public`, and there's no package-private. `internal` is wider (the whole module) and `private` at the top level is narrower (the file).

---

## Inheritance is opt-in

Classes and members are final unless marked `open` or `abstract`:

```kotlin
abstract class Shape(val name: String) {
    abstract fun area(): Double
    open fun describe() = "$name with area ${area()}"
}

class Square(private val side: Double) : Shape("square") {
    override fun area() = side * side
}

class Circle(private val r: Double) : Shape("circle") {
    override fun area() = Math.PI * r * r
    override fun describe() = "round " + super.describe()
}

Square(2.0).describe()                       // => "square with area 4.0"
Circle(1.0).describe().startsWith("round")   // => true
```

`override` is mandatory. A class extends one class and implements any number of interfaces, all after the colon. The superclass gets parentheses, because its constructor is being called. Interfaces don't.

Interfaces are covered in chapter 17. Prefer them, and composition, to a class hierarchy.

---

## `object`: one instance

`object` declares a class and its only instance together. It's created on first use, thread-safely:

```kotlin
object IdGenerator {
    private var next = 0
    fun next(): Int = ++next
}

IdGenerator.next()     // => 1
IdGenerator.next()     // => 2
```

An `object` with mutable state is a global variable, with everything that implies for tests. Keep them for stateless things: constants, a comparator, a "no-op" implementation.

An **anonymous object** implements an interface on the spot:

```kotlin
interface Listener {
    fun onOpen()
    fun onClose(code: Int)
}

val logging = object : Listener {
    override fun onOpen() = println("open")
    override fun onClose(code: Int) = println("closed with $code")
}
logging.onClose(3)     // prints: closed with 3
```

If the interface has a single method, use a lambda instead (chapter 17).

---

## Companion objects

There's no `static`. Members that belong to the class rather than to an instance go in its companion object, and are called through the class name:

```kotlin
class Color private constructor(val rgb: Int) {
    companion object {
        val BLACK = Color(0x000000)

        fun parse(hex: String): Color = Color(hex.removePrefix("#").toInt(16))
    }
}

Color.parse("#ff0000").rgb     // => 16711680
Color.BLACK.rgb                // => 0
```

The two good uses are factory functions, which can have names and return `null`, and constants tied to the class. A helper that touches no private members should be a top-level function.

<!-- Kotlin 2.5, experimental --> Kotlin 2.5 previews `companion { }` blocks, which declare such members without creating an object. They need a compiler flag, so expect to see them but don't rely on them yet.

---

## Nested and inner classes

A class inside a class is independent of the outer instance. Add `inner` when it needs one:

```kotlin
class Tree {
    var size = 0
    class Node(val value: Int)                                 // no reference to a Tree
    inner class Cursor { fun position() = "of $size nodes" }   // holds its Tree
}

Tree.Node(3).value            // => 3
Tree().Cursor().position()    // => "of 0 nodes"
```

> **Coming from Java/C#:** The defaults are swapped compared to Java: nested means static. An `inner` class keeps its outer instance alive, which is how memory leaks start, so it's the one you have to ask for.

---

## Operators and special names

A function marked `operator` with a known name can be called by symbol:

```kotlin
data class Vec(val x: Int, val y: Int) {
    operator fun plus(o: Vec) = Vec(x + o.x, y + o.y)
    operator fun times(k: Int) = Vec(x * k, y * k)
    operator fun get(i: Int) = if (i == 0) x else y
}

Vec(1, 2) + Vec(3, 4) * 2     // => Vec(x=7, y=10)
Vec(5, 6)[1]                  // => 6
```

| Written | Calls |
|---|---|
| `a + b`, `a - b`, `a * b` | `plus`, `minus`, `times` |
| `a[i]`, `a[i] = v` | `get`, `set` |
| `a in b` | `b.contains(a)` |
| `a < b` | `compareTo` |
| `a()` | `invoke` |
| `a..b` | `rangeTo` |
| `for (x in a)` | `iterator` |

Define an operator only when the symbol means what a reader expects. `Money + Money` is fine. `User + Role` isn't.

---

## Rules of thumb

- Put properties in the constructor header, and validate in `init` with `require`.
- Everything is `val` and `private` until something needs more.
- Read-only type outside, mutable inside: an explicit backing field.
- `get()` for cheap derived values, a plain initialiser for anything expensive.
- Don't mark a class `open` unless it's designed to be extended.
- Stateless `object`s only. Pass stateful things in.
- Top-level functions before companion objects.
