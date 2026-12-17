package io.github.long173.onmyojitool

import android.annotation.SuppressLint
import android.app.Activity
import android.graphics.BitmapFactory
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.MotionEvent
import android.view.WindowInsets
import android.widget.ImageView

/**
 * A pretend Area Boss made of the test fixtures, so the whole app can be tried
 * without anybody's account. The second boss is lost once, as happens.
 */
class FakeGameActivity : Activity() {
    private val main = Handler(Looper.getMainLooper())
    private lateinit var picture: ImageView
    private var screen = ""
    private var ultra = false
    private var boss = 0
    private var beaten = emptySet<Int>()
    private var lost = false

    @SuppressLint("ClickableViewAccessibility")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        picture = ImageView(this).apply { scaleType = ImageView.ScaleType.FIT_XY }
        setContentView(picture)
        picture.windowInsetsController?.hide(WindowInsets.Type.systemBars())
        picture.setOnTouchListener { view, event ->
            if (event.actionMasked == MotionEvent.ACTION_DOWN)
                press(event.x * 1122 / view.width, event.y * 633 / view.height)
            true
        }
        show("world_map")
    }

    private fun show(name: String) {
        screen = name
        picture.setImageBitmap(assets.open("$name.png").use(BitmapFactory::decodeStream))
        Log.i(TAG, "screen=$name boss=$boss beaten=$beaten")
    }

    private fun later(milliseconds: Long, then: () -> Unit) {
        main.postDelayed(then, milliseconds)
    }

    private fun press(x: Float, y: Float) {
        Log.i(TAG, "press %.0f,%.0f on %s".format(x, y, screen))
        when (screen) {
            "world_map" -> if (y > 530) show("map")
            "map" -> if (x > 950 && y < 85) show("list")
            "list" -> if (x in 900f..1040f && y > 180) {
                boss = Math.round((y - 231) / 136)
                later(600, ::panel)
            }
            "panel_says_normal", "panel_says_ultra" -> onPanel(x, y)
            "panel_beaten" -> if (x > 1030 && y < 80) show("map")
            "ready" -> if (x > 940 && y > 470) {
                show("battle")
                later(6000, ::result)
            }
            "victory" -> show("reward")
            "failed", "reward" -> {
                show("map")
                later(2500) { if (screen == "map") panel() }
            }
        }
    }

    private fun onPanel(x: Float, y: Float) {
        when {
            x > 1030 && y < 80 -> show("map")
            x in 200f..300f && y in 80f..160f -> {
                ultra = !ultra
                panel()
            }
            x > 980 && y > 490 -> {
                show("battle_round")
                later(1500) { show("ready") }
            }
        }
    }

    private fun panel() = show(when {
        boss in beaten -> "panel_beaten"
        ultra -> "panel_says_normal"
        else -> "panel_says_ultra"
    })

    private fun result() {
        if (boss == 1 && !lost) {
            lost = true
            show("failed")
            return
        }
        beaten = beaten + boss
        show("victory")
    }

    private companion object {
        const val TAG = "FakeGame"
    }
}
