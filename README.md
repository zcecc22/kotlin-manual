# The Kotlin Manual

A working reference for Kotlin on the JVM, written for people who already program well in something else.

**Targets Kotlin 2.5.0**, with kotlinx.coroutines 1.11.0, kotlinx.serialization 1.13.0, Gradle 9.9.4 and JDK 25. Anything that needs a recent version is marked inline in the source, e.g. `<!-- Kotlin 2.4+ -->`, so you can see what won't be available on an older compiler. The markers come from the release notes. The behaviour itself was checked against that real toolchain rather than recalled.

**The JVM only.** No Multiplatform, no Kotlin/JS, no Native, no Wasm. For Android there is a companion, [The Android Manual](https://github.com/zcecc22/android-manual), which stands on its own and links here for depth.

**Standard library, JDK and official kotlinx only.** That means `kotlin-stdlib`, `kotlin.test`, `kotlinx.coroutines` and `kotlinx.serialization`. No Ktor, no Spring, no Arrow, no mocking library. Where the ecosystem has an obvious answer that these lack, the manual shows you how to hand-roll it. Knowing the shape of the thing is what makes the library version readable later.

---

## Who this is for

You already know Java, C#, Go, Python, JavaScript/TypeScript or something like them. You do not need to be told what a loop is. What you need is:

- the places where Kotlin's model is genuinely different from what you're used to,
- what idiomatic Kotlin actually looks like, as opposed to Java without semicolons,
- the specific traps that bite everyone in their first months.

So the chapters skip the fundamentals and spend their budget on those three things.

---

## Reading order

Chapters are grouped in **tiers by priority**, not by difficulty. Read Tier 1 in order, because it builds. After that the tiers are largely independent, so take them when you need them.

The tier list below is the authority on reading order. File numbers are just stable identifiers.

### Tier 1 — Core language

Everything else assumes these. Read all ten, in order.

| # | Chapter | Covers |
|---|---|---|
| 01 | [Orientation](docs/01-orientation.md) | The Kotlin model, a Gradle project, `main`, what Kotlin lacks |
| 02 | [Values and types](docs/02-values-and-types.md) | `val`/`var`, numbers, conversions, strings and templates, equality |
| 03 | [Null safety](docs/03-null-safety.md) | `T?`, `?.`, `?:`, smart casts, `lateinit`, where `null` still gets in |
| 04 | [Control flow](docs/04-control-flow.md) | `if` and `when` as expressions, exhaustiveness, ranges, labels |
| 05 | [Functions and lambdas](docs/05-functions-and-lambdas.md) | Default and named arguments, trailing lambdas, references, `inline` |
| 06 | [Classes and objects](docs/06-classes-and-objects.md) | Constructors, properties, backing fields, `object`, companions, operators |
| 07 | [Data, enum, sealed and value classes](docs/07-data-enum-sealed-value-classes.md) | Modelling a domain, `copy`, destructuring by name, sealed types |
| 08 | [Extensions and scope functions](docs/08-extensions-and-scope-functions.md) | Extension functions, `let`/`run`/`with`/`apply`/`also` and their limits |
| 09 | [Collections and sequences](docs/09-collections-and-sequences.md) | Read-only vs mutable, the standard operations, lazy sequences |
| 10 | [Errors](docs/10-errors.md) | `require`/`check`, exceptions vs `null` vs sealed results, `use` |

### Tier 2 — Concurrency

Kotlin's headline library. Read 11–13 in order; 16 is a pattern catalogue to return to.

| # | Chapter | Covers |
|---|---|---|
| 11 | [Coroutines](docs/11-coroutines.md) | `suspend`, `launch`, `async`, dispatchers, main-safety, wrapping callbacks |
| 12 | [Structured concurrency and cancellation](docs/12-structured-concurrency.md) | Scopes, failure, supervision, cancellation, timeouts |
| 13 | [Flow](docs/13-flow.md) | Cold streams, operators, `flowOn`, errors, backpressure |
| 14 | [StateFlow, SharedFlow and channels](docs/14-stateflow-sharedflow-channels.md) | Hot streams, state vs events, `stateIn`, queues |
| 15 | [Shared state and threads](docs/15-shared-state-and-threads.md) | Races, atomics, `Mutex`, confinement, virtual threads |
| 16 | [Concurrency patterns](docs/16-concurrency-patterns.md) | Limits, retries, races, worker pools, rate limiting, shutdown |

### Tier 3 — Abstraction and engineering

| # | Chapter | Covers |
|---|---|---|
| 17 | [Interfaces and delegation](docs/17-interfaces-and-delegation.md) | Default methods, `fun interface`, `by`, `lazy`, delegated properties |
| 18 | [Generics and variance](docs/18-generics.md) | Constraints, `in`/`out`, star projection, `reified` |
| 19 | [Receivers, DSLs and context parameters](docs/19-receivers-dsls-context.md) | Lambdas with receiver, builders, `@DslMarker`, `context(...)` |
| 20 | [Java interop](docs/20-java-interop.md) | Platform types, SAM conversion, `@Jvm...` annotations, futures |
| 21 | [Packages and Gradle](docs/21-packages-and-gradle.md) | Build files, version catalogs, modules, `internal` |
| 22 | [Testing](docs/22-testing.md) | `kotlin.test`, `runTest` and virtual time, fakes |
| 23 | [Tooling](docs/23-tooling.md) | Formatting, compiler options, KDoc, stack traces, debugging coroutines |

### Tier 4 — Real work on the JVM

Take these as your projects demand them.

| # | Chapter | Covers |
|---|---|---|
| 24 | [Text and regex](docs/24-text-and-regex.md) | Splitting, formatting, `Regex`, Unicode, encodings |
| 25 | [Files and I/O](docs/25-files-and-io.md) | `kotlin.io.path`, streaming, atomic replacement, safe paths |
| 26 | [JSON with kotlinx.serialization](docs/26-json-serialization.md) | `@Serializable`, lenient input, polymorphism, custom serializers |
| 27 | [HTTP servers](docs/27-http-servers.md) | The JDK's `HttpServer`, routing and middleware by hand, shutdown |
| 28 | [HTTP clients](docs/28-http-clients.md) | `java.net.http` with coroutines, timeouts, typed clients, retries |
| 29 | [CLI tools](docs/29-cli-tools.md) | Arguments, exit codes, processes, signals, start-up time |
| 30 | [Time and logging](docs/30-time-and-logging.md) | `Instant`, `Duration`, zones, clocks in tests, what to log |

### Tier 5 — Advanced and occasional

| # | Chapter | Covers |
|---|---|---|
| 31 | [Reflection and annotations](docs/31-reflection-and-annotations.md) | `kotlin-reflect`, use-site targets, and why to prefer generated code |
| 32 | [Performance](docs/32-performance.md) | Profiling, reading bytecode, boxing, sequences, leaks |
| 33 | [Randomness and crypto](docs/33-randomness-and-crypto.md) | `SecureRandom`, HMAC, AES-GCM, password hashing |

### Reference

- **[STYLE.md](STYLE.md)** — the style guide, as decidable rules with examples. Read it after Tier 1; reread it after Tier 3.
- **[CHEATSHEET.md](CHEATSHEET.md)** — one page of syntax and idioms, for when you know what you want and forget how to spell it.

---

## Conventions used throughout

Callouts are consistent, so you can skim for them.

> **Coming from Java/C#:** Where Kotlin's behaviour will surprise you specifically because of habits from its closest relatives.

> **Coming from Go/Python/JS:** Where it will surprise you because of habits from further away.

> ⚠️ **Gotcha:** A trap that bites real people in real code. These are the highest-value paragraphs in the manual.

Every chapter opens with one line on what you'll be able to do afterwards, and closes with **Rules of thumb**, short statements you can actually apply while writing code.

Code that intentionally fails is labelled **`// Does not compile`** or **`// Throws`**, with the start of the real error message. Everything else has been compiled with Kotlin 2.5.0 and, unless it's only a fragment, run on JDK 25. Results are shown as `// =>` comments, and printed output as `// prints:`. Both are observed, not predicted. Strings are shown in quotes, everything else as its `toString()`.

Examples build on earlier ones in the same chapter. Imports are left out where the chapter's text names the library.

### Checking the examples

`tools/check.sh` compiles every example, runs it, and compares the results with the `// =>`, `// Throws` and `// prints:` comments. It also checks links and headings. It runs on Linux, needs Python 3 and curl, and downloads the pinned compiler and libraries into `tools/.work`. The same script runs on every push. For a new example, write `// => ?` and run it with `--fill`.

---

## The five-minute version

If you read nothing else, these are the differences that cause the most early pain:

1. **`null` is in the type.** A `String` is never `null`, a `String?` may be, and the compiler makes you deal with it. The holes are Java code and `!!`. → [Ch. 03](docs/03-null-safety.md)
2. **Almost everything is an expression.** `if`, `when` and `try` return values, so you rarely declare a variable first and assign it later. → [Ch. 04](docs/04-control-flow.md)
3. **Read-only isn't immutable.** `val` fixes the reference, and `List` only hides the mutating functions. Real immutability is something you design, with data classes and `copy`. → [Ch. 07](docs/07-data-enum-sealed-value-classes.md), [Ch. 09](docs/09-collections-and-sequences.md)
4. **Model alternatives with sealed types,** and let `when` check that you covered them all. It replaces flags, nullable fields and most class hierarchies. → [Ch. 07](docs/07-data-enum-sealed-value-classes.md)
5. **Every coroutine has a parent** that waits for it, cancels it, and hears about its failure. Fight that and you get leaks. Use it and concurrency becomes ordinary code. → [Ch. 12](docs/12-structured-concurrency.md)
