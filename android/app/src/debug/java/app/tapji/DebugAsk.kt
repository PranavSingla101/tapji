package app.tapji

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent

/** adb shell am broadcast -n app.tapji/.DebugAsk -a app.tapji.ASK --es text "'the screen is too bright'" */
class DebugAsk : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        TapJiService.instance?.ask(null, intent.getStringExtra("text") ?: return)
    }
}
