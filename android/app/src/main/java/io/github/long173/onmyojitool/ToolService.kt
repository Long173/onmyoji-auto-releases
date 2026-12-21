package io.github.long173.onmyojitool

import android.accessibilityservice.AccessibilityService
import android.annotation.SuppressLint
import android.content.Intent
import android.content.res.Configuration
import android.graphics.Color
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import android.widget.FrameLayout

/** Lives as long as the switch in Accessibility is on, and holds it all together. */
class ToolService : AccessibilityService(), Panel.Host {
    private val main = Handler(Looper.getMainLooper())
    private lateinit var choices: Choices
    private lateinit var bubble: Bubble
    private lateinit var panel: Panel
    private lateinit var screen: Screen
    private var status = Status()
    private var starting = false
    private var catcher: View? = null
    private var anchor: View? = null

    private val tick = object : Runnable {
        override fun run() {
            Engine.status(::onStatus)
            main.postDelayed(this, TICK_MS)
        }
    }

    override fun onServiceConnected() {
        choices = Choices(this)
        bubble = Bubble(this, choices, ::onBubbleTap, ::onBubbleHold) { screen.onTouch() }
        panel = Panel(this, choices, this)
        screen = Screen(this, bubble)
        isOn = true
        dropAnchor()
        bubble.show()
        Engine.load(this) { error ->
            if (error != null) bubble.say(Lang.t("Không khởi động được: ", "Could not start: ") + error)
        }
    }

    override fun onUnbind(intent: Intent?): Boolean {
        isOn = false
        main.removeCallbacksAndMessages(null)
        if (::screen.isInitialized) {
            screen.cancel()
            if (Engine.isReady) Engine.stop()
            dropCatcher()
            panel.close()
            bubble.hide()
        }
        anchor?.let { getSystemService(WindowManager::class.java).removeView(it) }
        anchor = null
        return super.onUnbind(intent)
    }

    /**
     * One clear pixel that stays up for as long as the switch is on. Xiaomi freezes
     * every app with nothing on the screen the moment a game starts, and a frozen
     * tool never hears that the game is there to show the bubble over.
     */
    private fun dropAnchor() {
        if (anchor != null) return
        anchor = View(this).also {
            getSystemService(WindowManager::class.java).addView(
                it, overlay(1, 1, WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE))
        }
    }

