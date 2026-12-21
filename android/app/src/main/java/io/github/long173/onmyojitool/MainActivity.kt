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
        steps.add(label(Lang.t("Bản Android ", "Android version ") + BuildConfig.VERSION_NAME, 13f,
            Look.TEXT_MUTED), top = 4)
        permissionStep(on)
        gameStep(on)
        step("3", Lang.t("Chạm bong bóng", "Tap the bubble"), Lang.t(
            "Chạm để mở bảng tác vụ. Giữ để dừng, hoặc chạy lại tác vụ vừa rồi. Kéo để dời chỗ.",
            "Tap to open the task panel. Hold to stop, or to run the last task again. Drag to move it."))
    }

    private fun permissionStep(on: Boolean) {
        if (on) return step("1", Lang.t("Đã bật quyền Trợ năng", "Accessibility is on"),
            Lang.t("Bong bóng đã sẵn sàng.", "The bubble is ready."))
        if (isSwitchedOn()) return step("1",
            Lang.t("Tắt rồi bật lại quyền Trợ năng", "Turn Accessibility off and on again"),
            Lang.t("Công tắc đang bật nhưng Android đã ngắt tool, thường là sau khi app bị buộc " +
                "dừng. Tắt rồi bật lại là chạy.",
                "The switch is on but Android has cut the tool off, usually after the app was " +
                "force-stopped. Turn it off and on again and it works."),
            OPEN_ACCESSIBILITY, filled = true) {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }
        step("1", Lang.t("Bật quyền Trợ năng", "Turn on Accessibility"),
            Lang.t("Tìm Onmyoji Tool trong danh sách rồi gạt công tắc. Quyền này để tool nhìn màn " +
                "hình game và bấm thay bạn. Tool không có quyền dùng mạng nên không gửi gì " +
                "ra ngoài.",
                "Find Onmyoji Tool in the list and flip its switch. It lets the tool see the " +
                "game screen and tap for you. The tool has no network permission, so nothing " +
                "leaves the phone."),
            OPEN_ACCESSIBILITY, filled = true) {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }
        // From Android 13, an app installed from a file has that switch greyed out.
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU)
            step("", Lang.t("Công tắc bị mờ, không gạt được?", "Switch greyed out?"),
                Lang.t("Mở Thông tin ứng dụng, bấm dấu ba chấm góc trên, cho phép chế độ cài đặt bị " +
                    "hạn chế, rồi quay lại bước 1.",
                    "Open App info, tap the three dots at the top, allow restricted settings, " +
                    "then come back to step 1."),
                Lang.t("Mở Thông tin ứng dụng", "Open App info")) {
                startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                    Uri.fromParts("package", packageName, null)))
            }
    }

    /** The switch can stay on after Android has let go of the service. */
    private fun isSwitchedOn() = Settings.Secure.getString(
        contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES,
    ).orEmpty().split(':').any { it.startsWith("$packageName/") }

    private fun gameStep(on: Boolean) {
        val title = Lang.t("Mở game", "Open the game")
        val game = game() ?: return step("2", title,
            Lang.t("Không thấy Onmyoji trên máy này.", "Onmyoji is not on this phone."))
        step("2", title, Lang.t("Vào sẵn màn hình của tác vụ, ví dụ bảng Phá kết giới.",
            "Go to the task's screen, for example the Realm Raid board."),
            Lang.t("Mở Onmyoji", "Open Onmyoji"), filled = on) { startActivity(game) }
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

    private companion object {
        val OPEN_ACCESSIBILITY = Lang.t("Mở cài đặt Trợ năng", "Open Accessibility settings")
    }
}
