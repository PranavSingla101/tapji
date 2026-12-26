package app.tapji

import android.graphics.Rect
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction
import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.abs

/**
 * One thing on screen: a button, switch, slider, writing box or piece of text. "words" were found in
 * the picture, because Android's description left them out.
 */
data class Item(
    val id: Int,
    val label: String,
    val type: String,
    val clickable: Boolean,
    val checked: Boolean?,
    /** False when the label is only there for screen readers, so the parent can't see it. */
    val visible: Boolean,
    val bounds: Rect,
)

data class Screen(
    val pkg: String,
    val title: String,
    val home: Boolean,
    val canScrollDown: Boolean,
    val canScrollUp: Boolean,
    /** Has a list that moves up and down, unlike the first home screen. */
    val list: Boolean,
    /** There's a password or PIN box, so TapJi doesn't look at the picture. */
    val secret: Boolean,
    val items: List<Item>,
    /** Android keeps this page from TapJi, so only its name is known. */
    val hidden: Boolean = false,
    /** The keyboard is up, so the bottom of the page can't be seen. */
    val keyboard: Boolean = false,
) {
    val page = "$pkg/${if (home) list else title}"

    /** Changes when the parent has moved to something new, but not when a clock or timer ticks, or they type. */
    val signature: String = "$pkg $canScrollDown $canScrollUp " + items.filter { it.type !in PLAIN }
        .joinToString("|") { if (it.type == "box") "box" else "${steady(it.label)}:${it.checked}" }

    private val buttons: Set<String> = items.filter { it.type !in PLAIN }.map { steady(it.label) }.toSet()

    /**
     * Whether this is still the page [before] was, perhaps slid a little. A page's name isn't enough: a list of
     * chats and one chat can share it, and both can have a button called "Rahul".
     */
    fun follows(before: Screen): Boolean =
        page == before.page && before.buttons.count { it in buttons } * 5 >= before.buttons.size * 2

    /** The same page, give or take something that moves by itself. What TapJi was about to say still holds. */
    fun barelyMoved(before: Screen): Boolean =
        page == before.page && canScrollDown == before.canScrollDown && canScrollUp == before.canScrollUp &&
            (buttons - before.buttons).size + (before.buttons - buttons).size <= 2

    fun byId(id: Int): Item? = items.firstOrNull { it.id == id }

    /** The button with this label. If there are several, the one closest to where it was before. */
    fun find(label: String, near: Rect? = null): Item? {
        val same = items.filter { it.type !in PLAIN && it.label == label }
        return if (near == null) same.firstOrNull() else same.minByOrNull {
            abs(it.bounds.centerX() - near.centerX()) + abs(it.bounds.centerY() - near.centerY())
        }
    }

    /** Adds words from the picture that aren't known already. Anything inside [hidden] isn't part of the app. */
    fun plus(words: List<Eyes.Words>, hidden: List<Rect>): Screen {
        val extra = words.filter { word ->
            val text = plain(word.text)
            val x = word.bounds.centerX()
            val y = word.bounds.centerY()
            text.length >= 3 && !MISREAD.containsMatchIn(word.text) && hidden.none { it.contains(x, y) } &&
                // Known already, if the same words are in the same place. The same words elsewhere are something
                // else, such as a message they're writing that they've also sent before.
                items.none { it.visible && it.bounds.contains(x, y) && sameWords(plain(it.label), text, it, word) }
        }.take(40)
        return copy(items = items + extra.mapIndexed { n, word ->
            Item(items.size + n + 1, ScreenReader.hideCodes(word.text), "words", false, null, true, word.bounds)
        })
    }

    /** [known] is what TapJi remembers of this list beyond what's on screen. */
    fun toJson(known: ListMemory.Known?, size: Rect): JSONObject = JSONObject()
        .put("package", pkg).put("app", title).put("home", home).put("secret", secret && !hidden).put("hidden", hidden)
        .put("keyboard", keyboard)
        .put("can_scroll_down", canScrollDown).put("can_scroll_up", canScrollUp)
        .put("items", JSONArray(items.map {
            JSONObject().put("id", it.id).put("label", it.label).put("type", it.type)
                .put("clickable", it.clickable).put("checked", it.checked ?: JSONObject.NULL).put("visible", it.visible)
                .put("x", it.bounds.centerX() * 1000 / size.width()).put("y", it.bounds.centerY() * 1000 / size.height())
        }))
        .put("seen_top", known?.seenTop ?: false).put("seen_bottom", known?.seenBottom ?: false)
        .put("missed", known?.missed?.name?.lowercase() ?: JSONObject.NULL)
        .put("passed", JSONArray(known?.passed.orEmpty().map { (row, way) ->
            JSONObject().put("label", row.label).put("type", row.type).put("where", way.name.lowercase())
        }))

    private companion object {
        /** Not buttons, so they don't count as a new screen when they change. */
        val PLAIN = setOf("text", "words")

        /** A label without its numbers, because timers, percentages and counts change by themselves. */
        fun steady(label: String) = label.replace(NUMBERS, "#")
        val NUMBERS = Regex("\\d+")

        /** The reader knows English and Hindi letters. When it sees others, it has misread an icon. */
        val MISREAD = Regex("[^\\p{IsLatin}\\p{IsDevanagari}\\p{IsCommon}\\p{IsInherited}]")
        /** Letters and numbers only, keeping the vowel signs that Hindi puts on its letters. */
        fun plain(text: String) = text.lowercase().filter {
            it.isLetterOrDigit() || it.category == CharCategory.NON_SPACING_MARK || it.category == CharCategory.COMBINING_SPACING_MARK
        }

        /** A line that sits tightly on a label is that label, even if a letter was read differently. */
        fun sameWords(label: String, text: String, item: Item, word: Eyes.Words) = label.isNotEmpty() &&
            (text in label || label in text || item.bounds.height() < 2 * word.bounds.height())
    }
}

