# 09 — Collections and sequences

*After this chapter you can choose a collection, transform it with the standard operations instead of loops, and know when to switch to a lazy sequence.*

---

## Read-only and mutable

Every collection interface comes in two versions:

| Read-only | Mutable | Created with |
|---|---|---|
| `List<T>` | `MutableList<T>` | `listOf`, `mutableListOf` |
| `Set<T>` | `MutableSet<T>` | `setOf`, `mutableSetOf` |
| `Map<K, V>` | `MutableMap<K, V>` | `mapOf`, `mutableMapOf` |

```kotlin
val langs = listOf("go", "kotlin")
langs + "clojure"             // => [go, kotlin, clojure]   a new list
langs                         // => [go, kotlin]
langs.add("java")             // Does not compile: unresolved reference 'add'

val stack = mutableListOf(1, 2)
stack += 3                    // changes the list in place
stack.removeLast()            // => 3
```

> ⚠️ **Gotcha:** Read-only isn't immutable. A `List` may be somebody else's `MutableList`, and then it changes under you:
>
> ```kotlin
> val backing = mutableListOf(1, 2)
> val view: List<Int> = backing
> backing += 3
> view                  // => [1, 2, 3]
> val snapshot = backing.toList()
> backing += 4
> snapshot              // => [1, 2, 3]
> ```
>
> Hand out `toList()` when the caller must not see later changes.

Sets and maps made by these functions keep insertion order. For sorted ones, use `sortedMapOf`, or sort when you print.

`buildList`, `buildSet` and `buildMap` give you a mutable collection inside the block and a read-only one afterwards:

```kotlin
buildList {
    add("header")
    if (langs.isNotEmpty()) addAll(langs)
}
// => [header, go, kotlin]
```

---

## Reading elements

```kotlin
val xs = listOf(10, 20, 30)

xs[0]                       // => 10
xs[9]                       // Throws: ArrayIndexOutOfBoundsException: Index 9 out of bounds for length 3
xs.getOrNull(9)             // => null
xs.first()                  // => 10
xs.last()                   // => 30
xs.firstOrNull { it > 15 }  // => 20
emptyList<Int>().first()    // Throws: NoSuchElementException: List is empty.
xs.take(2)                  // => [10, 20]
xs.drop(1)                  // => [20, 30]
20 in xs                    // => true
```

Each function that can fail has an `OrNull` twin. Use it whenever the collection could be empty.

---

## Transforming

These cover the great majority of loops:

```kotlin
data class Order(val customer: String, val total: Int, val paid: Boolean)

val orders = listOf(
    Order("ada", 30, true),
    Order("bob", 15, false),
    Order("ada", 20, true),
)

orders.filter { it.paid }.map { it.total }          // => [30, 20]
orders.sumOf { it.total }                           // => 65
orders.count { !it.paid }                           // => 1
orders.any { it.total > 25 }                        // => true
orders.all { it.paid }                              // => false
orders.maxByOrNull { it.total }?.customer           // => "ada"
orders.sortedByDescending { it.total }.map { it.total }   // => [30, 20, 15]
orders.map { it.customer }.distinct()               // => [ada, bob]
```

Building maps:

```kotlin
orders.groupBy { it.customer }.mapValues { (_, os) -> os.sumOf { it.total } }
// => {ada=50, bob=15}
orders.groupingBy { it.customer }.eachCount()       // => {ada=2, bob=1}
orders.associateBy { it.total }.keys                // => [30, 15, 20]
listOf("a", "bb").associateWith { it.length }       // => {a=1, bb=2}
orders.partition { it.paid }.second                 // => [Order(customer=bob, total=15, paid=false)]
```

> ⚠️ **Gotcha:** `associateBy` keeps only the **last** element for each key, without a warning. If keys can repeat, you want `groupBy`.

Splitting, joining and flattening:

```kotlin
(1..7).chunked(3)                                   // => [[1, 2, 3], [4, 5, 6], [7]]
(1..4).windowed(2)                                  // => [[1, 2], [2, 3], [3, 4]]
listOf(1, 2, 3).zip(listOf("a", "b"))               // => [(1, a), (2, b)]
listOf(listOf(1), listOf(2, 3)).flatten()           // => [1, 2, 3]
listOf("ab", "c").flatMap { it.toList() }           // => [a, b, c]
```

When nothing more specific fits, `fold` carries an accumulator:

```kotlin
listOf(1, 2, 3).fold(100) { acc, x -> acc - x }     // => 94
```

