import com.sun.net.httpserver.*
import java.net.*
import java.net.http.*
import kotlinx.serialization.*
import kotlinx.serialization.json.*
import java.util.concurrent.*
fun fetch(method: String, url: String, body: String? = null): String {
    val b = if (body == null) HttpRequest.BodyPublishers.noBody() else HttpRequest.BodyPublishers.ofString(body)
    val r = HttpClient.newHttpClient().send(HttpRequest.newBuilder(URI(url)).method(method, b).build(), HttpResponse.BodyHandlers.ofString())
    return "${r.statusCode()} ${r.body()}"
}
//!norun fun main() {
import java.util.concurrent.atomic.AtomicInteger
//!stderr unhandled: java.lang.IllegalStateException: secret details
