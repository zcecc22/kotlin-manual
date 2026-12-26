# Kotlin Cheatsheet

Fast lookup. Each section links to the chapter that explains it.

---

## Project · [Ch. 01](docs/01-orientation.md) · [Ch. 21](docs/21-packages-and-gradle.md)

```kotlin
// build.gradle.kts
plugins {
    kotlin("jvm") version "2.5.0"
    kotlin("plugin.serialization") version "2.5.0"
    application
}
repositories { mavenCentral() }
dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.11.0")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.13.0")
    testImplementation(kotlin("test"))
    testImplementation("org.jetbrains.kotlinx:kotlinx-coroutines-test:1.11.0")
}
kotlin { jvmToolchain(25) }
application { mainClass = "app.MainKt" }
tasks.test { useJUnitPlatform() }
```

```sh
./gradlew run --args="x"     ./gradlew build     ./gradlew test --tests '*Cart*'
./gradlew installDist        ./gradlew dependencyInsight --dependency coroutines
```

---

## Values and strings · [Ch. 02](docs/02-values-and-types.md) · [Ch. 24](docs/24-text-and-regex.md)

```kotlin
val a = 1                  // read-only
var b = 2L                 // Int 1, Long 1L, Double 1.0, Float 1f, UInt 1u, 0xFF, 1_000
const val MAX = 3          // top level or in an object

"$a and ${a + 1}"          // => "1 and 2"
"""raw \n "quotes"""".length    // => 15
$$"""$ref costs $$a"""     // => "$ref costs 1"
"42".toInt() + ("x".toIntOrNull() ?: 0)      // => 42
7 / 2                      // => 3
b.toInt() + a              // => 3   no implicit widening
"a,b".split(",")           // => [a, b]
listOf(1, 2).joinToString("-") { "<$it>" }   // => "<1>-<2>"
"%.2f".format(java.util.Locale.ROOT, 2.0)    // => "2.00"
```

`==` compares values, `===` references. `x is T` smart-casts, `x as? T` gives `null` on a mismatch.

---

## Null · [Ch. 03](docs/03-null-safety.md)

```kotlin
val s: String? = null
s?.length                          // => null
s?.length ?: 0                     // => 0
s.orEmpty()                        // => ""
s?.let { it.trim() }               // => null
requireNotNull(s) { "s missing" }  // Throws: IllegalArgumentException: s missing
fun f(s: String?): Int { val t = s ?: return -1; return t.length }
```

---

## Control flow · [Ch. 04](docs/04-control-flow.md)

```kotlin
val n = 5
val size = if (n > 3) "big" else "small"
val kind = when (n) {
    0 -> "zero"
    1, 2 -> "few"
    in 3..9 if n % 2 == 1 -> "odd digit"
    else -> "other"
}
kind                               // => "odd digit"
for (i in 0..<3) print(i)
for (i in 6 downTo 0 step 3) print(i)
for ((i, c) in "ab".withIndex()) print("$i$c")
println()
// prints: 0126300a1b
```

`return@label`, `break@outer`. A bare `return` in an inline lambda leaves the enclosing function.

---

## Functions · [Ch. 05](docs/05-functions-and-lambdas.md) · [Ch. 08](docs/08-extensions-and-scope-functions.md)

```kotlin
fun greet(name: String = "you", loud: Boolean = false) = if (loud) "HI $name" else "hi $name"
greet(loud = true)                 // => "HI you"

val dbl: (Int) -> Int = { it * 2 }
listOf(1, 2).map(dbl)              // => [2, 4]
listOf("a").map(String::uppercase) // => [A]
fun String.shout() = uppercase() + "!"
"hey".shout()                      // => "HEY!"
inline fun <T> twice(block: () -> T): T { val _ = block(); return block() }
```

| | object as `this` | object as `it` |
|---|---|---|
| returns object | `apply` | `also` |
| returns result | `run`, `with` | `let` |

---

## Classes · [Ch. 06](docs/06-classes-and-objects.md) · [Ch. 07](docs/07-data-enum-sealed-value-classes.md)

```kotlin
class Account(val id: String, balance: Long = 0) {
    var balance = balance
        private set
    val history: List<Long>
        field = mutableListOf()
    init { require(balance >= 0) }
    companion object { fun empty() = Account("-") }
}

data class User(val id: Int, val name: String)
enum class Level { LOW, HIGH }
sealed interface Shape {
    data class Circle(val r: Double) : Shape
    data object Empty : Shape
}
@JvmInline value class UserId(val value: String)
object Registry
abstract class Base { open fun f() {}; abstract fun g() }

val u = User(1, "Ada").copy(name = "Bob")
(val name, val uid = id) = u        // by name
val [id, _] = u                     // by position
"$name $uid $id"                    // => "Bob 1 1"
Level.entries                       // => [LOW, HIGH]
```

---

## Collections · [Ch. 09](docs/09-collections-and-sequences.md)

```kotlin
val xs = listOf(3, 1, 2)
xs.sorted()                              // => [1, 2, 3]
xs.filter { it > 1 }.map { it * 10 }     // => [30, 20]
xs.sumOf { it }                          // => 6
xs.maxOrNull()                           // => 3
xs.partition { it > 1 }                  // => ([3, 2], [1])
xs.groupBy { it % 2 }                    // => {1=[3, 1], 0=[2]}
xs.associateWith { it * it }             // => {3=9, 1=1, 2=4}
xs.zip("abc".toList())                   // => [(3, a), (1, b), (2, c)]
xs.chunked(2)                            // => [[3, 1], [2]]
xs.fold(0) { acc, x -> acc * 10 + x }    // => 312
xs + 9 - 1                               // => [3, 2, 9]
buildList { add(1); addAll(xs) }         // => [1, 3, 1, 2]
mapOf("a" to 1)["b"]                     // => null
xs.asSequence().map { it + 1 }.first { it > 2 }    // => 4
```

