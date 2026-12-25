package app.tapji

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaDataSource
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.util.Base64
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.sqrt

/** Records one question. Stops when they stop talking. */
class Recorder {
    @Volatile private var stopped = false

    fun stop() { stopped = true }

    /** Returns a WAV, or null if nobody spoke. Blocks, so call from a background thread. */
    @SuppressLint("MissingPermission") // checked before the button starts listening
    fun record(onLevel: (Float) -> Unit): ByteArray? {
        stopped = false
        val size = maxOf(AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT), FRAME * 4)
        val mic = AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, size)
        check(mic.state == AudioRecord.STATE_INITIALIZED) { "The microphone isn't available" }
        val pcm = ByteArrayOutputStream()
        val frame = ShortArray(FRAME)
        var spokenMs = 0
        var quietMs = 0
        var totalMs = 0
        var noise = 0f
        try {
            mic.startRecording()
            while (!stopped && totalMs < MAX_MS) {
                val n = mic.read(frame, 0, FRAME)
                if (n <= 0) break
                val bytes = ByteBuffer.allocate(n * 2).order(ByteOrder.LITTLE_ENDIAN)
                var sum = 0.0
                for (i in 0 until n) { bytes.putShort(frame[i]); sum += frame[i].toDouble() * frame[i] }
                pcm.write(bytes.array())
                val level = sqrt(sum / n).toFloat()
                totalMs += FRAME_MS
                // The first moments set how noisy the room is.
                if (totalMs <= 200) noise = maxOf(noise, level)
                val speaking = level > maxOf(350f, minOf(noise * 2.5f, 1500f))
                if (speaking) { spokenMs += FRAME_MS; quietMs = 0 } else quietMs += FRAME_MS
                onLevel((level / 4000f).coerceIn(0f, 1f))
                if (spokenMs >= 200 && quietMs >= 1000) break
                if (spokenMs < 200 && totalMs >= 6000) break
            }
        } finally {
            mic.stop()
            mic.release()
        }
        return if (spokenMs >= 200) wav(pcm.toByteArray()) else null
    }

    private fun wav(pcm: ByteArray): ByteArray =
        ByteBuffer.allocate(44 + pcm.size).order(ByteOrder.LITTLE_ENDIAN)
            .put("RIFF".toByteArray()).putInt(36 + pcm.size).put("WAVEfmt ".toByteArray())
            .putInt(16).putShort(1).putShort(1).putInt(RATE).putInt(RATE * 2).putShort(2).putShort(16)
            .put("data".toByteArray()).putInt(pcm.size).put(pcm).array()

    private companion object {
        const val RATE = 16_000
        const val FRAME_MS = 40
        const val FRAME = RATE * FRAME_MS / 1000
        const val MAX_MS = 10_000
    }
}

/** Plays TapJi's voice. A new line replaces the old one. */
class Speaker {
    private var player: MediaPlayer? = null

    fun play(base64: String) {
        stop()
        val wav = Base64.decode(base64, Base64.DEFAULT)
        player = MediaPlayer().apply {
            setDataSource(object : MediaDataSource() {
                override fun getSize() = wav.size.toLong()
                override fun close() = Unit
                override fun readAt(position: Long, buffer: ByteArray, offset: Int, size: Int): Int {
                    if (position >= wav.size) return -1
                    val n = minOf(size, wav.size - position.toInt())
                    wav.copyInto(buffer, offset, position.toInt(), position.toInt() + n)
                    return n
                }
            })
            setOnCompletionListener { if (player === it) stop() }
            prepare()
            start()
        }
    }

    fun stop() {
        player?.release()
        player = null
    }
}
