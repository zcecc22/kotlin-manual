# 05 — Functions and lambdas

*After this chapter you can design functions with defaults instead of overloads, pass behaviour around as lambdas, and know what `inline` buys.*

---

## Declaring functions

```kotlin
fun area(width: Double, height: Double): Double {
    return width * height
}

fun areaShort(width: Double, height: Double): Double = width * height
```

A single-expression body needs no braces and no `return`. Its return type can be inferred, but write it on public functions, where it's documentation and a check. A block body without a return type returns `Unit`.

Functions can be declared at the top level, in a class, or inside another function. A local function sees the variables around it:

```kotlin
fun validate(name: String, email: String) {
    fun check(ok: Boolean, field: String) {
        require(ok) { "invalid $field for '$name'" }
    }
    check(name.isNotBlank(), "name")
    check("@" in email, "email")
}

validate("Ada", "nope")    // Throws: IllegalArgumentException: invalid email for 'Ada'
```

---

## Default and named arguments

```kotlin
fun connect(host: String, port: Int = 443, tls: Boolean = true, retries: Int = 3) =
    "$host:$port tls=$tls retries=$retries"

connect("db")                         // => "db:443 tls=true retries=3"
connect("db", tls = false)            // => "db:443 tls=false retries=3"
connect(port = 80, host = "db")       // => "db:80 tls=true retries=3"
```

Defaults are evaluated at each call, and may refer to earlier parameters.

> **Coming from Java/C#:** This replaces both overloads and the builder pattern. If you're writing `Foo.Builder()`, you want named arguments.

> **Coming from Go/Python/JS:** Unlike Python, a default is not evaluated once and shared. `fun f(xs: MutableList<Int> = mutableListOf())` gives every call its own list.

Name any argument whose meaning isn't obvious from its value. `connect("db", 443, true, 3)` is legal and unreadable.

`vararg` takes any number of arguments, as an array. The spread operator `*` passes an existing array:

```kotlin
fun sum(vararg xs: Int): Int = xs.sum()

sum(1, 2, 3)                      // => 6
sum(0, *intArrayOf(4, 5))         // => 9
```

---

## Lambdas

A lambda is a block of code as a value. Its type is written `(A, B) -> R`:

```kotlin
val add: (Int, Int) -> Int = { a, b -> a + b }
val isEven = { n: Int -> n % 2 == 0 }

add(2, 3)      // => 5
isEven(4)      // => true
```

The value of the last expression is the result. There's no `return` (chapter 04 explains what `return` does in there).

Two pieces of syntax make lambdas pleasant, and both are everywhere in Kotlin code:

- A lambda with **one parameter** can leave it out and call it `it`.
- A lambda that's the **last argument** goes outside the parentheses. If it's the only argument, the parentheses go too.

These three are the same call:

```kotlin
val words = listOf("fig", "apple", "kiwi")

words.filter({ w -> w.length > 3 })    // => [apple, kiwi]
words.filter { w -> w.length > 3 }     // => [apple, kiwi]
words.filter { it.length > 3 }         // => [apple, kiwi]
```

Name the parameter when the lambda is longer than a line, or when lambdas nest. An inner `it` hides the outer one.

An unused parameter is `_`, and a destructured one goes in parentheses:

```kotlin
mapOf("a" to 1, "b" to 2).map { (key, value) -> "$key=$value" }    // => [a=1, b=2]
listOf("x", "y").mapIndexed { i, _ -> i }                          // => [0, 1]
```

---

## Function references

`::` turns a named function, a method, a property or a constructor into a function value:

```kotlin
data class User(val name: String)

fun isShort(s: String) = s.length < 5

words.filter(::isShort)                    // => [fig, kiwi]
words.map(String::uppercase)               // => [FIG, APPLE, KIWI]
words.map(::User).map(User::name)          // => [fig, apple, kiwi]
words.sortedBy(String::length)             // => [fig, kiwi, apple]
```

Use a reference when the function already exists, and a lambda otherwise.

---

## Writing higher-order functions

Put the function parameter last, so callers get the trailing-lambda syntax:

```kotlin
fun <T> retry(times: Int, block: (attempt: Int) -> T): T {
    repeat(times - 1) { i ->
        try {
            return block(i + 1)
        } catch (e: IllegalStateException) {
            println("attempt ${i + 1} failed: ${e.message}")
        }
    }
    return block(times)
}

val result = retry(3) { attempt ->
    check(attempt == 3) { "not yet" }
    "ok after $attempt"
}
println(result)
// prints:
// attempt 1 failed: not yet
// attempt 2 failed: not yet
// ok after 3
```

A nullable function parameter is written `((Int) -> Unit)?`, and called with `onDone?.invoke(1)`.

### Closures capture variables, not values

A lambda can read *and change* the variables around it:

```kotlin
var total = 0
listOf(1, 2, 3).forEach { total += it }
total      // => 6
```

> **Coming from Java/C#:** Captured variables needn't be effectively final. The compiler wraps a captured `var` in a small holder object, which is convenient and, if the lambda runs on another thread, a data race (chapter 15).

---

## `inline`

Every lambda that's stored is an object. For small functions called in hot loops that adds up, so Kotlin can copy the function's body, and the lambda's, into the call site:

```kotlin
inline fun <T> logged(label: String, block: () -> T): T {
    println("$label starts")
    try {
        return block()
    } finally {
        println("$label ends")
    }
}

logged("sum") { (1..100).sum() }
// => 5050
// prints:
// sum starts
// sum ends
```

`map`, `filter`, `forEach`, `let` and most of the standard library's higher-order functions are `inline`. That has consequences beyond speed:

- A bare `return` in the lambda leaves the enclosing function (chapter 04).
- Coroutines can suspend inside the lambda, because there's no separate function (chapter 11).
- Type parameters can be `reified`, so you can test `is T` (chapter 18).

Mark your own function `inline` when it takes a lambda and is small. Without a lambda parameter there's nothing to gain, and the compiler warns you.

---

## Unused results

The compiler warns when you drop a result that matters. Most of the standard library is marked for this check: <!-- Kotlin 2.5+ -->

```kotlin
fun normalise(names: MutableList<String>) {
    names.map { it.trim() }      // Warning: unused return value of 'map'
}
```

The bug here is real: `map` returns a new list, and `names` is unchanged. To mark your own functions, put `@MustUseReturnValues` on a class or a file. To drop a result on purpose, assign it to an underscore: `val _ = compute()`.

---

## `tailrec`

A function whose last action is to call itself can be marked `tailrec`, which compiles it to a loop with no stack growth:

```kotlin
tailrec fun gcd(a: Int, b: Int): Int = if (b == 0) a else gcd(b, a % b)

gcd(48, 18)    // => 6
```

If the call isn't really in tail position the compiler warns and leaves the recursion alone.

---

## Rules of thumb

- Default and named arguments, not overloads.
- Name every `Boolean` argument at the call site.
- Expression bodies for one-liners, with an explicit return type if public.
- `it` for one-line lambdas, a real name for anything longer or nested.
- The lambda parameter goes last.
- `inline` for small functions that take lambdas, and nothing else.
- Don't ignore an unused-result warning. It's usually a `map` that should have been a `forEach`, or a lost copy.
