// 4.0 phase 3k: secret chats (app.js startSecretChat and secretChatSheet: the key's emojis and picture,
// the self-destruct timer, a new key, the screenshot notice and closing the chat) and exporting a chat
// (chat_export.js: the options, the work as it goes, then share, save or discard it). As
// native/ios/App/TGSecretExport.swift. Plain Kotlin like TGShare.kt: it runs (and is tested) on a desktop
// JVM; TGSecretExportViews.kt draws it.
package org.tgas.nativeui

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import org.json.JSONArray
import org.json.JSONObject

// ---- secret chats

/** What `secret_info` says of a secret chat: what proves its key, and its self-destruct timer. */
data class TGSecretInfo(
    /** Five emojis from the key, as the other phone shows them. */
    val emojis: String = "",
    /** The key's picture: 12 rows of 12 cells, each one of four shades (□ ▤ ▦ ■). */
    val grid: List<String> = emptyList(),
    val hex: String = "",
    val state: String = "",
    val layer: Int = 0,
    /** The timer, in seconds (0: off), and the ones the core offers. */
    val ttl: Int = 0,
    val choices: List<Int> = emptyList(),
    /** The other person, for «… the phone of {name}». */
    val userName: String = "",
) {
    /** The emojis spaced out, or a lock while there are none (app.js). */
    val shownEmojis: String get() = emojis.split(" ").filter { it.isNotEmpty() }.joinToString("  ").ifEmpty { "🔒" }

    /** The timer's choices with the current one among them, in order. */
    val timers: List<Int> get() = (choices + ttl).distinct().sorted()

    companion object {
        fun from(value: Any?): TGSecretInfo? {
            val item = value as? JSONObject ?: return null
            fun text(key: String) = if (item.isNull(key)) "" else item.optString(key)
            fun numbers(rows: JSONArray?) = (0 until (rows?.length() ?: 0)).map { rows!!.optInt(it) }
            val grid = item.optJSONArray("grid")
            return TGSecretInfo(
                emojis = text("emojis"),
                grid = (0 until (grid?.length() ?: 0)).map { grid!!.optString(it) }.filter { it.isNotEmpty() },
                hex = text("hex"), state = text("state"), layer = item.optInt("layer"), ttl = item.optInt("ttl"),
                choices = numbers(item.optJSONArray("ttl_choices")), userName = text("user_name"),
            )
        }

        /** The shade of a cell of the key's picture (app.js secretKeyGrid), as 0xRRGGBB. */
        val SHADES = mapOf('□' to 0xFFFFFF, '▤' to 0xD5E6F3, '▦' to 0x2D5775, '■' to 0x2F99C9)

        /**
         * The timer as app.js ttlLabel says it: how many of the biggest unit (week, day, hour, minute or
         * second) that divides it; null when it is off («Desactivado»). The screen words it in its language.
         */
        fun unit(seconds: Int): Pair<Int, String>? {
            if (seconds <= 0) return null
            val (size, unit) = listOf(604800 to "week", 86400 to "day", 3600 to "hour", 60 to "minute", 1 to "second")
                .first { seconds % it.first == 0 }
            return seconds / size to unit
        }
    }
}

data class TGSecretsState(
    /** The chat whose «Clave de cifrado y autodestrucción» is up, and what the core said of it. */
    val chat: TGChat? = null,
    val info: TGSecretInfo? = null,
    /** A change of the timer, a new key or the notice on its way. */
    val busy: Boolean = false,
    /** The secret chat last closed from its sheet ([endings] counts them): its screens go. */
    val ended: Long? = null,
    val endings: Int = 0,
)

class TGSecrets(private val store: TGStore) {
    private val mutable = MutableStateFlow(TGSecretsState())
    val state: StateFlow<TGSecretsState> = mutable.asStateFlow()
    private val api get() = store.client.api
    private var account: String? = null

    private fun current(owner: String?): Boolean = store.state.value.let { it.account == owner && !it.locked && it.stage == TGStage.READY }

    private fun showing(chat: TGChat): Boolean = mutable.value.chat?.id == chat.id && current(account)