/** Turns what's on screen into a short list. Password fields and OTP-like codes never get in. */
class ScreenReader(private val homePackage: String?) {

    /**
     * [title] is the page's own name, when Android knows it. [open] is the part of the screen the phone's own bars
     * don't cover. A button can reach under them, and pressing it there would press Home instead.
     */
    fun read(root: AccessibilityNodeInfo, title: String?, open: Rect): Screen {
        val items = mutableListOf<Item>()
        var down = false
        var up = false
        var secret = false

        fun add(node: AccessibilityNodeInfo, label: String, type: String, clickable: Boolean, checked: Boolean? = null, visible: Boolean = true) {
            if (label.isBlank() || items.size >= MAX_ITEMS) return
            val bounds = Rect().also(node::getBoundsInScreen)
            if (bounds.isEmpty || !bounds.intersect(open)) return
            items += Item(items.size + 1, hideCodes(label.trim().take(200)), type, clickable, checked, visible, bounds)
        }

        fun walk(node: AccessibilityNodeInfo, insideButton: Boolean) {
            if (!node.isVisibleToUser) return
            if (node.isPassword) { secret = true; return }
            if (node.isScrollable) {
                val can = node.actionList
                // Some lists only say "forward" and "back", which could also mean sideways.
                val plain = AccessibilityAction.ACTION_SCROLL_DOWN !in can && AccessibilityAction.ACTION_SCROLL_UP !in can && goesDown(node)
                down = down || AccessibilityAction.ACTION_SCROLL_DOWN in can || plain && AccessibilityAction.ACTION_SCROLL_FORWARD in can
                up = up || AccessibilityAction.ACTION_SCROLL_UP in can || plain && AccessibilityAction.ACTION_SCROLL_BACKWARD in can
            }
            val slider = node.rangeInfo != null && node.className?.contains("SeekBar") == true
            when {
                slider -> { add(node, ownLabel(node).ifBlank { "Slider" }, "slider", false); return }
                node.isEditable -> {
                    add(node, ownLabel(node).ifBlank { node.hintText?.toString().orEmpty() }.ifBlank { "Writing box" }, "box", true)
                    return
                }
                node.isClickable -> {
                    val switch = findSwitch(node)
                    val words = visibleWords(node)
                    add(node, words ?: hiddenLabel(node).orEmpty(), if (switch != null) "switch" else "button", true, switch, words != null)
                }
                !insideButton -> add(node, ownLabel(node), "text", false)
            }
            for (i in 0 until node.childCount) node.getChild(i)?.let { walk(it, insideButton || node.isClickable) }
        }
        walk(root, false)

        val pkg = root.packageName?.toString().orEmpty()
        val home = pkg == homePackage
        val name = title?.ifBlank { null } ?: items.firstOrNull { it.type == "text" }?.label ?: items.firstOrNull()?.label.orEmpty()
        // On the home screen, sliding up opens the full list of apps.
        return Screen(pkg, name, home, down || (home && !up), up, down || up, secret, items)
    }

