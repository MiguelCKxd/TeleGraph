package org.tgas.nativeui

import android.app.Activity
import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.ShortcutInfo
import android.content.pm.ShortcutManager
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.drawable.Icon
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.SystemClock
import android.util.AtomicFile
import android.view.View
import android.view.WindowManager
import android.widget.RemoteViews
import java.io.File
import java.io.IOException
import java.lang.ref.WeakReference
import java.util.UUID
import java.util.concurrent.Executors
import org.json.JSONArray
import org.json.JSONObject

/**
 * Local icon library shared by the Kotlin and web designs. A launcher receives the rendered icon,
 * its visible label and an opaque random id. Neither the account key nor the editing source leave
 * the app. Independent from the "telegraph-home" shortcut used by the app-name preference.
 */
object TGHomeIcons {
    data class Entry(
        val id: String = "",
        val name: String = "TeleGraph",
        val account: String = "",
        val method: String = "auto",
        val badge: Boolean = false,
        val badgeColor: Int = 0xffef4459.toInt(),
        val adaptive: Boolean = false,
        val options: String = ""
    ) {
        fun useShortcut(widgetPlaced: Boolean, shortcutsAvailable: Boolean): Boolean = method == "shortcut" ||
            method == "auto" && !badge && name.isNotBlank() && !widgetPlaced && shortcutsAvailable

        fun target(accounts: List<Account>, ageMs: Long): String? = when {
            ageMs !in 0L..600_000L -> null
            account.isEmpty() -> "__last__"
            accounts.any { it.key == account } -> account
            else -> null
        }
    }

    data class Account(val key: String, val name: String, val unread: Int, val active: Boolean)

    private const val PREFIX = "telegraph-icon:"
    internal const val PIN = "org.tgas.home.PIN"
    internal const val OPEN = "org.tgas.home.OPEN"
    private val worker = Executors.newSingleThreadExecutor()
    private val files = Any()
    @Volatile private var initialized = false
    @Volatile private var blocked = true
    @Volatile private var roster = emptyList<Account>()
    @Volatile private var translations = "{}"
    @Volatile private var night = false
    @Volatile private var tint = 0xff2288ff.toInt()
    @Volatile private var editor = WeakReference<Activity>(null)
    @Volatile private var listener: Runnable? = null
    private var shown: Runnable? = null
    private var hidden: Runnable? = null
    private var visible = false
    private var pending: Pair<String, Long>? = null
    private var tappedWidget: Pair<Int, Long>? = null

    fun accounts() = if (blocked) emptyList() else roster
    fun language() = translations
    fun dark() = night
    fun accent() = tint
    fun locked() = blocked

    @JvmStatic fun openEditor(context: Context): Boolean {
        if (blocked) return false
        return try {
            val intent = Intent(context, TGIconEditorActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP)
            if (context !is Activity) intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(intent)
            true
        } catch (_: RuntimeException) { false }
    }

    fun observeLock(activity: Activity) {
        activity.window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        editor = WeakReference(activity)
        if (blocked) activity.finish()
    }

    @JvmStatic fun setVisibilityListener(shown: Runnable, hidden: Runnable) {
        this.shown = shown
        this.hidden = hidden
        if (visible) shown.run()
    }

    fun visibility(value: Boolean) {
        if (visible == value) return
        visible = value
        (if (value) shown else hidden)?.run()
    }

    /** Counts, names and the unlocked state are process-local. A cold widget never trusts old counts. */
    @JvmStatic fun sync(context: Context, accountsJson: String, locked: Boolean, language: String, dark: Boolean, accent: Int) {
        val next = if (locked) emptyList() else runCatching {
            val a = JSONArray(accountsJson)
            List(a.length()) { i ->
                val row = a.getJSONObject(i)
                Account(row.getString("key"), row.getString("name"), row.optInt("unread").coerceAtLeast(0),
                    row.optBoolean("active"))
            }.filter { it.key.isNotBlank() }.distinctBy { it.key }
        }.getOrDefault(emptyList())
        translations = language
        night = dark
        tint = accent
        // The launcher may have kept a previous process’s counter, including on a locked start.
        val changed = !initialized || next != roster || blocked != locked
        initialized = true
        if (locked) {
            blocked = true
            editor.get()?.let { activity -> activity.runOnUiThread { activity.finish() } }
        }
        roster = next
        blocked = locked
        if (changed) refresh(context.applicationContext)
    }

