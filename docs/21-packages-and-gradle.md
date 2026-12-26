# 21 — Packages and Gradle

*After this chapter you can lay out a project, write a build file you understand, manage versions in one place, and split a build into modules.*

---

## Packages

A package is a namespace. The declaration comes first in the file:

```kotlin
package shop.orders

import shop.catalog.Item
import shop.catalog.Item as CatalogItem
import shop.pricing.*
```

By convention directories mirror packages, usually leaving out the common prefix. The compiler doesn't insist, unlike Java's.

Imports can name classes, functions, properties and extensions alike. `as` renames. Several things are always imported: `kotlin.*`, `kotlin.collections.*`, `kotlin.text.*`, `java.lang.*` and a few more.

There is no package-private visibility. The unit of encapsulation is the module, with `internal` (chapter 06). That's a reason to split up a large project.

**Organise by feature, not by kind.** `orders`, `catalog` and `payments` each holding their own types, storage and routes age better than `models`, `services` and `utils`.

---

## The build file

Gradle is the standard build tool for Kotlin. A complete, sensible `build.gradle.kts` for an application:

```kotlin
// build.gradle.kts
plugins {
    alias(libs.plugins.kotlin.jvm)
    alias(libs.plugins.kotlin.serialization)
    application
}

dependencies {
    implementation(libs.coroutines.core)
    implementation(libs.serialization.json)

    testImplementation(kotlin("test"))
    testImplementation(libs.coroutines.test)
}

kotlin {
    jvmToolchain(25)
    compilerOptions {
        allWarningsAsErrors = true
    }
}

application {
    mainClass = "shop.MainKt"
}

tasks.test {
    useJUnitPlatform()
}
```

```kotlin
// settings.gradle.kts
plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version "1.0.0"
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = "shop"
```

- **`jvmToolchain(25)`** selects the JDK that compiles and runs the code, whichever one runs Gradle. The foojay plugin lets Gradle download it if it's missing.
- **`allWarningsAsErrors`** is easy to turn on in a new project and hard in an old one. Turn it on now.
- **`kotlin("test")`** is versioned together with the compiler, so it needs no number.

> ⚠️ **Gotcha:** This is a program that *configures* a build, not one that performs it. Code at the top level of a build file runs on every invocation, even `./gradlew help`. Work belongs inside a task.

---

## The version catalog

Versions live in `gradle/libs.versions.toml`. Gradle turns that file into the type-safe `libs` accessors used above:

```toml
[versions]
kotlin = "2.5.0"
coroutines = "1.11.0"
serialization = "1.13.0"

[libraries]
coroutines-core = { module = "org.jetbrains.kotlinx:kotlinx-coroutines-core", version.ref = "coroutines" }
coroutines-test = { module = "org.jetbrains.kotlinx:kotlinx-coroutines-test", version.ref = "coroutines" }
serialization-json = { module = "org.jetbrains.kotlinx:kotlinx-serialization-json", version.ref = "serialization" }

[plugins]
kotlin-jvm = { id = "org.jetbrains.kotlin.jvm", version.ref = "kotlin" }
kotlin-serialization = { id = "org.jetbrains.kotlin.plugin.serialization", version.ref = "kotlin" }
```

A dash in a name becomes a dot in the accessor. One file to update, and every module agrees. Compiler plugins such as serialization always have the compiler's version.

---

## Dependency configurations

| Configuration | On your compile classpath | On your users' |
|---|---|---|
| `implementation` | yes | no |
| `api` | yes | yes |
| `compileOnly` | yes | no, and not at runtime either |
| `runtimeOnly` | no | at runtime only |
| `testImplementation` | tests only | no |

Use `implementation` unless one of the dependency's types appears in your own public API. `api` requires the `java-library` plugin.

```sh
./gradlew dependencies --configuration runtimeClasspath    # the whole tree
./gradlew dependencyInsight --dependency serialization     # who wants this, and why this version
```

When two libraries want different versions of a third, Gradle picks the **highest**. That's usually fine, and `dependencyInsight` tells you when it wasn't.

---

## Several modules

A module is a directory with its own `build.gradle.kts`, listed in the settings:

```kotlin
// settings.gradle.kts
include(":app", ":orders", ":catalog")
```

```kotlin
// app/build.gradle.kts
dependencies {
    implementation(project(":orders"))
}
```

What you get is real encapsulation through `internal`, parallel compilation, and rebuilds that stop at module boundaries. What you pay is more build files. Start with one module, and split when a part has a clear interface or when builds get slow. Dependencies between modules can't form a cycle, which tends to improve the design.

Put shared build logic into a *convention plugin*: a file such as `build-logic/src/main/kotlin/shop.kotlin-module.gradle.kts`, which each module then applies by name. Don't use `allprojects { }` or `subprojects { }`. They couple all the modules, and get in the way of Gradle's caches.

---

## Everyday commands

```sh
./gradlew build               # compile, test, package
./gradlew test --tests '*Cart*'
./gradlew run --args="--port 8080"
./gradlew installDist         # a runnable distribution with start scripts
./gradlew build --scan        # uploads build details, asks first
./gradlew --stop              # stop the daemon if it's acting up
```

Two settings in `gradle.properties` save a lot of time:

```properties
org.gradle.configuration-cache=true
org.gradle.caching=true
```

The first skips the configuration phase if nothing in it has changed. The second reuses task outputs across branches and clean builds.

---

## What to check in

Yes: `gradlew`, `gradlew.bat`, `gradle/wrapper/` (including the jar), `gradle/libs.versions.toml`, all build files.

No: `build/`, `.gradle/`, `.kotlin/`, `local.properties`.

Upgrade the wrapper with `./gradlew wrapper --gradle-version 9.9.4`, run twice, so the second run uses the new version to write the final files.

---

## Rules of thumb

- Packages by feature. No `utils` package.
- Versions only in the catalog, `jvmToolchain` for the JDK.
- `implementation` by default, `api` only for types you expose.
- No logic at the top level of a build file.
- One module until there's a reason for two.
- Warnings are errors from the first day.
