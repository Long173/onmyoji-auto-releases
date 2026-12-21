package io.github.long173.onmyojitool

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Bitmap
import android.graphics.Path
import android.os.Build
import android.os.SystemClock
import android.util.Log
import android.view.Display
import java.nio.ByteBuffer
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executor
import java.util.concurrent.TimeUnit

/** One capture, RGBA. [pixels] is written over by the next one, so copy it first. */
class Shot(val width: Int, val height: Int, val pixels: ByteArray)

/**
 * The game's screen as the task loops see it. Called from Python's own threads.
 *
 * Nothing is looked at or pressed while the panel is open or another app is in
 * front: every call waits here instead, so a tap decided a moment earlier cannot
 * land on something else.
 */
class Screen(private val service: AccessibilityService, private val bubble: Bubble) {
    @Volatile var gameInFront = true
    @Volatile var covered = false
    @Volatile private var cancelled = false
    private var lastShot = 0L
    @Volatile private var turn = 0
    @Volatile private var heldUntil = 0L

    /** Counted down when the tap being sent is felt. Null while none is. */
    @Volatile private var touch: CountDownLatch? = null

    /**
     * Whether a tap not felt means a tap lost. Until one has been felt it proves
     * nothing, except where Android is known to jam: that outlives this app, so the
     * very first tap can already be lost.
     */
    private var canFeel = Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE
    private val direct = Executor { it.run() }

    /**
     * One array for every capture. Python can hold on to what it is handed until
     * its own collector runs, and 6 MB a second of that fills the heap in a minute.
     */
    private var pixels = ByteArray(0)

    fun reopen() {
        cancelled = false
        heldUntil = 0
    }

    fun cancel() { cancelled = true }

    fun holdOff(milliseconds: Long) {
        heldUntil = maxOf(heldUntil, SystemClock.uptimeMillis() + milliseconds)
    }

    private val isHeld get() = covered || !gameInFront || bubble.isTouched ||
        SystemClock.uptimeMillis() < heldUntil

    private fun waitForTheGame() {
        while (isHeld) {
            check(!cancelled) { "stopped" }
            Thread.sleep(POLL_MS)
        }
        check(!cancelled) { "stopped" }
    }

    @Synchronized
    fun capture(): Shot {
        var shot: Shot? = null
        for (attempt in 1..ATTEMPTS) {
            waitForTheGame()
            // Android refuses a screenshot taken too soon after the last one.
            Thread.sleep((lastShot + INTERVAL_MS - SystemClock.uptimeMillis()).coerceAtLeast(0))
            shot = takeOne()
            lastShot = SystemClock.uptimeMillis()
            if (shot != null) break
        }
        return checkNotNull(shot) { Lang.t("Không chụp được màn hình", "Could not capture the screen") }
    }

    private fun takeOne(): Shot? {
        val done = CountDownLatch(1)
        var shot: Shot? = null
        val mine = ++turn
        service.takeScreenshot(Display.DEFAULT_DISPLAY, direct,
            object : AccessibilityService.TakeScreenshotCallback {
                override fun onSuccess(result: AccessibilityService.ScreenshotResult) {
                    try {
                        shot = result.hardwareBuffer.use { buffer ->
                            // Given up on already, and the next one is using the array.
                            if (mine != turn) null
                            else Bitmap.wrapHardwareBuffer(buffer, result.colorSpace)?.toShot()
                        }
                    } catch (e: RuntimeException) {
                        Log.w(TAG, "Capture could not be read", e)
                    } finally {
                        done.countDown()
                    }
                }

                override fun onFailure(errorCode: Int) = done.countDown()
            })
        done.await(TIMEOUT_MS, TimeUnit.MILLISECONDS)
        return shot
    }

    private fun Bitmap.toShot(): Shot? {
        val readable: Bitmap = copy(Bitmap.Config.ARGB_8888, false) ?: return null
        if (pixels.size != readable.byteCount) pixels = ByteArray(readable.byteCount)
        readable.copyPixelsToBuffer(ByteBuffer.wrap(pixels))
        return Shot(readable.width, readable.height, pixels).also {
            readable.recycle()
            recycle()
        }
    }

