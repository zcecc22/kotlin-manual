# 32 — Performance

*After this chapter you can measure before changing anything, see what the compiler makes of your code, and avoid the few Kotlin constructs that cost more than they look.*

---

## Measure first

Kotlin compiles to roughly what Java would, and the JVM optimises both alike. Programs are slow because of I/O, algorithms and allocation, seldom because of a language construct.

1. **Profile the real program.** JDK Flight Recorder is built in and cheap enough for production:

   ```sh
   java -XX:StartFlightRecording=duration=60s,filename=app.jfr -jar app.jar
   ```

   Open the file in IntelliJ or JDK Mission Control. Look at where time goes *and* what gets allocated.
2. **Fix the largest item.**
3. **Benchmark small pieces with JMH**, or JetBrains' wrapper `kotlinx-benchmark`.

> ⚠️ **Gotcha:** A `measureTime` around a loop isn't a benchmark. The JIT compiles in the middle of it, removes work whose result isn't used, and your first run includes class loading. It's fine for "is this 10 ms or 10 s", and misleading for comparing two implementations.

---

## Looking at the bytecode

When you wonder what a construct costs, look. In the IDE it's **Tools > Kotlin > Show Kotlin Bytecode**, then **Decompile**, which shows it as Java. On the command line, use `javap`:

```sh
javap -c -p build/classes/kotlin/main/shop/CartKt.class
```

What you'll find:

| Kotlin | Becomes |
|---|---|
| Top-level function, extension | static method |
| `val` property | private field and a getter |
| `Int` | `int` |
| `Int?`, or `Int` as a type argument | `java.lang.Integer` |
| `value class` | the wrapped value |
| `when` on strings or enums | a hash or table switch |
| `for (i in 0..<n)` | a counting loop, no range object |
| Lambda to an `inline` function | the code, pasted in |
| Any other lambda | an object, created once if it captures nothing |
| `suspend fun` | a method with a state machine and an extra parameter |
| Default arguments | a second method, `name$default`, with a bit mask |

---

## Boxing

The gap between `int` and `Integer` is the one language-level cost that regularly matters. A `List<Int>` stores pointers to objects:

```kotlin
val boxed: List<Int> = List(1_000) { it }           // 1000 references to Integer
val flat = IntArray(1_000) { it }                   // 4000 bytes in a row

flat.sum() == boxed.sum()      // => true
```

An array of a million `Int`s takes 4 MB, a list of them four or five times as much, and following the pointers defeats the CPU's cache. In numeric inner loops use `IntArray`, `LongArray` and `DoubleArray`. Elsewhere it's not worth the inconvenience.

> ⚠️ **Gotcha:** `Array<Int>` is an `Integer[]`, boxed. `IntArray` is an `int[]`. They're different types, and `arrayOf(1, 2)` gives you the first.

Because boxed numbers are objects, `===` on them can surprise. The JVM caches small ones only:

```kotlin
val x: Int? = 1000
val y: Int? = 1000
x == y        // => true
x === y       // Warning: identity equality for arguments of types 'Int?' and 'Int?' is prohibited
```

---

## Collections

Each step of a chain on a list allocates a new list. For three steps on fifty elements, nobody cares. For three steps on five million, use a sequence (chapter 09), or one loop:

```kotlin
val data = List(100_000) { it }

val a = data.filter { it % 3 == 0 }.map { it * 2L }.sum()
val b = data.asSequence().filter { it % 3 == 0 }.map { it * 2L }.sum()
var c = 0L
for (n in data) if (n % 3 == 0) c += n * 2L
a == b && b == c       // => true
```

The better wins are usually elsewhere:

- `x in list` inside a loop is quadratic. Convert the list to a `Set` first.
- `list + element` in a loop copies the list each time. Use `buildList`.
- String `+=` in a loop is the same mistake. Use `buildString`.
- `sortedBy { }.first()` sorts everything to find one. That's `minBy { }`.
- Give the size if you know it: `ArrayList(n)`, `HashMap.newHashMap(n)`.

---

## `inline`, once more

Inlining (chapter 05) avoids a lambda object and allows primitives to stay unboxed. It isn't free: the body is copied to every call site. So:

- Small functions with lambda parameters: yes.
- Large ones: move the bulk to a normal function, and inline only the wrapper.
- Functions without lambda parameters: no. The JIT inlines those by itself.

---

## `lazy`, delegates, reflection

- `by lazy` allocates an object and takes a lock on first access. In a class with a million instances that's noticeable. Use `LazyThreadSafetyMode.NONE` or a nullable field there.
- A delegated property costs an object per instance and a call for each access.
- `kotlin-reflect` is slow on first use, by hundreds of milliseconds. Avoid it on the start-up path.

---

## Coroutines

Launching one costs a few hundred bytes and well under a microsecond. Suspending allocates little or nothing. What costs is switching threads:

- `withContext(Dispatchers.IO)` around a tiny operation, in a loop, spends more on the switch than on the work. Put it around the loop.
- A `Flow` with ten operators passes each value through ten calls. For millions of small values, emit chunks.
- Between `Dispatchers.Default` and `Dispatchers.IO` a switch is often free, because they share threads.

---

## Memory

Kotlin objects leak the way Java's do: something long-lived holds a reference. The usual suspects are a cache without a limit, a listener never removed, a coroutine in a scope that's never cancelled, and a lambda or `inner` class that captures its surrounding object.

To find one, take a heap dump, and look for the path from a GC root to the object that should be gone:

```sh
jcmd <pid> GC.heap_dump /tmp/heap.hprof
```

---

## Rules of thumb

- Profile, then fix the biggest thing, then measure again.
- Algorithms and I/O before language constructs.
- Primitive arrays in numeric code only.
- `Set` for membership, `buildList` and `buildString` for accumulation.
- Sequences for long chains on large data.
- Don't trade clarity for speed without a number that says it matters.