    @JvmStatic fun setListener(listener: Runnable?) { this.listener = listener }

    /** Only the private routing activity calls this. The target is resolved on unlock, not on tap. */
    internal fun tapped(id: String?, widget: Int = -1) {
        synchronized(files) {
            val now = SystemClock.elapsedRealtime()
            pending = id?.takeIf(::valid)?.let { it to now }
            tappedWidget = if (widget > 0 && id.isNullOrEmpty()) widget to now else null
        }
        if (!id.isNullOrEmpty()) runCatching { listener?.run() }
    }

    @JvmStatic fun takePending(context: Context): String? = synchronized(files) {
        if (blocked) return null
        val (id, whenTapped) = pending ?: return null
        pending = null
        val row = read(context)?.optJSONObject(id) ?: return null
        model(row, id).target(roster, SystemClock.elapsedRealtime() - whenTapped)
    }

    /** Invalidate the stored mapping before the core can reuse a logged-out session slot. */
    @JvmStatic fun forget(context: Context, account: String) {
        val app = context.applicationContext
        synchronized(files) {
            roster = roster.filterNot { account.isEmpty() || it.key == account }
            val data = read(app) ?: return
            val deleted = entries(data).filter { account.isEmpty() || it.account == account }
            if (deleted.isEmpty()) return
            val images = deleted.mapNotNull { data.optJSONObject(it.id) }
            deleted.forEach { data.remove(it.id) }
            if (!write(app, data)) return
            worker.execute {
                images.forEach { discard(app, it) }
                deactivate(app, deleted.map { it.id })
            }
        }
    }

    /** Android disables a shortcut whose launcher alias was disabled. Rebind only our own photos. */
    @JvmStatic fun rebind(context: Context) {
        val app = context.applicationContext
        worker.execute {
            if (Build.VERSION.SDK_INT < 26) return@execute
            runCatching {
                val manager = app.getSystemService(ShortcutManager::class.java) ?: return@execute
                val pinned = manager.pinnedShortcuts.filter { it.id.startsWith(PREFIX) }
                if (pinned.isEmpty()) return@execute
                val alias = alias(app) ?: return@execute
                val ids = synchronized(files) { entries(read(app)).map { PREFIX + it.id }.toSet() }
                val ours = pinned.filter { it.id in ids }
                if (ours.isEmpty()) return@execute
                if (manager.updateShortcuts(ours.map { ShortcutInfo.Builder(app, it.id).setActivity(alias).build() })) {
                    manager.enableShortcuts(ours.map { it.id })
                }
            }
        }
    }

    // One atomic manifest points to complete PNG pairs. A failed write never replaces a good pair.
    private fun directory(context: Context) = File(context.noBackupFilesDir, "home-icons")
    private fun index(context: Context) = AtomicFile(File(directory(context), "icons.json"))
    private fun valid(id: String) = runCatching { UUID.fromString(id).toString() == id }.getOrDefault(false)
    private fun read(context: Context): JSONObject? {
        val file = index(context)
        // Android 7–10 move the old index to a .bak file until the new write succeeds.
        if (!file.baseFile.exists() && !File(file.baseFile.path + ".bak").exists()) return JSONObject()
        return try { JSONObject(String(file.readFully(), Charsets.UTF_8)) } catch (_: Exception) { null }
    }

    private fun write(context: Context, data: JSONObject): Boolean {
        val file = index(context)
        return try {
            directory(context).mkdirs()
            val out = file.startWrite()
            try {
                out.write(data.toString().toByteArray(Charsets.UTF_8))
                file.finishWrite(out)
                true
            } catch (_: Exception) {
                file.failWrite(out)
                false
            }
        } catch (_: Exception) { false }
    }

    private fun model(row: JSONObject, id: String) = Entry(id, row.optString("name"), row.optString("account"),
        row.optString("method", "auto"), row.optBoolean("badge"), row.optInt("badgeColor", 0xffef4459.toInt()),
        row.optBoolean("adaptive"), row.optString("options"))
    private fun entries(data: JSONObject?) = data?.keys()?.asSequence()?.filter(::valid)?.mapNotNull { id ->
        data.optJSONObject(id)?.let { model(it, id) }
    }?.toList().orEmpty()

