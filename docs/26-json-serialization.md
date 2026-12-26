# 26 — JSON with kotlinx.serialization

*After this chapter you can convert between Kotlin classes and JSON, cope with input that doesn't match exactly, and model polymorphic data.*

---

## Setup

Serialization is a compiler plugin plus a library. The plugin generates the conversion code at compile time, so there's no reflection:

```kotlin
// build.gradle.kts
plugins {
    kotlin("jvm") version "2.5.0"
    kotlin("plugin.serialization") version "2.5.0"
}
dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.13.0")
}
```

Without the plugin, `@Serializable` compiles and does nothing, and you get `Serializer for class 'User' is not found` at runtime.

---

## Encode and decode

```kotlin
@Serializable
data class User(val id: Int, val name: String, val tags: List<String> = emptyList())

Json.encodeToString(User(1, "Ada", listOf("admin")))
// => "{\"id\":1,\"name\":\"Ada\",\"tags\":[\"admin\"]}"

Json.decodeFromString<User>("""{"id": 1, "name": "Ada"}""")
// => User(id=1, name=Ada, tags=[])
```

The imports are `kotlinx.serialization.*` and `kotlinx.serialization.json.*`. Every type inside must be serializable too: primitives, strings, enums, collections, maps, nullable types, `kotlin.time.Instant` and `Uuid` are out of the box.

> **Coming from Java/C#:** Jackson and Gson fill fields by reflection, and so can put `null` in a non-null `String` or skip your `init` block. This library calls the real constructor. A decoded object is as valid as any other, `require` checks and default values included.

---

## Configure one instance

The defaults are strict. Create a `Json` once, and use it everywhere:

```kotlin
val json = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
}
```

| Option | Default | Effect when turned on |
|---|---|---|
| `ignoreUnknownKeys` | off | extra keys in the input are skipped rather than an error |
| `explicitNulls` | **on** | when off: `null` isn't written, and a missing nullable key is `null` |
| `encodeDefaults` | off | properties equal to their default are written too |
| `coerceInputValues` | off | a `null` or unknown enum value falls back to the default |
| `prettyPrint` | off | indented output |
| `isLenient` | off | accepts unquoted keys and strings |

Turn on `ignoreUnknownKeys` for every API you don't control. Otherwise the server adds a field, and your released program stops working.

> ⚠️ **Gotcha:** A property that equals its default isn't written. It surprises people when the receiving side doesn't know the default:
>
> ```kotlin
> @Serializable
> data class Prefs(val theme: String = "dark", val size: Int = 12)
>
> Json.encodeToString(Prefs(size = 14))       // => "{\"size\":14}"
> val full = Json { encodeDefaults = true }
> full.encodeToString(Prefs(size = 14))       // => "{\"theme\":\"dark\",\"size\":14}"
> ```
>
> `@EncodeDefault` on a single property does it just for that one.

A `Json` instance caches what it learns about your classes. Creating one per call is slow, and the compiler plugin warns about it.

---

## Missing, null and optional

| Declaration | Key missing | Key is `null` |
|---|---|---|
| `val a: String` | error | error |
| `val a: String?` | error | `null` |
| `val a: String? = null` | `null` | `null` |
| `val a: String = "x"` | `"x"` | error, or `"x"` with `coerceInputValues` |

> ⚠️ **Gotcha:** The second row is the one to remember. Nullable isn't the same as optional. Without a default, the key must be there:
>
> ```kotlin
> @Serializable
> data class Strict(val nick: String?)
>
> Json.decodeFromString<Strict>("{}")
> // Throws: MissingFieldException: Field 'nick' is required
> json.decodeFromString<Strict>("{}")     // => Strict(nick=null)   explicitNulls = false
> ```

---

## Names

```kotlin
@Serializable
data class Repo(
    @SerialName("full_name") val fullName: String,
    @SerialName("stargazers_count") val stars: Int = 0,
    @Transient val cached: Boolean = false,
)

json.decodeFromString<Repo>("""{"full_name": "a/b", "stargazers_count": 5, "fork": true}""")
// => Repo(fullName=a/b, stars=5, cached=false)
```

If a whole API uses snake case, set `namingStrategy = JsonNamingStrategy.SnakeCase` on the `Json` instance instead. `@SerialName` has an advantage, though: you can search the code for the name you see in the JSON, and renaming a property doesn't change the format.

