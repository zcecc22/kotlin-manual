# 22 — Testing

*After this chapter you can write readable tests with `kotlin.test`, test coroutines without waiting, and use hand-written fakes instead of a mocking library.*

---

## The basics

`kotlin.test` is a small assertion library that runs on JUnit. With `testImplementation(kotlin("test"))` and `useJUnitPlatform()` in the build (chapter 21), tests go into `src/test/kotlin`:

```kotlin
class Cart {
    private val prices = mutableListOf<Int>()
    fun add(price: Int) {
        require(price >= 0) { "negative price: $price" }
        prices += price
    }
    fun total(): Int = prices.sum().let { if (it > 100) it * 9 / 10 else it }
}

class CartTest {
    private val cart = Cart()          // a new instance for every test

    @Test
    fun `an empty cart costs nothing`() {
        assertEquals(0, cart.total())
    }

    @Test
    fun `orders above 100 get ten percent off`() {
        cart.add(80)
        cart.add(40)
        assertEquals(108, cart.total())
    }

    @Test
    fun `negative prices are rejected`() {
        val e = assertFailsWith<IllegalArgumentException> { cart.add(-1) }
        assertEquals("negative price: -1", e.message)
    }
}
```

Function names in backticks may contain spaces, so the name can be the sentence that should be true.

JUnit creates a new instance of the class for each test, so properties are fresh each time, and `@BeforeTest` is rarely needed.

| Assertion | |
|---|---|
| `assertEquals(expected, actual)` | expected first |
| `assertTrue(x)`, `assertFalse(x)` | |
| `assertNull(x)`, `assertNotNull(x)` | the second returns `x` as non-null |
| `assertIs<T>(x)` | smart-casts `x` afterwards |
| `assertFailsWith<E> { }` | returns the exception |
| `assertContains(collection, x)` | |
| `assertContentEquals(a, b)` | arrays and sequences |

Compare whole values. `assertEquals(User(1, "Ada"), result)` covers every property and prints both on failure.

---

## Table-driven tests

For many inputs with the same logic, JUnit's dynamic tests report each case separately:

```kotlin
class ParseTest {
    @TestFactory
    fun `parses ports`() = listOf(
        "80" to 80,
        " 443 " to 443,
        "0" to null,
        "x" to null,
    ).map { (input, expected) ->
        DynamicTest.dynamicTest("'$input' gives $expected") {
            assertEquals(expected, input.trim().toIntOrNull()?.takeIf { it in 1..65535 })
        }
    }
}
```

`@TestFactory` and `DynamicTest` are from `org.junit.jupiter.api`. JUnit's `@ParameterizedTest` does the same with annotations.

---

## Testing coroutines

`runTest`, from `kotlinx-coroutines-test`, runs a test in **virtual time**. `delay` doesn't wait, it moves a clock forward:

```kotlin
suspend fun <T> pollUntil(limit: Int, probe: suspend () -> T?): T? {
    repeat(limit) {
        probe()?.let { return it }
        delay(30.seconds)
    }
    return null
}

class PollTest {
    @OptIn(ExperimentalCoroutinesApi::class)
    @Test
    fun `polls every thirty seconds`() = runTest {
        var calls = 0
        val result = pollUntil(5) { if (++calls == 3) "ready" else null }

        assertEquals("ready", result)
        assertEquals(60_000, currentTime)      // virtual milliseconds, and no real time
    }
}
```

`= runTest { }` must be the function's whole body, since JUnit needs it to return `Unit`.

Coroutines launched in a test don't run until something suspends. Three functions control that:

| Function | Does |
|---|---|
| `runCurrent()` | runs everything that's due now |
| `advanceTimeBy(10.seconds)` | moves the clock, running what comes due before then |
| `advanceUntilIdle()` | runs until nothing is left |

`backgroundScope` is for coroutines that never finish, such as a collector. It's cancelled when the test ends:

