# 25 — Files and I/O

*After this chapter you can read, write and walk files with `kotlin.io.path`, stream what doesn't fit in memory, and replace files without corrupting them.*

---

## Paths

Use `java.nio.file.Path` with Kotlin's extensions from `kotlin.io.path`. The older `java.io.File` works too, but its functions report errors as `false` instead of saying what went wrong.

```kotlin
val p = Path("/srv/app") / "data" / "users.csv"

p.toString()                      // => "/srv/app/data/users.csv"
p.name                            // => "users.csv"
p.extension                       // => "csv"
p.nameWithoutExtension            // => "users"
p.parent.toString()               // => "/srv/app/data"
Path("/srv/app/../x").normalize().toString()     // => "/srv/x"
p.relativeTo(Path("/srv")).toString()            // => "app/data/users.csv"
```

The import is `kotlin.io.path.*`. `/` joins paths. Nothing has touched the disk yet: a `Path` is only a name.

---

## Whole files

```kotlin
val file = tmp / "notes.txt"

file.writeText("one\ntwo\n")
file.appendText("three\n")
file.readText().length            // => 14
file.readLines()                  // => [one, two, three]
file.exists()                     // => true
file.fileSize()                   // => 14
(tmp / "missing.txt").readText()  // Throws: NoSuchFileException
```

(`tmp` is a temporary directory made with `createTempDirectory()`.)

All of them use UTF-8 and close the file. They're right for configuration, templates and anything else known to be small. `readBytes` and `writeBytes` do the same for binary data.

`writeText` replaces the content. To fail if the file is there already, pass `StandardOpenOption.CREATE_NEW`.

---

## Large files

`useLines` gives you a lazy `Sequence` of lines, and closes the file when the block ends:

```kotlin
val log = tmp / "app.log"
log.writeLines((1..10_000).map { if (it % 1000 == 0) "ERROR $it" else "ok $it" })

log.useLines { lines -> lines.count { it.startsWith("ERROR") } }      // => 10
log.useLines { lines -> lines.first { it.startsWith("ERROR") } }      // => "ERROR 1000"
```

The second call read only a thousand lines.

> ⚠️ **Gotcha:** Don't let the sequence escape. `log.useLines { it.filter { l -> l.isNotEmpty() } }` returns a sequence over a file that's closed by then, and fails on first use with `IOException: Stream closed`. Finish with `toList()`, `count()` or similar *inside* the block.

For writing, take a buffered writer and close it with `use`:

```kotlin
val out = tmp / "big.csv"
out.bufferedWriter().use { w ->
    w.appendLine("id,square")
    for (i in 1..3) w.appendLine("$i,${i * i}")
}
out.readLines()       // => [id,square, 1,1, 2,4, 3,9]
```

Copying between streams is one call:

```kotlin
val copy = tmp / "copy.csv"
out.inputStream().use { input ->
    copy.outputStream().use { output -> input.copyTo(output) }
}
// => 22
```

`copyTo` returns the number of bytes, and doesn't close anything. That's what `use` is for.

---

## Directories

```kotlin
(tmp / "a" / "b").createDirectories()             // like mkdir -p
(tmp / "a" / "x.kt").writeText("x")
(tmp / "a" / "b" / "y.kt").writeText("y")

(tmp / "a").listDirectoryEntries().map { it.name }.sorted()          // => [b, x.kt]
(tmp / "a").listDirectoryEntries("*.kt").map { it.name }             // => [x.kt]
(tmp / "a").walk().map { it.name }.sorted().toList()                 // => [x.kt, y.kt]
```

`walk()` visits files at any depth, without the directories themselves. Order isn't specified, so sort if it matters.

```kotlin
import java.nio.file.StandardCopyOption

val a = tmp / "from.txt"
a.writeText("v1")
a.copyTo(tmp / "to.txt", overwrite = true)
a.moveTo(tmp / "moved.txt", overwrite = true)
a.exists()                            // => false
a.deleteIfExists()                    // => false
```

Deleting a whole tree is `path.deleteRecursively()`, which is still marked experimental and needs `@OptIn(ExperimentalPathApi::class)`:

```kotlin
@OptIn(ExperimentalPathApi::class)
fun wipe(dir: Path) = dir.deleteRecursively()

wipe(tmp / "a")
(tmp / "a").exists()                  // => false
```

---

## Replacing a file safely

A crash in the middle of `writeText` leaves half a file. Write to a temporary file in the same directory, then rename, which is atomic on one file system:

```kotlin
fun Path.writeAtomically(text: String) {
    val temp = createTempFile(absolute().parent, prefix = ".$name", suffix = ".tmp")
    try {
        temp.writeText(text)
        temp.moveTo(this, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
    } finally {
        temp.deleteIfExists()
    }
}

val config = tmp / "config.json"
config.writeAtomically("{}")
config.readText()       // => "{}"
```

> ⚠️ **Gotcha:** The new file has the permissions of the temporary one, which only its owner may read and write. If another user has to read it, such as a web server, copy the old file's permissions before the move, with `setPosixFilePermissions`.

Readers see either the old or the new version, never a mixture. (To survive a power cut too, the data has to be forced to disk first, with `FileChannel.force`.)

---

## Paths from outside

If a file name comes from a request, `../../etc/passwd` is a valid name. Resolve it, then check that it's still inside:

```kotlin
fun resolveInside(root: Path, name: String): Path {
    val base = root.toRealPath()
    val target = base.resolve(name).normalize()
    require(target.startsWith(base)) { "path leaves the root: $name" }
    return target
}

resolveInside(tmp, "ok.txt").name           // => "ok.txt"
resolveInside(tmp, "../../etc/passwd")      // Throws: IllegalArgumentException: path leaves the root: ../../etc/passwd
```

`normalize` works on the text only. If an attacker could create symbolic links inside the root, check `toRealPath()` of the target as well.

> ⚠️ **Gotcha:** `Path.startsWith` compares whole components, and `String.startsWith` characters. By string, `/srv/app-secret` starts with `/srv/app`. Always compare `Path`s.

---

## Resources

Files in `src/main/resources` are packed into the jar. They're not files at runtime, so read them through the class loader:

```kotlin
fun resource(name: String): String =
    requireNotNull(object {}.javaClass.getResource("/$name")) { "no resource $name" }.readText()

resource("nope.txt")     // Throws: IllegalArgumentException: no resource nope.txt
```

---

## Blocking, in coroutines

All of this blocks the thread. In a `suspend` function, wrap it in `withContext(Dispatchers.IO)` (chapter 11):

```kotlin
suspend fun loadNotes(path: Path): List<String> = withContext(Dispatchers.IO) { path.readLines() }

loadNotes(file)      // => [one, two, three]
```

---

## Rules of thumb

- `kotlin.io.path` over `java.io.File`.
- `readText` for small files, `useLines` and `use` for everything else.
- Never return a lazy sequence from `useLines`.
- Replace files with a temporary file and an atomic move.
- Check paths from outside with `Path.startsWith`, after normalising.
- File access in coroutines goes to `Dispatchers.IO`.
