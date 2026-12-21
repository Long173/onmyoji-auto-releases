package io.github.long173.onmyojitool

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.Color
import android.os.Handler
import android.os.Looper
import android.text.TextUtils
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

/**
 * What the bubble opens: the tasks down one side, the chosen one's options on
 * the other, and one button. The options are drawn from the PC app's registry.
 *
 * It covers the game, so nothing runs while it is open, and starting closes it.
 */
class Panel(
    private val context: Context, private val choices: Choices, private val host: Host,
) {
    interface Host {
        fun start(task: Task)
        fun stop()
        fun pickPoint(onPicked: (String) -> Unit)
        fun onPanelClosed()
    }

    private val windows = context.getSystemService(WindowManager::class.java)
    private val main = Handler(Looper.getMainLooper())
    private var root: View? = null
    private var status = Status()
    private var chosen = ""
    private var notesOpen = false

    private lateinit var list: LinearLayout
    private lateinit var detail: LinearLayout
    private lateinit var figures: TextView
    private lateinit var action: FrameLayout

    val isOpen get() = root != null

    fun open(now: Status) {
        if (isOpen) return
        status = now
        notesOpen = false
        chosen = now.task.takeIf { now.running }
            ?: choices.lastTask.takeIf { id -> Engine.tasks.any { it.id == id } }
            ?: Engine.tasks.first().id

        val area = windows.maximumWindowMetrics.bounds
        val margin = context.dp(16)
        val card = build()
        val scrim = FrameLayout(context).apply {
            setBackgroundColor(Color.parseColor("#8c000000"))
            setOnClickListener { close() }
            addView(card, FrameLayout.LayoutParams(
                minOf(context.dp(600), area.width() - 2 * margin),
                minOf(context.dp(380), area.height() - 2 * margin), Gravity.CENTER))
        }
        windows.addView(scrim, overlay(FILL, FILL))
        root = scrim
        card.alpha = 0f
        card.scaleX = 0.96f
        card.scaleY = 0.96f
        card.animate().alpha(1f).scaleX(1f).scaleY(1f).setDuration(140).start()
        redraw()
    }

    fun close() {
        val view = root ?: return
        root = null
        windows.removeView(view)
        host.onPanelClosed()
    }

    fun update(now: Status) {
        val changed = now.running != status.running || now.outcome != status.outcome
        status = now
        if (!isOpen) return
        if (changed) redraw() else drawFigures()
    }

    private fun build() = context.row {
        isClickable = true       // a press on the card is not a press outside it
        gravity = Gravity.TOP
        background = rounded(Look.WINDOW, context.dp(8), Look.CONTROL, context.dp(1))
        clipToOutline = true
        add(buildList(), context.dp(176), FILL)
        add(buildDetail(), 0, FILL, 1f)
    }

    private fun buildList() = context.column {
        setBackgroundColor(Look.PAGE)
        setPadding(0, context.dp(14), 0, context.dp(6))
        add(context.label("Onmyoji Tool", 19f, Look.TEXT, Look.display(context)).apply {
            setPadding(context.dp(16), 0, context.dp(8), context.dp(10))
        })
        list = context.column()
        add(ScrollView(context).apply {
            isVerticalScrollBarEnabled = false
            addView(list)
        }, FILL, 0, 1f)
    }

    private fun buildDetail() = context.column {
        detail = context.column {
            setPadding(context.dp(20), context.dp(16), context.dp(20), context.dp(16))
        }
        add(ScrollView(context).apply { addView(detail) }, FILL, 0, 1f)
        add(View(context).apply { setBackgroundColor(Look.DIVIDER) }, FILL, context.dp(1))
        add(context.row {
            setPadding(context.dp(20), context.dp(10), context.dp(12), context.dp(10))
            figures = context.label("", 13f, Look.TEXT_SECONDARY).apply {
                maxLines = 3
                ellipsize = TextUtils.TruncateAt.END
                setLineSpacing(context.dp(2).toFloat(), 1f)
            }
            add(figures, 0, weight = 1f)
            action = FrameLayout(context)
            add(action, context.dp(128), start = 12)
        }, FILL)
    }

    private fun redraw() {
        drawList()
        drawDetail()
        drawFigures()
        drawAction()
    }

    private fun drawAction() {
        action.removeAllViews()
        val task = task() ?: return
        val button = if (status.running) {
            context.button(Lang.t("Dừng", "Stop"), false) { host.stop() }.apply {
                setTextColor(Look.DANGER)
                background = pressable(
                    rounded(Color.TRANSPARENT, context.dp(4), Look.ERROR, context.dp(1)))
            }
        } else {
            context.button(Lang.t("Bắt đầu", "Start"), true) {
                choices.lastTask = task.id
                host.start(task)
            }
        }
        action.addView(button, FrameLayout.LayoutParams(FILL, context.dp(44)))
    }

    private fun task() = Engine.tasks.firstOrNull { it.id == chosen }

    private fun drawList() {
        list.removeAllViews()
        for (task in Engine.tasks) list.add(taskRow(task), FILL)
    }

    private fun taskRow(task: Task): View {
        val here = task.id == chosen
        val busy = status.running && status.task == task.id
        return context.row {
            minimumHeight = context.dp(42)
            background = pressable(rounded(if (here) Look.HOVER else Color.TRANSPARENT, 0))
            add(View(context).apply {
                setBackgroundColor(if (here) Look.ACCENT else Color.TRANSPARENT)
            }, context.dp(3), context.dp(42))
            add(context.label(task.name, 14f, if (here) Look.TEXT else Look.TEXT_SECONDARY),
                0, weight = 1f, start = 13)
            if (busy) add(View(context).apply {
                background = rounded(Look.ACCENT, context.dp(4))
            }, context.dp(8), context.dp(8))
            setPadding(0, 0, context.dp(12), 0)
            setOnClickListener { choose(task) }
            alpha = if (status.running && !busy) 0.45f else 1f
        }
    }

    private fun choose(task: Task) {
        if (chosen == task.id || status.running) return
        chosen = task.id
        notesOpen = false
        redraw()
    }

    private fun drawDetail() {
        detail.removeAllViews()
        val task = task() ?: return
        detail.add(context.label(task.name, 26f, Look.TEXT, Look.display(context)))
        detail.add(prose(task.summary, Look.TEXT_MUTED), FILL, top = 6)
        for (option in task.fields) drawOption(task.id, option)
        for (option in Engine.shared) drawOption(Choices.SHARED, option)

        val notes = task.fields.filter { it.kind == "note" }
        if (notes.isEmpty()) return
        val heading = if (notesOpen) Lang.t("Ẩn lưu ý", "Hide notes") else Lang.t("Xem lưu ý", "Show notes")
        detail.add(context.label(heading, 13f, Look.ACCENT).apply {
            gravity = Gravity.CENTER_VERTICAL
            minHeight = context.dp(44)
            setOnClickListener {
                notesOpen = !notesOpen
                drawDetail()
            }
        }, top = 6)
        if (notesOpen) for (note in notes)
            detail.add(prose(note.label, Look.TEXT_SECONDARY), FILL, top = 8)
    }

    private fun prose(text: String, color: Int) = context.label(text, 13f, color).apply {
        setLineSpacing(context.dp(3).toFloat(), 1f)
    }

    private fun drawOption(scope: String, option: Option) {
        val value = choices.get(scope, option)
        val control = when (option.kind) {
            "segmented" -> chips(scope, option, value)
            "toggle" -> chips(scope, option.copy(options = listOf("off", "on"),
                labels = listOf(Lang.t("Tắt", "Off"), Lang.t("Bật", "On"))),
                if (value == true) "on" else "off") { it == "on" }
            "number" -> stepper(scope, option, (value as? Number)?.toInt() ?: option.min)
            "dropdown" -> picker(scope, option, value)
            "point" -> pointButton(scope, option, value)
            else -> return           // prose, and a click sequence the panel cannot edit yet
        }
        detail.add(context.row {
            minimumHeight = context.dp(44)
            add(context.label(option.label, 14f, Look.TEXT_SECONDARY), 0, weight = 1f)
            add(control, start = 12)
            if (status.running || isSwitchedOff(scope, option)) {
                alpha = 0.4f
                disable(this)
            }
        }, FILL, top = 8)
    }

    private fun isSwitchedOff(scope: String, option: Option): Boolean {
        val (key, whenIs) = option.disabledBy ?: return false
        val other = task()?.fields?.firstOrNull { it.key == key } ?: return false
        return choices.get(scope, other) == whenIs
    }

    private fun disable(view: View) {
        view.isEnabled = false
        if (view is ViewGroup) for (i in 0 until view.childCount) disable(view.getChildAt(i))
    }

    private fun save(scope: String, option: Option, value: Any) {
        choices.set(scope, option.key, value)
        drawDetail()
    }

    private fun chips(
        scope: String, option: Option, value: Any?, stored: (String) -> Any = { it },
    ) = context.row {
        option.options.forEachIndexed { index, choice ->
            val on = choice == value
            add(context.label(option.labels.getOrElse(index) { choice }, 13f, if (on) Look.ACCENT else Look.TEXT_MUTED).apply {
                gravity = Gravity.CENTER
                minHeight = context.dp(36)
                minWidth = context.dp(48)
                setPadding(context.dp(12), 0, context.dp(12), 0)
                background = pressable(rounded(
                    if (on) Look.ACCENT_FILL else Color.TRANSPARENT, context.dp(4),
                    if (on) Look.ACCENT else Look.CONTROL, context.dp(1)))
                setOnClickListener { save(scope, option, stored(choice)) }
            }, start = if (childCount == 0) 0 else 6)
        }
    }

    private fun stepper(scope: String, option: Option, value: Int): View {
        var now = value
        val shown = context.label("", 14f, Look.TEXT, Look.mono(context)).apply {
            gravity = Gravity.CENTER
            minWidth = context.dp(76)
        }
        fun move(by: Int) {
            now = (now + by).coerceIn(option.min, option.max)
            shown.text = if (option.special.isNotEmpty() && now == option.min) option.special
            else "$now ${option.suffix}".trim()
        }
        move(0)
        return context.row {
            add(holdable("−", { move(-1) }) { choices.set(scope, option.key, now) })
            add(shown)
            add(holdable("+", { move(1) }) { choices.set(scope, option.key, now) })
        }
    }

    private fun square(sign: String) = context.label(sign, 18f, Look.ACCENT, Look.mono(context)).apply {
        gravity = Gravity.CENTER
        width = context.dp(40)
        height = context.dp(36)
        background = pressable(rounded(Color.TRANSPARENT, context.dp(4), Look.CONTROL, context.dp(1)))
    }

    /** Presses once, then runs on for as long as it is held. */
    @SuppressLint("ClickableViewAccessibility")
    private fun holdable(sign: String, change: () -> Unit, done: () -> Unit) = square(sign).apply {
        val again = object : Runnable {
            override fun run() {
                change()
                main.postDelayed(this, 60)
            }
        }
        setOnTouchListener { view, event ->
            if (!view.isEnabled) return@setOnTouchListener false
            when (event.actionMasked) {
                MotionEvent.ACTION_DOWN -> {
                    view.isPressed = true
                    change()
                    main.postDelayed(again, 400)
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    view.isPressed = false
                    main.removeCallbacks(again)
                    done()
                }
            }
            true
        }
    }

    private fun picker(scope: String, option: Option, value: Any?) = context.row {
        val at = option.options.indexOf(value).coerceAtLeast(0)
        fun arrow(sign: String, to: Int) = square(sign).apply {
            setOnClickListener {
                save(scope, option, option.options[to.mod(option.options.size)])
            }
        }
        add(arrow("‹", at - 1))
        add(context.label(option.labels.getOrElse(at) { option.options[at] }, 14f, Look.TEXT).apply {
            gravity = Gravity.CENTER
            minWidth = context.dp(100)
        })
        add(arrow("›", at + 1))
    }

    private fun pointButton(scope: String, option: Option, value: Any?): View {
        val text = if (value is String) Lang.t("Đã chọn, bấm để đổi", "Picked, tap to change")
        else Lang.t("Chọn trên màn hình", "Pick on screen")
        return context.label(text, 13f, Look.ACCENT).apply {
            gravity = Gravity.CENTER
            minHeight = context.dp(36)
            setPadding(context.dp(12), 0, context.dp(12), 0)
            background = pressable(
                rounded(Color.TRANSPARENT, context.dp(4), Look.CONTROL, context.dp(1)))
            setOnClickListener {
                choices.lastTask = chosen
                host.pickPoint { choices.set(scope, option.key, it) }
            }
        }
    }

    private fun drawFigures() {
        val task = task() ?: return
        val mine = status.task == task.id
        figures.setTextColor(
            if (mine && status.outcome == "error") Look.DANGER else Look.TEXT_SECONDARY)
        figures.text = when {
            mine && status.running -> {
                val time = "%02d:%02d".format(status.elapsed / 60, status.elapsed % 60)
                val count = if (task.progress.isEmpty()) ""
                else "${status.progress} ${task.progress} · "
                "$count$time\n" + Lang.t("Đang tạm dừng, đóng bảng để chạy tiếp", "Paused, close the panel to carry on")
            }
            mine && status.message.isNotEmpty() -> status.message
            else -> Lang.t("Mở sẵn màn hình của tác vụ trong game rồi bấm Bắt đầu.",
                "Open the task's screen in the game, then press Start.")
        }
    }
}
