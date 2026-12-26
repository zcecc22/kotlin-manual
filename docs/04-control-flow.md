# 04 — Control flow

*After this chapter you can use `if`, `when` and `try` as expressions, loop over ranges and collections, and jump out of nested loops and lambdas.*

---

## `if` is an expression

It returns the last value of the branch taken, so there's no ternary operator:

```kotlin
val n = 7
val parity = if (n % 2 == 0) "even" else "odd"
parity      // => "odd"
```

As an expression it needs an `else`. As a statement it doesn't. A branch can be a block, whose last line is its value.

> **Coming from Java/C#:** Assignment is *not* an expression. `if (x = 5)` and `while ((line = read()) != null)` don't compile. Use `generateSequence` or `forEachLine` for the second.

---

## `when`

`when` replaces `switch` and most `if`/`else if` chains. With a subject, each branch is compared to it:

```kotlin
fun describe(x: Any?): String = when (x) {
    null -> "nothing"
    0, 1 -> "small"
    in 2..9 -> "digit"
    is Int -> "int ${x + 1}"            // smart cast to Int
    is String -> "string of ${x.length}"
    else -> "other"
}

describe(1)         // => "small"
describe(5)         // => "digit"
describe(41)        // => "int 42"
describe("four")    // => "string of 4"
```

The first matching branch wins, and there's no fallthrough. Without a subject, the branches are conditions:

```kotlin
fun grade(score: Int) = when {
    score >= 90 -> "A"
    score >= 75 -> "B"
    else -> "C"
}
```

You can bind the subject to a name, and add a guard with `if`: <!-- Kotlin 2.2+ -->

```kotlin
fun route(path: String, admin: Boolean): String = when (val p = path.trim('/')) {
    "" -> "home"
    "settings" if admin -> "admin settings"
    "settings" -> "settings"
    else -> "not found: $p"
}

route("/settings/", admin = true)     // => "admin settings"
route("/x/", admin = false)           // => "not found: x"
```

### Exhaustiveness

When `when` is used as an expression it must cover every case. For enums, booleans and sealed types the compiler checks that, and you leave out `else`:

```kotlin
enum class Light { RED, AMBER, GREEN }

fun action(l: Light): String = when (l) {
    Light.RED, Light.AMBER -> "stop"
    Light.GREEN -> "go"
}

fun broken(l: Light): String = when (l) {      // Does not compile: 'when' expression must be exhaustive
    Light.RED -> "stop"
    Light.GREEN -> "go"
}
```

> ⚠️ **Gotcha:** Don't add an `else` to a `when` over your own enum or sealed type. It silences the compiler for good. Without it, adding a fourth light breaks the build at every place that needs a decision, which is what you want.

The compiler also tracks what earlier code has ruled out. A case you've already returned on doesn't need a branch: <!-- Kotlin 2.3+ -->

```kotlin
fun afterCheck(l: Light): String {
    if (l == Light.GREEN) return "go"
    return when (l) {
        Light.RED -> "stop"
        Light.AMBER -> "prepare"
    }
}
```

---

## Loops

`for` iterates over anything with an `iterator()`: ranges, collections, strings, maps.

```kotlin
for (i in 1..3) print("$i ")
for (i in 0 until 3) print("$i ")
for (i in 0..<3) print("$i ")
for (i in 10 downTo 1 step 4) print("$i ")
println()
// prints: 1 2 3 0 1 2 0 1 2 10 6 2
```

`1..3` includes 3. `0..<3` and `0 until 3` exclude it, and mean the same thing.

```kotlin
val names = listOf("Ada", "Bob")

for (name in names) println(name)
for ((i, name) in names.withIndex()) println("$i: $name")
for ((key, value) in mapOf("a" to 1)) println("$key -> $value")
for (i in names.indices) println(i)
// prints:
// Ada
// Bob
// 0: Ada
// 1: Bob
// a -> 1
// 0
// 1
```

`while` and `do`/`while` work as elsewhere. For "do this n times", use `repeat(3) { ... }`.

There's no C-style `for (;;)`. Most loops that build a result are better written as `map`, `filter` or `sumOf` (chapter 09).

### `break`, `continue` and labels

`break` and `continue` affect the innermost loop. A label names an outer one:

```kotlin
outer@ for (x in 1..3) {
    for (y in 1..3) {
        if (x * y == 4) {
            println("found $x,$y")
            break@outer
        }
    }
}
// prints: found 2,2
```

---

## `return` inside lambdas

This surprises everyone once. In a lambda passed to an `inline` function such as `forEach`, a bare `return` leaves the **enclosing function**, not the lambda:

```kotlin
fun firstNegative(xs: List<Int>): Int? {
    xs.forEach {
        if (it < 0) return it        // returns from firstNegative
    }
    return null
}

firstNegative(listOf(3, -1, -2))    // => -1
```

To leave only the lambda, return to its label. The label is the name of the function the lambda was passed to:

```kotlin
fun printPositive(xs: List<Int>) {
    xs.forEach {
        if (it <= 0) return@forEach   // like `continue`
        print("$it ")
    }
    println("done")
}

printPositive(listOf(1, -2, 3))     // prints: 1 3 done
```

A lambda given to a function that *isn't* inline can't use a bare `return`, because the enclosing function may have finished already. The compiler tells you.

> ⚠️ **Gotcha:** If you use `return@forEach`, a `for` loop with `continue` is nearly always clearer. Use `forEach` at the end of a chain, and `for` everywhere else.

---

## `try` is an expression too

```kotlin
val port = try {
    "80a".toInt()
} catch (e: NumberFormatException) {
    8080
}
port      // => 8080
```

`finally` runs either way, but doesn't contribute a value. Chapter 10 has the rest.

---

## Ranges as values

A range is an object you can store, test and iterate:

```kotlin
val teens = 13..19
15 in teens                   // => true
'k' in 'a'..'z'               // => true
"kiwi" in "apple".."mango"    // => true
teens.last                    // => 19
(1..10).sum()                 // => 55
15.coerceIn(0, 10)            // => 10
```

`in` works for collections and maps as well, and `!in` negates it.

---

## Rules of thumb

- Prefer expressions: `val x = if ... else ...` and `val y = when ...`, not a `var` set in branches.
- Three or more branches want a `when`.
- No `else` on enums and sealed types that you own.
- `0..<n` for indices. Better, `indices` or `withIndex()`.
- `for` for side effects, collection functions for results.
- A bare `return` in a `forEach` leaves the function. Know that you meant it.