    override fun onInterrupt() = Unit

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        if (!::panel.isInitialized) return
        panel.close()
        bubble.onScreenChanged()
    }

    /** Which app is in front decides whether the bubble shows and a task may act. */
    override fun onAccessibilityEvent(event: AccessibilityEvent) {
        val owner = event.packageName?.toString() ?: return
        val window = event.className?.toString() ?: return
        // Our own overlays report here too, under a plain view's name.
        if (owner == packageName && !window.startsWith("$CODE.")) return
        // The shade, a banner or the volume bar, over the game. Nothing says when it
        // is gone, so hands off for a few seconds.
        if (owner == "com.android.systemui") return screen.holdOff(SYSTEM_HOLD_MS)
        // Something small floating over whatever is in front: Xiaomi's game sidebar,
        // a keyboard, a chat head. An app coming forward reports its activity's own
        // class; these report the framework's. The game is still there, so only wait.
        if (window.startsWith("android.")) return screen.holdOff(SYSTEM_HOLD_MS)
        val game = owner.startsWith(GAME_PACKAGE) || window == "$CODE.FakeGameActivity"
        screen.gameInFront = game
        if (game || owner == packageName) {
            bubble.show()
        } else {
            dropCatcher()
            panel.close()
            bubble.hide()
        }
        pauseIfNeeded()
    }

    private fun pauseIfNeeded() {
        if (status.running) Engine.setPaused(screen.covered || !screen.gameInFront)
    }

    private fun onBubbleTap() {
        if (!Engine.isReady) return bubble.say(Lang.t("Đang khởi động, đợi vài giây.", "Starting up, wait a few seconds."))
        screen.covered = true
        pauseIfNeeded()
        panel.open(status)
    }

    /** The quick way: stop what runs, or start what ran last. */
    private fun onBubbleHold() {
        if (status.running) {
            stop()
            return bubble.say(Lang.t("Đang dừng", "Stopping"))
        }
        val last = Engine.tasks.firstOrNull { it.id == choices.lastTask } ?: return onBubbleTap()
        bubble.say(Lang.t("Bắt đầu ", "Starting ") + last.name)
        start(last)
    }

    override fun onPanelClosed() {
        // A moment for the panel to leave the screen before it is photographed.
        main.postDelayed({
            if (!panel.isOpen) {
                screen.covered = false
                pauseIfNeeded()
            }
        }, CLEAR_MS)
    }

    override fun start(task: Task) {
        if (starting) return
        panel.close()
        if (!screen.gameInFront) return bubble.say(Lang.t("Mở game trước, rồi bấm Bắt đầu.", "Open the game first, then press Start."))
        starting = true
        main.postDelayed({
            Engine.start(task.id, choices.forTask(task.id), screen) { error ->
                starting = false
                onStarted(error)
            }
        }, CLEAR_MS + 100)
    }

    private fun onStarted(error: String) {
        if (error.isNotEmpty()) {
            bubble.set(Mood.FAILED, null)
            return bubble.say(error)
        }
        main.removeCallbacks(tick)
        // It is running as far as we know: one that ends before the first look at
        // it still has an ending to tell.
        status = Status(running = true)
        tick.run()
    }

    override fun stop() {
        screen.cancel()
        Engine.stop()
    }

    private fun onStatus(now: Status) {
        val ended = status.running && !now.running
        status = now
        val task = Engine.tasks.firstOrNull { it.id == now.task }
        val count = now.progress.takeIf { task?.progress?.isNotEmpty() == true }
        if (now.running) bubble.set(Mood.BUSY, count)
        if (ended) {
            main.removeCallbacks(tick)
            bubble.set(when (now.outcome) {
                "error" -> Mood.FAILED
                "finished" -> Mood.DONE
                else -> Mood.IDLE
            }, count)
            bubble.say(now.message.ifEmpty { Lang.t("Đã dừng", "Stopped") })
        }
        if (now.notice.isNotEmpty()) bubble.say(now.notice)
        panel.update(now)
    }

    /** Clears the screen for one touch on the game, and keeps where it landed. */
    @SuppressLint("ClickableViewAccessibility")
    override fun pickPoint(onPicked: (String) -> Unit) {
        panel.close()
        val windows = getSystemService(WindowManager::class.java)
        val area = windows.maximumWindowMetrics.bounds
        val sheet = FrameLayout(this).apply {
            setBackgroundColor(Color.parseColor("#26c9a15c"))
            addView(label(Lang.t("Chạm vào chỗ muốn tool nhấn", "Touch where the tool should press"), 15f, Look.TEXT).apply {
                background = rounded(Look.WINDOW, dp(4), Look.ACCENT, dp(1))
                setPadding(dp(18), dp(12), dp(18), dp(12))
            }, FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.WRAP_CONTENT,
                Gravity.TOP or Gravity.CENTER_HORIZONTAL,
            ).apply { topMargin = dp(24) })
        }
        sheet.setOnTouchListener { _, event ->
            if (event.actionMasked == MotionEvent.ACTION_UP) {
                dropCatcher()
                Engine.referencePoint(
                    event.rawX.toInt(), event.rawY.toInt(), area.width(), area.height(),
                ) {
                    onPicked(it)
                    onBubbleTap()
                }
            }
            true
        }
        windows.addView(sheet, overlay(FILL, FILL))
        catcher = sheet
    }

    private fun dropCatcher() {
        catcher?.let { getSystemService(WindowManager::class.java).removeView(it) }
        catcher = null
    }

    companion object {
        /** Whether the switch is on. The setup screen shows it. */
        var isOn = false
            private set
        const val GAME_PACKAGE = "com.netease.onmyoji"
        private const val CODE = "io.github.long173.onmyojitool"
        private const val TICK_MS = 1000L
        private const val CLEAR_MS = 350L
        private const val SYSTEM_HOLD_MS = 5000L
    }
}
