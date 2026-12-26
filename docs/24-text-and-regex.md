# 24 — Text and regex

*After this chapter you can parse and format text, use regular expressions safely, and avoid the usual mistakes with characters, encodings and locales.*

---

## Taking text apart

Before reaching for a regex, check whether the standard library already does it:

```kotlin
val line = "  2026-03-01;ERROR;disk full  "

line.trim().split(";")                          // => [2026-03-01, ERROR, disk full]
line.trim().split(";", limit = 2)               // => [2026-03-01, ERROR;disk full]
"src/app/Main.kt".substringAfterLast("/")       // => "Main.kt"
"src/app/Main.kt".substringBeforeLast("/")      // => "src/app"
"--port=80".removePrefix("--")                  // => "port=80"
"[a, b]".removeSurrounding("[", "]")            // => "a, b"
"a\nb\r\nc".lines()                             // => [a, b, c]
"key: value".split(": ").let { (k, v) -> "$v=$k" }    // => "value=key"
```

`substringBefore` and its siblings return the **whole string** if the delimiter is missing. A second argument changes that: `s.substringAfter("=", missingDelimiterValue = "")`.

Characters can be tested and filtered:

```kotlin
"a1-b2".filter { it.isLetterOrDigit() }         // => "a1b2"
"2026".all { it.isDigit() }                     // => true
"hello world".split(" ").joinToString(" ") { w -> w.replaceFirstChar { it.uppercase() } }
// => "Hello World"
```

> ⚠️ **Gotcha:** `isDigit()` accepts every Unicode digit, including Arabic and Devanagari ones. For ASCII, test `it in '0'..'9'`.

---

## Formatting

Templates have no format specifiers. Use `format`, which takes Java's:

```kotlin
"%.2f".format(java.util.Locale.ROOT, 3.14159)        // => "3.14"
"%05d".format(42)                                    // => "00042"
"%-4s|%3d".format("pen", 7)                          // => "pen |  7"
"%,d".format(java.util.Locale.US, 1234567)           // => "1,234,567"
255.toString(radix = 16)                             // => "ff"
"pen".padEnd(6, '.') + 7                             // => "pen...7"
```

> ⚠️ **Gotcha:** `format` without a locale uses the machine's. On a German one, `"%.2f".format(3.14)` gives `3,14`, and whatever reads your file breaks. Pass `Locale.ROOT` for anything a program will read, and the user's locale for anything a person will.
>
> `uppercase()` and `lowercase()` are safe: unlike Java's versions they ignore the machine's locale.

---

## Regular expressions

Write patterns as raw strings, so backslashes needn't be doubled:

```kotlin
val date = Regex("""(\d{4})-(\d{2})-(\d{2})""")

date.matches("2026-03-01")                       // => true   the whole string
date.containsMatchIn("on 2026-03-01 at noon")    // => true   anywhere
date.find("on 2026-03-01")?.value                // => "2026-03-01"
date.findAll("2026-03-01, 2026-04-02").map { it.groupValues[2] }.toList()   // => [03, 04]
```

`matchEntire` with destructuring is the neat way to parse a line. The groups come in order, as strings:

```kotlin
data class Entry(val level: String, val code: Int, val message: String)

val entryPattern = Regex("""(\w+)\[(\d+)]: (.*)""")

fun parse(line: String): Entry? {
    val (level, code, message) = entryPattern.matchEntire(line)?.destructured ?: return null
    return Entry(level, code.toInt(), message)
}

parse("WARN[17]: low disk")      // => Entry(level=WARN, code=17, message=low disk)
parse("garbage")                 // => null
```

Named groups read better when there are more than a few:

```kotlin
val m = Regex("""(?<user>[^@]+)@(?<host>.+)""").matchEntire("ada@example.com")
m?.groups?.get("host")?.value    // => "example.com"
```

Replacing takes a string, with `$1` for groups, or a lambda:

```kotlin
"a1b22".replace(Regex("""\d+"""), "#")                                    // => "a#b#"
"a1b22".replace(Regex("""\d+""")) { (it.value.toInt() * 2).toString() }   // => "a2b44"
"2026-03-01".replace(date, "$3.$2.$1")                                    // => "01.03.2026"
"a  b   c".split(Regex("""\s+"""))                                        // => [a, b, c]
```

> ⚠️ **Gotcha:** In Java, `s.split("|")` and `s.replaceAll(".", "")` treat the argument as a regex. In Kotlin, `split` and `replace` with a `String` are **literal**. Only a `Regex` object is a pattern:
>
> ```kotlin
> "a.b".replace(".", "-")               // => "a-b"
> "a.b".replace(Regex("."), "-")        // => "---"
> ```

Three more points:

- Compiling a pattern costs something. Keep it in a top-level or companion `val`, not inside a loop.
- Use `Regex.escape(input)` to match user input literally.
- Some patterns take exponential time on certain inputs, `(a+)+b` being the classic. Never run a pattern from a user, and avoid nested quantifiers.

---

## Characters, code points and what a person sees

A `Char` is a UTF-16 unit. Emoji and many scripts need two, and what a reader sees as one character may consist of several code points:

```kotlin
val family = "👩‍👧"
family.length                                     // => 5
family.codePointCount(0, family.length)           // => 3
"é" == "e\u0301"                                  // => false
java.text.Normalizer.normalize("e\u0301", java.text.Normalizer.Form.NFC) == "é"    // => true
```

So `take(10)` may cut an emoji in half, and `reversed()` on user text can produce garbage. To cut text for display, use `java.text.BreakIterator`, which knows about visible characters. Normalise to NFC before comparing or storing text that people typed.

<!-- Kotlin 2.5, experimental --> Kotlin 2.5 adds a `CodePoint` type in `kotlin.text.unicode`, still behind an opt-in.

---

## Bytes and encodings

Strings become bytes by way of an encoding, and in Kotlin the default is always UTF-8:

```kotlin
val bytes = "héllo".encodeToByteArray()
bytes.size                                        // => 6
bytes.decodeToString()                            // => "héllo"
bytes.toString(Charsets.ISO_8859_1)               // => "hÃ©llo"
```

That last line is what a wrong encoding looks like. `decodeToString` replaces invalid bytes with `�`. Pass `throwOnInvalidSequence = true` to reject them instead.

Hex and Base64 are built in:

```kotlin
import kotlin.io.encoding.Base64

byteArrayOf(1, 0xAB.toByte()).toHexString()             // => "01ab"
"01ab".hexToByteArray().toList()                        // => [1, -85]
Base64.encode("hi?>".encodeToByteArray())               // => "aGk/Pg=="
Base64.UrlSafe.encode("hi?>".encodeToByteArray())       // => "aGk_Pg=="
```

---

## Rules of thumb

- `substringBefore`, `split` and `removePrefix` before a regex.
- Raw strings for patterns, `matchEntire` with `destructured` for parsing.
- A string argument is literal, a `Regex` is a pattern.
- Name a locale in every `format`.
- Don't index or cut text from users by `Char`.
- UTF-8 everywhere. Name the encoding when it's something else.