```kotlin
class Counter {
    val state: StateFlow<Int>
        field = MutableStateFlow(0)
    fun increment() { state.update { it + 1 } }
}

class CounterTest {
    @OptIn(ExperimentalCoroutinesApi::class)
    @Test
    fun `emits every state`() = runTest {
        val counter = Counter()
        val seen = mutableListOf<Int>()
        backgroundScope.launch(UnconfinedTestDispatcher(testScheduler)) {
            counter.state.toList(seen)
        }

        counter.increment()
        counter.increment()

        assertEquals(listOf(0, 1, 2), seen)
    }
}
```

`UnconfinedTestDispatcher` runs the collector immediately on every change, so conflation doesn't hide the values in between.

> ⚠️ **Gotcha:** Virtual time covers only code that runs on the test's dispatcher. A class that hard-codes `Dispatchers.IO` runs on real threads, really waits, and makes the test flaky. Pass the dispatcher in:
>
> ```kotlin
> class Loader(private val io: CoroutineDispatcher = Dispatchers.IO) {
>     suspend fun load(): String = withContext(io) { delay(5.seconds); "data" }
> }
>
> class LoaderTest {
>     @Test
>     fun loads() = runTest {
>         val loader = Loader(StandardTestDispatcher(testScheduler))
>         assertEquals("data", loader.load())
>     }
> }
> ```

---

## Fakes, not mocks

If a class depends on a small interface, the test double is a few lines of ordinary code:

```kotlin
interface UserStore {
    suspend fun find(id: Int): String?
    suspend fun save(id: Int, name: String)
}

class FakeUserStore(vararg initial: Pair<Int, String>) : UserStore {
    val users = mutableMapOf(*initial)
    var failure: Exception? = null

    override suspend fun find(id: Int): String? { failure?.let { throw it }; return users[id] }
    override suspend fun save(id: Int, name: String) { users[id] = name }
}

class RenameService(private val store: UserStore) {
    suspend fun rename(id: Int, name: String): Boolean {
        if (store.find(id) == null) return false
        store.save(id, name.trim())
        return true
    }
}

class RenameServiceTest {
    @Test
    fun `renames an existing user`() = runTest {
        val store = FakeUserStore(1 to "Ada")

        assertTrue(RenameService(store).rename(1, " Grace "))

        assertEquals("Grace", store.users[1])
    }
}
```

The test states an outcome ("the name is now Grace") rather than a sequence of calls. It survives a refactoring of `RenameService`, and the fake can be shared by every test that needs it.

For time, pass in a clock. `kotlin.time.Clock` is an interface with one function, so a fake is short:

```kotlin
import kotlin.time.Clock
import kotlin.time.Instant

class FixedClock(var time: Instant) : Clock {
    override fun now(): Instant = time
}
```

---

## Integration tests

Use the real thing if it's cheap. A temporary directory instead of a fake file system, a local `HttpServer` (chapter 27) on port 0 instead of a mocked client:

```kotlin
import java.nio.file.Path
import kotlin.io.path.*
import org.junit.jupiter.api.io.TempDir

class SaveTest {
    @TempDir
    lateinit var dir: Path

    @Test
    fun `writes the file`() {
        val file = dir.resolve("out.txt")
        file.writeText("hello")
        assertEquals("hello", file.readText())
    }
}
```

---

## Better failure messages: power-assert

<!-- experimental --> The `plugin.power-assert` compiler plugin rewrites `assert(...)` so that a failure shows the value of every sub-expression. It ships with Kotlin but is still experimental:

```kotlin
// build.gradle.kts
plugins {
    kotlin("plugin.power-assert") version "2.5.0"
}
```

---

## Rules of thumb

- Test names are sentences, in backticks.
- Compare whole objects with one `assertEquals`.
- `runTest` for anything that suspends, and dispatchers passed in.
- Fakes over mocks. If a fake is hard to write, the interface is too big.
- No real sleeping in tests, ever.
- Construct what you test in a property or in the test. Skip `@BeforeTest`.
