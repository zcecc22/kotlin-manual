# 01 — Orientation

*After this chapter you can create a Kotlin project, build and run it on the JVM, and know which parts of the language replace what you're used to.*

---

## The model

Kotlin is a statically typed language that compiles to JVM bytecode. The compiler, `kotlinc`, turns `.kt` files into the same `.class` files that Java produces, so a Kotlin program can call any Java library and the reverse. This manual only covers that JVM target. Kotlin also compiles to JavaScript, WebAssembly and native code, which it leaves out.

Three pieces are involved, and it helps to keep them apart:

1. **The language and compiler**, version 2.5 here. The compiler is where null safety, smart casts and coroutines are implemented.
2. **The standard library**, `kotlin-stdlib`. It is small, because it extends the JDK rather than replacing it. `String`, `List` and `Map` are the JDK's own classes with Kotlin's types and extra functions on top.
3. **The kotlinx libraries**, published by JetBrains but versioned separately. Coroutines (chapter 11) and JSON serialization (chapter 26) live there.

> **Coming from Java/C#:** Kotlin isn't a different runtime, only a different front end. Garbage collection, threads, class loading, the debugger and the profiler are the JVM's, and everything you know about them still applies.

> **Coming from Go/Python/JS:** You get type inference strong enough that most code has few annotations, but the types are always there and always checked. The price is a JVM startup of a few hundred milliseconds and a build tool.

---

## A project from scratch

You need a JDK and Gradle. The build file is itself Kotlin, which is why it ends in `.kts`:

```kotlin
// build.gradle.kts
plugins {
    kotlin("jvm") version "2.5.0"
    application
}

repositories {
    mavenCentral()
}

kotlin {
    jvmToolchain(25)
}

application {
    mainClass = "hello.MainKt"
}
```

```kotlin
// settings.gradle.kts
rootProject.name = "hello"
```

Sources live under `src/main/kotlin`. This is `src/main/kotlin/hello/Main.kt`:

```kotlin
package hello

fun greet(name: String): String = "Hello, $name!"

fun main(args: Array<String>) {
    println(greet(args.firstOrNull() ?: "world"))
}
```

```sh
gradle wrapper              # once: writes ./gradlew, which pins the Gradle version
./gradlew run
./gradlew run --args="Ada"
```

```
Hello, world!
Hello, Ada!
```

From here on, always use `./gradlew`, never a globally installed `gradle`. The wrapper is checked in, so everybody builds with the same version. Chapter 21 covers the build file properly.

> ⚠️ **Gotcha:** `main` isn't in a class, but the JVM needs one. The compiler puts the top-level functions of `Main.kt` in a class called `MainKt`, so the main class is `hello.MainKt`, not `hello.Main`. Get it wrong and the error is `Could not find or load main class hello.Main`.

---

## What a file looks like

```kotlin
package shop

import kotlin.math.max

const val FREE_SHIPPING_FROM = 50

data class Item(val name: String, val price: Int, val quantity: Int = 1)

fun total(items: List<Item>): Int = items.sumOf { it.price * it.quantity }

fun shipping(items: List<Item>): Int =
    if (total(items) >= FREE_SHIPPING_FROM) 0 else max(5, items.size)

fun main() {
    val cart = listOf(Item("pen", 3, quantity = 4), Item("notebook", 12))
    println("total ${total(cart)}, shipping ${shipping(cart)}")
    // prints: total 24, shipping 5
}
```

Most of what sets Kotlin apart shows up in those lines:

- Functions and constants sit at the top level. No class is needed to hold them.
- `val` is a read-only variable, and types come after names. Both are often inferred.
- `data class` is a complete value type in one line (chapter 07).
- `if` is an expression, so it can be a function body (chapter 04).
- `{ it.price * it.quantity }` is a lambda, passed outside the parentheses (chapter 05).
- There are no semicolons and no `new`.

A file can hold any number of classes and functions, and its name doesn't have to match them.

---

## Trying things out

The compiler has an interactive shell, but the practical way to experiment is a scratch file in IntelliJ IDEA or Android Studio, or a small test you rerun. For a one-file program without a build, use the command-line compiler:

```sh
kotlinc hello.kt -include-runtime -d hello.jar
java -jar hello.jar
```

`-include-runtime` copies the standard library into the jar. Without it, running the jar fails on the first standard library call.

---

## What Kotlin deliberately lacks

Things you'll reach for and not find:

- **Checked exceptions.** Nothing forces a caller to handle or declare an exception, and the signature doesn't tell you (chapter 10).
- **`static`.** Use a top-level function, or a companion object when it belongs to a class (chapter 06).
- **Implicit numeric widening.** An `Int` variable isn't accepted where a `Long` is expected (chapter 02).
- **The ternary operator.** `if` already returns a value.
- **Primitive types in the source.** `Int` looks like a class. The compiler stores it as a JVM `int` where it can (chapter 32).
- **`null` by default.** A plain `String` can't hold `null` (chapter 03).
- **Fallthrough in `switch`.** `when` runs one branch and stops (chapter 04).

---

## Rules of thumb

- Build with `./gradlew`, and check the wrapper in.
- Put functions at the top level unless they need an object's state.
- The main class of `Main.kt` is `MainKt`.
- Reach for the JDK freely. Kotlin expects you to use it, and only wraps what it can improve.
- Use the newest stable compiler. Kotlin releases are small, frequent and source-compatible, and this manual assumes 2.5.
