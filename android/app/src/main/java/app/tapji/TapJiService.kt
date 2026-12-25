package app.tapji

import android.Manifest
import android.accessibilityservice.AccessibilityService
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.PixelFormat
import android.graphics.Rect
import android.media.AudioManager
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.view.WindowManager.LayoutParams
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityWindowInfo
import java.util.concurrent.Executors

/**
 * The loop: read the screen, ask what's next, point, wait for the parent to press.
 *
 * TapJi never presses anything itself. Don't add performAction or dispatchGesture here.
 */
class TapJiService : AccessibilityService() {
    private val main = Handler(Looper.getMainLooper())
    private val io = Executors.newSingleThreadExecutor()
    private val server = Server(BuildConfig.SERVER)
    private val recorder = Recorder()
    private val speaker = Speaker()

    private lateinit var windowManager: WindowManager
    private lateinit var reader: ScreenReader
    private lateinit var pointer: Pointer
    private lateinit var button: MicButton
    private lateinit var buttonPlace: LayoutParams

    /** Where the parent left the button. It moves aside when it would cover what they need to press. */
    private var buttonHome = 0

    /** Goes up with every question and answer, so a late reply to an old one is ignored. */
    private var turn = 0
    private var guiding = false
    private var busy = false
    private var seen = ""
    private var pointingAt: String? = null
    private var language = "hi-IN"
    private var firstChange = 0L