Put `@SerialName` on enum constants too, if the wire uses other names than your code.

---

## Errors

Everything the library throws while decoding is a `SerializationException`, which is an `IllegalArgumentException`:

```kotlin
fun parseUser(text: String): User? = try {
    json.decodeFromString<User>(text)
} catch (e: SerializationException) {
    null
}

parseUser("""{"id": "x"}""")       // => null
Json.decodeFromString<User>("""{"id": 1}""")
// Throws: MissingFieldException: Field 'name' is required
```

An exception from your own `init` block arrives as it was thrown, so a failed `require` is an `IllegalArgumentException`, not a `SerializationException`. Catch the supertype to handle both.

> ⚠️ **Gotcha:** The messages can quote the input. Logging them may log personal data. `exceptionsWithDebugInfo = false`, still experimental, leaves the input out.

---

## Polymorphic data

A sealed type maps to JSON with a discriminator key, `type` by default:

```kotlin
@Serializable
sealed interface Event

@Serializable @SerialName("login")
data class Login(val user: String) : Event

@Serializable @SerialName("purchase")
data class Purchase(val item: String, val cents: Int) : Event

val events: List<Event> = listOf(Login("ada"), Purchase("pen", 300))
val text = Json.encodeToString(events)
text
// => "[{\"type\":\"login\",\"user\":\"ada\"},{\"type\":\"purchase\",\"item\":\"pen\",\"cents\":300}]"
Json.decodeFromString<List<Event>>(text) == events      // => true
```

Always give each case a `@SerialName`. Without it the full class name is written, and moving a class to another package breaks stored data.

> ⚠️ **Gotcha:** The discriminator is written only when the *static* type is the sealed parent:
>
> ```kotlin
> Json.encodeToString(Login("ada"))              // => "{\"user\":\"ada\"}"
> Json.encodeToString<Event>(Login("ada"))       // => "{\"type\":\"login\",\"user\":\"ada\"}"
> ```

For another key name, use `@JsonClassDiscriminator("kind")` on the sealed type, or `classDiscriminator` in the configuration.

---

## JSON without classes

Sometimes you need two fields from a big document. Parse it into a tree:

```kotlin
val tree = Json.parseToJsonElement("""{"data": {"items": [{"id": 7}, {"id": 8}]}}""")

tree.jsonObject["data"]!!.jsonObject["items"]!!.jsonArray.map { it.jsonObject["id"]!!.jsonPrimitive.int }
// => [7, 8]
```

And build one:

```kotlin
buildJsonObject {
    put("ok", true)
    putJsonArray("ids") { add(1); add(2) }
}
// => {"ok":true,"ids":[1,2]}
```

A property of type `JsonElement` keeps part of a document as it is, which helps with free-form fields.

---

## Custom serializers

For a type that you don't own, or one that has a simple string form, delegate to a primitive:

```kotlin
import kotlinx.serialization.descriptors.*
import kotlinx.serialization.encoding.*
import java.time.LocalDate

object LocalDateSerializer : KSerializer<LocalDate> {
    override val descriptor = PrimitiveSerialDescriptor("LocalDate", PrimitiveKind.STRING)
    override fun serialize(encoder: Encoder, value: LocalDate) = encoder.encodeString(value.toString())
    override fun deserialize(decoder: Decoder): LocalDate = LocalDate.parse(decoder.decodeString())
}

@Serializable
data class Invoice(@Serializable(with = LocalDateSerializer::class) val due: LocalDate)

Json.encodeToString(Invoice(LocalDate.of(2026, 3, 1)))     // => "{\"due\":\"2026-03-01\"}"
```

For anything more complicated, a separate class that mirrors the JSON, plus a `toDomain()` function, is easier to maintain than a clever serializer. It also keeps the wire format from leaking into the rest of the program.

---

## Rules of thumb

- One shared `Json` instance, with `ignoreUnknownKeys = true` for input from elsewhere.
- Optional means "has a default". Give nullable properties `= null`.
- `@SerialName` on everything stored or sent, and on every sealed case.
- Encode sealed values through their parent type.
- Separate wire classes from domain classes as soon as they differ.
- Catch `SerializationException` where the text comes in, not deep inside.
