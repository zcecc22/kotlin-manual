# 27 — HTTP servers

*After this chapter you can run an HTTP server with nothing but the JDK, structure its routes and error handling, and shut it down cleanly.*

---

## What the JDK gives you

`com.sun.net.httpserver` has been in the JDK for years, is supported, and is enough for internal tools, webhooks and tests. It has no routing, no JSON and no middleware, so you write those: about sixty lines, below. For a public service with authentication, WebSockets and HTTP/2, use a framework (Ktor is JetBrains' own). Its parts will look familiar after this chapter.

---

## The smallest server

```kotlin
fun main() {
    val server = HttpServer.create(InetSocketAddress("127.0.0.1", 8080), 0)
    server.executor = Executors.newVirtualThreadPerTaskExecutor()
    server.createContext("/hello") { exchange ->
        val body = "hello\n".encodeToByteArray()
        exchange.sendResponseHeaders(200, body.size.toLong())
        exchange.responseBody.use { it.write(body) }
    }
    server.start()
}
```

> ⚠️ **Gotcha:** Without an `executor`, every request runs on one thread, one after the other. With a virtual thread for each request (chapter 15) handlers may block as they please.

Bind to `127.0.0.1` in development. `InetSocketAddress(8080)` listens on every network interface.

The raw API has sharp edges. The length must be passed before the body, and `-1`, not `0`, means "no body" (`0` means chunked). `createContext("/hello")` also matches `/hello/world`, and in fact `/helloworld`. So wrap it once.

---

## Requests, responses, routes

Model them as plain data, and a handler as a function:

```kotlin
class Request(
    val method: String,
    val path: String,
    val params: Map<String, String>,
    val query: Map<String, String>,
    val headers: Map<String, String>,
    val body: String,
)

data class Response(val status: Int, val body: String = "", val type: String = "text/plain; charset=utf-8")

typealias Handler = suspend (Request) -> Response

class Route(val method: String, pattern: String, val handler: Handler) {
    private val parts = pattern.trim('/').split('/')

    /** Path parameters if [path] matches this route, otherwise null. */
    fun match(path: String): Map<String, String>? {
        val actual = path.trim('/').split('/')
        if (actual.size != parts.size) return null
        return buildMap {
            for ((p, a) in parts.zip(actual)) {
                if (p.startsWith("{")) put(p.trim('{', '}'), a) else if (p != a) return null
            }
        }
    }
}

val route = Route("GET", "/users/{id}") { Response(200) }
route.match("/users/7")       // => {id=7}
route.match("/users/7/x")     // => null
route.match("/users") == null // => true
```

A small builder (chapter 19) makes a table of routes readable:

```kotlin
class Router {
    private val routes = mutableListOf<Route>()

    fun get(pattern: String, handler: Handler) { routes += Route("GET", pattern, handler) }
    fun post(pattern: String, handler: Handler) { routes += Route("POST", pattern, handler) }

    suspend fun handle(method: String, path: String, build: (Map<String, String>) -> Request): Response {
        val matching = routes.mapNotNull { r -> r.match(path)?.let { r to it } }
        if (matching.isEmpty()) return Response(404, "not found")
        val (r, params) = matching.find { it.first.method == method } ?: return Response(405, "method not allowed")
        return r.handler(build(params))
    }
}

fun router(block: Router.() -> Unit) = Router().apply(block)
```

---

## Middleware

A middleware takes a handler and returns another one. Composition is all there is to it:

```kotlin
fun logged(log: (String) -> Unit, next: Handler): Handler = { req ->
    val start = System.nanoTime()
    val res = next(req)
    log("${req.method} ${req.path} -> ${res.status} in ${(System.nanoTime() - start) / 1_000_000} ms")
    res
}

fun requireToken(token: String, next: Handler): Handler = { req ->
    val given = req.headers["authorization"].orEmpty().removePrefix("Bearer ")
    val same = java.security.MessageDigest.isEqual(given.encodeToByteArray(), token.encodeToByteArray())
    if (same) next(req) else Response(401, "unauthorized")
}
```

Tokens are compared with `MessageDigest.isEqual`, whose timing doesn't reveal how much was right (chapter 33).

---

## Connecting it to the JDK server

One function turns exchanges into requests, and every exception into a proper response:

```kotlin
class BadRequest(message: String) : Exception(message)

const val MAX_BODY = 1_000_000

fun parseQuery(raw: String?): Map<String, String> =
    raw.orEmpty().split('&').filter { it.isNotEmpty() }.associate {
        val dec = { s: String -> URLDecoder.decode(s, Charsets.UTF_8) }
        dec(it.substringBefore('=')) to dec(it.substringAfter('=', ""))
    }

fun serve(port: Int, router: Router): HttpServer {
    val server = HttpServer.create(InetSocketAddress("127.0.0.1", port), 0)
    server.executor = Executors.newVirtualThreadPerTaskExecutor()
    server.createContext("/") { exchange ->
        exchange.use {
            val response = try {
                val bytes = exchange.requestBody.readNBytes(MAX_BODY + 1)
                if (bytes.size > MAX_BODY) throw BadRequest("body too large")
                runBlocking {
                    router.handle(exchange.requestMethod, exchange.requestURI.path) { params ->
                        Request(
                            exchange.requestMethod, exchange.requestURI.path, params,
                            parseQuery(exchange.requestURI.rawQuery),
                            exchange.requestHeaders.entries.associate { (k, v) -> k.lowercase() to v.first() },
                            bytes.decodeToString(),
                        )
                    }
                }
            } catch (e: BadRequest) {
                Response(400, e.message.orEmpty())
            } catch (e: SerializationException) {
                Response(400, "malformed JSON")
            } catch (e: Exception) {
                System.err.println("unhandled: $e")
                Response(500, "internal error")
            }
            val body = response.body.encodeToByteArray()
            exchange.responseHeaders["Content-Type"] = response.type
            exchange.sendResponseHeaders(response.status, if (body.isEmpty()) -1 else body.size.toLong())
            if (body.isNotEmpty()) exchange.responseBody.write(body)
        }
    }
    server.start()
    return server
}
```

- The body is limited. Without that, anybody can fill your memory.
- `runBlocking` is acceptable here, because each request has its own virtual thread.
- The client learns that something failed, but not what. The details go to the log.

---

## Putting it together

```kotlin
@Serializable
data class Note(val id: Int, val text: String)

@Serializable
data class NewNote(val text: String)

fun notesApi(): Router {
    val notes = ConcurrentHashMap<Int, Note>()
    val ids = AtomicInteger()

    return router {
        get("/notes/{id}") { req ->
            val id = req.params.getValue("id").toIntOrNull() ?: throw BadRequest("id must be a number")
            notes[id]?.let { json(200, it) } ?: Response(404, "no note $id")
        }
        post("/notes") { req ->
            val new = Json.decodeFromString<NewNote>(req.body)
            if (new.text.isBlank()) throw BadRequest("text is empty")
            val note = Note(ids.incrementAndGet(), new.text)
            notes[note.id] = note
            json(201, note)
        }
        get("/crash") { error("secret details") }
    }
}

inline fun <reified T> json(status: Int, value: T) =
    Response(status, Json.encodeToString(value), "application/json")

val server = serve(port = 0, notesApi())          // port 0: any free port
val base = "http://127.0.0.1:${server.address.port}"

fetch("POST", "$base/notes", """{"text": "milk"}""")    // => "201 {\"id\":1,\"text\":\"milk\"}"
fetch("GET", "$base/notes/1")                           // => "200 {\"id\":1,\"text\":\"milk\"}"
fetch("GET", "$base/notes/9")                           // => "404 no note 9"
fetch("GET", "$base/notes/x")                           // => "400 id must be a number"
fetch("POST", "$base/notes", "{oops")                   // => "400 malformed JSON"
fetch("DELETE", "$base/notes/1")                        // => "405 method not allowed"
fetch("GET", "$base/crash")                             // => "500 internal error"
server.stop(0)
```

(`fetch` is a five-line helper around the client of chapter 28.)

Because a handler is only a function, most tests need no server at all. Call `router.handle(...)` directly.

---

## Shutting down

`stop(delay)` refuses new connections and waits up to that many seconds for running exchanges. Hook it to SIGTERM:

```kotlin
fun stopOnSignal(server: HttpServer) {
    Runtime.getRuntime().addShutdownHook(Thread {
        server.stop(10)
        // then close database pools and the like
    })
}
```

---

## Rules of thumb

- Set an executor, with one virtual thread per request.
- Handlers are functions from request to response. Middleware wraps functions.
- Limit the size of request bodies.
- One place that maps exceptions to status codes. Details to the log, not to the client.
- 400 for what the caller got wrong, 500 for what you got wrong.
- Port 0 in tests.
- Put a reverse proxy in front for TLS. For more than this, use a framework.