    override fun onServiceConnected() {
        windowManager = getSystemService(WindowManager::class.java)
        val home = packageManager.resolveActivity(
            Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME), PackageManager.MATCH_DEFAULT_ONLY)
        reader = ScreenReader(home?.activityInfo?.packageName)
        addOverlays()
        instance = this
    }

    // ---- What they see ----

    private fun addOverlays() {
        pointer = Pointer(this).apply { visibility = View.GONE }
        windowManager.addView(pointer, LayoutParams(
            LayoutParams.MATCH_PARENT, LayoutParams.MATCH_PARENT, LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            LayoutParams.FLAG_NOT_TOUCHABLE or LayoutParams.FLAG_NOT_FOCUSABLE or
                LayoutParams.FLAG_LAYOUT_IN_SCREEN or LayoutParams.FLAG_LAYOUT_NO_LIMITS,
            PixelFormat.TRANSLUCENT,
        ).apply { layoutInDisplayCutoutMode = LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS })

        val size = (88 * resources.displayMetrics.density).toInt()
        val screen = windowManager.currentWindowMetrics.bounds
        buttonPlace = LayoutParams(
            size, size, LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            LayoutParams.FLAG_NOT_FOCUSABLE or LayoutParams.FLAG_LAYOUT_IN_SCREEN, PixelFormat.TRANSLUCENT,
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = screen.width() - size
            y = (screen.height() * 0.62f).toInt()
        }
        button = MicButton(this, ::onMic) { dx, dy ->
            buttonPlace.x = (buttonPlace.x + dx).coerceIn(0, screen.width() - size)
            buttonPlace.y = (buttonPlace.y + dy).coerceIn(0, screen.height() - size)
            buttonHome = buttonPlace.y
            windowManager.updateViewLayout(button, buttonPlace)
        }
        buttonHome = buttonPlace.y
        windowManager.addView(button, buttonPlace)
    }

    /** Moves the button up or down if it covers the target, and back again when it doesn't. */
    private fun keepClearOf(target: Rect?) {
        val size = buttonPlace.height
        val gap = size / 4
        val side = Rect(buttonPlace.x, buttonHome - gap, buttonPlace.x + size, buttonHome + size + gap)
        var y = buttonHome
        if (target != null && Rect.intersects(side, target)) {
            y = target.top - size - gap
            if (y < size) y = target.bottom + gap
        }
        if (y != buttonPlace.y) {
            buttonPlace.y = y
            windowManager.updateViewLayout(button, buttonPlace)
        }
    }

    private fun setMode(mode: MicButton.Mode) { button.mode = mode }

    // ---- Listening ----

    private fun onMic() {
        speaker.stop()
        if (!guiding) pointer.clear()
        if (button.mode == MicButton.Mode.LISTENING) return recorder.stop()
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            startActivity(Intent(this, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            return
        }
        val mine = begin(MicButton.Mode.LISTENING)
        io.execute {
            val audio = runCatching { recorder.record { button.level = it } }
                .onFailure { Log.w(TAG, "Recording failed", it) }.getOrNull()
            main.post { if (mine == turn) if (audio != null) ask(audio, "") else finishTurn() }
        }
    }

    /** Sends a question. Text stands in for speech in debug builds. */
    fun ask(audio: ByteArray?, text: String, tries: Int = 0) {
        val screen = readScreen() ?: return lookAgain(tries, ::finishTurn) { ask(audio, text, tries + 1) }
        if (BuildConfig.DEBUG) Log.d(TAG, "SEES ${screen.pkg} ${screen.items.map { "${it.type}:${it.label}" }}")
        send(screen) { server.ask(screen, audio, text) }
    }

    // ---- The loop ----

    private fun begin(mode: MicButton.Mode): Int {
        busy = true
        main.removeCallbacksAndMessages(null)
        setMode(mode)
        return ++turn
    }

    private fun finishTurn() { busy = false; setMode(MicButton.Mode.READY) }

    private fun send(screen: Screen, request: () -> Reply) {
        val mine = begin(MicButton.Mode.THINKING)
        io.execute {
            val reply = runCatching(request).onFailure { Log.w(TAG, "Request failed", it) }.getOrNull()
            main.post {
                if (mine != turn) return@post
                finishTurn()
                if (reply == null) stopGuiding(OFFLINE[language] ?: OFFLINE.getValue("en-IN")) else act(reply, screen)
            }
        }
    }

    private fun act(reply: Reply, asked: Screen, tries: Int = 0) {
        reply.language?.let { language = it }
        val now = readScreen() ?: return lookAgain(tries, { stopGuiding() }) { act(reply, asked, tries + 1) }
        val guidingAction = reply.action in setOf("point", "back", "scroll", "scroll_up") && !reply.final

        // They moved on while TapJi was thinking, so look again instead of pointing at an old screen.
        if (guidingAction && now.signature != asked.signature) { guiding = true; return send(now) { server.next(now) } }

        seen = now.signature
        pointingAt = null
        when (reply.action) {
            "point", "explain" -> {
                val item = reply.target?.let(now::find)
                val hand = if (item?.type == "slider") Pointer.Hand.SLIDE else Pointer.Hand.POINT
                pointer.show(if (item == null) Pointer.Hand.NONE else hand, item?.bounds, reply.say)
                pointingAt = item?.label
            }
            "back" -> pointer.show(Pointer.Hand.POINT, findBack(now), reply.say)
            "scroll" -> pointer.show(Pointer.Hand.SWIPE_UP, null, reply.say)
            "scroll_up" -> pointer.show(Pointer.Hand.SWIPE_DOWN, null, reply.say)
            "why" -> pointer.say(reply.say)
            "blocked" -> pointer.clear()
            "verdict" -> pointer.show(Pointer.Hand.NONE, null, reply.say, reply.verdict == "likely_scam", atTop = true)
            else -> pointer.show(Pointer.Hand.NONE, null, reply.say)
        }
        keepClearOf(pointer.targetBounds)
        if (BuildConfig.DEBUG) Log.d(TAG, "STEP ${reply.action};${reply.target.orEmpty()};${pointer.spot()};${reply.verdict.orEmpty()};${reply.say}")
        // "why" and "ask" leave the task as it was.
        if (reply.action !in setOf("why", "ask")) guiding = guidingAction
        reply.audio?.let(speaker::play)

        if (guiding) {
            // Say it once more if nothing happens, then wait quietly.
            main.postDelayed({ if (guiding && !busy) reply.audio?.let(speaker::play) }, REPEAT_MS)
        } else {
            main.postDelayed({ if (!busy) pointer.clear() }, maxOf(8_000L, reply.say.length * 130L))
        }
    }

    private fun stopGuiding(message: String? = null) {
        guiding = false
        pointingAt = null
        if (message == null) return pointer.clear()
        pointer.show(Pointer.Hand.NONE, null, message)
        main.postDelayed({ pointer.clear() }, 6_000)
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent) {
        if (!::button.isInitialized || event.packageName == packageName && event.className != MainActivity::class.java.name) return
        if (event.eventType != AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED) hideInBlockedApps()
        if (!guiding || busy) return
        // Wait for the screen to settle, but not forever: some apps never stop moving.
        val time = System.currentTimeMillis()
        if (!main.hasCallbacks(look)) firstChange = time
        main.removeCallbacks(look)
        main.postDelayed(look, if (time - firstChange > 1_500) 0 else SETTLE_MS)
    }

    private val look: Runnable = Runnable {
        if (!guiding || busy) return@Runnable
        // They're on a call, whether they made it or it came in. Not the time to talk.
        if (getSystemService(AudioManager::class.java).mode != AudioManager.MODE_NORMAL) {
            speaker.stop()
            return@Runnable stopGuiding()
        }
        val now = readScreen() ?: return@Runnable again()
        if (now.signature != seen) {
            pointer.clear()
            speaker.stop()
            send(now) { server.next(now) }
        } else pointingAt?.let(now::find)?.let { pointer.moveTo(it.bounds); keepClearOf(it.bounds) }
    }

    /** While one page turns into another, Android briefly has no screen to give. */
    private fun lookAgain(tries: Int, giveUp: () -> Unit, retry: () -> Unit) {
        val mine = turn
        if (tries >= 8 || inBlockedApp()) return giveUp()
        main.postDelayed({ if (mine == turn) retry() }, 250)
    }

    private fun again() {
        if (inBlockedApp()) return stopGuiding()
        main.removeCallbacks(look)
        main.postDelayed(look, 250)
    }

    // ---- The screen ----

    private fun activeRoot(): AccessibilityNodeInfo? {
        // Not rootInActiveWindow: while they touch TapJi's button, that is TapJi itself.
        val usable = windows.filter {
            it.type == AccessibilityWindowInfo.TYPE_APPLICATION || it.type == AccessibilityWindowInfo.TYPE_SYSTEM && it.isFocused
        }
        return (usable.firstOrNull { it.isFocused } ?: usable.maxByOrNull { it.layer })?.root
    }

    /** Null in bank and payment apps, and when there's nothing to read. */
    private fun readScreen(): Screen? {
        val root = activeRoot() ?: return null
        if (ScreenReader.isBlocked(root.packageName?.toString().orEmpty())) return null
        return reader.read(root)
    }

    private fun inBlockedApp() = ScreenReader.isBlocked(activeRoot()?.packageName?.toString().orEmpty())

    private fun hideInBlockedApps() {
        val hide = inBlockedApp()
        button.visibility = if (hide) View.GONE else View.VISIBLE
        if (!hide) return
        turn++
        recorder.stop()
        speaker.stop()
        finishTurn()
        stopGuiding()
    }

    /** The arrow inside the app if there is one, otherwise the phone's own back button. */
    private fun findBack(screen: Screen): Rect? =
        screen.items.firstOrNull { it.clickable && it.label.lowercase() in setOf("navigate up", "back") }?.bounds
            ?: windows.filter { it.type == AccessibilityWindowInfo.TYPE_SYSTEM }.firstNotNullOfOrNull { w ->
                w.root?.findAccessibilityNodeInfosByViewId("com.android.systemui:id/back")?.firstOrNull()
                    ?.let { node -> Rect().also(node::getBoundsInScreen) }
            }

    override fun onInterrupt() = speaker.stop()

    override fun onDestroy() {
        instance = null
        turn++
        main.removeCallbacksAndMessages(null)
        recorder.stop()
        speaker.stop()
        io.shutdown()
        if (::button.isInitialized) { windowManager.removeView(button); windowManager.removeView(pointer) }
        super.onDestroy()
    }

    companion object {
        private const val TAG = "TapJi"
        private const val SETTLE_MS = 500L
        private const val REPEAT_MS = 20_000L
        private val OFFLINE = mapOf(
            "hi-IN" to "अभी इंटरनेट नहीं चल रहा। थोड़ी देर में फिर कोशिश कीजिए।",
            "pa-IN" to "ਹੁਣੇ ਇੰਟਰਨੈੱਟ ਨਹੀਂ ਚੱਲ ਰਿਹਾ। ਥੋੜ੍ਹੀ ਦੇਰ ਬਾਅਦ ਫਿਰ ਕੋਸ਼ਿਸ਼ ਕਰੋ।",
            "en-IN" to "I can't connect right now. Please try again in a little while.",
        )

        /** Only for the debug build's test command. */
        var instance: TapJiService? = null
            private set
    }
}
