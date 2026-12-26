package app.tapji

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.AccessibilityService.ScreenshotResult
import android.graphics.Bitmap
import android.graphics.Rect
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.Display
import android.view.accessibility.AccessibilityWindowInfo
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.devanagari.DevanagariTextRecognizerOptions
import java.util.concurrent.Executors

/**
 * Finds words that Android's own description of the screen leaves out, by reading a picture of it.
 *
 * The picture is read on the phone and thrown away. It is never saved and never sent. Don't add
 * anything here that writes it to a file or hands it to the network.
 */
class Eyes(private val service: AccessibilityService) {
    data class Words(val text: String, val bounds: Rect)

    private val main = Handler(Looper.getMainLooper())
    private val background = Executors.newSingleThreadExecutor()
    private val reader = TextRecognition.getClient(DevanagariTextRecognizerOptions.Builder().build())

    /** Newer phones can leave TapJi's own button and finger out of the picture. */
    val seeTapJi = Build.VERSION.SDK_INT < Build.VERSION_CODES.UPSIDE_DOWN_CAKE

    /**
     * Calls [done] on the main thread with the words in [window], or null if it couldn't look.
     * Android itself refuses pictures of screens that apps mark as private.
     */
    fun look(window: AccessibilityWindowInfo, done: (List<Words>?) -> Unit) {
        var finished = false
        fun finish(words: List<Words>?) = main.post { if (!finished) { finished = true; done(words) } }
        main.postDelayed({ if (!finished) Log.w("TapJi", "The picture took too long"); finish(null) }, PATIENCE_MS) // the help matters more than the picture
        take(window, retry = true, ::finish)
    }

    private fun take(window: AccessibilityWindowInfo, retry: Boolean, finish: (List<Words>?) -> Unit) {
        val place = Rect().also(window::getBoundsInScreen)
        val callback = object : AccessibilityService.TakeScreenshotCallback {
            override fun onSuccess(shot: ScreenshotResult) = read(shot, if (seeTapJi) Rect() else place, finish)
            override fun onFailure(error: Int) {
                if (retry && error == AccessibilityService.ERROR_TAKE_SCREENSHOT_INTERVAL_TIME_SHORT) {
                    main.postDelayed({ take(window, false, finish) }, 350)
                } else {
                    Log.w("TapJi", "No picture, error $error")
                    finish(null)
                }
            }
        }
        if (seeTapJi) service.takeScreenshot(Display.DEFAULT_DISPLAY, background, callback)
        else service.takeScreenshotOfWindow(window.id, background, callback)
    }

    private fun read(shot: ScreenshotResult, place: Rect, finish: (List<Words>?) -> Unit) {
        val picture = shot.hardwareBuffer.use { buffer ->
            Bitmap.wrapHardwareBuffer(buffer, shot.colorSpace)?.copy(Bitmap.Config.ARGB_8888, false)
        } ?: return finish(null)
        reader.process(InputImage.fromBitmap(picture, 0)).addOnCompleteListener(background) { task ->
            picture.recycle()
            if (!task.isSuccessful) Log.w("TapJi", "Couldn't read the picture", task.exception)
            finish(if (!task.isSuccessful) null else task.result.textBlocks.flatMap { it.lines }.mapNotNull { line ->
                line.boundingBox?.let { Words(line.text.trim(), Rect(it).apply { offset(place.left, place.top) }) }
            })
        }
    }

    fun close() { reader.close(); background.shutdown() }

    companion object { private const val PATIENCE_MS = 1_500L }
}