    /** What failed, said once (unless the account changed meanwhile). */
    private fun failed(error: Exception, owner: String?) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        if (current(owner)) {
            store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
            store.play(TGHaptic.ERROR)
        }
    }

    /** «Iniciar chat secreto» with a person: the new chat, to open; null once it has said what failed. */
    suspend fun start(person: TGChat): TGChat? {
        val owner = store.state.value.account ?: return null
        store.showToast(store.t("Iniciando chat secreto..."))
        return try {
            val chat = TGChat.from(api.secretStart(peer = person.id))
            if (!current(owner)) null else chat?.also { store.play(TGHaptic.SUCCESS) }
        } catch (error: Exception) {
            failed(error, owner)
            null
        }
    }

    /** The key's sheet for [chat]: it rises once the core has said what it is (nothing more if it fails). */
    suspend fun show(chat: TGChat) {
        val owner = store.state.value.account ?: return
        try {
            val info = TGSecretInfo.from(api.secretInfo(peer = chat.id)) ?: return
            if (!current(owner)) return
            account = owner
            mutable.update { it.copy(chat = chat, info = info, busy = false) }
        } catch (error: Exception) {
            failed(error, owner)
        }
    }

    fun dismiss() = mutable.update { it.copy(chat = null, info = null, busy = false) }

    /** Follows the shell: another account, the lock or signing out closes the sheet. */
    fun follow() {
        if (mutable.value.chat != null && !current(account)) dismiss()
    }

    /** The self-destruct timer: the seconds the core confirmed (the screen says them), or null when it failed. */
    suspend fun timer(seconds: Int): Int? {
        val chat = mutable.value.chat ?: return null
        if (mutable.value.busy) return null
        mutable.update { it.copy(busy = true) }
        return try {
            val confirmed = (api.secretTtl(peer = chat.id, seconds = seconds) as? JSONObject)?.optInt("ttl") ?: 0
            if (!showing(chat)) return null
            mutable.update { it.copy(busy = false, info = it.info?.copy(ttl = confirmed)) }
            store.play(TGHaptic.SUCCESS)
            confirmed
        } catch (error: Exception) {
            if (showing(chat)) mutable.update { it.copy(busy = false) }
            failed(error, account)
            null
        }
    }

    /** «Rotar clave ahora (PFS)»: a new key is asked for (the sheet then goes, and says so). */
    suspend fun rekey(): Boolean = act("Rotación de clave solicitada (PFS).") { api.secretRekey(peer = it.id) }

    /** «Enviar aviso de captura de pantalla»: the other phone is told (the sheet then goes, and says so). */
    suspend fun screenshot(): Boolean = act("Enviado.") { api.secretScreenshot(peer = it.id) }

    private suspend fun act(notice: String, work: suspend (TGChat) -> Any?): Boolean {
        val chat = mutable.value.chat ?: return false
        if (mutable.value.busy) return false
        mutable.update { it.copy(busy = true) }
        return try {
            work(chat)
            if (!showing(chat)) return false
            mutable.update { it.copy(busy = false) }
            store.showToast(store.t(notice))
            store.play(TGHaptic.SUCCESS)
            true
        } catch (error: Exception) {
            if (showing(chat)) mutable.update { it.copy(busy = false) }
            failed(error, account)
            false
        }
    }

    /** A secret chat was closed from its sheet (TGChats.leave did it): its screens go too. */
    fun ended(peer: Long) = mutable.update { it.copy(chat = null, info = null, busy = false, ended = peer, endings = it.endings + 1) }
}

/**
 * A tool of a chat's menus (app.js chatTools, phase 3k): its words, whether it is about a secret chat, its
 * picture in «Moderno» ([symbol]: lock, share, background or translate), whether it is on, and its work.
 */
