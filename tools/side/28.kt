import java.net.*
import java.net.http.*
import java.io.IOException
import kotlinx.coroutines.future.await
import kotlin.time.*
import kotlin.time.Duration.Companion.seconds
import kotlin.time.Duration.Companion.milliseconds
import kotlinx.serialization.*
import kotlinx.serialization.json.*
var flakyHits = 0
val baseUrl: String = run {
    val s = com.sun.net.httpserver.HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
    s.executor = java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()
    fun on(p: String, f: (com.sun.net.httpserver.HttpExchange) -> Pair<Int, String>) = s.createContext(p) { x ->
        val (c, b) = f(x); x.sendResponseHeaders(c, b.length.toLong()); x.responseBody.use { it.write(b.toByteArray()) } }
    val _ = on("/users/1") { 200 to """{"id":1,"name":"Ada"}""" }
    val _ = on("/users/9") { 404 to "no such user" }
    val _ = on("/slow") { Thread.sleep(2000); 200 to "slow" }
    val _ = on("/flaky") { if (++flakyHits < 3) 503 to "busy" else 200 to "ok" }
    val _ = on("/lines") { 200 to "a\nb\nc\n" }
    val _ = on("/echo") { x -> 201 to x.requestMethod + " " + x.requestHeaders.getFirst("Content-Type") + " " + x.requestBody.readBytes().decodeToString() }
    s.start(); "http://127.0.0.1:${s.address.port}"
}
//!top client
