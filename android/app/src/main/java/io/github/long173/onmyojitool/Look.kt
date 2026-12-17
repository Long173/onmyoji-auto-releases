package io.github.long173.onmyojitool

import android.content.Context
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.LinearLayout
import android.widget.TextView

/** The PC app's look (src/theme.py): dark ground, brass accent, three typefaces. */
object Look {
    val PAGE = Color.parseColor("#100f0e")
    val WINDOW = Color.parseColor("#171614")
    val CARD = Color.parseColor("#1c1a18")
    val HOVER = Color.parseColor("#24211d")
    val DIVIDER = Color.parseColor("#2a2723")
    val CONTROL = Color.parseColor("#3a352e")
    val TEXT = Color.parseColor("#edeae3")
    val TEXT_SECONDARY = Color.parseColor("#b8b2aa")
    val TEXT_MUTED = Color.parseColor("#96908a")
    val ACCENT = Color.parseColor("#c9a15c")
    val ACCENT_FILL = Color.parseColor("#29c9a15c")
    val DANGER = Color.parseColor("#d08a7a")
    val ERROR = Color.parseColor("#b4564a")
    val SUCCESS = Color.parseColor("#8a9a7b")

    private val faces = HashMap<String, Typeface>()

    private fun face(context: Context, file: String) =
        faces.getOrPut(file) { Typeface.createFromAsset(context.assets, file) }

    fun display(context: Context) = face(context, "CormorantGaramond-600.ttf")
    fun body(context: Context) = face(context, "Lora-400.ttf")
    fun strong(context: Context) = face(context, "Lora-600.ttf")
    fun mono(context: Context) = face(context, "IBMPlexMono-500.ttf")
}

fun Context.dp(value: Number): Int =
    Math.round(value.toFloat() * resources.displayMetrics.density)

fun rounded(fill: Int, radius: Int, stroke: Int = 0, width: Int = 0) = GradientDrawable().apply {
    setColor(fill)
    cornerRadius = radius.toFloat()
    if (width > 0) setStroke(width, stroke)
}

fun pressable(shape: GradientDrawable) =
    RippleDrawable(ColorStateList.valueOf(Color.parseColor("#33c9a15c")), shape, null)

fun Context.label(text: CharSequence, size: Float, color: Int, face: Typeface = Look.body(this)) =
    TextView(this).apply {
        this.text = text
        textSize = size
        setTextColor(color)
        typeface = face
        includeFontPadding = false
    }

fun Context.column(build: LinearLayout.() -> Unit = {}) = LinearLayout(this).apply {
    orientation = LinearLayout.VERTICAL
    build()
}

fun Context.row(build: LinearLayout.() -> Unit = {}) = LinearLayout(this).apply {
    orientation = LinearLayout.HORIZONTAL
    gravity = Gravity.CENTER_VERTICAL
    build()
}

fun ViewGroup.add(
    view: View, width: Int = ViewGroup.LayoutParams.WRAP_CONTENT,
    height: Int = ViewGroup.LayoutParams.WRAP_CONTENT, weight: Float = 0f,
    top: Int = 0, start: Int = 0,
): View {
    addView(view, LinearLayout.LayoutParams(width, height, weight).apply {
        topMargin = context.dp(top)
        marginStart = context.dp(start)
    })
    return view
}

const val FILL = ViewGroup.LayoutParams.MATCH_PARENT

/** A button with a hairline border; filled when it is the one thing to do next. */
fun Context.button(text: String, filled: Boolean, onClick: () -> Unit) =
    label(text, 14f, if (filled) Look.PAGE else Look.ACCENT, Look.strong(this)).apply {
        gravity = Gravity.CENTER
        minHeight = dp(44)
        setPadding(dp(20), 0, dp(20), 0)
        background = pressable(
            if (filled) rounded(Look.ACCENT, dp(4))
            else rounded(Color.TRANSPARENT, dp(4), Look.ACCENT, dp(1)))
        setOnClickListener { onClick() }
    }
