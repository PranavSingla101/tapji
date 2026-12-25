package app.tapji

import android.Manifest
import android.app.Activity
import android.content.ComponentName
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.provider.Settings
import android.view.View
import android.view.WindowInsets
import android.widget.Button
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView

/** Set-up, done once by the family member. */
class MainActivity : Activity() {
    private lateinit var page: LinearLayout
    private val dp get() = resources.displayMetrics.density

    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        page = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setOnApplyWindowInsetsListener { v, insets ->
                val bars = insets.getInsets(WindowInsets.Type.systemBars())
                val side = (24 * dp).toInt()
                v.setPadding(side, bars.top + side, side, bars.bottom + side)
                insets
            }
        }
        setContentView(page)
    }

    override fun onResume() { super.onResume(); draw() }

    override fun onRequestPermissionsResult(code: Int, permissions: Array<String>, results: IntArray) = draw()

    private fun draw() {
        val mic = checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED
        val screen = serviceIsOn()
        page.removeAllViews()
        page.addView(ImageView(this).apply { setImageResource(R.drawable.ic_tapji) },
            LinearLayout.LayoutParams((72 * dp).toInt(), (72 * dp).toInt()))
        page.addView(words("It shows. You tap.", 34f, bold = true, top = 20))
        page.addView(words(
            if (mic && screen) "TapJi is ready. Tap the round button on any screen and say what you need."
            else "Two things to turn on, once.", 19f, top = 8))
        step("Microphone", "So TapJi can hear the question. It listens only after a tap.", mic) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 1)
        }
        step("Reading the screen", "Find TapJi in the list and turn it on. Android will warn you, because TapJi reads the " +
            "words on the screen to find the next button. It never presses anything, and it hides in bank and payment apps.", screen) {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }
    }

    private fun step(title: String, why: String, done: Boolean, onClick: () -> Unit) {
        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            val pad = (20 * dp).toInt()
            setPadding(pad, pad, pad, pad)
            background = GradientDrawable().apply { setColor(0xFFFFFFFF.toInt()); cornerRadius = 20 * dp }
        }
        card.addView(words(if (done) "✓  $title" else title, 22f, bold = true, colour = if (done) MicButton.GREEN else MicButton.INK))
        if (!done) {
            card.addView(words(why, 17f, top = 6))
            card.addView(Button(this).apply {
                text = "Turn on"
                isAllCaps = false
                textSize = 19f
                setTextColor(0xFFFFFFFF.toInt())
                background = GradientDrawable().apply { setColor(MicButton.GREEN); cornerRadius = 28 * dp }
                setOnClickListener { onClick() }
            }, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, (56 * dp).toInt()).apply { topMargin = (16 * dp).toInt() })
        }
        page.addView(card, LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT)
            .apply { topMargin = (18 * dp).toInt() })
    }

    private fun words(value: String, size: Float, bold: Boolean = false, top: Int = 0, colour: Int = MicButton.INK): View =
        TextView(this).apply {
            text = value
            textSize = size
            setTextColor(colour)
            if (bold) typeface = Typeface.create("sans-serif-medium", Typeface.BOLD)
            setPadding(0, (top * dp).toInt(), 0, 0)
        }

    private fun serviceIsOn(): Boolean {
        val on = Settings.Secure.getString(contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES).orEmpty()
        val me = ComponentName(this, TapJiService::class.java)
        return on.split(':').any { ComponentName.unflattenFromString(it) == me }
    }
}