`reduce` is `fold` without a start value, and throws on an empty collection.

> **Coming from Go/Python/JS:** These are eager, like JavaScript's array methods and unlike Python's generators. Each call builds a new list. That's fine for ordinary sizes, and sequences (below) are there for the rest.

---

## Sorting

```kotlin
val people = listOf("Bob" to 30, "ada" to 30, "Cy" to 25)

people.sortedWith(compareBy({ it.second }, { it.first.lowercase() }))
// => [(Cy, 25), (ada, 30), (Bob, 30)]
people.sortedWith(compareByDescending<Pair<String, Int>> { it.second }.thenBy { it.first })
// => [(Bob, 30), (ada, 30), (Cy, 25)]
```

`sorted...` functions return a new list. `sort...` functions change a `MutableList` in place. All of them are stable, so equal elements keep their order.

---

## Maps

```kotlin
val stock = mutableMapOf("pen" to 3)

stock["ink"] = 1
stock["pen"]                                 // => 3
stock["cap"]                                 // => null
stock.getOrDefault("cap", 0)                 // => 0
stock.getOrPut("cap") { 7 }                  // => 7
stock.merge("pen", 2, Int::plus)             // => 5
stock.filterValues { it > 2 }                // => {pen=5, cap=7}
stock.remove("pen")                          // => 5
for ((item, n) in stock) println("$item: $n")
// prints:
// ink: 1
// cap: 7
```

Removing entries while looping over a map or list throws `ConcurrentModificationException`. Use `removeAll { }` or `stock.values.removeIf { }`.

---

## Arrays

`Array<T>` is a JVM array: fixed size, mutable, and without a useful `equals` or `toString`. `IntArray`, `LongArray`, `ByteArray` and so on hold unboxed primitives.

```kotlin
val a = intArrayOf(3, 1, 2)
a.sort()
a.toList()                       // => [1, 2, 3]
IntArray(4) { it * it }.toList() // => [0, 1, 4, 9]
```

Use a `List` unless a Java API demands an array, the data is bytes, or a profiler says so.

---

## Sequences

A chain of list operations builds a full list at every step. A `Sequence` processes one element at a time through the whole chain, and only as many as needed:

```kotlin
listOf(1, 2, 3, 4)
    .asSequence()
    .map { print("map $it, "); it * 10 }
    .filter { print("filter $it, "); it > 10 }
    .first()
// => 20
// prints: map 1, filter 10, map 2, filter 20,
```

Elements 3 and 4 were never touched. With lists, all four would have been mapped, then all four filtered.

Intermediate operations (`map`, `filter`, `take`) return another sequence and do nothing. A terminal one (`toList`, `first`, `sum`, `forEach`) runs the chain.

> ⚠️ **Gotcha:** A sequence without a terminal operation does nothing at all, silently:
>
> ```kotlin
> val pending = listOf("a", "b").asSequence().onEach { println("saving $it") }
> println("done")
> // prints: done
> ```

Sequences can also be endless, or read from something slow:

```kotlin
generateSequence(1) { it * 2 }.takeWhile { it < 100 }.toList()
// => [1, 2, 4, 8, 16, 32, 64]

val fib = sequence {
    var a = 0
    var b = 1
    while (true) {
        yield(a)
        val next = a + b
        a = b
        b = next
    }
}
fib.take(8).toList()     // => [0, 1, 1, 2, 3, 5, 8, 13]
```

**Which to use?** Lists, by default. For a few hundred elements and two or three steps they're as fast or faster, since list operations are inlined and sequence ones aren't. Switch to a sequence when the data is large, when you stop early, or when the source is endless.

---

## Newer conveniences

<!-- Kotlin 2.4+ --> `isSorted()`, `isSortedBy { }` and friends check order without sorting:

```kotlin
listOf(1, 2, 2, 5).isSorted()                   // => true
orders.isSortedBy { it.total }                  // => false
```

<!-- experimental --> Collection literals, `val xs: List<Int> = [1, 2, 3]`, exist behind a compiler flag. Until they're stable, write `listOf`.

---

## Rules of thumb

- Read-only types in every signature. Keep `MutableList` inside a function or class.
- `toList()` when you hand out a snapshot of something that changes.
- Look for a named operation before writing a loop, and before writing `fold`.
- `firstOrNull`, `getOrNull`, `maxByOrNull` for anything that could be empty.
- `groupBy` if keys can repeat, `associateBy` only if they can't.
- Lists by default, sequences for large, early-stopping or endless data.
- Every sequence needs a terminal operation.