`firstOrNull`, `getOrNull(i)`, `getOrPut(k) { }`, `mapNotNull`, `flatMap`, `distinct`, `windowed`, `sortedWith(compareBy({ }, { }))`.

---

## Errors · [Ch. 10](docs/10-errors.md)

```kotlin
require(n > 0) { "n must be positive: $n" }     // IllegalArgumentException
check(n < 10) { "too late" }                    // IllegalStateException
val port = try { "x".toInt() } catch (e: NumberFormatException) { 80 }
port                                            // => 80
"abc".reader().use { it.readText() }            // => "abc"
error("unreachable")                            // Throws: IllegalStateException: unreachable
```

---

## Coroutines · [Ch. 11](docs/11-coroutines.md) · [Ch. 12](docs/12-structured-concurrency.md)

```kotlin
suspend fun load(id: Int): String = withContext(Dispatchers.IO) { "item $id" }

suspend fun both() = coroutineScope {
    val a = async { load(1) }
    val b = async { load(2) }
    a.await() + ", " + b.await()
}
both()                                          // => "item 1, item 2"

listOf(1, 2).map { async { load(it) } }.awaitAll()     // => [item 1, item 2]
withTimeoutOrNull(10.milliseconds) { delay(1.seconds) }    // => null
val job = launch { delay(1.seconds) }
job.cancelAndJoin()

class Owner : AutoCloseable {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)
    override fun close() = scope.cancel()
}
```

Rethrow `CancellationException`. `ensureActive()` in long loops. `supervisorScope` if siblings are independent. `Mutex.withLock` for state across suspension ([Ch. 15](docs/15-shared-state-and-threads.md)).

---

## Flow · [Ch. 13](docs/13-flow.md) · [Ch. 14](docs/14-stateflow-sharedflow-channels.md)

```kotlin
val f = flow { emit(1); delay(1.milliseconds); emit(2) }
f.map { it * 2 }.flowOn(Dispatchers.Default).toList()              // => [2, 4]
f.onEach { }.catch { emit(-1) }.first()                            // => 1
combine(flowOf(1), flowOf("a")) { n, s -> "$n$s" }.toList()        // => [1a]

val state = MutableStateFlow(0)
state.update { it + 1 }
state.value                                                        // => 1
```

`debounce`, `distinctUntilChanged`, `flatMapLatest`, `conflate`, `collectLatest`, `launchIn(scope)`, `stateIn(scope, SharingStarted.WhileSubscribed(5_000), initial)`, `callbackFlow { ...; awaitClose { } }`.

---

## Interfaces and generics · [Ch. 17](docs/17-interfaces-and-delegation.md) · [Ch. 18](docs/18-generics.md)

```kotlin
fun interface Rule { fun ok(s: String): Boolean }
val short = Rule { it.length < 5 }
short.ok("abc")                                // => true

class Counting<T>(private val inner: MutableList<T>) : MutableList<T> by inner
val expensive by lazy { 42 }

interface Source<out T> { fun next(): T }      // produces T
interface Sink<in T> { fun put(x: T) }         // consumes T
fun <T : Comparable<T>> larger(a: T, b: T) = if (a > b) a else b
inline fun <reified T> Any.isA() = this is T
"x".isA<String>()                              // => true
```

---

## Receivers and context · [Ch. 19](docs/19-receivers-dsls-context.md)

```kotlin
fun html(block: StringBuilder.() -> Unit) = StringBuilder().apply(block).toString()
html { append("<p>"); append("hi") }           // => "<p>hi"

interface Log { fun log(s: String) }
context(l: Log) fun work() = l.log("working")
context(object : Log { override fun log(s: String) = println(s) }) { work() }
// prints: working
```

---

## Testing · [Ch. 22](docs/22-testing.md)

```kotlin
class SumTest {
    @Test fun `adds up`() = assertEquals(3, 1 + 2)
    @Test fun `fails`() { val e = assertFailsWith<IllegalStateException> { error("x") }; assertEquals("x", e.message) }
    @Test fun `virtual time`() = runTest { delay(1.hours) }
}
```

---

## Files, JSON, time · [Ch. 25](docs/25-files-and-io.md) · [Ch. 26](docs/26-json-serialization.md) · [Ch. 30](docs/30-time-and-logging.md)

```kotlin
val p = createTempDirectory() / "a.txt"
p.writeText("x\ny")
p.readLines()                                  // => [x, y]
p.useLines { it.count() }                      // => 2

@Serializable data class Dto(@SerialName("user_name") val name: String, val age: Int? = null)
val json = Json { ignoreUnknownKeys = true }
json.decodeFromString<Dto>("""{"user_name": "Ada", "x": 1}""")    // => Dto(name=Ada, age=null)
json.encodeToString(Dto("Ada"))                // => "{\"user_name\":\"Ada\"}"

90.seconds                                     // => 1m 30s
Instant.parse("2026-03-01T00:00:00Z") + 1.hours    // => 2026-03-01T01:00:00Z
val took = measureTime { }
```

---

## Calling Java, being called · [Ch. 20](docs/20-java-interop.md)

`X::class.java`, `Runnable { }`, `` `when` ``. `@JvmStatic`, `@JvmOverloads`, `@JvmField`, `@file:JvmName("X")`, `@Throws(E::class)`. Type every value that comes from Java: `val s: String? = javaCall()`.
