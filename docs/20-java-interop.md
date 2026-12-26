# 20 — Java interop

*After this chapter you can use any Java library from Kotlin without surprises, and write Kotlin that Java code can call comfortably.*

---

## Calling Java

It mostly just works, with a few adaptations:

```kotlin
val list = java.util.ArrayList<String>()     // Java classes, no wrapper
list.add("a")
list[0]                                       // => "a"

val file = File("/tmp/data.txt")
file.name                                     // => "data.txt"   getName()
file.isAbsolute                               // => true   isAbsolute()

val pool = Executors.newFixedThreadPool(1)
pool.submit { println("a lambda as a Runnable") }.get()
pool.shutdown()
// prints: a lambda as a Runnable
```

- Getters and setters become properties: `getName()` is `.name`, `setName(x)` is `.name = x`.
- A lambda fits any Java interface with one method.
- Static members are called on the class: `Files.readString(path)`.
- A name that's a Kotlin keyword goes in backticks, as in Mockito's `` `when`(x) ``.
- `File::class.java` gives you a `Class<File>`.

Two operators have different names: Java's `instanceof` is `is`, and bit operations are functions, `shl`, `shr`, `and`, `or`, `xor`, `inv`.

---

## Nullability at the border

Java types say nothing about `null`, so the compiler lets you decide. Decide immediately, with an explicit type (chapter 03):

```kotlin
val path: String? = System.getenv("NO_SUCH_VARIABLE")
path?.length       // => null
```

If the Java code has nullability annotations, Kotlin uses them. JSpecify's `@NullMarked` and `@Nullable`, the common standard today, are enforced as errors. Older annotation sets are mostly honoured too, some only with warnings.

> ⚠️ **Gotcha:** Java collections are both read-only and mutable from Kotlin's point of view: a returned `java.util.List` is a `(Mutable)List<T!>!`. Assign it to a `List<T>`, and remember that whoever gave it to you may still change it. In the other direction, a `List` made by `listOf` throws `UnsupportedOperationException` when Java code tries to `add` to it.

---

## Exceptions

Kotlin has no checked exceptions, so Java's needn't be caught:

```kotlin
Files.readString(Path.of("/no/such/file"))     // Throws: NoSuchFileException: /no/such/file
```

In the other direction, a Java caller can't `catch (IOException e)` around a Kotlin function, because the Java compiler believes it's never thrown. `@Throws` declares it:

```kotlin
@Throws(IOException::class)
fun loadConfig(path: String): String = File(path).readText()
```

---

## Being called from Java

Take this file, `Shapes.kt`:

```kotlin
@file:JvmName("Shapes")

package geo

class Circle(val radius: Double) {
    companion object {
        const val UNIT_NAME = "cm"
        @JvmStatic fun unit() = Circle(1.0)
        fun big() = Circle(100.0)
    }
}

@JvmOverloads
fun Circle.scale(factor: Double = 2.0): Circle = Circle(radius * factor)
```

This is how it looks from Java:

```java
Circle c = Circle.unit();             // @JvmStatic
Circle b = Circle.Companion.big();    // without it
String u = Circle.UNIT_NAME;          // const: a real static field
double r = c.getRadius();
Circle s = Shapes.scale(c);           // extension: static, receiver first
Circle t = Shapes.scale(c, 3.0);      // @JvmOverloads made the one above
```

| Annotation | Effect for Java callers |
|---|---|
| `@file:JvmName("X")` | top-level functions are in class `X`, not `FileKt` |
| `@JvmStatic` | a real static method for a companion or object member |
| `@JvmOverloads` | overloads for default arguments |
| `@JvmField` | a public field instead of getter and setter |
| `@JvmName("x")` | another method name, for clashes or readability |
| `@Throws(E::class)` | a `throws` clause |

Default arguments don't exist in Java: without `@JvmOverloads` it sees only the full signature. Add these annotations only to code that Java really calls.

<!-- Kotlin 2.5+ --> If you publish a library, adding a parameter with a default breaks callers compiled against the old version. `@IntroducedAt("1.1")` on the new parameter keeps the old signature available to them.

### What Java can't use well

- **`suspend` functions** have an extra `Continuation` parameter. Offer a wrapper that returns a `CompletableFuture`, with `future { }` from `kotlinx-coroutines-core`.
- **Value classes** get mangled method names, unless you add `@JvmExposeBoxed`, which is experimental.
- **`inline` functions with `reified`** can't be called at all.
- **Function types** appear as `Function1<A, B>`. A `fun interface` (chapter 17) is friendlier.

---

## Coroutines and futures

Java libraries return `CompletableFuture`. `await()` suspends until it's done:

```kotlin
import kotlinx.coroutines.future.await
import kotlinx.coroutines.future.future

suspend fun compute(): Int = CompletableFuture.supplyAsync { 21 }.await() * 2

fun computeForJava(scope: CoroutineScope): CompletableFuture<Int> = scope.future { compute() }

compute()       // => 42
```

Cancelling the coroutine cancels the future.

---

## Mixed projects

`src/main/java` and `src/main/kotlin` can live in the same module and refer to each other in both directions. The Kotlin compiler reads the Java sources first, then Java compiles against the result. So a Java project can be migrated one file at a time, starting with tests or with plain data classes. IntelliJ converts a file for you. Treat the output as a draft: it's correct Java written in Kotlin syntax, full of `!!`.

Annotation processors need **KSP**, which understands Kotlin. The older `kapt` generates Java stubs first, is slow, and is in maintenance only. Use it if a processor offers nothing else.

---

## Rules of thumb

- Give every value that comes from Java an explicit nullable or non-null type.
- Wrap an awkward Java API once, in a few extension functions, and use those.
- Add `@Jvm...` annotations when there's a Java caller, not before.
- `await()` for futures, `suspendCancellableCoroutine` for callbacks (chapter 11).
- KSP over kapt.