    fun list(context: Context): List<Entry> = synchronized(files) {
        if (blocked) emptyList() else entries(read(context))
    }

    private fun png(context: Context, generation: String, source: Boolean) =
        File(directory(context), generation + if (source) "-source.png" else ".png")

    private fun discard(context: Context, row: JSONObject) {
        val generation = row.optString("image").takeIf(::valid) ?: return
        png(context, generation, false).delete()
        png(context, generation, true).delete()
    }

    private fun store(file: File, image: Bitmap) {
        file.outputStream().buffered().use {
            if (!image.compress(Bitmap.CompressFormat.PNG, 100, it)) throw IOException("PNG")
        }
    }

    private fun decode(context: Context, row: JSONObject, source: Boolean, sample: Int = 1): Bitmap? {
        val generation = row.optString("image").takeIf(::valid) ?: return null
        val file = png(context, generation, source)
        if (!file.isFile) return null
        return BitmapFactory.decodeFile(file.path, BitmapFactory.Options().apply { inSampleSize = sample })
    }

    fun load(context: Context, id: String, source: Boolean = false): Bitmap? {
        if (blocked || !valid(id)) return null
        val row = synchronized(files) { read(context)?.optJSONObject(id) } ?: return null
        return decode(context, row, source)?.takeUnless { blocked }
    }

    private fun component(context: Context) = ComponentName(context, TGHomeWidget::class.java)
    private fun widgetIds(context: Context) = runCatching {
        AppWidgetManager.getInstance(context).getAppWidgetIds(component(context)).toList()
    }.getOrDefault(emptyList())

    private fun canRequestWidget(context: Context) =
        Build.VERSION.SDK_INT >= 26 && AppWidgetManager.getInstance(context).isRequestPinAppWidgetSupported

    fun available(context: Context, method: String): Boolean = try {
        when (method) {
            "shortcut" -> Build.VERSION.SDK_INT >= 26 &&
                context.getSystemService(ShortcutManager::class.java)?.isRequestPinShortcutSupported == true
            "widget" -> canRequestWidget(context) || unbound(context) != null
            "auto" -> available(context, "shortcut") || available(context, "widget")
            "export" -> true
            else -> false
        }
    } catch (_: RuntimeException) { false }

    /** Auto keeps an already placed widget and never drops a custom counter or an empty label. */
    fun usesShortcut(context: Context, entry: Entry): Boolean {
        if (entry.method != "auto") return entry.method == "shortcut"
        val placed = entry.id.isNotEmpty() && widgetIds(context).any { binding(context, it) == entry.id }
        return entry.useShortcut(placed, available(context, "shortcut"))
    }

    private fun unbound(context: Context): Int? {
        val ids = widgetIds(context)
        if (ids.isEmpty()) return null
        val data = synchronized(files) { read(context) } ?: return null
        return ids.firstOrNull { !data.has("widget:$it") }
    }

