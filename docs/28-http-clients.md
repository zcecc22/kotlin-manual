# 28 — HTTP clients

*After this chapter you can call HTTP APIs with the JDK's client from coroutines, with timeouts, proper error handling and retries.*

---

## One client

`java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2, pools connections, and works asynchronously. Create it once and share it:

```kotlin
val client: HttpClient = HttpClient.newBuilder()
    .connectTimeout(5.seconds.toJavaDuration())
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build()
```

> ⚠️ **Gotcha:** A client per request means a new connection and TLS handshake each time, plus threads that hang around until it's collected. By default redirects aren't followed, and there's no timeout at all.

---

## A suspending request

`sendAsync` returns a `CompletableFuture`, and `await()` (chapter 20) suspends on it. No thread is blocked, and cancelling the coroutine cancels the request:

```kotlin
suspend fun get(url: String): HttpResponse<String> {
    val request = HttpRequest.newBuilder(URI(url))
        .timeout(10.seconds.toJavaDuration())
        .header("Accept", "application/json")
        .build()
    return client.sendAsync(request, HttpResponse.BodyHandlers.ofString()).await()
}

val r = get("$baseUrl/users/1")
r.statusCode()      // => 200
r.body()            // => "{\"id\":1,\"name\":\"Ada\"}"
```

(`baseUrl` points to a small test server like the one in chapter 27.)

> ⚠️ **Gotcha:** A 404 or a 500 isn't an exception. The call succeeded, as far as HTTP is concerned. You have to look at the status code:
>
> ```kotlin
> get("$baseUrl/users/9").statusCode()     // => 404
> ```

### The two timeouts

`connectTimeout` covers establishing the connection. The request's `timeout` runs until the response headers arrive, and doesn't cover a body that trickles in. For a limit on the whole call, wrap it in `withTimeout`:

```kotlin
withTimeoutOrNull(100.milliseconds) { get("$baseUrl/slow").body() }     // => null
```

---

## A typed API client

Callers shouldn't see status codes and JSON. Put them in one class with functions named for what they do:

```kotlin
@Serializable
data class User(val id: Int, val name: String)

class ApiException(val status: Int, message: String) : IOException(message)

class UserApi(private val client: HttpClient, private val baseUrl: String) {
    private val json = Json { ignoreUnknownKeys = true }

    /** Returns the user, or null if there isn't one with this [id]. */
    suspend fun user(id: Int): User? {
        val r = send(request("/users/$id").GET().build())
        return when (r.statusCode()) {
            200 -> json.decodeFromString<User>(r.body())
            404 -> null
            else -> throw ApiException(r.statusCode(), "GET /users/$id: ${r.statusCode()} ${r.body().take(200)}")
        }
    }

    private fun request(path: String): HttpRequest.Builder =
        HttpRequest.newBuilder(URI(baseUrl + path)).timeout(10.seconds.toJavaDuration())

    private suspend fun send(r: HttpRequest): HttpResponse<String> =
        client.sendAsync(r, HttpResponse.BodyHandlers.ofString()).await()
}

val api = UserApi(client, baseUrl)
api.user(1)      // => User(id=1, name=Ada)
api.user(9)      // => null
```

"Not found" is an expected answer here, so it's a `null`. Anything else unexpected is an exception (chapter 10). The status and part of the body in the message will save you an hour one day.

---

## Sending data

```kotlin
val post = HttpRequest.newBuilder(URI("$baseUrl/echo"))
    .timeout(10.seconds.toJavaDuration())
    .header("Content-Type", "application/json")
    .POST(HttpRequest.BodyPublishers.ofString(Json.encodeToString(User(2, "Bob"))))
    .build()
val created = client.sendAsync(post, HttpResponse.BodyHandlers.ofString()).await()
created.statusCode()     // => 201
created.body()           // => "POST application/json {\"id\":2,\"name\":\"Bob\"}"
```

`PUT(...)` works alike, and `method("PATCH", publisher)` covers the rest.

Never paste values into a URL. Encode them:

```kotlin
fun query(vararg params: Pair<String, String>): String =
    params.joinToString("&") { (k, v) ->
        URLEncoder.encode(k, Charsets.UTF_8) + "=" + URLEncoder.encode(v, Charsets.UTF_8)
    }

query("q" to "a&b c", "page" to "2")      // => "q=a%26b+c&page=2"
```

(`URLEncoder` produces form encoding, with `+` for a space. That's right in a query string and wrong in a path.)

---

## Large bodies

`ofString` holds the whole response in memory. Other handlers stream it:

| Handler | Gives |
|---|---|
| `ofFile(path)` | writes it to a file |
| `ofLines()` | a `Stream<String>`, for line-based formats |
| `ofInputStream()` | an `InputStream` that you must close |

```kotlin
val lines = client.sendAsync(
    HttpRequest.newBuilder(URI("$baseUrl/lines")).build(),
    HttpResponse.BodyHandlers.ofLines(),
).await()
withContext(Dispatchers.IO) { lines.body().use { it.toList() } }     // => [a, b, c]
```

---

## Retries

Retry connection failures, 429 and 5xx, only for requests that are safe to repeat, and with a growing delay:

```kotlin
suspend fun getWithRetry(url: String, attempts: Int = 4): HttpResponse<String> {
    var wait = 50.milliseconds
    repeat(attempts - 1) {
        try {
            val r = get(url)
            if (r.statusCode() != 429 && r.statusCode() < 500) return r
            r.headers().firstValueAsLong("Retry-After").ifPresent { s -> wait = maxOf(wait, s.seconds) }
        } catch (e: IOException) {
            // connection refused or reset, or a timeout: try again
        }
        delay(wait)
        wait *= 2
    }
    return get(url)
}

getWithRetry("$baseUrl/flaky").body()     // => "ok"
```

`HttpTimeoutException` is an `IOException`, so timeouts are covered. Chapter 16 has the general version, with jitter. A `POST` may have been carried out even though the answer got lost, so don't repeat it unless the API supports idempotency keys.

---

## Many requests

Combine it with the concurrency limit from chapter 16. HTTP/2 puts many requests on one connection, but the server still has to do the work:

```kotlin
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit

suspend fun users(api: UserApi, ids: List<Int>): List<User> = coroutineScope {
    val permits = Semaphore(8)
    ids.map { id -> async { permits.withPermit { api.user(id) } } }.awaitAll().filterNotNull()
}

users(api, listOf(1, 9, 1)).map { it.id }     // => [1, 1]
```

---

## Rules of thumb

- One shared `HttpClient`, with a connect timeout and redirects configured.
- A timeout on every request, and `withTimeout` around the whole operation.
- Check the status code. HTTP errors aren't exceptions.
- Wrap each remote API in a class that speaks your domain's language.
- Encode every value that goes into a URL.
- Retry only what's transient and repeatable.
