package app.tapji

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import kotlin.math.abs
import kotlin.math.sin

/** The round button that floats over other apps. Tap to talk, drag to move. */
@SuppressLint("ViewConstructor")
class MicButton(
    context: Context,
    private val onTap: () -> Unit,
    private val onDrag: (dx: Int, dy: Int) -> Unit,
) : View(context) {
    enum class Mode { READY, LISTENING, THINKING }

    var mode = Mode.READY
        set(value) {
            field = value
            contentDescription = when (value) {
                Mode.READY -> "TapJi. Tap and say what you need"
                Mode.LISTENING -> "TapJi is listening"
                Mode.THINKING -> "TapJi is thinking"
            }
            invalidate()
        }
    var level = 0f
        set(value) { field = value; postInvalidateOnAnimation() }

    private val dp = resources.displayMetrics.density
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG)
    private val line = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE; strokeWidth = 3 * dp; strokeCap = Paint.Cap.ROUND
    }
    private val slop = ViewConfiguration.get(context).scaledTouchSlop
    private var downX = 0f
    private var downY = 0f
    private var lastX = 0f
    private var lastY = 0f
    private var dragging = false

    init { mode = Mode.READY }

    override fun onDraw(c: Canvas) {
        val x = width / 2f
        val y = height / 2f
        val time = System.currentTimeMillis() % 100_000 / 1000f
        val base = 30 * dp
        val listening = mode == Mode.LISTENING
        fill.color = if (listening) MARIGOLD else GREEN
        fill.alpha = 70
        val halo = when (mode) {
            Mode.READY -> 0f
            Mode.LISTENING -> (3 + 9 * level) * dp
            Mode.THINKING -> (5 + 4 * sin(time * 6)) * dp
        }
        c.drawCircle(x, y, base + halo, fill)
        fill.alpha = 255
        c.drawCircle(x, y, base, fill)

        line.color = if (listening) INK else CREAM
        c.drawRoundRect(RectF(x - 5 * dp, y - 14 * dp, x + 5 * dp, y + 3 * dp), 5 * dp, 5 * dp, line)
        c.drawArc(RectF(x - 11 * dp, y - 13 * dp, x + 11 * dp, y + 9 * dp), 10f, 160f, false, line)
        c.drawLine(x, y + 9 * dp, x, y + 14 * dp, line)
        if (mode == Mode.THINKING) postInvalidateOnAnimation()
    }

    override fun performClick(): Boolean { super.performClick(); onTap(); return true }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        when (e.actionMasked) {
            MotionEvent.ACTION_DOWN -> {
                downX = e.rawX; downY = e.rawY; lastX = downX; lastY = downY; dragging = false
            }
            MotionEvent.ACTION_MOVE -> {
                if (!dragging && (abs(e.rawX - downX) > slop || abs(e.rawY - downY) > slop)) dragging = true
                if (dragging) {
                    onDrag((e.rawX - lastX).toInt(), (e.rawY - lastY).toInt())
                    lastX = e.rawX; lastY = e.rawY
                }
            }
            MotionEvent.ACTION_UP -> if (!dragging) performClick()
        }
        return true
    }

    companion object {
        const val GREEN = 0xFF0B8A62.toInt()
        const val MARIGOLD = 0xFFF6B23C.toInt()
        const val CREAM = 0xFFFFF8EA.toInt()
        const val INK = 0xFF17211D.toInt()
        const val RED = 0xFFA3261F.toInt()
    }
}