internal class TGChatTool(val label: String, val secret: Boolean, val symbol: String, val checked: Boolean = false,
                          val work: suspend () -> Unit) {
    fun menuId(chat: TGChat) = when (symbol) {
        "phone" -> "call"
        "bell" -> "notifications"
        "lock" -> if (chat.kind == "secret") "secret_key" else "start_secret"
        "share" -> "export"
        "window" -> "new_window"
        "background" -> "wallpaper"
        else -> symbol
    }

    /** In «Clásico» the secret chat's items start with the lock and one that is on with a tick (as app.js);
     *  «Moderno» draws them. */
    fun title(modern: Boolean): String = when {
        modern -> label
        secret -> "🔒 $label"
        checked -> "✓ $label"
        else -> label
    }
}

/**
 * Phase 3n's «Notifications», «Iniciar chat secreto» with a person (the new chat then opens with [openChat]), a secret chat's «Clave de
 * cifrado y autodestrucción», «Exportar chat» for any chat that is not secret, phase 3l's «Fondo del chat» and,
 * inside the chat ([inChat]), «Traducción automática (Premium)».
 */
internal fun TGStore.chatTools(chat: TGChat, inChat: Boolean = false, openChat: (TGChat) -> Unit): List<TGChatTool> {
    val open = conversation.state.value
    val translating = open.peer == chat.id && open.translate != null
    val dial = calls.dials(chat)
    return listOfNotNull(
        // Phase 3s: «Call», «Video call» and «Conference call» with a person, a group's or channel's «Group call».
        TGChatTool(t("Call"), false, "phone") { calls.start(chat.id, video = false) }.takeIf { dial },
        TGChatTool(t("Video call"), false, "video") { calls.start(chat.id, video = true) }.takeIf { dial },
        TGChatTool(t("Conference call"), false, "conference") { calls.groupAct("conference", peer = chat.id) }
            .takeIf { dial && calls.state.value.groupAvailable },
        TGChatTool(t("Group call"), false, "group_call") { calls.openGroup(chat) }.takeIf { calls.gathers(chat) },
        // Phase 3n: Telegram's notification settings of this chat (app.js chatNotifications).
        TGChatTool(t("Notifications"), false, "bell") { notifications.chat(chat.id, chat.name) },
        TGChatTool(t("Iniciar chat secreto"), true, "lock") { secrets.start(chat)?.let(openChat) }.takeIf { chat.kind == "user" && !chat.isSelf },
        TGChatTool(t("Clave de cifrado y autodestrucción"), true, "lock") { secrets.show(chat) }.takeIf { chat.kind == "secret" },
        TGChatTool(t("Exportar chat"), false, "share") { exports.open(chat) }.takeIf { chat.kind != "secret" },
        TGChatTool(t("Open chat in new window"), false, "window") { windows.open(chat) },
        TGChatTool(t("Chat background"), false, "background") { wallpapers.open(chat) },
        TGChatTool(t("Automatic translation (Premium)"), false, "translate", checked = translating) {
            conversation.toggleTranslation(open)
        }.takeIf { inChat && chat.kind != "secret" && open.peer == chat.id && conversation.offersTranslation },
    )
}

// ---- exporting a chat

/** An export as the core reports it (chat_export.py's view, and the `chat_export` event). */
data class TGExportJob(
    val id: String,
    val peer: Long,
    val account: String,
    /** working, ready, cancelled or error. */
    val state: String,
    val revision: Int = 0,
    val messages: Int = 0,
    val files: Int = 0,
    val bytes: Long = 0,
    val skipped: Int = 0,
    /** What failed: the core's code and the catalogue's key that says it. */
    val error: String? = null,
    val errorLabel: String? = null,
    val retryAfter: Int = 0,
    /** «own»: in a public chat only the account's own messages go. */
    val scope: String? = null,
) {
    val working: Boolean get() = state == "working"
    val ready: Boolean get() = state == "ready"

    /** The sheet's line (chat_export.js update): what went so far, «Cancelado», or what failed. */
    fun status(t: (String) -> String): String {
        val line = when (state) {
            "error" -> t(errorLabel ?: "No disponible") + " (" + (error ?: "") + ")" + if (retryAfter > 0) " · $retryAfter s" else ""
            "cancelled" -> t("Cancelado")
            else -> listOf(t("Mensajes") + " " + messages, t("Archivos") + " " + files, TGDownload.size(bytes),
                t("Omitidos") + " " + skipped).joinToString(" · ")
        }
        return if (scope == "own") line + " · " + t("En los chats públicos solo se exportan tus mensajes.") else line
    }

    companion object {
        fun from(value: Any?): TGExportJob? {
            val item = value as? JSONObject ?: return null
            fun text(key: String) = if (item.isNull(key) || !item.has(key)) null else item.optString(key)
            return TGExportJob(
                id = text("id") ?: return null, peer = item.optLong("peer"), account = text("account") ?: "",
                state = text("state") ?: "", revision = item.optInt("revision"),
                messages = item.optInt("messages"), files = item.optInt("files"), bytes = item.optLong("bytes"),
                skipped = item.optInt("skipped"), error = text("error"), errorLabel = text("error_label"),
                retryAfter = item.optInt("retry_after"), scope = text("scope"),
            )
        }
    }
}

