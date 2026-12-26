package app.tapji

import android.app.NotificationManager
import android.app.UiModeManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.media.AudioManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import android.net.wifi.WifiManager
import android.os.BatteryManager
import android.os.Environment
import android.os.StatFs
import android.provider.Settings
import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.roundToInt

/**
 * Facts about the phone itself: the apps it has, and how it's set. With these TapJi can tell that no
 * calls are coming because airplane mode is on, or that the brightness really did go down.
 */
class Phone(private val context: Context) {
    fun toJson(): JSONObject = JSONObject().put("apps", JSONArray(apps())).put("now", JSONObject(state()))

    /** Names only. Bank apps are left out, apart from the payment apps TapJi can point to. */
    private fun apps(): List<String> {
        val packages = context.packageManager
        return packages.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0)
            .map { it.activityInfo.packageName to it.loadLabel(packages).toString() }
            .filter { (pkg, name) -> pkg != context.packageName && (!ScreenReader.isBlocked(pkg) || name.lowercase() in PAYMENT) }
            .map { it.second }.distinct().sorted().take(120)
    }

    /**
     * Asks Android which apps can take a UPI payment, so a bank nobody thought of is off limits too. WhatsApp can as
     * well, but people need help with it, and TapJi stops at any page that asks for a UPI PIN.
     */
    fun findPaymentApps() {
        ScreenReader.payment = context.packageManager
            .queryIntentActivities(Intent(Intent.ACTION_VIEW, Uri.parse("upi://pay")), PackageManager.MATCH_ALL)
            .map { it.activityInfo.packageName }.toSet() - setOf("com.whatsapp", "com.whatsapp.w4b")
    }

    private fun state(): Map<String, String> = buildMap {
        // Each fact on its own, so one that a phone won't share doesn't lose the others.
        fun fact(name: String, value: () -> String?) { runCatching(value).getOrNull()?.let { put(name, it) } }
        fun onOff(on: Boolean) = if (on) "on" else "off"
        val files = context.contentResolver
        val sound = context.getSystemService(AudioManager::class.java)
        fun volume(stream: Int) = "${sound.getStreamVolume(stream) * 100 / sound.getStreamMaxVolume(stream)}%"

        fact("brightness") { "${Settings.System.getInt(files, Settings.System.SCREEN_BRIGHTNESS) * 100 / 255}%" }
        fact("automatic brightness") { onOff(Settings.System.getInt(files, Settings.System.SCREEN_BRIGHTNESS_MODE) == 1) }
        // Straight from the settings, because the app's own copies of these two are a few seconds late.
        fact("text size") { "${(Settings.System.getFloat(files, Settings.System.FONT_SCALE, 1f) * 100).roundToInt()}% of normal" }
        fact("dark mode") {
            when (context.getSystemService(UiModeManager::class.java).nightMode) {
                UiModeManager.MODE_NIGHT_YES -> "on"
                UiModeManager.MODE_NIGHT_NO -> "off"
                else -> onOff(context.resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES)
            }
        }
        fact("screen turns when tilted") { onOff(Settings.System.getInt(files, Settings.System.ACCELEROMETER_ROTATION) == 1) }
        fact("ringer") {
            when (sound.ringerMode) {
                AudioManager.RINGER_MODE_SILENT -> "silent"
                AudioManager.RINGER_MODE_VIBRATE -> "vibrate only"
                else -> "on"
            }
        }
        fact("ring volume") { volume(AudioManager.STREAM_RING) }
        fact("video and music volume") { volume(AudioManager.STREAM_MUSIC) }
        fact("do not disturb") {
            val filter = context.getSystemService(NotificationManager::class.java).currentInterruptionFilter
            onOff(filter > NotificationManager.INTERRUPTION_FILTER_ALL)
        }
        fact("airplane mode") { onOff(Settings.Global.getInt(files, Settings.Global.AIRPLANE_MODE_ON) == 1) }
        fact("wi-fi") { onOff(context.getSystemService(WifiManager::class.java).isWifiEnabled) }
        fact("internet") {
            val network = context.getSystemService(ConnectivityManager::class.java)
            val works = network.getNetworkCapabilities(network.activeNetwork)
            if (works?.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED) == true) "working" else "not working"
        }
        fact("battery") {
            val battery = context.getSystemService(BatteryManager::class.java)
            "${battery.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)}%${if (battery.isCharging) ", charging" else ""}"
        }
        fact("free space") {
            StatFs(Environment.getDataDirectory().path).run { "${availableBytes * 100 / totalBytes}%" }
        }
    }

    private companion object {
        /** Keep in step with MONEY_APPS in server/safety.py. */
        val PAYMENT = setOf("paytm", "phonepe", "google pay", "gpay", "bhim")
    }
}