    /** Call on IO. "requested" means the launcher is asking for consent, not that it was granted. */
    fun save(context: Context, entry: Entry, icon: Bitmap, source: Bitmap? = null, pin: Boolean = true): String {
        if (blocked) return "locked"
        if (entry.id.isNotEmpty() && !valid(entry.id) || entry.method !in listOf("widget", "shortcut", "auto", "export") ||
            entry.options.length > 32768 || entry.name.length > 120 || icon.width !in 1..2048 || icon.height !in 1..2048 ||
            source != null && (source.width > 4096 || source.height > 4096)) return "error"
        val id = entry.id.ifEmpty { UUID.randomUUID().toString() }
        val generation = UUID.randomUUID().toString()
        val row = JSONObject().put("image", generation).put("name", entry.name.trim())
            .put("account", entry.account).put("adaptive", entry.adaptive).put("badge", entry.badge)
            .put("badgeColor", entry.badgeColor).put("method", entry.method).put("options", entry.options)
        val current = model(row, id)
        val app = context.applicationContext
        var committed = false
        try {
            directory(app).mkdirs()
            store(png(app, generation, false), icon)
            if (source != null) store(png(app, generation, true), source)
            synchronized(files) {
                if (blocked) return "locked"
                if (current.account.isNotEmpty() && roster.none { it.key == current.account }) return "error"
                val data = read(app) ?: return "error"
                val old = data.optJSONObject(id)
                if (entry.id.isNotEmpty() && old == null) return "error"
                if (!write(app, data.put(id, row))) return "error"
                committed = true
                if (old != null) discard(app, old)
            }
        } catch (_: Exception) { return "error" }
        finally { if (!committed) discard(app, row) }

        // All existing home items sharing this id must follow edits, even after a method change.
        return try {
            val widgets = widgetIds(app).filter { binding(app, it) == id }
            for (widget in widgets) render(app, widget)
            val manager = if (Build.VERSION.SDK_INT >= 26) app.getSystemService(ShortcutManager::class.java) else null
            val shortcut = manager?.pinnedShortcuts?.any { it.id == PREFIX + id } == true
            if (shortcut && !updateShortcut(app, current, icon)) return "unavailable"
            if (!pin || entry.method == "export") return "saved"
            if (blocked) return "locked"
            val useWidget = !current.useShortcut(widgets.isNotEmpty(), shortcut || available(app, "shortcut"))
            when {
                useWidget && widgets.isNotEmpty() -> "updated"
                useWidget -> requestWidget(app, id)
                shortcut -> "updated"
                Build.VERSION.SDK_INT < 26 || !available(app, "shortcut") || current.name.isEmpty() -> "unavailable"
                manager?.requestPinShortcut(shortcut(app, current, icon), null) == true -> "requested"
                else -> "unavailable"
            }
        } catch (_: RuntimeException) { "unavailable" }
    }

    fun remove(context: Context, id: String): Boolean {
        if (blocked || !valid(id)) return false
        synchronized(files) {
            val data = read(context) ?: return false
            val old = data.optJSONObject(id) ?: return false
            data.remove(id)
            if (!write(context, data)) return false
            discard(context, old)
        }
        deactivate(context, listOf(id))
        return true
    }

    private fun deactivate(context: Context, ids: List<String>) {
        if (Build.VERSION.SDK_INT >= 26) runCatching {
            val manager = context.getSystemService(ShortcutManager::class.java) ?: return@runCatching
            val pinned = manager.pinnedShortcuts.map { it.id }.intersect(ids.map { PREFIX + it }.toSet())
            if (pinned.isNotEmpty()) {
                // A disabled shortcut can stay on the launcher's grid. Ask it to forget the old
                // photo and label too. Removing the cell itself belongs to the home screen.
                runCatching reset@{
                    val alias = alias(context) ?: return@reset
                    val resource = context.packageManager.getActivityInfo(alias, 0).iconResource
                    val icon = if (resource != 0) Icon.createWithResource(context, resource) else
                        Icon.createWithResource("android", android.R.drawable.sym_def_app_icon)
                    manager.updateShortcuts(pinned.map { key ->
                        ShortcutInfo.Builder(context, key).setActivity(alias).setShortLabel("TeleGraph")
                            .setLongLabel("TeleGraph").setIcon(icon).setIntent(open(context, "")).build()
                    })
                }
                manager.disableShortcuts(pinned.toList())
            }
        }
        widgetIds(context).filter { binding(context, it) in ids }.forEach { widget ->
            // Do not assign a removed cell again until the person taps it.
            synchronized(files) {
                val data = read(context) ?: return@forEach
                if (data.optString("widget:$widget") in ids) write(context, data.put("widget:$widget", "removed"))
            }
            render(context, widget)
        }
    }

    private fun open(context: Context, id: String) = Intent(context, TGIconOpenActivity::class.java)
        .setAction(OPEN).putExtra("icon", id)

    private fun alias(context: Context) = context.packageManager.getLaunchIntentForPackage(context.packageName)?.component

    private fun shortcut(context: Context, entry: Entry, image: Bitmap): ShortcutInfo {
        val title = entry.name.ifEmpty { "TeleGraph" }
        val limit = context.getSystemService(ShortcutManager::class.java)?.iconMaxWidth?.coerceIn(48, 384) ?: 144
        val icon = if (entry.adaptive && Build.VERSION.SDK_INT >= 26) {
            // Reserve the outer 18dp on each side of Android's 108dp adaptive icon.
            val size = limit * 3 / 2
            val padded = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
            val d = (size - limit) / 2f
            Canvas(padded).drawBitmap(image, null, RectF(d, d, d + limit, d + limit), Paint(Paint.FILTER_BITMAP_FLAG))
            Icon.createWithAdaptiveBitmap(padded)
        } else Icon.createWithBitmap(Bitmap.createScaledBitmap(image, limit, limit, true))
        return ShortcutInfo.Builder(context, PREFIX + entry.id).setShortLabel(title).setLongLabel(title)
            .setActivity(requireNotNull(alias(context))).setIntent(open(context, entry.id)).setIcon(icon).build()
    }