    /** Whether a list's rows sit under each other, rather than side by side. */
    private fun goesDown(list: AccessibilityNodeInfo): Boolean {
        val rows = (0 until list.childCount).mapNotNull(list::getChild).filter { it.isVisibleToUser }.map { Rect().also(it::getBoundsInScreen) }
        return rows.any { it.top >= rows[0].bottom }
    }

    private fun ownLabel(node: AccessibilityNodeInfo): String =
        node.text?.toString()?.ifBlank { null } ?: node.contentDescription?.toString().orEmpty()

    /** The first words shown on a button or row, without going into buttons inside it. */
    private fun visibleWords(node: AccessibilityNodeInfo): String? =
        node.text?.toString()?.ifBlank { null } ?: parts(node).firstNotNullOfOrNull(::visibleWords)

    /** What a screen reader would say for an icon with no words. */
    private fun hiddenLabel(node: AccessibilityNodeInfo): String? =
        node.contentDescription?.toString()?.ifBlank { null } ?: parts(node).firstNotNullOfOrNull(::hiddenLabel)

    private fun parts(node: AccessibilityNodeInfo): List<AccessibilityNodeInfo> =
        (0 until node.childCount).mapNotNull(node::getChild).filter { !it.isClickable && !it.isPassword && it.isVisibleToUser }

    private fun findSwitch(node: AccessibilityNodeInfo): Boolean? {
        if (node.isCheckable) return node.isChecked
        for (i in 0 until node.childCount) {
            val child = node.getChild(i) ?: continue
            if (!child.isClickable) findSwitch(child)?.let { return it }
        }
        return null
    }

    companion object {
        private const val MAX_ITEMS = 80
        private val CODE = Regex("(?<!\\p{Nd})\\p{Nd}{4,8}(?!\\p{Nd})")
        /** A code with gaps, such as 482 913. Tried second: on its own it would let parts of a phone number through. */
        private val SPACED = Regex("(?<![\\p{Nd}#])(?<![\\p{Nd}#][ \u00a0\u2009.-])\\p{Nd}{1,4}(?:[ \u00a0\u2009.-]\\p{Nd}{1,4})+(?![ \u00a0\u2009.-]?[\\p{Nd}#])")
        /** Cards and Aadhaar. A phone number with its country code starts with +. */
        private val LONG = Regex("(?<![\\p{Nd}+])\\p{Nd}{12,19}(?!\\p{Nd})")

        /** Keep in step with hide_codes in server/safety.py. */
        fun hideCodes(text: String) = SPACED.replace(LONG.replace(CODE.replace(text, "####"), "####")) { found ->
            if (found.value.count(Char::isDigit) in 4..8) "####" else found.value
        }

        /** TapJi hides in these. Nothing on their screens is read or sent. Keep in step with server/safety.py. */
        private val BLOCKED = setOf(
            "net.one97.paytm", "com.phonepe.app", "com.google.android.apps.nbu.paisa.user",
            "in.org.npci.upiapp", "in.amazon.mShop.android.shopping", "com.sbi.lotusintouch",
            "com.csam.icici.bank.imobile", "com.snapwork.hdfc", "com.axis.mobile",
            "com.dreamplug.androidapp", "com.mobikwik_new", "com.Version1", // the last is PNB ONE
        )
        private val BLOCKED_WORDS = Regex("bank|upi|wallet|paisa", RegexOption.IGNORE_CASE)

        /** Apps on this phone that take UPI payments, whatever they're called. Filled in by Phone. */
        @Volatile var payment: Set<String> = emptySet()

        fun isBlocked(pkg: String) = pkg in BLOCKED || pkg in payment || BLOCKED_WORDS.containsMatchIn(pkg)
    }
}
