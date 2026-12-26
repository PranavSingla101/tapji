package app.tapji

import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Typeface
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import android.view.View
import kotlin.math.min
import kotlin.math.sin

/** Draws the finger, the ring and the caption. Touches go straight through it. */
class Pointer(context: Context) : View(context) {
    enum class Hand { NONE, POINT, SLIDE, SWIPE_UP, SWIPE_DOWN }

    private var hand = Hand.NONE
    private var target: Rect? = null
    private var caption = ""
    private var warning = false
    private var atTop = false
    private var shownAt = 0L

    private val dp = resources.displayMetrics.density
    private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; color = MicButton.GREEN }
    private val skin = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFD9A8.toInt() }
    private val nail = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xFFFFF1DC.toInt() }
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE; color = MicButton.INK; strokeWidth = 6f
        strokeJoin = Paint.Join.ROUND; strokeCap = Paint.Cap.ROUND
    }
    private val box = Paint(Paint.ANTI_ALIAS_FLAG)
    private val text = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
        color = 0xFFFFFFFF.toInt(); textSize = 23 * resources.displayMetrics.scaledDensity
        typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
    }
    // Drawn on a 176 x 220 grid, with the fingertip at (79, 7).
    private val handShape = Path().apply {
        moveTo(62f, 24f); arcTo(RectF(62f, 7f, 96f, 41f), 180f, 180f)
        rLineTo(0f, 72f); rLineTo(50f, 12f); rCubicTo(16f, 4f, 23f, 16f, 20f, 32f)
        rLineTo(-12f, 70f); lineTo(76f, 210f); lineTo(22f, 146f)
        rCubicTo(-10f, -14f, 6f, -30f, 20f, -19f); rLineTo(20f, 17f); close()
    }
    private val knuckles = Path().apply {
        moveTo(96f, 96f); rLineTo(0f, 26f); moveTo(121f, 103f); rLineTo(0f, 22f); moveTo(145f, 109f); rLineTo(0f, 19f)
    }
    private val nailShape = Path().apply {
        moveTo(70f, 26f); arcTo(RectF(70f, 17f, 88f, 35f), 180f, 180f); rLineTo(0f, 10f); lineTo(70f, 36f); close()
    }

    fun show(hand: Hand, target: Rect?, caption: String, warning: Boolean = false, atTop: Boolean = false) {
        this.atTop = atTop; this.hand = hand; this.target = target; this.caption = caption; this.warning = warning
        shownAt = System.currentTimeMillis()
        visibility = VISIBLE
        invalidate()
    }

    /** New words, same finger. Used when they ask why. */
    fun say(caption: String) { this.caption = caption; warning = false; visibility = VISIBLE; invalidate() }

    val targetBounds: Rect? get() = target

    /** Where the caption is on screen, so TapJi never reads its own words. */
    var captionBounds: Rect? = null
        private set

    /** Takes the finger away while they write, but keeps the words, out of the keyboard's way. */
    fun rest() { if (hand != Hand.NONE) { hand = Hand.NONE; atTop = true; invalidate() } }

    fun moveTo(bounds: Rect) { if (bounds != target) { target = bounds; invalidate() } }

    /** Where the finger points, for the debug log. */
    fun spot(): String = target?.let { "${it.centerX()},${it.centerY()}" }.orEmpty()

    fun clear() { hand = Hand.NONE; target = null; caption = ""; captionBounds = null; visibility = GONE }

    override fun onDraw(c: Canvas) {
        val at = IntArray(2).also(::getLocationOnScreen)
        val time = (System.currentTimeMillis() - shownAt) / 1000f
        val spot = target?.let { RectF(it).apply { offset(-at[0].toFloat(), -at[1].toFloat()) } }

        if (spot != null && hand == Hand.POINT) {
            val pad = 3 * dp
            val r = RectF(spot.left + pad, spot.top + pad, spot.right - pad, spot.bottom - pad)
            val corner = min(20 * dp, r.height() / 2)
            ring.strokeWidth = 10 * dp; ring.alpha = (50 + 30 * sin(time * 4)).toInt()
            c.drawRoundRect(r, corner, corner, ring)
            ring.strokeWidth = 4 * dp; ring.alpha = 255
            c.drawRoundRect(r, corner, corner, ring)
        }
        when (hand) {
            Hand.NONE -> Unit
            Hand.POINT -> if (spot != null) {
                // On a wide row, point to the right of the words. On an icon, from below its name.
                val wide = spot.width() > width * 0.5f
                val x = if (wide) spot.left + spot.width() * 0.78f else spot.centerX()
                val y = if (wide) spot.centerY() else spot.bottom - 4 * dp
                drawHand(c, x, y + 5 * dp * sin(time * 5), flip = y > height * 0.85f)
            }
            Hand.SLIDE -> if (spot != null)
                drawHand(c, spot.centerX() + spot.width() * 0.3f * sin(time * 1.8f), spot.centerY(), false)
            Hand.SWIPE_UP, Hand.SWIPE_DOWN -> {
                val go = min(1f, (time % 1.8f) / 1.1f)
                val from = if (hand == Hand.SWIPE_UP) 0.62f else 0.32f
                val to = if (hand == Hand.SWIPE_UP) 0.32f else 0.62f
                drawHand(c, width * 0.5f, height * (from + (to - from) * go * go * (3 - 2 * go)), false)
            }
        }
        if (caption.isNotBlank()) drawCaption(c, spot)
        if (hand != Hand.NONE) postInvalidateOnAnimation()
    }

    /** The fingertip lands on x, y. Near the bottom of the screen, the hand comes from above. */
    private fun drawHand(c: Canvas, x: Float, y: Float, flip: Boolean) {
        c.save()
        c.translate(x, y)
        val s = 0.42f * dp
        c.scale(s, if (flip) -s else s)
        c.translate(-79f, -7f)
        c.drawPath(handShape, skin)
        c.drawPath(handShape, ink)
        c.drawPath(knuckles, ink)
        c.drawPath(nailShape, nail)
        c.restore()
    }

    private fun drawCaption(c: Canvas, spot: RectF?) {
        val side = 14 * dp
        val pad = 20 * dp
        val layout = StaticLayout.Builder.obtain(caption, 0, caption.length, text, (width - 2 * side - 2 * pad).toInt())
            .setAlignment(Layout.Alignment.ALIGN_NORMAL).setLineSpacing(0f, 1.1f).build()
        val tall = layout.height + 2 * pad
        // Never cover the button they need: go to the top if it's in the lower half. New messages
        // sit at the bottom, so a verdict goes to the top as well.
        val top = if (atTop || spot != null && spot.centerY() > height * 0.5f) 44 * dp else height - tall - 64 * dp
        val at = IntArray(2).also(::getLocationOnScreen)
        captionBounds = Rect(at[0], at[1] + top.toInt(), at[0] + width, at[1] + (top + tall).toInt())
        box.color = if (warning) MicButton.RED else MicButton.GREEN
        c.drawRoundRect(RectF(side, top, width - side, top + tall), 26 * dp, 26 * dp, box)
        c.save()
        c.translate(side + pad, top + pad)
        layout.draw(c)
        c.restore()
    }
}