    private fun updateShortcut(context: Context, entry: Entry, image: Bitmap): Boolean {
        val manager = context.getSystemService(ShortcutManager::class.java) ?: return false
        return manager.updateShortcuts(listOf(shortcut(context, entry, image)))
    }

    // Keep an explicit widgetId -> iconId mapping. requestPinAppWidget may be cancelled,
    // interrupted by process death or confirmed out of order. Never bind a "last requested" id.
    private fun requestWidget(context: Context, id: String): String {
        // A tap on an empty home cell selects that cell. On Android 7 the launcher can only
        // add a widget manually, so use an unassigned cell if the person has already added one.
        val selected = synchronized(files) { tappedWidget.also { tappedWidget = null } }
        if (selected != null && SystemClock.elapsedRealtime() - selected.second in 0L..600_000L &&
            bind(context, selected.first, id)) return "updated"
        if (!canRequestWidget(context)) {
            val widget = unbound(context) ?: return "unavailable"
            return if (bind(context, widget, id)) "updated" else "unavailable"
        }
        val callback = Intent(context, TGHomeWidget::class.java).setAction(PIN)
            .setData(Uri.Builder().scheme("telegraph-widget").authority(context.packageName)
                .appendPath(id).appendPath(UUID.randomUUID().toString()).build())
        // The launcher adds EXTRA_APPWIDGET_ID; only this explicit receiver can be targeted.
        val mutable = if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0
        val success = PendingIntent.getBroadcast(context, 0, callback, PendingIntent.FLAG_ONE_SHOT or mutable)
        val options = Bundle().apply {
            putParcelable(AppWidgetManager.EXTRA_APPWIDGET_PREVIEW, views(context, id))
        }
        if (AppWidgetManager.getInstance(context).requestPinAppWidget(component(context), options, success)) {
            return "requested"
        }
        success.cancel()
        return "unavailable"
    }

    private fun binding(context: Context, widget: Int) = synchronized(files) {
        read(context)?.optString("widget:$widget")?.takeIf(::valid)
    }

    private fun bind(context: Context, widget: Int, id: String?): Boolean {
        if (id != null && widget !in widgetIds(context)) return false
        synchronized(files) {
            val data = read(context) ?: return false
            if (id != null) {
                if (!valid(id) || !data.has(id) || data.optString("widget:$widget").let(::valid)) return false
                data.put("widget:$widget", id)
            } else data.remove("widget:$widget")
            if (!write(context, data)) return false
        }
        if (widget in widgetIds(context)) render(context, widget)
        return true
    }

