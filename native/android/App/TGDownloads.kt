// 4.0 phase 3a: downloads, as downloads.js (and native/ios/App/TGDownloads.swift). The core fetches a file
// once and keeps it; this model follows its jobs through the `downloads` event (and the `state` snapshot)
// and opens, saves or shares a finished one. Plain Kotlin like TGChats: it runs (and is tested) on a
// desktop JVM; TGDownloadsViews.kt draws it in both designs.
package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONObject
import java.util.Locale

/** A download of the core (`DownloadJob.snapshot()`). */
data class TGDownload(
    val id: String,
    val account: String,
    val peer: Long = 0,
    val messageId: Long = 0,
    val name: String = "",
    val state: String = "queued",
    val bytes: Long = 0,
    val total: Long? = null,
    val percent: Int? = null,
    val error: String? = null,
    val attempt: Any? = null,
    val revision: Long = 0,
    val startedRevision: Long = 0,
    val action: String? = null,
) {
    /** Still coming (the indicator shows these). */
    val coming: Boolean get() = state in setOf("queued", "downloading", "cancelling")

    /** A bar while it is not finished. */
    val showsProgress: Boolean get() = state in setOf("queued", "downloading", "pausing", "paused")

    /** What it is doing, as the panel says it (downloads.js labels): a catalogue key. */
    val stateKey: String get() {
        if (state == "opening") {
            if (action == "save" || action == "save_gallery") return "Guardando…"
            if (action == "share") return "Preparando para compartir…"
        }
        return LABELS[state] ?: "En cola"
    }

    /** «1,2 MB / 3 MB · 40%», or only what has arrived when the size is unknown. */
    val amount: String get() {
        val have = size(bytes)
        val total = total ?: return have
        return have + " / " + size(total) + (percent?.let { " · $it%" } ?: "")
    }

    /** The catalogue key of what went wrong, or null. */
    val errorKey: String? get() = error?.let { ERRORS[it] ?: ERRORS.getValue("unexpected") }

    /** A photo or a video, which can also go to the gallery. */
    val galleryMedia: Boolean get() = galleryName(name)

    companion object {
        val LABELS = mapOf("queued" to "En cola", "downloading" to "Descargando…", "pausing" to "Pausando…",
            "paused" to "Pausada", "ready" to "Descarga completada", "failed" to "Descarga fallida",
            "cancelling" to "Cancelando…", "cancelled" to "Descarga cancelada", "opening" to "Abriendo…")
        val ERRORS = mapOf(
            "permission" to "Este archivo está protegido o la cuenta ya no está disponible.",
            "timeout" to "La descarga se interrumpió por falta de respuesta. Puedes reintentarla.",
            "network" to "La descarga se interrumpió. Comprueba la conexión y vuelve a intentarlo.",
            "storage_full" to "No hay espacio suficiente para guardar el archivo.",
            "rate_limited" to "Telegram ha limitado temporalmente las descargas. Espera antes de volver a intentarlo.",
            "unavailable" to "El archivo ya no está disponible.",
            "unexpected" to "No se pudo completar la descarga. Puedes reintentarla.",
            "open_failed" to "No se pudo abrir el archivo. Puedes guardarlo o compartirlo.",
        )

        fun galleryName(name: String?): Boolean = (name ?: "").substringAfterLast('.', "").lowercase() in
            setOf("jpg", "jpeg", "png", "webp", "gif", "heic", "mp4", "mov", "m4v", "webm", "mkv")

        /** Bytes as the system's file sizes read: «48 KB», «2,4 MB». */
        fun size(bytes: Long): String {
            if (bytes < 1000) return "$bytes B"
            val units = listOf("KB", "MB", "GB", "TB")
            var value = bytes / 1000.0
            var unit = 0
            while (value >= 1000 && unit < units.size - 1) { value /= 1000; unit++ }
            val digits = if (value < 10 && unit > 0) 1 else 0
            return String.format(Locale.getDefault(), "%.${digits}f %s", value, units[unit])
        }

        fun from(value: Any?): TGDownload? {
            val item = value as? JSONObject ?: return null
            if (!item.has("id") || !item.has("account")) return null
            fun long(key: String) = if (item.isNull(key) || !item.has(key)) null else item.optLong(key)
            fun text(key: String) = if (item.isNull(key) || !item.has(key)) null else item.optString(key)
            return TGDownload(
                id = item.optString("id"),
                account = item.optString("account"),
                peer = item.optLong("peer"),
                messageId = item.optLong("message_id"),
                name = text("name").orEmpty(),
                state = text("state") ?: "queued",
                bytes = maxOf(0L, item.optLong("bytes")),
                total = long("total")?.takeIf { it > 0 },
                percent = long("percent")?.toInt(),
                error = text("error"),
                attempt = item.opt("attempt").takeUnless { it == JSONObject.NULL },
                revision = item.optLong("revision"),
                startedRevision = item.optLong("started_revision"),
                action = text("action"),
            )
        }
    }
}

