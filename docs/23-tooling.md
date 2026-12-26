# 23 — Tooling

*After this chapter you can set up formatting, static checks and documentation, read what the compiler generated, and find your way through a stack trace.*

---

## The IDE

IntelliJ IDEA, and Android Studio which is built on it, are where Kotlin is at home. JetBrains makes both the language and the IDE. Learn these, whatever your keymap calls them:

- **Show type / quick documentation** on an inferred `val`.
- **Convert between expression and block body**, between `if` and `when`, and similar *intentions*, in the light bulb menu.
- **Reformat** on save.
- **Paste Java as Kotlin**: copied Java code gets converted.
- **Show Kotlin bytecode**, then **Decompile** (chapter 32).

For other editors there is an official language server, `kotlin-lsp`, still young.

---

## Formatting

There is an official style, described in the coding conventions, and the IDE's formatter follows it. Set it for everyone, in `gradle.properties`:

```properties
kotlin.code.style=official
```

To enforce it from the command line, the community uses **ktlint** (formatting, almost no options) or **ktfmt** (Google's, no options at all). Both are third-party tools, which this manual doesn't cover beyond the advice to pick one and let CI run it. For deeper checks such as complexity and suspicious patterns there's **detekt**.

An `.editorconfig` is read by the IDE and by ktlint:

```ini
[*.{kt,kts}]
indent_size = 4
max_line_length = 120
ij_kotlin_allow_trailing_comma = true
```

---

## Compiler options worth knowing

```kotlin
// build.gradle.kts
kotlin {
    explicitApi()                          // libraries: public needs a modifier and a type
    compilerOptions {
        allWarningsAsErrors = true
        extraWarnings = true               // additional checks, such as an unused `var`
        optIn.add("kotlinx.coroutines.ExperimentalCoroutinesApi")
        freeCompilerArgs.add("-Xreturn-value-checker=full")   // chapter 05: check your own functions too
    }
}
```

Suppress a warning at the narrowest place, and say why:

```kotlin
@Suppress("UNCHECKED_CAST")   // the registry only ever stores T under this key
fun <T> cast(x: Any): T = x as T
```

`explicitApi()` is for libraries. It turns "I forgot `internal`" into an error.

### Experimental APIs

An unstable API is marked so that using it is an error or a warning until you opt in:

```kotlin
@OptIn(ExperimentalStdlibApi::class)
fun allSame(xs: List<Int>): Boolean = xs.allEqual()

allSame(listOf(2, 2))      // => true
```

You can protect your own unfinished APIs in the same way, with an annotation marked `@RequiresOptIn`.

---

## Deprecation with a replacement

`@Deprecated` can carry the new code, and the IDE applies it at every call with one keystroke:

```kotlin
@Deprecated("use fetchUser", ReplaceWith("fetchUser(id)"), DeprecationLevel.WARNING)
fun getUser(id: Int) = fetchUser(id)

fun fetchUser(id: Int) = "user$id"
```

Raise the level to `ERROR` a release later, and to `HIDDEN` after that. Hidden functions can't be called from source, but old binaries still find them.

---

## KDoc

```kotlin
/**
 * Moves [amount] cents between two accounts.
 *
 * The transfer is atomic: either both balances change or neither does.
 *
 * @throws IllegalArgumentException if [amount] isn't positive
 * @see refund
 */
fun transfer(from: String, to: String, amount: Long) {
    require(amount > 0) { "amount must be positive: $amount" }
}

/** Reverses a transfer. */
fun refund(id: String) {}
```

It's Markdown, and `[name]` links to a parameter, function or class. Write prose instead of a `@param` for each parameter that only repeats its name. **Dokka** generates HTML from it.

---

## Reading a stack trace

Kotlin's constructs show up under generated names:

| In the trace | Is |
|---|---|
| `CartKt.total` | a top-level function in `Cart.kt` |
| `Cart$Companion.parse` | a companion object member |
| `Cart$total$1` | an anonymous object or lambda inside `total` |
| `Cart.total$lambda$0` | a lambda compiled to a method |
| `invokeSuspend` | the body of a coroutine |
| `total$default` | the bridge that fills in default arguments |

A coroutine's trace shows only the code since it was last resumed, not who called it. For development, switch on debug mode. Thread names then include the coroutine, and exceptions passed between coroutines get both stack traces:

```sh
java -Dkotlinx.coroutines.debug -jar app.jar
```

(It's on by default when assertions are enabled, so in tests you have it already.)

---

## The debugger and coroutines

IntelliJ's debugger has a **Coroutines** tab that lists every coroutine with its state and the stack of suspended functions. Stepping over a suspending call works as expected, even if the coroutine moves to another thread. If a variable has been optimised out, the compiler flag `-Xdebug` keeps it. Don't use that in production, because it causes leaks.

For hung programs, `jstack` or `jcmd <pid> Thread.print` shows threads, but suspended coroutines aren't on any. `kotlinx-coroutines-debug` can dump those with `DebugProbes.dumpCoroutines()`.

---

## Rules of thumb

- `kotlin.code.style=official`, a formatter in CI, and no style discussions.
- Warnings are errors. Suppress one line, with a reason, never a file.
- `explicitApi()` in libraries.
- `@Deprecated` with `ReplaceWith`, in three steps.
- Turn on coroutine debug mode while developing.
- KDoc says what the signature can't.
