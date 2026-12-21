package io.github.long173.onmyojitool

import android.content.Context
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Outline
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Rect
import android.graphics.RectF
import android.view.View
import android.view.ViewOutlineProvider

/** How the last run is going, told by the ring's colour. */
enum class Mood(val ring: Int, val says: String) {
    IDLE(Look.CONTROL, "Onmyoji Tool"),
    BUSY(Look.ACCENT, Lang.t("Onmyoji Tool, đang chạy", "Onmyoji Tool, running")),
    DONE(Look.SUCCESS, Lang.t("Onmyoji Tool, đã xong", "Onmyoji Tool, finished")),
    FAILED(Look.ERROR, Lang.t("Onmyoji Tool, đã dừng vì lỗi", "Onmyoji Tool, stopped by an error")),
}

/** The app's icon in a ring, with the count on it while a task runs. */
class BubbleFace(context: Context) : View(context) {
    private var mood = Mood.IDLE
    private var count: Int? = null

    private val icon = BitmapFactory.decodeResource(resources, R.drawable.icon)
    private val inset = context.dp(4)
    private val picture = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val ground = Paint(Paint.ANTI_ALIAS_FLAG)
    private val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = Look.PAGE
        textAlign = Paint.Align.CENTER
        typeface = Look.mono(context)
        textSize = context.dp(11).toFloat()
    }
    private val circle = Path()
    private val square = Rect()
    private val tag = RectF()

    init {
        contentDescription = mood.says
        elevation = context.dp(6).toFloat()
        outlineProvider = object : ViewOutlineProvider() {
            override fun getOutline(view: View, outline: Outline) =
                outline.setOval(inset, inset, view.width - inset, view.height - inset)
        }
    }

    fun set(mood: Mood, count: Int?) {
        if (mood == this.mood && count == this.count) return
        this.mood = mood
        this.count = count
        contentDescription = mood.says
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        val middle = width / 2f
        val radius = middle - inset
        ground.color = Look.PAGE
        canvas.drawCircle(middle, middle, radius, ground)
        circle.reset()
        circle.addCircle(middle, middle, radius, Path.Direction.CW)
        canvas.save()
        canvas.clipPath(circle)
        square.set(inset, inset, width - inset, height - inset)
        canvas.drawBitmap(icon, null, square, picture)
        canvas.restore()

        ring.color = mood.ring
        ring.strokeWidth = context.dp(if (mood == Mood.IDLE) 1 else 3).toFloat()
        canvas.drawCircle(middle, middle, radius - ring.strokeWidth / 2, ring)
        count?.let { drawCount(canvas, it.toString()) }
    }

    private fun drawCount(canvas: Canvas, number: String) {
        val half = maxOf(ink.measureText(number) / 2 + context.dp(5), context.dp(8).toFloat())
        tag.set(width - 2 * half, height - context.dp(17).toFloat(),
            width.toFloat(), height - context.dp(1).toFloat())
        ground.color = mood.ring
        canvas.drawRoundRect(tag, tag.height() / 2, tag.height() / 2, ground)
        canvas.drawText(number, tag.centerX(),
            tag.centerY() - (ink.ascent() + ink.descent()) / 2, ink)
    }
}