data class TGDownloadsState(
    /** Newest first, as the core lists them. */
    val items: List<TGDownload> = emptyList(),
    /** The panel is open. */
    val showing: Boolean = false,
    /** A line over the list: what failed. */
    val notice: String? = null,
) {
    /** The newest download still on its way, for the indicator. */
    val latest: TGDownload? get() = items.filter { it.coming }.maxByOrNull { it.startedRevision }

    /** The one for a message, if there is one. */
    fun item(peer: Long, message: Long): TGDownload? = items.firstOrNull { it.peer == peer && it.messageId == message }
}

/** The downloads of the active account. Everything is dropped when the account, the stage or the lock changes. */
class TGDownloads(private val store: TGStore, private val scope: CoroutineScope) {
    private val mutable = MutableStateFlow(TGDownloadsState())
    val state: StateFlow<TGDownloadsState> = mutable.asStateFlow()
    private val api get() = store.client.api
    private val lock = Any()
    private var owner: String? = null
    private var ownerRevision = -1
    private var revision = -1L
    /** What to do with a download once it is ready (open, save, share). */
    private data class Waiting(val attempt: Any?, val action: String)
    private val pending = mutableMapOf<String, Waiting>()

    private fun context(): Boolean = store.state.value.let { !it.locked && it.stage == TGStage.READY && it.account != null }
    private fun revisionNow() = store.state.value.revision

    /** Another account, the lock or signing out: nothing of the previous one stays. */
    fun follow() {
        val shell = store.state.value
        synchronized(lock) {
            if (owner == shell.account && ownerRevision == shell.revision && context()) return
            pending.clear()
            revision = -1
            owner = shell.account
            ownerRevision = shell.revision
            mutable.value = TGDownloadsState()
        }
    }

    /** The `downloads` event or the `state` snapshot: every job of the account, with a revision. */
    fun update(payload: Any?) {
        follow()
        val data = payload as? JSONObject ?: return
        val list = data.optJSONArray("items") ?: return
        if (!context()) return
        val ready = synchronized(lock) {
            if (data.optString("account") != owner) return
            val incoming = data.optLong("revision")
            if (incoming < revision) return
            revision = incoming
            val known = mutable.value.items.associateBy { it.id }
            val items = (0 until list.length()).mapNotNull { TGDownload.from(list.opt(it)) }.filter { it.account == owner }
                .map { item -> known[item.id]?.takeIf { it.revision > item.revision } ?: item }  // an answer can be newer
            pending.keys.retainAll(items.map { it.id }.toSet())
            mutable.update { it.copy(items = items) }
            settle()
        }
        ready.forEach { (item, action) -> scope.launch { open(item, action) } }
    }

    private fun accept(item: TGDownload) {
        if (item.account != owner) return
        mutable.update { state ->
            val index = state.items.indexOfFirst { it.id == item.id }
            state.copy(items = when {
                index < 0 -> listOf(item) + state.items
                state.items[index].revision <= item.revision -> state.items.toMutableList().also { it[index] = item }
                else -> state.items
            })
        }
        revision = maxOf(revision, item.revision)
    }

    /** Ready downloads that have an action waiting (downloads.js draw()); the caller runs them. */
    private fun settle(): List<Pair<TGDownload, String>> =
        mutable.value.items.mapNotNull { item ->
            val waiting = pending[item.id] ?: return@mapNotNull null
            if (waiting.attempt == item.attempt && item.state in setOf("queued", "downloading")) return@mapNotNull null
            pending.remove(item.id)
            if (waiting.attempt == item.attempt && item.state == "ready") item to waiting.action else null
        }

    /** The panel, with the latest state. */
    fun show() {
        follow()
        if (!context()) return
        mutable.update { it.copy(showing = true) }
        scope.launch { refresh() }
    }

    fun hide() = mutable.update { it.copy(showing = false) }

    suspend fun refresh() {
        if (!context()) return
        val account = owner ?: return
        val started = revisionNow()
        try {
            val answer = api.downloadStatus(account = account)
            if (started != revisionNow()) return
            mutable.update { it.copy(notice = null) }
            update(answer)
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (started == revisionNow()) mutable.update { it.copy(notice = store.t("No se pudo consultar la descarga. Vuelve a intentarlo.")) }
        }
    }

