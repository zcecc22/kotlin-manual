# 29 — CLI tools

*After this chapter you can write a command-line program that parses its arguments, reports errors the way a shell expects, runs other programs, and starts reasonably fast.*

---

## Entry point and exit codes

`main` receives the arguments, without the program's name. The process exits with 0 when `main` returns, and with 1 when an exception escapes, along with an ugly stack trace.

Keep `main` tiny. Put the program in a function that returns the exit code, so tests can call it:

```kotlin
class UsageError(message: String) : Exception(message)

fun run(args: List<String>, out: Appendable, err: Appendable): Int = try {
    val options = parseOptions(args)
    out.appendLine("counting ${options.files} with limit ${options.limit}")
    0
} catch (e: UsageError) {
    err.appendLine("wc: ${e.message}")
    err.appendLine("usage: wc [--limit N] [--verbose] FILE...")
    2
} catch (e: IOException) {
    err.appendLine("wc: ${e.message}")
    1
}

data class Options(val files: List<String>, val limit: Int = 10, val verbose: Boolean = false)

fun parseOptions(args: List<String>): Options {
    var options = Options(emptyList())
    val rest = ArrayDeque(args)
    while (rest.isNotEmpty()) {
        when (val arg = rest.removeFirst()) {
            "--verbose", "-v" -> options = options.copy(verbose = true)
            "--limit" -> {
                val value = rest.removeFirstOrNull() ?: throw UsageError("--limit needs a value")
                val n = value.toIntOrNull() ?: throw UsageError("not a number: $value")
                options = options.copy(limit = n)
            }
            "--" -> { options = options.copy(files = options.files + rest); rest.clear() }
            else -> {
                if (arg.startsWith("-") && arg != "-") throw UsageError("unknown option: $arg")
                options = options.copy(files = options.files + arg)
            }
        }
    }
    if (options.files.isEmpty()) throw UsageError("no files given")
    return options
}

parseOptions(listOf("--limit", "5", "a.txt"))     // => Options(files=[a.txt], limit=5, verbose=false)

val err = StringBuilder()
run(listOf("--limt", "5"), StringBuilder(), err)  // => 2
err.lines().first()                               // => "wc: unknown option: --limt"
```

```kotlin
fun main(args: Array<String>) {
    exitProcess(run(args.toList(), System.out, System.err))
}
```

The conventions:

- **Results to stdout, everything else to stderr**, so that piping works.
- **0** for success, **1** for failure, **2** for wrong usage.
- An error is one line, starting with the program's name. A stack trace is for bugs.
- `--` ends the options, and `-` means standard input.

> ⚠️ **Gotcha:** `exitProcess` ends the JVM at once. `finally` blocks and `use` further up don't run. Call it only at the very end of `main`.

Thirty lines of parsing are fine for a handful of options. For subcommands and generated help, Clikt is the usual library.

---

## Reading standard input

```kotlin
fun countLines(input: BufferedReader): Int = input.useLines { lines -> lines.count { it.isNotBlank() } }

countLines("a\n\nb\n".reader().buffered())       // => 2
```

Pass ``System.`in`.bufferedReader()`` in the real program, with backticks, since `in` is a keyword. For a prompt, `readln()` returns a line and throws at the end of input, and `readlnOrNull()` returns `null` instead.

`System.console()` is `null` when there's no terminal. Its `readPassword()` reads without echoing.

---

## Environment

```kotlin
val home: String? = System.getenv("HOME")
val level = System.getenv("LOG_LEVEL_FOR_WC") ?: "info"
level       // => "info"
```

The usual order of precedence is option, then environment, then configuration file, then default. Read it all once, at the start, into one immutable class. Don't pass secrets as arguments: any user can see them in the process list.

---

## Running other programs

`ProcessBuilder` takes the arguments as a list, and no shell is involved:

```kotlin
data class Output(val code: Int, val stdout: String, val stderr: String)

fun exec(vararg command: String, timeoutSeconds: Long = 30): Output {
    val process = ProcessBuilder(*command).start()
    process.outputStream.close()                              // no input
    val stderr = java.util.concurrent.CompletableFuture.supplyAsync {
        process.errorStream.bufferedReader().readText()
    }
    val stdout = java.util.concurrent.CompletableFuture.supplyAsync {
        process.inputStream.bufferedReader().readText()
    }
    if (!process.waitFor(timeoutSeconds, TimeUnit.SECONDS)) {
        process.destroyForcibly()
        throw IOException("${command.first()} timed out")
    }
    return Output(process.exitValue(), stdout.join(), stderr.join())
}

exec("echo", "a b; rm -rf x").stdout   // => "a b; rm -rf x\n"
exec("ls", "/no/such/dir").code != 0   // => true
exec("no-such-program")                // Throws: IOException
```

> ⚠️ **Gotcha:** A pipe holds about 64 KB. If you wait for the process first and read afterwards, a program that prints more than that blocks for ever, and so do you. The same happens if you read stdout to the end while stderr fills up. Read both concurrently, as above, or call `redirectErrorStream(true)` to merge them.

> ⚠️ **Gotcha:** Never build a string for `sh -c` from outside input. As a list, `"a b; rm -rf x"` is just one odd argument. In a shell it's two commands.

To let the child use your terminal, for an editor or a pager, call `inheritIO()`.

---

## Signals

Ctrl-C and SIGTERM start the JVM's orderly shutdown, which runs your hooks:

```kotlin
fun cleanupOnExit(action: () -> Unit) {
    Runtime.getRuntime().addShutdownHook(Thread(action))
}
```

Hooks run in parallel, in no particular order, and nobody waits for them for ever. Keep them short. SIGKILL runs nothing.

A closed pipe, as in `wc ... | head -1`, isn't reported by `println`: `System.out` swallows write errors. A program with endless output should call `System.out.checkError()` now and then, and stop when it returns `true`.

---

## Speed of output

`println` flushes on every call. For a lot of lines, buffer:

```kotlin
fun printAll(rows: Sequence<String>, out: OutputStream) {
    val w = out.bufferedWriter()
    rows.forEach { w.appendLine(it) }
    w.flush()
}

val sink = ByteArrayOutputStream()
printAll(sequenceOf("a", "b"), sink)
sink.toString()       // => "a\nb\n"
```

---

## Shipping it

`./gradlew installDist` creates `build/install/<name>` with start scripts and all the jars. It needs a JRE on the target machine.

JVM start-up costs a tenth of a second or two, before your own classes. For a tool that runs often:

- The flags `-XX:TieredStopAtLevel=1 -Xshare:auto` reduce it, through `applicationDefaultJvmArgs` in the build file.
- An AOT cache, part of the JDK since 24, reduces it considerably more.
- `jlink` and `jpackage` bundle a trimmed runtime, so users needn't install Java.
- GraalVM's `native-image` compiles to a binary that starts in milliseconds, with restrictions on reflection.

If start-up time is the main requirement, the JVM may be the wrong tool.

---

## Rules of thumb

- `main` calls `exitProcess(run(...))`, and nothing else does.
- Errors to stderr, one line, with the right exit code.
- Arguments as lists, never a shell string.
- Read a child's stdout and stderr at the same time, and give it a timeout.
- Buffer large output.
- Configuration is read once, into one immutable object.
