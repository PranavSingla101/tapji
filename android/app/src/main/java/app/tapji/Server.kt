package app.tapji

import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

data class Reply(
    val action: String, val say: String, val target: String?, val targetId: Int, val final: Boolean,
    /** A button they scrolled past, and what to say when it comes back into view. */
    val watch: String?, val then: String?,
    val language: String?, val verdict: String?,
)

/** Talks to the TapJi server. Call from a background thread. */
class Server(private val base: String) {
    private var session = UUID.randomUUID().toString()

    /** A new conversation. The server forgets what was said before. */
    fun startOver() { session = UUID.randomUUID().toString() }

    fun ask(screen: JSONObject, audio: ByteArray?, text: String, inTask: Boolean): Reply {
        val edge = "tapji-${UUID.randomUUID()}"
        val body = ByteArrayOutputStream()
        fun part(head: String, content: ByteArray) {
            body.write("--$edge\r\nContent-Disposition: form-data; $head\r\n\r\n".toByteArray())
            body.write(content)
            body.write("\r\n".toByteArray())
        }
        part("name=\"session\"", session.toByteArray())
        part("name=\"in_task\"", inTask.toString().toByteArray())
        part("name=\"screen\"", screen.toString().toByteArray())
        if (audio != null) part("name=\"audio\"; filename=\"question.wav\"\r\nContent-Type: audio/wav", audio)
        else part("name=\"text\"", text.toByteArray())
        body.write("--$edge--\r\n".toByteArray())
        return send("/ask", "multipart/form-data; boundary=$edge", body.toByteArray())
    }

    fun next(screen: JSONObject): Reply = send(
        "/next", "application/json",
        JSONObject().put("session", session).put("screen", screen).toString().toByteArray(),
    )

    /** The sound for something TapJi just said, as a base64 WAV. */
    fun voice(text: String, language: String): String? = post(
        "/speak", "application/json", JSONObject().put("text", text).put("language", language).toString().toByteArray(),
    ).text("audio")

    private fun JSONObject.text(key: String) = if (isNull(key)) null else getString(key)

    private fun send(path: String, type: String, body: ByteArray): Reply {
        val json = post(path, type, body)
        fun text(key: String) = json.text(key)
        return Reply(
            action = json.getString("action"),
            say = text("say").orEmpty(),
            watch = text("watch"),
            then = text("then"),
            target = json.optJSONObject("target")?.getString("label"),
            targetId = json.optJSONObject("target")?.getInt("id") ?: 0,
            final = json.optBoolean("final"),
            language = text("language"),
            verdict = text("verdict"),
        )
    }

    private fun post(path: String, type: String, body: ByteArray): JSONObject {
        val http = URL(base + path).openConnection() as HttpURLConnection
        try {
            http.requestMethod = "POST"
            http.connectTimeout = 5_000
            http.readTimeout = 25_000
            http.doOutput = true
            http.setRequestProperty("Content-Type", type)
            http.outputStream.use { it.write(body) }
            check(http.responseCode == 200) { "Server said ${http.responseCode}" }
            return JSONObject(http.inputStream.bufferedReader().use { it.readText() })
        } finally {
            http.disconnect()
        }
    }
}
