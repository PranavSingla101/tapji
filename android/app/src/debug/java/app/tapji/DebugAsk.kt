package app.tapji

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/**
 * Lets the tests type a question, or save the words TapJi sees:
 * adb shell am broadcast -n app.tapji/.DebugAsk -a app.tapji.ASK --es text "'the screen is too bright'"
 * adb shell am broadcast -n app.tapji/.DebugAsk -a app.tapji.LOOK
 * adb shell am broadcast -n app.tapji/.DebugAsk -a app.tapji.FORGET
 */
class DebugAsk : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val service = TapJiService.instance ?: return
        when (intent.action) {
            "app.tapji.LOOK" -> service.lookNow { context.filesDir.resolve("screen.json").writeText(it.toString()) }
            "app.tapji.FORGET" -> service.forget()
            else -> service.ask(null, intent.getStringExtra("text") ?: return)
        }
    }
}
