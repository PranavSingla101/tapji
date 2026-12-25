package app.tapji

import android.graphics.Rect
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityNodeInfo.AccessibilityAction
import org.json.JSONArray
import org.json.JSONObject

/** One thing on screen: a button, switch, slider or piece of text. */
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
    val items: List<Item>,
) {
    /** Changes when the parent has moved to something new, but not when a clock ticks. */
    val signature: String =
        "$pkg $canScrollDown $canScrollUp " + items.filter { it.type != "text" }.joinToString("|") { "${it.label}:${it.checked}" }

    fun find(label: String): Item? =
        items.firstOrNull { it.type != "text" && it.label == label }

    fun toJson(): JSONObject = JSONObject()
        .put("package", pkg).put("app", title).put("home", home)
        .put("can_scroll_down", canScrollDown).put("can_scroll_up", canScrollUp)
        .put("items", JSONArray(items.map {
            JSONObject().put("id", it.id).put("label", it.label).put("type", it.type)
                .put("clickable", it.clickable).put("checked", it.checked ?: JSONObject.NULL).put("visible", it.visible)
        }))
}

/** Turns what's on screen into a short list. Password fields and OTP-like codes never get in. */
class ScreenReader(private val homePackage: String?) {

    fun read(root: AccessibilityNodeInfo): Screen {
        val items = mutableListOf<Item>()
        var down = false
        var up = false

        fun add(node: AccessibilityNodeInfo, label: String, type: String, clickable: Boolean, checked: Boolean? = null, visible: Boolean = true) {
            if (label.isBlank() || items.size >= MAX_ITEMS) return
            val bounds = Rect().also(node::getBoundsInScreen)
            if (bounds.isEmpty) return
            items += Item(items.size + 1, CODE.replace(label.trim().take(200), "####"), type, clickable, checked, visible, bounds)
        }

        fun walk(node: AccessibilityNodeInfo, insideButton: Boolean) {
            if (!node.isVisibleToUser || node.isPassword) return
            if (node.isScrollable) {
                down = down || AccessibilityAction.ACTION_SCROLL_DOWN in node.actionList
                up = up || AccessibilityAction.ACTION_SCROLL_UP in node.actionList
            }
            val slider = node.rangeInfo != null && node.className?.contains("SeekBar") == true
            when {
                slider -> { add(node, ownLabel(node).ifBlank { "Slider" }, "slider", false); return }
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
        val title = items.firstOrNull { it.type == "text" }?.label ?: items.firstOrNull()?.label.orEmpty()
        // On the home screen, sliding up opens the full list of apps.
        return Screen(pkg, title, home, down || (home && !up), up, items)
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
        private val CODE = Regex("(?<!\\d)\\d{4,8}(?!\\d)")

        /** TapJi hides in these. Nothing on their screens is read or sent. Keep in step with server/safety.py. */
        private val BLOCKED = setOf(
            "net.one97.paytm", "com.phonepe.app", "com.google.android.apps.nbu.paisa.user",
            "in.org.npci.upiapp", "in.amazon.mShop.android.shopping", "com.sbi.lotusintouch",
            "com.csam.icici.bank.imobile", "com.snapwork.hdfc", "com.axis.mobile",
            "com.dreamplug.androidapp", "com.mobikwik_new",
        )
        private val BLOCKED_WORDS = Regex("bank|upi|wallet|paisa", RegexOption.IGNORE_CASE)

        fun isBlocked(pkg: String) = pkg in BLOCKED || BLOCKED_WORDS.containsMatchIn(pkg)
    }
}