    private fun views(context: Context, id: String?, widget: Int = -1): RemoteViews {
        val row = synchronized(files) { id?.let { read(context)?.optJSONObject(it) } }
        val entry = if (id == null || row == null) null else model(row, id)
        // The preview and both shipping packages have different R namespaces.
        val layout = context.resources.getIdentifier("tg_home_icon", "layout", context.packageName)
        val views = RemoteViews(context.packageName, layout)
        if (entry != null && row != null) {
            val image = decode(context, row, false, 4)
            if (image != null) {
                val count = if (!entry.badge || blocked) 0 else accounts().firstOrNull {
                    if (entry.account.isEmpty()) it.active else entry.account == it.key
                }?.unread ?: 0
                views.setImageViewBitmap(android.R.id.icon, framed(image, count, entry.badgeColor))
            } else views.setImageViewResource(android.R.id.icon, android.R.drawable.ic_input_add)
            views.setViewVisibility(android.R.id.text1, if (entry.name.isEmpty()) View.INVISIBLE else View.VISIBLE)
            views.setTextViewText(android.R.id.text1, entry.name)
        } else {
            // Hosts may recycle the previous RemoteViews while a pin is being confirmed or removed.
            views.setImageViewResource(android.R.id.icon, android.R.drawable.ic_input_add)
            views.setViewVisibility(android.R.id.text1, View.VISIBLE)
            views.setTextViewText(android.R.id.text1, "TeleGraph")
        }
        views.setContentDescription(android.R.id.content, entry?.name?.ifEmpty { "TeleGraph" } ?: "TeleGraph")
        if (widget > 0) {
            val key = entry?.id.orEmpty()
            val intent = open(context, key).putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, widget)
                .setData(Uri.fromParts("telegraph-icon", key.ifEmpty { "default" }, null))
            views.setOnClickPendingIntent(android.R.id.content,
                PendingIntent.getActivity(context, widget, intent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE))
        }
        return views
    }

    private fun framed(image: Bitmap, unread: Int, color: Int): Bitmap {
        val size = 192
        val badge = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(badge)
        val brush = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
        // Reserve headroom for the system clip and the counter even with zero unread.
        canvas.drawBitmap(image, null, RectF(21f, 16f, 171f, 166f), brush)
        if (unread <= 0) return badge
        val text = if (unread > 99) "99+" else unread.toString()
        brush.textSize = 39f
        brush.textAlign = Paint.Align.CENTER
        brush.typeface = Typeface.DEFAULT_BOLD
        val bounds = RectF(184f - (brush.measureText(text) + 22f).coerceAtLeast(58f), 4f, 184f, 62f)
        brush.color = color or Color.BLACK
        canvas.drawRoundRect(bounds, 29f, 29f, brush)
        brush.color = if (Color.luminance(brush.color) > 0.18f) Color.BLACK else Color.WHITE
        canvas.drawText(text, bounds.centerX(), bounds.centerY() - (brush.ascent() + brush.descent()) / 2f, brush)
        return badge
    }

    private fun render(context: Context, widget: Int) {
        runCatching {
            AppWidgetManager.getInstance(context).updateAppWidget(widget, views(context, binding(context, widget), widget))
        }
    }

    private fun refresh(context: Context) {
        worker.execute {
            val data = synchronized(files) { read(context) } ?: return@execute
            if (data.length() == 0) return@execute
            widgetIds(context).filter { widget ->
                data.optJSONObject(data.optString("widget:$widget"))?.optBoolean("badge") == true
            }.forEach { render(context, it) }
        }
    }

    internal fun widgetEvent(context: Context, event: Intent, finished: () -> Unit) {
        worker.execute {
            try {
                when (event.action) {
                    PIN -> {
                        val uri = event.data ?: return@execute
                        if (uri.scheme != "telegraph-widget" || uri.authority != context.packageName) return@execute
                        val id = uri.pathSegments.firstOrNull() ?: return@execute
                        bind(context, event.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, -1), id)
                    }
                    AppWidgetManager.ACTION_APPWIDGET_DELETED ->
                        bind(context, event.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, -1), null)
                    AppWidgetManager.ACTION_APPWIDGET_UPDATE ->
                        event.getIntArrayExtra(AppWidgetManager.EXTRA_APPWIDGET_IDS)?.forEach { render(context, it) }
                }
            } finally { finished() }
        }
    }
}

/** Android can wake just this receiver. There is no timer, account access or network call. */
class TGHomeWidget : AppWidgetProvider() {
    override fun onReceive(context: Context, intent: Intent) {
        val result = goAsync()
        TGHomeIcons.widgetEvent(context.applicationContext, intent) { result.finish() }
    }
}

/** Separate, non-exported target. There are no public URI handlers for sensitive account routing. */
class TGIconOpenActivity : Activity() {
    override fun onCreate(state: Bundle?) {
        super.onCreate(state)
        try {
            if (intent.action != TGHomeIcons.OPEN) return
            val main = ComponentName(packageName, "org.beeware.android.MainActivity")
            val target = if (runCatching { packageManager.getActivityInfo(main, 0) }.isSuccess)
                Intent.makeMainActivity(main) else packageManager.getLaunchIntentForPackage(packageName) ?: return
            TGHomeIcons.tapped(intent.getStringExtra("icon"), intent.getIntExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, -1))
            startActivity(target.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (_: RuntimeException) { TGHomeIcons.tapped(null) }
        finally { finish() }
    }
}