    /**
     * Fetches a message's file (once) and then opens, saves or shares it. [panel]: show the panel
     * meanwhile, as the web does; the viewer shows the progress itself.
     */
    suspend fun start(peer: Long, message: TGMessage, action: String = "file", panel: Boolean = true) {
        if (message.protected || store.chats.state.value.chat(peer)?.protected == true) return
        follow()
        if (!context()) return
        val account = owner ?: return
        if (panel) mutable.update { it.copy(showing = true) }
        val started = revisionNow()
        try {
            val answer = message.filename?.let { api.downloadStart(peer = peer, id = message.id, account = account, name = it) }
                ?: api.downloadStart(peer = peer, id = message.id, account = account)
            if (started != revisionNow()) return
            val item = TGDownload.from(answer)?.takeIf { it.account == account } ?: return
            val ready = synchronized(lock) {
                accept(item)
                val live = mutable.value.items.firstOrNull { it.id == item.id }
                if (live != null && live.attempt == item.attempt && live.state in setOf("queued", "downloading", "ready"))
                    pending[item.id] = Waiting(item.attempt, action)
                settle()
            }
            mutable.update { it.copy(notice = null) }
            ready.forEach { (job, next) -> scope.launch { open(job, next) } }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (started != revisionNow()) return
            val text = store.t("No se pudo iniciar la descarga. Comprueba la conexión y vuelve a intentarlo.")
            if (panel) mutable.update { it.copy(notice = text) } else store.showToast(text)
            store.play(TGHaptic.ERROR)
        }
    }

    /** pause, resume, cancel, retry, dismiss or delete. */
    suspend fun control(item: TGDownload, action: String) {
        if (!context() || owner != item.account || store.state.value.account != item.account || ownerRevision != revisionNow()) return
        val account = item.account
        if (state.value.items.none { it.id == item.id && it.attempt == item.attempt }) return
        synchronized(lock) { pending.remove(item.id) }
        val started = revisionNow()
        val attempt = item.attempt ?: Unset
        try {
            val answer = when (action) {
                "pause" -> api.downloadPause(id = item.id, account = account, attempt = attempt)
                "resume" -> api.downloadResume(id = item.id, account = account, attempt = attempt)
                "cancel" -> api.downloadCancel(id = item.id, account = account, attempt = attempt)
                "retry" -> api.downloadRetry(id = item.id, account = account, attempt = attempt)
                "delete" -> api.downloadDelete(id = item.id, account = account, attempt = attempt)
                else -> api.downloadDismiss(id = item.id, account = account, attempt = attempt)
            }
            if (started != revisionNow()) return
            if (action == "delete" || action == "dismiss") {
                mutable.update { state -> state.copy(items = state.items.filter { it.id != item.id }) }
            } else {
                TGDownload.from(answer)?.let { fresh -> synchronized(lock) { accept(fresh) } }
            }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (started == revisionNow()) failed()
        }
    }

    /** file (open with the system), save, save_gallery or share a finished download. */
    suspend fun open(item: TGDownload, action: String) {
        if (!context() || owner != item.account || store.state.value.account != item.account || ownerRevision != revisionNow()) return
        val account = item.account
        if (state.value.items.none { it.id == item.id && it.attempt == item.attempt && it.state == "ready" }) return
        val started = revisionNow()
        try {
            val answer = api.downloadOpen(id = item.id, action = action, account = account, attempt = item.attempt ?: Unset) as? JSONObject ?: JSONObject()
            if (started != revisionNow()) return
            if (answer.optBoolean("cancelled")) return  // the system's picker was closed
            when {
                !answer.optBoolean("opened") -> say(store.t(TGDownload.ERRORS.getValue("open_failed")))
                action == "save_gallery" -> { say(store.t("Guardado en la galería.")); store.play(TGHaptic.SUCCESS) }
                action == "save" -> { say(store.t("Archivo guardado.")); store.play(TGHaptic.SUCCESS) }
            }
            refresh()
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (started == revisionNow()) failed()
        }
    }

    private fun failed() {
        say(store.t("No se pudo completar esta acción. Vuelve a intentarlo."))
        store.play(TGHaptic.ERROR)
    }

    /** In the panel when it is open, as a toast otherwise. */
    private fun say(text: String) {
        if (mutable.value.showing) mutable.update { it.copy(notice = text) } else store.showToast(text)
    }
}
