package app.tapji

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log
import android.view.accessibility.AccessibilityNodeInfo
import android.view.accessibility.AccessibilityWindowInfo

/**
 * Lets the tests type a question, or save the words TapJi sees:
 * adb shell am broadcast -n app.tapji/.DebugAsk -a app.tapji.ASK --es text "'the screen is too bright'"
 * Or play it a recorded question, saved as files/question.wav, as if it came from the microphone:
 * adb shell am broadcast -n app.tapji/.DebugAsk -a app.tapji.HEAR
 * adb shell am broadcast -n app.tapji/.DebugAsk -a app.tapji.LOOK
 * adb shell am broadcast -n app.tapji/.DebugAsk -a app.tapji.FORGET
 * Or log which windows and lists TapJi is given, for when it can't see something:
 * adb shell am broadcast -n app.tapji/.DebugAsk -a app.tapji.WINDOWS
 */
class DebugAsk : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val service = TapJiService.instance ?: return
        when (intent.action) {
            "app.tapji.LOOK" -> service.lookNow { context.filesDir.resolve("screen.json").writeText(it.toString()) }
            "app.tapji.WINDOWS" -> service.windows.forEach { window ->
                Log.d("TapJi", "WINDOW type=${window.type} focused=${window.isFocused} layer=${window.layer} title=${window.title} app=${window.root?.packageName}")
                fun lists(node: AccessibilityNodeInfo?) {
                    if (node == null) return
                    if (node.isScrollable) Log.d("TapJi", "  LIST ${node.className} seen=${node.isVisibleToUser} ${node.actionList.map { it.id }}")
                    for (i in 0 until node.childCount) lists(node.getChild(i))
                }
                if (window.type == AccessibilityWindowInfo.TYPE_APPLICATION) lists(window.root)
            }
            "app.tapji.FORGET" -> service.forget()
            "app.tapji.HEAR" -> service.ask(context.filesDir.resolve("question.wav").readBytes(), "")
            else -> service.ask(null, intent.getStringExtra("text") ?: return)
        }
    }
}
