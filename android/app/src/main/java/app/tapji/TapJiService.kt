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
import org.json.JSONObject
import java.util.concurrent.Executors
import kotlin.math.abs

/**
 * The loop: read the screen, ask what's next, point, wait for the parent to press.
 *
 * TapJi never presses anything itself. Don't add performAction or dispatchGesture here.
 */
class TapJiService : AccessibilityService() {
    private val main = Handler(Looper.getMainLooper())
    private val io = Executors.newSingleThreadExecutor()
    private val voice = Executors.newSingleThreadExecutor()
    private val server = Server(BuildConfig.SERVER)
    private val recorder = Recorder()
    private val speaker = Speaker()
    private val memory = ListMemory()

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
    private var pointingAt: Item? = null
    private var pointingPage = ""
    private var watching: Reply? = null
    private var lastGlance = 0L
    private var lastSpot = -1
    private var loading = ""
    private var lastTask = 0L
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
        if (System.currentTimeMillis() - lastTask > FORGET_MS) {
            memory.clear()
            server.startOver()
        }
        val inTask = guiding
        if (BuildConfig.DEBUG) Log.d(TAG, "SEES ${screen.pkg} ${screen.items.map { "${it.type}:${it.label}" }}")
        send(screen) { server.ask(it, audio, text, inTask) }
    }

    // ---- The loop ----

    private fun begin(mode: MicButton.Mode): Int {
        busy = true
        main.removeCallbacksAndMessages(null)
        setMode(mode)
        return ++turn
    }

    private fun finishTurn() { busy = false; setMode(MicButton.Mode.READY) }

    private fun send(screen: Screen, request: (JSONObject) -> Reply) {
        val mine = begin(MicButton.Mode.THINKING)
        lastTask = System.currentTimeMillis()
        watching = null
        remember(screen)
        val json = screen.toJson(memory.recall(screen.page, screen.items.map { it.label }.toSet()))
        io.execute {
            val reply = runCatching { request(json) }.onFailure { Log.w(TAG, "Request failed", it) }.getOrNull()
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
        val goesOn = reply.action in setOf("point", "back", "home", "scroll", "scroll_up") && !reply.final
        val item = reply.target?.let(now::find)

        // They moved on while TapJi was thinking, so look again instead of pointing at an old screen.
        val stillThere = item != null && now.page == asked.page
        if (goesOn && now.signature != asked.signature && !stillThere) {
            guiding = true
            return send(now) { server.next(it) }
        }

        seen = now.signature
        pointingAt = null
        when (reply.action) {
            "point", "explain" -> {
                val hand = if (item?.type == "slider") Pointer.Hand.SLIDE else Pointer.Hand.POINT
                pointer.show(if (item == null) Pointer.Hand.NONE else hand, item?.bounds, reply.say)
                pointingAt = item
                pointingPage = now.page
            }
            "back" -> pointer.show(Pointer.Hand.POINT, findBack(now), reply.say)
            "home" -> pointer.show(Pointer.Hand.POINT, findSystemButton("home"), reply.say)
            "scroll" -> pointer.show(Pointer.Hand.SWIPE_UP, null, reply.say)
            "scroll_up" -> pointer.show(Pointer.Hand.SWIPE_DOWN, null, reply.say)
            "why" -> pointer.say(reply.say)
            "blocked" -> pointer.clear()
            "verdict" -> pointer.show(Pointer.Hand.NONE, null, reply.say, reply.verdict == "likely_scam", atTop = true)
            else -> pointer.show(Pointer.Hand.NONE, null, reply.say)
        }
        keepClearOf(pointer.targetBounds)
        if (BuildConfig.DEBUG) Log.d(TAG, "STEP ${reply.action};${reply.target ?: reply.watch.orEmpty()};${pointer.spot()};${reply.verdict.orEmpty()};${reply.say}")
        // "why" and "ask" leave the task as it was.
        if (reply.action !in setOf("why", "ask")) guiding = goesOn
        watching = reply.takeIf { it.watch != null }
        speak(reply.say)

        if (!guiding) main.postDelayed({ if (!busy) pointer.clear() }, maxOf(8_000L, reply.say.length * 130L))
    }

    private fun speak(words: String) {
        if (words.isBlank()) return
        val mine = turn
        val tongue = language
        voice.execute {
            if (mine != turn) return@execute
            val sound = runCatching { server.voice(words, tongue) }.onFailure { Log.w(TAG, "No voice", it) }.getOrNull()
            main.post {
                if (mine != turn || sound == null) return@post
                speaker.play(sound)
                // Say it once more if nothing happens, then wait quietly.
                main.postDelayed({ if (guiding && !busy && mine == turn) speaker.play(sound) }, REPEAT_MS)
            }
        }
    }

    private fun stopGuiding(message: String? = null) {
        guiding = false
        pointingAt = null
        watching = null
        if (message == null) return pointer.clear()
        pointer.show(Pointer.Hand.NONE, null, message)
        main.postDelayed({ pointer.clear() }, 6_000)
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent) {
        if (!::button.isInitialized || event.packageName == packageName && event.className != MainActivity::class.java.name) return
        if (event.eventType != AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED) hideInBlockedApps()
        if (!guiding || busy) return
        if (event.eventType == AccessibilityEvent.TYPE_VIEW_SCROLLED) glance()
        // Wait for the screen to settle, but not forever: some apps never stop moving.
        val time = System.currentTimeMillis()
        if (!main.hasCallbacks(look)) firstChange = time
        main.removeCallbacks(look)
        main.postDelayed(look, if (time - firstChange > 1_200) 0 else SETTLE_MS)
    }

    /** A quick look while the list is still moving, so nothing slips past unnoticed. */
    private fun glance() {
        val time = System.currentTimeMillis()
        if (time - lastGlance < GLANCE_MS) return
        lastGlance = time
        val now = readScreen() ?: return
        remember(now)
        // Only once it has all but stopped, or they'd press where the button used to be.
        val spot = watching?.watch?.let(now::find)?.bounds?.top ?: -1
        val still = spot >= 0 && abs(spot - lastSpot) < 12
        lastSpot = spot
        if (still) showIfInView(now)
    }

    /** The button they scrolled past is back on screen: point at it straight away. */
    private fun showIfInView(now: Screen): Boolean {
        val wanted = watching ?: return false
        val item = now.find(wanted.watch!!) ?: return false
        val height = windowManager.currentWindowMetrics.bounds.height()
        if (item.bounds.centerY() !in height / 12..height * 11 / 12) return false
        watching = null
        turn++ // drops the voice still telling them to scroll
        speaker.stop()
        pointingAt = item
        pointingPage = now.page
        seen = now.signature
        pointer.show(Pointer.Hand.POINT, item.bounds, wanted.then.orEmpty())
        keepClearOf(item.bounds)
        if (BuildConfig.DEBUG) Log.d(TAG, "STEP point;${item.label};${pointer.spot()};;${wanted.then}")
        speak(wanted.then.orEmpty())
        return true
    }

    private val look: Runnable = Runnable {
        if (!guiding || busy) return@Runnable
        // They're on a call, whether they made it or it came in. Not the time to talk.
        if (getSystemService(AudioManager::class.java).mode != AudioManager.MODE_NORMAL) {
            speaker.stop()
            return@Runnable stopGuiding()
        }
        val now = readScreen() ?: return@Runnable again()
        remember(now)
        if (showIfInView(now)) return@Runnable
        val target = pointingAt?.takeIf { now.page == pointingPage }?.let { old ->
            now.find(old.label)?.takeIf { it.checked == old.checked }
        }
        when {
            // Still on the same page with the same button in view: just follow it.
            target != null -> { seen = now.signature; pointer.moveTo(target.bounds); keepClearOf(target.bounds) }
            now.signature != seen -> {
                // A page that's still loading looks empty, so wait until two looks agree.
                if (now.signature != loading) {
                    loading = now.signature
                    main.postDelayed(look, CONFIRM_MS)
                    return@Runnable
                }
                pointer.clear()
                speaker.stop()
                send(now) { server.next(it) }
            }
        }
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

    private fun remember(screen: Screen) {
        if (!screen.list) return
        val rows = screen.items.filter { (it.type == "button" || it.type == "switch") && it.visible }
            .map { ListMemory.Row(it.label, it.type, it.bounds.top) }
        memory.remember(screen.page, rows, screen.canScrollUp, screen.canScrollDown)
    }

    // ---- The screen ----

    private fun activeWindow(): AccessibilityWindowInfo? {
        // Not rootInActiveWindow: while they touch TapJi's button, that is TapJi itself.
        val usable = windows.filter {
            it.type == AccessibilityWindowInfo.TYPE_APPLICATION || it.type == AccessibilityWindowInfo.TYPE_SYSTEM && it.isFocused
        }
        return usable.firstOrNull { it.isFocused } ?: usable.maxByOrNull { it.layer }
    }

    private fun activeRoot(): AccessibilityNodeInfo? = activeWindow()?.root

    /** Null in bank and payment apps, and when there's nothing to read. */
    private fun readScreen(): Screen? {
        val window = activeWindow() ?: return null
        val root = window.root ?: return null
        if (ScreenReader.isBlocked(root.packageName?.toString().orEmpty())) return null
        return reader.read(root, window.title?.toString())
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
            ?: findSystemButton("back")

    /** Back or home at the bottom of the screen. Phones keep these in different apps, so look in all of them. */
    private fun findSystemButton(name: String): Rect? {
        fun search(node: AccessibilityNodeInfo): AccessibilityNodeInfo? {
            if (node.viewIdResourceName?.substringAfter(":id/") in setOf(name, "${name}_button")) return node
            for (i in 0 until node.childCount) node.getChild(i)?.let(::search)?.let { return it }
            return null
        }
        return windows.filter { it.type == AccessibilityWindowInfo.TYPE_SYSTEM }.firstNotNullOfOrNull { it.root?.let(::search) }
            ?.let { node -> Rect().also(node::getBoundsInScreen) }?.takeIf { !it.isEmpty }
    }

    override fun onInterrupt() = speaker.stop()

    override fun onDestroy() {
        instance = null
        turn++
        main.removeCallbacksAndMessages(null)
        recorder.stop()
        speaker.stop()
        io.shutdown()
        voice.shutdown()
        memory.clear()
        if (::button.isInitialized) { windowManager.removeView(button); windowManager.removeView(pointer) }
        super.onDestroy()
    }

    companion object {
        private const val TAG = "TapJi"
        private const val SETTLE_MS = 250L
        private const val CONFIRM_MS = 150L
        private const val GLANCE_MS = 60L
        private const val FORGET_MS = 120_000L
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
