# 02 — Values and types

*After this chapter you can declare variables, pick the right number type, convert between types on purpose, and build strings without concatenation.*

---

## `val` and `var`

```kotlin
val name = "Ada"          // read-only: can't be reassigned
var count = 0             // reassignable
count += 1

val port: Int = 8080      // explicit type, when inference isn't clear enough
name = "Grace"            // Does not compile: 'val' cannot be reassigned
```

Use `val` until something forces you to use `var`. In idiomatic Kotlin the large majority of declarations are `val`.

> ⚠️ **Gotcha:** `val` freezes the reference, not the object. A `val` holding a mutable list still lets you change the list:
>
> ```kotlin
> val scores = mutableListOf(1, 2)
> scores.add(3)
> scores            // => [1, 2, 3]
> ```
>
> Read-only collections are a matter of type, not of `val` (chapter 09).

A constant known at compile time gets `const`. It has to be at the top level or in an `object`, and be a primitive, unsigned number or `String`:

```kotlin
const val MAX_RETRIES = 3
const val TIMEOUT_MS = 30 * 1_000
const val HEADER = "X-Request-Id"
```

---

## The basic types

| Type | Size | Literal |
|---|---|---|
| `Byte`, `Short` | 8, 16 bits | `val b: Byte = 1` |
| `Int` | 32 bits | `42`, `1_000_000`, `0xFF`, `0b1010` |
| `Long` | 64 bits | `42L` |
| `UByte`, `UShort`, `UInt`, `ULong` | unsigned | `42u`, `42uL` |
| `Float`, `Double` | 32, 64 bits | `1.5f`, `1.5` |
| `Boolean` | | `true`, `false` |
| `Char` | one UTF-16 unit | `'a'` |
| `String` | | `"text"` |

An integer literal is an `Int`, or a `Long` if it doesn't fit. A decimal literal is a `Double`.

```kotlin
val big = 3_000_000_000      // Long, because it doesn't fit an Int
big::class.simpleName        // => "Long"
7 / 2                        // => 3   integer division truncates
7 / 2.0                      // => 3.5
-7 % 3                       // => -1   sign follows the dividend
(-7).mod(3)                  // => 2   sign follows the divisor
```

**Integer arithmetic wraps silently.** There's no overflow error:

```kotlin
Int.MAX_VALUE + 1            // => -2147483648
Math.addExact(Int.MAX_VALUE, 1)   // Throws: ArithmeticException: integer overflow
```

Never keep money in a `Double`. Use a `Long` of cents, or `BigDecimal`, for which Kotlin defines the usual operators:

```kotlin
0.1 + 0.2                                       // => 0.30000000000000004
"0.1".toBigDecimal() + "0.2".toBigDecimal()     // => 0.3
```

---

## Conversions are explicit

A smaller number type isn't a subtype of a larger one, and there's no automatic widening of variables:

```kotlin
val small: Int = 100
val wide: Long = small            // Does not compile: initializer type mismatch: expected 'Long', actual 'Int'
val converted: Long = small.toLong()
val mixed = small + 1L            // Long: the arithmetic operators are overloaded
```

> **Coming from Java/C#:** The rule exists because `Int` can be boxed. If an `Int` silently became a `Long`, equality between boxed values would depend on which conversions had happened. The cost is an occasional `.toLong()`.

Narrowing conversions truncate and never throw. Parsing strings can throw, so there's an `OrNull` version of each function:

```kotlin
300.toByte()              // => 44
3.99.toInt()              // => 3
"42".toInt()              // => 42
"42px".toIntOrNull()      // => null
"42px".toInt()            // Throws: NumberFormatException
"ff".toInt(radix = 16)    // => 255
```

---

## Strings

Templates replace concatenation. `$name` inserts a variable, and `${...}` any expression:

```kotlin
val user = "Ada"
val items = listOf("pen", "ink")
"$user has ${items.size} items, first ${items[0].uppercase()}"
// => "Ada has 2 items, first PEN"
```

A raw string has three quotes, no escapes and can span lines. `trimIndent` removes the common indentation:

```kotlin
val query = """
    SELECT id, name
    FROM users
    WHERE name = '$user'
""".trimIndent()
println(query)
// prints:
// SELECT id, name
// FROM users
// WHERE name = 'Ada'
```

(Don't build real SQL that way. It's an injection hole.)

Raw strings have no escape for `$`. When the text is full of dollar signs, start the string with `$$`, and only a double dollar interpolates: <!-- Kotlin 2.2+ -->

```kotlin
val field = "price"
println($$"""{"$ref": "#/defs/$$field"}""")
// prints: {"$ref": "#/defs/price"}
```

Strings are immutable. To build one in a loop use `buildString`, which hands you a `StringBuilder`:

```kotlin
buildString {
    for (i in 1..3) append(i).append(';')
}
// => "1;2;3;"
```

The functions you'll use constantly:

```kotlin
"  pad ".trim()                       // => "pad"
"a,b,,c".split(",")                   // => [a, b, , c]
"key=val=x".substringBefore("=")      // => "key"
"key=val=x".substringAfter("=")       // => "val=x"
listOf(1, 2, 3).joinToString("-")     // => "1-2-3"
"abc".reversed()                      // => "cba"
"7".padStart(3, '0')                  // => "007"
"   ".isBlank()                       // => true
"Hello".contains("ell")               // => true
```

A `Char` isn't a number. Convert with `.code` for the UTF-16 value, or `.digitToInt()` for the digit:

```kotlin
'A'.code             // => 65
'7'.digitToInt()     // => 7
'a' + 1              // => 'b'
"héllo".length       // => 5
"👍".length          // => 2   UTF-16 units, not characters
```

Chapter 24 deals with text that isn't plain ASCII.

---

## `Any`, `Unit` and `Nothing`

- **`Any`** is the root of all non-null types, like `Object`. It has `equals`, `hashCode` and `toString`.
- **`Unit`** is what a function without a useful result returns. It's a real value, so generic code works with it, but you never write it.
- **`Nothing`** is the type of an expression that never completes, such as `throw` or an endless loop. It's a subtype of everything, which lets this compile:

```kotlin
fun fail(message: String): Nothing = throw IllegalStateException(message)

fun parsePort(s: String): Int = s.toIntOrNull() ?: fail("bad port: $s")

parsePort("80")      // => 80
parsePort("http")    // Throws: IllegalStateException: bad port: http
```

---

## Equality

`==` compares contents: it calls `equals`, and handles `null` on either side. `===` compares references.

```kotlin
val a = listOf(1, 2)
val b = listOf(1, 2)
a == b        // => true
a === b       // => false
```

> **Coming from Java/C#:** This is the reverse of Java. `==` is what you want nearly always, including for strings, and `===` is rare enough to deserve a comment.

> ⚠️ **Gotcha:** Arrays don't implement `equals`, so `==` on them compares references, and the compiler warns you. Use `contentEquals`, or a `List`:
>
> ```kotlin
> arrayOf(1, 2) == arrayOf(1, 2)               // => false
> arrayOf(1, 2).contentEquals(arrayOf(1, 2))   // => true
> ```

---

## Type checks and smart casts

`is` tests a type. After the test the compiler knows the type, and you don't cast:

```kotlin
fun describe(x: Any): String =
    if (x is String) "string of ${x.length}" else "something else"

describe("four")      // => "string of 4"

val thing: Any = 42
thing as String       // Throws: ClassCastException
thing as? String      // => null
```

Smart casts also work after an early return, and on the right-hand side of `&&`. They don't work on something that could change between the check and the use, such as a `var` property of another object. Copy it into a local `val` first.

---

## Rules of thumb

- `val` by default, `var` when you can say why.
- Leave types off locals, and write them on public functions and properties.
- `==` for values, `===` almost never, `contentEquals` for arrays.
- Use `toIntOrNull` and friends for any string that came from outside.
- Overflow is silent. Use `Long`, or the `Math.*Exact` functions where it matters.
- Templates over `+`, `buildString` in loops.
