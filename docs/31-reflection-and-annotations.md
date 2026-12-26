# 31 — Reflection and annotations

*After this chapter you can declare annotations, inspect classes at runtime when there's no better way, and judge when generated code is that better way.*

---

## References

Some reflection comes with the standard library: `::class` and `::name` give you objects that know their name:

```kotlin
data class User(val id: Int, val name: String)

User::class.simpleName             // => "User"
User::name.name                    // => "name"
User::name.get(User(1, "Ada"))     // => "Ada"
User(1, "Ada")::class == User::class    // => true
User::class.java.name.endsWith("User")  // => true
```

`User::name.name` instead of the string `"name"` survives a rename. It's common in messages, column names and tests.

---

## Full reflection

Listing members or calling constructors needs an extra library, `kotlin-reflect`, about 3 MB:

```kotlin
// build.gradle.kts
dependencies {
    implementation(kotlin("reflect"))
}
```

```kotlin
import kotlin.reflect.full.*

User::class.memberProperties.map { it.name }                          // => [id, name]
User::class.primaryConstructor!!.parameters.map { it.name }           // => [id, name]
User::class.memberProperties.associate { it.name to it.get(User(1, "Ada")) }   // => {id=1, name=Ada}
```

`memberProperties` has no guaranteed order. If order matters, go by the constructor's parameters.

`callBy` calls a function with named arguments and leaves out optional ones, which is the core of any "build an object from a map" code:

```kotlin
import kotlin.reflect.KClass

data class Server(val host: String, val port: Int = 443)

fun <T : Any> construct(type: KClass<T>, values: Map<String, Any?>): T {
    val constructor = requireNotNull(type.primaryConstructor) { "$type has no primary constructor" }
    val args = constructor.parameters.filter { it.name in values }.associateWith { values[it.name] }
    return constructor.callBy(args)
}

construct(Server::class, mapOf("host" to "db"))                  // => Server(host=db, port=443)
construct(Server::class, mapOf("port" to 80))                    // Throws: IllegalArgumentException
construct(Server::class, mapOf("host" to "db", "port" to "x"))   // Throws: IllegalArgumentException
```

Errors that the compiler used to find now appear at runtime. That's the price in a nutshell.

Private members are accessible after `isAccessible = true` (from `kotlin.reflect.jvm`), unless the JVM's module system forbids it.

### Types with their arguments

`typeOf` keeps what erasure removes (chapter 18), because the function is inline:

```kotlin
import kotlin.reflect.typeOf

typeOf<List<String?>>().toString()                    // => "kotlin.collections.List<kotlin.String?>"
typeOf<List<Int>>().arguments.first().type            // => kotlin.Int
```

---

## Annotations

An annotation class carries metadata. It does nothing by itself. Something has to look for it:

```kotlin
@Target(AnnotationTarget.PROPERTY)
@Retention(AnnotationRetention.RUNTIME)
annotation class Column(val name: String, val key: Boolean = false)

data class Product(
    @Column("product_id", key = true) val id: Int,
    @Column("title") val name: String,
    val cached: Boolean = false,
)

fun columnsOf(type: KClass<*>): Map<String, String> =
    type.memberProperties.mapNotNull { p -> p.findAnnotation<Column>()?.let { p.name to it.name } }.toMap()

columnsOf(Product::class)     // => {id=product_id, name=title}
```

Arguments must be compile-time constants: primitives, strings, enums, classes, other annotations, or arrays of these.

`@Retention` says how long it lasts: `SOURCE` (only for the compiler and processors), `BINARY` (in the class file) or `RUNTIME` (visible to reflection, the default).

### Where does it land?

A constructor property is a parameter, a property, a field and a getter at once. When an annotation's `@Target` allows several, Kotlin applies it to the parameter, and in addition to the property or else the field. <!-- Kotlin 2.4+ --> Say it explicitly when a Java framework is picky:

```kotlin
@Target(AnnotationTarget.FIELD, AnnotationTarget.PROPERTY_GETTER, AnnotationTarget.VALUE_PARAMETER)
annotation class Checked

class Form(
    @field:Checked val a: String,      // the backing field
    @get:Checked val b: String,        // the getter
    @all:Checked val c: String,        // everywhere it's allowed
)

Form::class.java.declaredFields.filter { it.isAnnotationPresent(Checked::class.java) }.map { it.name }
// => [a, c]
```

> ⚠️ **Gotcha:** An annotation that has no effect is usually on the wrong target. A Java validation library that reads fields won't see one that ended up on the constructor parameter. Try `@field:`.

---

## Reflection or generated code?

Reflection has costs: errors move to runtime, it's slower, shrinkers such as R8 remove what they can't see being used, and "find usages" doesn't work.

The alternatives, in the order to consider them:

1. **A plain function or `when`.** Often shorter than the reflective version.
2. **`inline` with `reified`** (chapter 18), when all you need is the type.
3. **A compiler plugin**, such as kotlinx.serialization (chapter 26), which generates code from annotations.
4. **KSP**, the Kotlin Symbol Processing API, for writing your own generator. It reads the program's structure and writes new source files. It can't modify existing ones.

Reflection is right for tools that must handle classes they've never seen: test runners, debuggers, plugin loaders.

---

## Rules of thumb

- `::name.name` rather than property names in strings.
- No `kotlin-reflect` in an application unless something can't be done without it.
- Generated code over reflection, and a plain function over both.
- When an annotation is ignored, check its use-site target first.
- Do reflection once, at start-up, and cache the result.
