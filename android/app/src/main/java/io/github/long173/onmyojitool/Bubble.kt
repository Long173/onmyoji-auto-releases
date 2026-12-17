package io.github.long173.onmyojitool

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.PixelFormat
import android.graphics.Rect
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.HapticFeedbackConstants
import android.view.MotionEvent
import android.view.View
import android.view.ViewConfiguration
import android.view.WindowManager
import android.widget.TextView
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.math.hypot

/** An overlay window only an accessibility service can open: no extra permission. */
fun overlay(width: Int, height: Int, flags: Int = 0) = WindowManager.LayoutParams(
    width, height, WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
    WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
        WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or
        WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS or flags,
    PixelFormat.TRANSLUCENT,
).apply {
    gravity = Gravity.TOP or Gravity.START
    layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS
}

/**
 * The floating button over the game. Tap opens the panel, hold starts or stops
 * the last task, drag moves it; let go and it returns to the nearer edge.
 */
class Bubble(
    private val context: Context, private val choices: Choices,
    private val onTap: () -> Unit, private val onHold: () -> Unit,
    private val onTouchElsewhere: () -> Unit,
) {
    private val windows = context.getSystemService(WindowManager::class.java)
    private val main = Handler(Looper.getMainLooper())
    private val size = context.dp(SIZE_DP)
    private val face = BubbleFace(context)
    // Told of every touch that lands outside it: the player's, and our own taps.
    private val place = overlay(
        size, size, WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH)
    private var shown = false

    /** A finger is on it. A tap sent now would make Android drop that touch. */
    @Volatile var isTouched = false
        private set

    /** Where it is, for Python's threads: empty while it is hidden. */
    @Volatile private var bounds = Rect()

    private val pill: TextView = context.label("", 13f, Look.TEXT).apply {
        setPadding(context.dp(14), context.dp(10), context.dp(14), context.dp(10))
        maxWidth = context.dp(320)
        setLineSpacing(context.dp(3).toFloat(), 1f)
        background = rounded(Look.WINDOW, context.dp(4), Look.CONTROL, context.dp(1))
    }
    private var pillShown = false
    private val hidePill = Runnable { dropPill() }
    private val fade = Runnable { face.animate().alpha(RESTING_ALPHA).setDuration(300).start() }

    init {
        follow()
    }

    fun show() {
        if (shown) return
        shown = true
        settle()
        windows.addView(face, place)
        wake()
    }

    fun hide() {
        if (!shown) return
        shown = false
        isTouched = false
        bounds = Rect()
        windows.removeView(face)
        dropPill()
    }

    fun set(mood: Mood, count: Int?) {
        face.set(mood, count)
        // The screen going dark ends the run as surely as Stop does.
        setFlag(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON, mood == Mood.BUSY)
    }

    /** A line beside the bubble, gone by itself. Never takes a touch. */
    fun say(text: String) {
        if (!shown || text.isBlank()) return
        dropPill()
        pill.text = text
        pill.measure(0, 0)
        val gap = context.dp(8)
        val onTheRight = place.x > screen().width() / 2
        val at = overlay(
            WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE,
        )
        at.x = if (onTheRight) place.x - gap - pill.measuredWidth else place.x + size + gap
        at.y = (place.y + (size - pill.measuredHeight) / 2).coerceAtLeast(gap)
        windows.addView(pill, at)
        pillShown = true
        wake()
        main.postDelayed(hidePill, PILL_MS)
    }

    private fun dropPill() {
        main.removeCallbacks(hidePill)
        if (pillShown) windows.removeView(pill)
        pillShown = false
    }

    /** Runs [press] with the bubble out of the way, if it is in the way at all. */
    fun letThrough(x: Int, y: Int, press: () -> Unit) {
        if (!bounds.contains(x, y)) return press()
        setTouchable(false)
        try {
            press()
        } finally {
            setTouchable(true)
        }
    }

    private fun setTouchable(touchable: Boolean) {
        val done = CountDownLatch(1)
        main.post {
            setFlag(WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE, !touchable)
            done.countDown()
        }
        done.await(1, TimeUnit.SECONDS)
        // The window manager hears about it a frame or two later.
        if (!touchable) Thread.sleep(80)
    }

    private fun setFlag(flag: Int, on: Boolean) {
        val flags = if (on) place.flags or flag else place.flags and flag.inv()
        if (flags == place.flags) return
        place.flags = flags
        refresh()
    }

    fun onScreenChanged() {
        if (!shown) return
        settle()
        refresh()
    }

    private fun wake() {
        main.removeCallbacks(fade)
        face.animate().cancel()
        face.alpha = 1f
        main.postDelayed(fade, RESTING_AFTER_MS)
    }

    private fun screen(): Rect = windows.maximumWindowMetrics.bounds

    private fun settle() {
        val area = screen()
        val (x, y) = choices.bubble
        place.x = if (x < 0.5f) 0 else area.width() - size
        place.y = ((area.height() - size) * y).toInt().coerceIn(0, area.height() - size)
        bounds = Rect(place.x, place.y, place.x + size, place.y + size)
    }

    private fun refresh() {
        if (shown) windows.updateViewLayout(face, place)
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun follow() {
        face.setOnClickListener { onTap() }
        face.setOnTouchListener(Finger())
    }

    private fun dropAtTheEdge() {
        val area = screen()
        choices.bubble = Pair(
            if (place.x + size / 2 < area.width() / 2) 0f else 1f,
            (place.y.toFloat() / (area.height() - size)).coerceIn(0f, 1f),
        )
        settle()
        refresh()
    }

    /** Tells a tap, a hold and a drag apart. */
    private inner class Finger : View.OnTouchListener {
        private val slop = ViewConfiguration.get(context).scaledTouchSlop
        private var downX = 0f
        private var downY = 0f
        private var fromX = 0
        private var fromY = 0
        private var dragging = false
        private var held = false
        private val hold = Runnable {
            held = true
            face.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS)
            onHold()
        }

        override fun onTouch(view: View, event: MotionEvent): Boolean {
            if (event.actionMasked == MotionEvent.ACTION_OUTSIDE) {
                onTouchElsewhere()
                return true
            }
            isTouched = event.actionMasked == MotionEvent.ACTION_DOWN ||
                event.actionMasked == MotionEvent.ACTION_MOVE
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> onDown(event)
                MotionEvent.ACTION_MOVE -> onMove(event.rawX - downX, event.rawY - downY)
                MotionEvent.ACTION_UP -> {
                    main.removeCallbacks(hold)
                    if (dragging) dropAtTheEdge() else if (!held) view.performClick()
                }
                // One of our own taps was under way and Android dropped this touch for
                // it. The panel has Stop in it, so the touch still gets an answer.
                MotionEvent.ACTION_CANCEL -> {
                    main.removeCallbacks(hold)
                    if (dragging) dropAtTheEdge() else if (!held && shown) onTap()
                }
            }
            return true
        }

        private fun onDown(event: MotionEvent) {
            downX = event.rawX
            downY = event.rawY
            fromX = place.x
            fromY = place.y
            dragging = false
            held = false
            wake()
            main.postDelayed(hold, ViewConfiguration.getLongPressTimeout() + 150L)
        }

        private fun onMove(dx: Float, dy: Float) {
            if (!dragging && !held && hypot(dx, dy) > slop) {
                dragging = true
                main.removeCallbacks(hold)
                dropPill()
            }
            if (!dragging) return
            place.x = fromX + dx.toInt()
            place.y = fromY + dy.toInt()
            refresh()
        }
    }

    private companion object {
        const val SIZE_DP = 52
        const val RESTING_ALPHA = 0.6f
        const val RESTING_AFTER_MS = 3500L
        const val PILL_MS = 7000L
    }
}