    fun tap(x: Int, y: Int) =
        perform(Path().apply { moveTo(x.toFloat(), y.toFloat()) }, TAP_MS, x, y)

    fun swipe(x1: Int, y1: Int, x2: Int, y2: Int, milliseconds: Int) =
        perform(Path().apply {
            moveTo(x1.toFloat(), y1.toFloat())
            lineTo(x2.toFloat(), y2.toFloat())
        }, milliseconds.toLong(), x1, y1)

    /**
     * One tap or swipe. Skipped if the game had to be waited for first: what it
     * was aimed at was seen before the wait, and may be gone. The loop looks again.
     */
    private fun perform(path: Path, milliseconds: Long, x: Int, y: Int) {
        if (isHeld) return waitForTheGame()
        if (send(stroke(path, milliseconds), milliseconds, x, y)) return
        Log.w(TAG, "Tap at $x,$y never arrived, letting go of the stuck finger")
        letGo(x, y)
        if (isHeld) return
        check(send(stroke(path, milliseconds), milliseconds, x, y)) {
            "Tap at $x,$y did not reach the game"
        }
    }

    /** False when Android says it was done and yet nothing was touched. */
    private fun send(gesture: GestureDescription, milliseconds: Long, x: Int, y: Int): Boolean {
        val done = CountDownLatch(1)
        val felt = CountDownLatch(1)
        var completed = false
        touch = felt
        var accepted = false
        // The bubble sits over the game and would take the tap meant for it.
        bubble.letThrough(x, y) {
            accepted = service.dispatchGesture(gesture,
                object : AccessibilityService.GestureResultCallback() {
                    override fun onCompleted(description: GestureDescription) {
                        completed = true
                        done.countDown()
                    }

                    override fun onCancelled(description: GestureDescription) = done.countDown()
                }, null)
            if (accepted) done.await(milliseconds + TIMEOUT_MS, TimeUnit.MILLISECONDS)
        }
        val arrived = felt.await(FELT_MS, TimeUnit.MILLISECONDS)
        touch = null
        check(accepted) { "Tap at $x,$y was refused" }
        // Called off because the player touched the screen at that moment. Theirs wins.
        if (!completed) holdOff(PLAYER_HOLD_MS)
        if (arrived) canFeel = true
        return arrived || !completed || !canFeel
    }

    /**
     * Android 14 and up can be left believing a finger of ours is still down, when
     * a tap is sent while the player is touching. It then drops every later tap and
     * reports each as done. The finger it remembers is the second one, so a
     * two-finger gesture whose second finger lifts last is what releases it.
     */
    private fun letGo(x: Int, y: Int) {
        val spot = Path().apply { moveTo(x.toFloat(), y.toFloat()) }
        val gesture = GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(spot, 0, TAP_MS / 2))
            .addStroke(GestureDescription.StrokeDescription(spot, 0, TAP_MS)).build()
        send(gesture, TAP_MS, x, y)
        Thread.sleep(POLL_MS)
    }

    private fun stroke(path: Path, milliseconds: Long) =
        GestureDescription.Builder()
            .addStroke(GestureDescription.StrokeDescription(path, 0, milliseconds)).build()

    /** Something touched the screen outside the bubble: our own tap, or the player. */
    fun onTouch() {
        touch?.countDown() ?: holdOff(PLAYER_HOLD_MS)
    }

    private companion object {
        const val POLL_MS = 100L
        const val PLAYER_HOLD_MS = 2000L
        const val FELT_MS = 400L
        const val TAG = "OnmyojiTool"
        const val TAP_MS = 60L
        const val TIMEOUT_MS = 3000L
        const val ATTEMPTS = 3
        /** Android 11 allows one a second, later ones three. A little over, for the clock. */
        val INTERVAL_MS = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) 350L else 1020L
    }
}
