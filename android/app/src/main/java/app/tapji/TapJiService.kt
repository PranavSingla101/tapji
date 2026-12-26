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
import android.view.WindowInsets
import android.view.WindowManager
import android.view.WindowManager.LayoutParams
import android.view.accessibility.AccessibilityEvent
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityWindowInfo
import org.json.JSONArray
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
    private lateinit var eyes: Eyes
    private lateinit var phone: Phone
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
    private var pointingOn: Screen? = null
    private var watching: Reply? = null
    private var lastGlance = 0L
    private var lastSpot = -1
    private var loading = ""
    private var lastTask = 0L
    private var language = "hi-IN"
    private var firstChange = 0L

    /** What they've done since the last step, such as "pressed Rahul". */
    private val happened = mutableListOf<String>()

    /** They've been asked to write something, and haven't started yet. */
    private var typing = false
    private var lastSaid = ""

    /** Which app each window belongs to, for pages Android doesn't show TapJi, and how often in a row it saw nothing. */
    private val owners = object : LinkedHashMap<Int, String>() {
        override fun removeEldestEntry(eldest: Map.Entry<Int, String>) = size > 50
    }
    private var blind = 0

    /** The last button they pressed, and the last app TapJi could read. */
    private var lastPress = ""
    private var lastApp = ""

    override fun onServiceConnected() {
        windowManager = getSystemService(WindowManager::class.java)
        val home = packageManager.resolveActivity(
            Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME), PackageManager.MATCH_DEFAULT_ONLY)
        reader = ScreenReader(home?.activityInfo?.packageName)
        eyes = Eyes(this)
        phone = Phone(this).also(Phone::findPaymentApps)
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
        lastSaid = ""
        phone.findPaymentApps() // one may have been added since last time
        val screen = readScreen() ?: return lookAgain(tries, ::finishTurn) { ask(audio, text, tries + 1) }
        if (System.currentTimeMillis() - lastTask > FORGET_MS) forget()
        val inTask = guiding
        send(screen) { server.ask(it, audio, text, inTask) }
    }

    /** A new conversation, with nothing remembered from the last one. */
    fun forget() {
        memory.clear()
        happened.clear()
        server.startOver()
    }

    /** What TapJi would send about this screen. Only the debug build uses it. */
    fun lookNow(then: (JSONObject) -> Unit) {
        val screen = readScreen() ?: return
        remember(screen)
        addWords(screen) { then(describe(it)) }
    }

    // ---- The loop ----

    private fun begin(mode: MicButton.Mode): Int {
        busy = true
        main.removeCallbacksAndMessages(null)
        setMode(mode)
        return ++turn
    }

    private fun finishTurn() { busy = false; setMode(MicButton.Mode.READY) }

    /** Looks at the screen properly, then asks the server what to do. */
    private fun send(screen: Screen, request: (JSONObject) -> Reply) {
        val mine = begin(MicButton.Mode.THINKING)
        lastTask = System.currentTimeMillis()
        watching = null
        remember(screen)
        addWords(screen) { full ->
            if (mine != turn) return@addWords
            val json = describe(full)
            happened.clear()
            io.execute {
                val reply = runCatching { request(json) }.onFailure { Log.w(TAG, "Request failed", it) }.getOrNull()
                main.post {
                    if (mine != turn) return@post
                    finishTurn()
                    if (reply == null) stopGuiding(OFFLINE[language] ?: OFFLINE.getValue("en-IN")) else act(reply, full)
                }
            }
        }
    }

    private fun describe(screen: Screen): JSONObject =
        screen.toJson(memory.recall(screen.page, screen.items.map { it.label }.toSet()), windowManager.currentWindowMetrics.bounds)
            .put("happened", JSONArray(happened)).put("phone", phone.toJson())

    /** Adds what only the picture shows. The home screen has names for everything already. */
    private fun addWords(screen: Screen, then: (Screen) -> Unit) {
        val window = activeWindow()
        if (window == null || screen.home || screen.secret) return then(screen)
        eyes.look(window) { words -> then(if (words == null) screen else screen.plus(words, notTheApp())) }
    }

    /** The keyboard, the bars at the top and bottom, and TapJi itself. */
    private fun notTheApp(): List<Rect> {
        val bounds = windowManager.currentWindowMetrics.bounds
        val bars = windowManager.currentWindowMetrics.windowInsets.getInsets(WindowInsets.Type.systemBars())
        return windows.filter { it.type == AccessibilityWindowInfo.TYPE_INPUT_METHOD }.map { Rect().also(it::getBoundsInScreen) } + listOf(
            Rect(0, 0, bounds.width(), bars.top), Rect(0, bounds.height() - bars.bottom, bounds.width(), bounds.height()),
        ) + if (eyes.seeTapJi) listOfNotNull(pointer.captionBounds, buttonPlace.run { Rect(x, y, x + width, y + height) }) else emptyList()
    }

    private fun act(reply: Reply, asked: Screen, tries: Int = 0) {
        reply.language?.let { language = it }
        val now = readScreen() ?: return lookAgain(tries, { stopGuiding() }) { act(reply, asked, tries + 1) }
        val goesOn = reply.action in setOf("point", "type", "back", "home", "scroll", "scroll_up") && !reply.final
        val same = now.signature == asked.signature
        val meant = asked.byId(reply.targetId)
        val item = when {
            reply.target == null -> null
            meant?.type == "words" -> meant.takeIf { same }
            else -> now.find(reply.target, meant?.bounds)
        }

        // They moved on while TapJi was thinking, so look again instead of pointing at an old screen.
        val stillThere = item != null && now.follows(asked)
        if (goesOn && !same && !stillThere && !(item == null && reply.target == null && now.barelyMoved(asked))) {
            guiding = true
            return send(now) { server.next(it) }
        }

        seen = now.signature
        typing = reply.action == "type"
        if (reply.action != "answer" || pointingOn?.let(now::follows) != true) pointingAt = null
        when (reply.action) {
            "point", "explain", "type" -> {
                val hand = if (item?.type == "slider") Pointer.Hand.SLIDE else Pointer.Hand.POINT
                pointer.show(if (item == null) Pointer.Hand.NONE else hand, item?.bounds, reply.say)
                pointingAt = item
                pointingOn = now
            }
            "back" -> pointer.show(Pointer.Hand.POINT, findBack(now), reply.say)
            "home" -> pointer.show(Pointer.Hand.POINT, findSystemButton("home"), reply.say)
            "scroll" -> pointer.show(Pointer.Hand.SWIPE_UP, null, reply.say)
            "scroll_up" -> pointer.show(Pointer.Hand.SWIPE_DOWN, null, reply.say)
            "answer" -> pointer.say(reply.say)
            "blocked" -> pointer.clear()
            "verdict" -> pointer.show(Pointer.Hand.NONE, null, reply.say, reply.verdict == "likely_scam", atTop = true)
            else -> pointer.show(Pointer.Hand.NONE, null, reply.say)
        }
        keepClearOf(pointer.targetBounds)
        if (BuildConfig.DEBUG) Log.d(TAG, "STEP ${reply.action};${reply.target ?: reply.watch.orEmpty()};${pointer.spot()};${reply.verdict.orEmpty()};${reply.say}")
        // An answer leaves the task as it was.
        if (reply.action != "answer") guiding = goesOn
        watching = reply.takeIf { it.watch != null }
        // The same step again, because the page moved a little, doesn't need saying again.
        if (reply.say != lastSaid || !goesOn) speak(reply.say)
        lastSaid = reply.say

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
                main.postDelayed({ if (guiding && !busy && !typing && mine == turn) speaker.play(sound) }, REPEAT_MS)
            }
        }
    }

    private fun stopGuiding(message: String? = null) {
        guiding = false
        typing = false
        pointingAt = null
        watching = null
        if (message == null) return pointer.clear()
        pointer.show(Pointer.Hand.NONE, null, message)
        main.postDelayed({ pointer.clear() }, 6_000)
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent) {
        if (!::button.isInitialized || event.packageName == packageName && event.className != MainActivity::class.java.name) return
        if (event.eventType == AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) event.packageName?.let { owners[event.windowId] = it.toString() }
        if (event.eventType != AccessibilityEvent.TYPE_WINDOW_CONTENT_CHANGED) hideInBlockedApps()
        if (guiding) note(event)
        if (!guiding || busy) return
        if (event.eventType == AccessibilityEvent.TYPE_VIEW_SCROLLED) glance()
        // Wait for the screen to settle, but not forever: some apps never stop moving.
        val time = System.currentTimeMillis()
        if (!main.hasCallbacks(look)) firstChange = time
        main.removeCallbacks(look)
        main.postDelayed(look, if (time - firstChange > 1_200) 0 else SETTLE_MS)
    }

    /** Keeps a short list of what they did. Never what they typed. */
    private fun note(event: AccessibilityEvent) {
        val what = when (event.eventType) {
            AccessibilityEvent.TYPE_VIEW_CLICKED -> {
                if (inBlockedApp()) return
                val name = event.text.joinToString(" ").ifBlank { event.contentDescription?.toString().orEmpty() }.trim().take(60)
                lastPress = name
                "pressed " + ScreenReader.hideCodes(name).ifBlank { "something without a name" }
            }
            AccessibilityEvent.TYPE_VIEW_TEXT_CHANGED -> TYPED
            else -> return
        }
        if (happened.lastOrNull() != what && happened.size < 12) happened += what
        // If a press changes nothing on screen, think again. The server works out whether a setting changed.
        if (event.eventType == AccessibilityEvent.TYPE_VIEW_CLICKED && !busy && !typing) {
            // A row is often reported with more words than its label, such as "Internet AndroidWifi".
            if (pointingAt?.let { what.startsWith("pressed ${it.label}") } == true) pointingAt = null
            pointer.clear() // at once, or it would point at the wrong thing on the next page
            main.removeCallbacks(nothingChanged)
            main.postDelayed(nothingChanged, NOTHING_MS)
        }
    }

    private val nothingChanged: Runnable = Runnable {
        if (!guiding || busy || typing) return@Runnable
        val now = readScreen() ?: return@Runnable again() // a page Android hides sends no word that it opened
        if (now.signature != seen) return@Runnable
        send(now) { server.next(it) }
    }

    private fun keyboardOpen() = windows.any { it.type == AccessibilityWindowInfo.TYPE_INPUT_METHOD }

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
        pointingOn = now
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
        if (typing && now.page == pointingOn?.page) {
            // As soon as they start, show what to press when they've finished. They decide when that is.
            if (TYPED in happened) return@Runnable send(now) { server.next(it) }
            if (keyboardOpen()) return@Runnable pointer.rest()
        }
        val old = pointingAt?.takeIf { pointingOn?.let(now::follows) == true }
        if (old?.type == "words" && now.signature == seen) return@Runnable follow(old, now)
        val target = old?.let { now.find(it.label, it.bounds)?.takeIf { new -> new.checked == old.checked } }
        when {
            // Still on the same page with the same button in view: just follow it.
            target != null -> { seen = now.signature; pointingOn = now; pointer.moveTo(target.bounds); keepClearOf(target.bounds) }
            now.signature != seen -> {
                // A page that's still loading looks empty, so wait until two looks agree.
                if (now.signature != loading) {
                    loading = now.signature
                    if (pointingAt != null && now.page != pointingOn?.page) pointer.clear() // not every app reports a press
                    main.postDelayed(look, CONFIRM_MS)
                    return@Runnable
                }
                pointer.clear()
                speaker.stop()
                send(now) { server.next(it) }
            }
        }
    }

    /** Only the picture shows this target, so check the picture to see whether it moved or went away. */
    private fun follow(old: Item, now: Screen) {
        val mine = turn
        addWords(now) { full ->
            if (mine != turn || busy || !guiding) return@addWords
            val found = full.items.firstOrNull { it.type == "words" && it.label == old.label } ?: return@addWords
            pointingAt = found
            pointer.moveTo(found.bounds)
            keepClearOf(found.bounds)
        }
    }

    /** While one page turns into another, Android briefly has no screen to give. */
    private fun lookAgain(tries: Int, giveUp: () -> Unit, retry: () -> Unit) {
        val mine = turn
        if (tries >= 8 || inBlockedApp()) {
            if (BuildConfig.DEBUG) Log.d(TAG, "CAN'T READ ${activeWindow()?.run { "$title, ${root?.packageName}" }}")
            return giveUp()
        }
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

    /** Null in bank and payment apps, and when there's nothing to read. */
    private fun readScreen(): Screen? {
        val window = activeWindow() ?: return null
        val root = window.root ?: return hiddenPage(window)
        blind = 0
        lastApp = root.packageName?.toString().orEmpty()
        if (ScreenReader.isBlocked(lastApp)) return null
        val metrics = windowManager.currentWindowMetrics
        val bars = metrics.windowInsets.getInsets(WindowInsets.Type.navigationBars())
        val open = metrics.bounds.run { Rect(left + bars.left, top, right - bars.right, bottom - bars.bottom) }
        return reader.read(root, window.title?.toString(), open).copy(keyboard = keyboardOpen())
    }

    /**
     * Android keeps some pages, such as Wi-Fi, from apps like this one. TapJi doesn't try to get round that, by
     * taking a picture for example. It only says which page it is, so the brain can explain it in words. Null at
     * first, because every page is empty for a moment, and always null if the app isn't known: it could be a bank.
     * A page named after the button they just pressed belongs to the app that button was in.
     */
    private fun hiddenPage(window: AccessibilityWindowInfo): Screen? {
        val title = window.title?.toString().orEmpty()
        val owner = owners[window.id] ?: lastApp.takeIf { title.isNotBlank() && title in lastPress }
        if (owner == null || ScreenReader.isBlocked(owner) || title.isBlank() || ++blind < 4) return null
        return Screen(owner, title, home = false, canScrollDown = false, canScrollUp = false, list = false, secret = true, items = emptyList(), hidden = true)
    }

    private fun inBlockedApp(): Boolean {
        val window = activeWindow() ?: return false
        return ScreenReader.isBlocked((window.root?.packageName ?: owners[window.id])?.toString().orEmpty())
    }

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
        screen.items.firstOrNull { it.clickable && it.label.lowercase() in setOf("navigate up", "back", "go back") }?.bounds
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
        if (::eyes.isInitialized) eyes.close()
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
        private const val TYPED = "started typing"
        private const val NOTHING_MS = 2_500L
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
