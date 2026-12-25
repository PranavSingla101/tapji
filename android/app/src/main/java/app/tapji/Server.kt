package app.tapji

import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID

data class Reply(
    val action: String, val say: String, val audio: String?, val target: String?, val final: Boolean,
    val language: String?, val verdict: String?,
)

/** Talks to the TapJi server. Call from a background thread. */
class Server(private val base: String) {
    private val session = UUID.randomUUID().toString()

    fun ask(screen: Screen, audio: ByteArray?, text: String = ""): Reply {
        val edge = "tapji-${UUID.randomUUID()}"
        val body = ByteArrayOutputStream()
        fun part(head: String, content: ByteArray) {
            body.write("--$edge\r\nContent-Disposition: form-data; $head\r\n\r\n".toByteArray())
            body.write(content)
            body.write("\r\n".toByteArray())
        }
        part("name=\"session\"", session.toByteArray())
        part("name=\"screen\"", screen.toJson().toString().toByteArray())
        if (audio != null) part("name=\"audio\"; filename=\"question.wav\"\r\nContent-Type: audio/wav", audio)
        else part("name=\"text\"", text.toByteArray())
        body.write("--$edge--\r\n".toByteArray())
        return send("/ask", "multipart/form-data; boundary=$edge", body.toByteArray())
    }

    fun next(screen: Screen): Reply = send(
        "/next", "application/json",
        JSONObject().put("session", session).put("screen", screen.toJson()).toString().toByteArray(),
    )

    private fun send(path: String, type: String, body: ByteArray): Reply {
        val http = URL(base + path).openConnection() as HttpURLConnection
        try {
            http.requestMethod = "POST"
            http.connectTimeout = 5_000
            http.readTimeout = 25_000
            http.doOutput = true
            http.setRequestProperty("Content-Type", type)
            http.outputStream.use { it.write(body) }
            check(http.responseCode == 200) { "Server said ${http.responseCode}" }
            val json = JSONObject(http.inputStream.bufferedReader().use { it.readText() })
            fun text(key: String) = if (json.isNull(key)) null else json.getString(key)
            return Reply(
                action = json.getString("action"),
                say = text("say").orEmpty(),
                audio = text("audio"),
                target = json.optJSONObject("target")?.getString("label"),
                final = json.optBoolean("final"),
                language = text("language"),
                verdict = text("verdict"),
            )
        } finally {
            http.disconnect()
        }
    }
}