/** The formats the core writes (chat_export.js): HTML, JSON or both. */
val TG_EXPORT_FORMATS = listOf("html" to "HTML", "json" to "JSON", "both" to "HTML + JSON")

data class TGExportState(
    /** The chat being exported (the sheet shows while there is one) and its name, as the core says it. */
    val peer: Long? = null,
    val name: String = "",
    /** The companion that asked for it (Apple Watch, Apple TV), when one did (app.js: chatExporter.companion). */
    val source: String? = null,
    /** Its export, once started (or one that was already going). */
    val job: TGExportJob? = null,
    /** Starting, cancelling, discarding or opening. */
    val busy: Boolean = false,
)

class TGExports(private val store: TGStore) {
    private val openSerial = java.util.concurrent.atomic.AtomicLong()
    private val mutable = MutableStateFlow(TGExportState())
    val state: StateFlow<TGExportState> = mutable.asStateFlow()
    private val api get() = store.client.api
    private var account: String? = null

    private fun current(owner: String?): Boolean = store.state.value.let { it.account == owner && !it.locked && it.stage == TGStage.READY }

    private fun showing(peer: Long): Boolean = mutable.value.peer == peer && current(account)

    private fun unavailable(error: Exception, owner: String?) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        if (current(owner)) {
            store.showToast(store.t("No disponible"))
            store.play(TGHaptic.ERROR)
        }
    }

    /** A companion requests the confirmation sheet on the unlocked main client. */
    internal suspend fun companion(event: TGEvent, revision: Int) {
        val data = event.data as? JSONObject ?: return
        val owner = data.opt("account") as? String ?: return
        if (store.client.windowAccount != null || !current(owner) || store.state.value.revision != revision ||
            (event.account != null && event.account != owner) || (data.opt("request_id") as? String).isNullOrBlank()) return
        val number = data.opt("peer") as? Number ?: return
        val peer = number.toLong()
        if (peer == 0L || peer !in -9007199254740991L..9007199254740991L || number.toDouble() != peer.toDouble()) return
        val source = when (data.optString("source")) {
            "apple_tv" -> "Apple TV"
            "apple_watch" -> "Apple Watch"
            else -> return
        }
        open(store.chats.state.value.chat(peer) ?: TGChat(peer, peer.toString()), source)
    }

    /** A newer request takes precedence if two export_info replies arrive out of order. */
    suspend fun open(chat: TGChat, source: String? = null) {
        val owner = store.state.value.account ?: return
        val revision = store.state.value.revision
        if (!current(owner) || chat.kind == "secret") return
        val request = openSerial.incrementAndGet()
        try {
            val info = api.exportInfo(peer = chat.id, account = owner) as? JSONObject ?: return
            if (request != openSerial.get() || !current(owner) || store.state.value.revision != revision ||
                info.optString("account") != owner || info.optLong("peer") != chat.id) return
            account = owner
            val name = info.optString("name").ifEmpty { chat.name }
            mutable.value = TGExportState(peer = chat.id, name = name, source = source,
                job = TGExportJob.from(info.opt("job")))
        } catch (error: Exception) {
            if (request == openSerial.get() && store.state.value.revision == revision) unavailable(error, owner)
        }
    }

    /** The sheet goes; an export still working keeps going in the core (it shows again from «Exportar chat»). */
    fun close() {
        openSerial.incrementAndGet()
        mutable.value = TGExportState()
    }

    /** Follows the shell: another account, the lock or signing out closes the sheet. */
    fun follow() {
        if (mutable.value.peer != null && !current(account)) close()
    }

    /**
     * Starts it: [format] (html, json or both), with the media of up to [maxMiB] MiB each when [media]. False
     * when the size is not a whole number from 1 to 4096 (nothing is asked then) or it failed.
     */
    suspend fun start(format: String, media: Boolean, maxMiB: Int?): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        if (old.busy || old.job != null) return false
        val limit = if (media) maxMiB ?: return false else 20
        if (limit !in 1..4096 || TG_EXPORT_FORMATS.none { it.first == format }) return false
        mutable.update { it.copy(busy = true) }
        return try {
            val job = TGExportJob.from(api.exportStart(peer = peer, account = account, format = format, includeMedia = media,
                maxFileBytes = limit * 1048576L))
            if (!showing(peer)) return false
            mutable.update { it.copy(busy = false) }
            // 5.1: an answer without its export left the sheet busy, every button off, until it was closed.
            if (job == null) {
                store.showToast(store.t("No disponible"))
                store.play(TGHaptic.ERROR)
                return false
            }
            adopt(job)
            // What it did while the answer travelled. 5.1: if only this fails, the export started all the same
            // (the `chat_export` event keeps it up to date): it is not said to be unavailable.
            try {
                TGExportJob.from(api.exportStatus(peer = peer, account = account, id = job.id))?.let { if (showing(peer)) adopt(it) }
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
            }
            true
        } catch (error: Exception) {
            if (showing(peer)) mutable.update { it.copy(busy = false) }
            unavailable(error, account)
            false
        }
    }

    /** The core's word on an export: kept if it is this sheet's, and not older than what it shows. */
    private fun adopt(job: TGExportJob) = mutable.update { old ->
        val shown = old.job
        if (old.peer != job.peer || job.account != account || (shown != null && (shown.id != job.id || shown.revision > job.revision))) old
        else old.copy(job = job)
    }

    /** The `chat_export` event: how the export goes. */
    fun update(value: Any?) {
        val job = TGExportJob.from(value) ?: return
        if (mutable.value.peer == null || !current(account)) return
        adopt(job)
    }

    suspend fun cancel(): Boolean = run("cancel") { peer, job ->
        TGExportJob.from(api.exportCancel(peer = peer, account = account, id = job.id))?.let(::adopt)
    }

    /** «Descartar»: the file goes (the sheet then closes). */
    suspend fun discard(): Boolean = run("discard") { peer, job -> api.exportDiscard(peer = peer, account = account, id = job.id) }

    /**
     * «Compartir» (the system's share sheet) or, on Android, «Guardar como…» ([choose]). When nothing opened,
     * the reason is said: «Cancelado», or that it could not be opened.
     */
    suspend fun share(choose: Boolean = false): Boolean = run("open") { peer, job ->
        val result = api.exportOpen(peer = peer, account = account, id = job.id, action = if (choose) "choose" else "share") as? JSONObject
        if (showing(peer) && result?.optBoolean("opened") != true) {
            store.showToast(store.t(if (result?.optBoolean("cancelled") == true) "Cancelado"
                else "No se pudo abrir el archivo. Puedes guardarlo o compartirlo."))
        }
    }

    private suspend fun run(name: String, work: suspend (Long, TGExportJob) -> Unit): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        val job = old.job ?: return false
        if (old.busy || (name == "open" && !job.ready)) return false
        mutable.update { it.copy(busy = true) }
        return try {
            work(peer, job)
            if (mutable.value.peer == peer) mutable.update { it.copy(busy = false) }
            true
        } catch (error: Exception) {
            if (mutable.value.peer == peer) mutable.update { it.copy(busy = false) }
            unavailable(error, account)
            false
        }
    }
}
