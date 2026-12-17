package io.github.long173.onmyojitool

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.Gravity
import android.widget.LinearLayout
import android.widget.ScrollView

/** Three steps to a bubble on the game. Nothing is run from here. */
class MainActivity : Activity() {
    private lateinit var steps: LinearLayout

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        steps = column { setPadding(dp(24), dp(28), dp(24), dp(28)) }
        setContentView(ScrollView(this).apply {
            setBackgroundColor(Look.PAGE)
            fitsSystemWindows = true
            isFillViewport = true
            addView(steps)
        })
    }

    override fun onResume() {
        super.onResume()
        draw()
    }

    private fun draw() {
        steps.removeAllViews()
        val on = ToolService.isOn
        steps.add(label("Onmyoji Tool", 34f, Look.TEXT, Look.display(this)))
        steps.add(label("Bản Android ${BuildConfig.VERSION_NAME}", 13f,
            Look.TEXT_MUTED), top = 4)
        permissionStep(on)
        gameStep(on)
        step("3", "Chạm bong bóng",
            "Chạm để mở bảng tác vụ. Giữ để dừng, hoặc chạy lại tác vụ vừa rồi. Kéo để dời chỗ.")
    }

    private fun permissionStep(on: Boolean) {
        if (on) return step("1", "Đã bật quyền Trợ năng", "Bong bóng đã sẵn sàng.")
        if (isSwitchedOn()) return step("1", "Tắt rồi bật lại quyền Trợ năng",
            "Công tắc đang bật nhưng Android đã ngắt tool, thường là sau khi app bị buộc " +
                "dừng. Tắt rồi bật lại là chạy.", "Mở cài đặt Trợ năng", filled = true) {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }
        step("1", "Bật quyền Trợ năng",
            "Tìm Onmyoji Tool trong danh sách rồi gạt công tắc. Quyền này để tool nhìn màn " +
                "hình game và bấm thay bạn. Tool không có quyền dùng mạng nên không gửi gì " +
                "ra ngoài.", "Mở cài đặt Trợ năng", filled = true) {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }
        // From Android 13, an app installed from a file has that switch greyed out.
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
            step("", "Công tắc bị mờ, không gạt được?",
                "Mở Thông tin ứng dụng, bấm dấu ba chấm góc trên, cho phép chế độ cài đặt bị " +
                    "hạn chế, rồi quay lại bước 1.", "Mở Thông tin ứng dụng") {
                startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                    Uri.fromParts("package", packageName, null)))
            }
    }

    /** The switch can stay on after Android has let go of the service. */
    private fun isSwitchedOn() = Settings.Secure.getString(
        contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES,
    ).orEmpty().split(':').any { it.startsWith("$packageName/") }

    private fun gameStep(on: Boolean) {
        val game = game() ?: return step("2", "Mở game", "Không thấy Onmyoji trên máy này.")
        step("2", "Mở game", "Vào sẵn màn hình của tác vụ, ví dụ bảng Phá kết giới.",
            "Mở Onmyoji", filled = on) { startActivity(game) }
    }

    private fun step(
        number: String, title: String, text: String, action: String? = null,
        filled: Boolean = false, onClick: () -> Unit = {},
    ) {
        steps.add(row {
            gravity = Gravity.TOP
            add(label(number, 22f, Look.ACCENT, Look.display(context)), dp(32))
            add(column {
                add(label(title, 17f, Look.TEXT, Look.strong(context)))
                add(label(text, 14f, Look.TEXT_SECONDARY).apply {
                    setLineSpacing(dp(4).toFloat(), 1f)
                }, FILL, top = 8)
                if (action != null) add(button(action, filled, onClick), top = 14)
            }, 0, weight = 1f)
        }, FILL, top = 30)
    }

    private fun game(): Intent? {
        val launchers = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        return packageManager.queryIntentActivities(launchers, 0)
            .map { it.activityInfo.packageName }
            .firstOrNull { it.startsWith(ToolService.GAME_PACKAGE) }
            ?.let(packageManager::getLaunchIntentForPackage)
    }
}
