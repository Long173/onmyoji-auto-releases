package io.github.long173.onmyojitool

import android.content.Context
import android.os.Handler
import android.os.Looper
import android.util.Log
import com.chaquo.python.PyObject
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.Executors

data class Option(
    val key: String, val kind: String, val label: String, val options: List<String>,
    /** What each of [options] reads as on screen; the option itself is what is kept. */
    val labels: List<String>, val default: Any?, val min: Int, val max: Int, val suffix: String, val special: String,
    val disabledBy: Pair<String, Any>?,
)

data class Task(
    val id: String, val name: String, val summary: String, val progress: String,
    val fields: List<Option>,
)

data class Status(
    val running: Boolean = false, val task: String = "", val progress: Int = 0,
    val elapsed: Int = 0, val outcome: String = "", val message: String = "",
    val notice: String = "",
)

/**
 * The PC app's task loops, running in Python inside this process.
 *
 * Every call goes through one background thread: importing OpenCV takes seconds
 * and a capture can hold a lock, and neither may freeze the bubble.
 */
object Engine {
    private const val TAG = "OnmyojiTool"
    private val worker = Executors.newSingleThreadExecutor { Thread(it, "Engine") }
    private val main = Handler(Looper.getMainLooper())
    private lateinit var bridge: PyObject

    var tasks: List<Task> = emptyList()
        private set
    var shared: List<Option> = emptyList()
        private set
    val isReady get() = tasks.isNotEmpty()

    fun load(context: Context, onDone: (error: String?) -> Unit) {
        val app = context.applicationContext
        call({
            if (!isReady) {
                if (!Python.isStarted()) Python.start(AndroidPlatform(app))
                bridge = Python.getInstance().getModule("mobile_bridge")
                bridge.callAttr("setup", (app.getExternalFilesDir(null) ?: app.filesDir).path, Lang.code)
                val all = JSONObject(bridge.callAttr("describe").toString())
                shared = all.getJSONArray("shared").objects().map(::option)
                tasks = all.getJSONArray("tasks").objects().map { task ->
                    Task(task.getString("id"), task.getString("name"), task.getString("summary"),
                        task.getString("progress"),
                        task.getJSONArray("fields").objects().map(::option))
                }
            }
            null
        }, onFailure = { onDone(it) }) { onDone(null) }
    }

    fun start(task: String, options: JSONObject, screen: Screen, onDone: (error: String) -> Unit) =
        call({
            // Here, not on the caller's thread: a stop still under way must end first.
            screen.reopen()
            bridge.callAttr("start", task, options.toString(), screen).toString()
        },
            onFailure = onDone, onDone)

    fun stop() = call({ bridge.callAttr("stop"); null }) {}

    fun setPaused(paused: Boolean) = call({ bridge.callAttr("set_paused", paused); null }) {}

    fun status(onDone: (Status) -> Unit) = call({
        val now = JSONObject(bridge.callAttr("status").toString())
        Status(now.getBoolean("running"), now.getString("task"), now.getInt("progress"),
            now.getInt("elapsed"), now.getString("outcome"), now.getString("message"),
            now.getString("notice"))
    }) { it?.let(onDone) }

    fun referencePoint(x: Int, y: Int, width: Int, height: Int, onDone: (String) -> Unit) =
        call({ bridge.callAttr("reference_point", x, y, width, height).toString() }) {
            it?.let(onDone)
        }

    private fun <T> call(
        work: () -> T, onFailure: (String) -> Unit = {}, onDone: (T) -> Unit,
    ) = worker.execute {
        val result = runCatching(work)
        main.post {
            result.onSuccess(onDone).onFailure {
                Log.e(TAG, "Python call failed", it)
                onFailure(it.message ?: it.toString())
            }
        }
    }

    private fun option(json: JSONObject): Option {
        val off = json.getJSONArray("disabled_when")
        return Option(json.getString("key"), json.getString("kind"), json.getString("label"),
            json.getJSONArray("options").let { a -> List(a.length()) { a.getString(it) } },
            json.getJSONArray("labels").let { a -> List(a.length()) { a.getString(it) } },
            json.opt("default").takeUnless { it == JSONObject.NULL },
            json.getInt("min"), json.getInt("max"), json.getString("suffix"),
            json.getString("special"),
            if (off.length() == 2) off.getString(0) to off.get(1) else null)
    }

    private fun JSONArray.objects() = List(length()) { getJSONObject(it) }
}
