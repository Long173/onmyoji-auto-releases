package io.github.long173.onmyojitool

import android.content.Context
import org.json.JSONObject

/** What the player chose, per task, and where they left the bubble. */
class Choices(context: Context) {
    private val store = context.getSharedPreferences("choices", Context.MODE_PRIVATE)

    var lastTask: String
        get() = store.getString("last_task", "") ?: ""
        set(value) = store.edit().putString("last_task", value).apply()

    /** Fractions of the screen, so it survives a rotation or another phone. */
    var bubble: Pair<Float, Float>
        get() = store.getFloat("bubble_x", 0f) to store.getFloat("bubble_y", 0.45f)
        set(value) = store.edit().putFloat("bubble_x", value.first)
            .putFloat("bubble_y", value.second).apply()

    private fun saved(scope: String) =
        JSONObject(store.getString("options_$scope", null) ?: "{}")

    fun get(scope: String, option: Option): Any? =
        saved(scope).opt(option.key) ?: option.default

    fun set(scope: String, key: String, value: Any) =
        store.edit().putString("options_$scope", saved(scope).put(key, value).toString()).apply()

    /** The app-wide answers with the task's own over them. Python fills the rest. */
    fun forTask(id: String): JSONObject {
        val all = saved(SHARED)
        val own = saved(id)
        own.keys().forEach { all.put(it, own.get(it)) }
        return all
    }

    companion object {
        const val SHARED = "shared"
    }
}
