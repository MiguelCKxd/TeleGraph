// 4.0: the native interface's state on Android, fed by the core's `state` snapshot and its /events
// stream, as app.js does with `adopt()` and `EVENTS` (and native/ios/App/TGStore.swift on iOS).
// Screens read [TGStore.state]; only the store calls the core. No Compose here: plain StateFlow,
// so the store also runs (and is tested) on a desktop JVM.
package org.tgas.nativeui

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.Job
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject

/** 5.1: where an account switch made inside the app should land (TGStore.switchKeepingPlace). */
internal data class TGKeptPlace(val account: String, val tab: String, val settingsTab: TGSettingsTab?, val pushed: Boolean,
                                val until: Long)

data class TGAccount(
    val key: String,
    val label: String,
    val alias: String,
    val userId: Long?,
    val current: Boolean,
    val failure: String,
    val emojiStatus: TGEmojiStatus? = null,
    val premium: Boolean = false,
) {
    val title: String get() = alias.ifEmpty { label.ifEmpty { "…" } }

    companion object {
        fun from(value: Any?): TGAccount {
            val item = value as? JSONObject ?: JSONObject()
            return TGAccount(
                key = item.optString("key"),
                label = item.optString("label"),
                alias = item.optString("alias"),
                userId = if (item.has("user_id") && !item.isNull("user_id")) item.optLong("user_id") else null,
                current = item.optBoolean("current"),
                failure = item.optString("failure"),
                emojiStatus = TGEmojiStatus.from(item),
                premium = item.opt("premium") == true,
            )
        }
    }
}

/** The app lock; [delay] is how many seconds in the background before it locks (Core.LOCK_DELAYS). */
data class TGLockInfo(val enabled: Boolean = false, val biometric: Boolean = false, val biometricAvailable: Boolean = false,
                      val delay: Int = 0) {
    companion object {
        fun from(value: Any?): TGLockInfo {
            val item = value as? JSONObject ?: return TGLockInfo()
            return TGLockInfo(item.optBoolean("enabled"), item.optBoolean("biometric"), item.optBoolean("biometric_available"),
                item.optInt("delay"))
        }
    }
}

/** The sign-in steps of the core (`Core.stage`). */
enum class TGStage(val wire: String) {
    LOADING("loading"), PHONE("phone"), CODE("code"), PASSWORD("password"), QR("qr"), SIGNUP("signup"),
    CHOOSE_ACCOUNT("choose_account"), READY("ready"), ERROR("error");

    companion object {
        fun from(value: String?): TGStage = entries.firstOrNull { it.wire == value } ?: ERROR
    }
}

/** Haptic taps the store asks for; the interface plays them (quiet when animations are off). */
enum class TGHaptic { ERROR, SUCCESS }

/** Phase 3w: the weekdays of the lists in the app's language, not the device's (app.js: state.language). */
@Volatile internal var tgDateLocale: java.util.Locale = java.util.Locale.getDefault()

internal fun tgLocaleOf(language: String): java.util.Locale =
    if (language.isEmpty()) java.util.Locale.getDefault() else java.util.Locale.forLanguageTag(language)

data class TGState(
    val stage: TGStage = TGStage.LOADING,
    val locked: Boolean = false,
    val lock: TGLockInfo = TGLockInfo(),
    val accounts: List<TGAccount> = emptyList(),
    val account: String? = null,
    val connection: String = "",
    val coreError: String = "",
    val askAccountAtStartup: Boolean = true,
    /** Settings > Unlimited local pins: pins kept on the device, not in folders. */
    val localPins: Boolean = false,
    /** «Show media in the chat» and «Photo previews»: pictures in the conversation, or placeholders. */
    val inlineMedia: Boolean = true,
    /** Settings > Advanced features turned off (`advanced_features`: polls, contacts, articles, checklists…). */
    val featuresOff: Set<String> = emptySet(),
    /** Phase 3i: «Texto ASCII» (`ascii_text`): messages without their formatting. */
    val animatedEmoji: Boolean = true,
    val asciiText: Boolean = false,
    val showSeconds: Boolean = false,
    val quickReaction: String? = null,
    val rtl: Boolean = false,
    /** The app's language (an app code such as es or zh-Hans), for dates the platform formats. */
    val language: String = "",
    val version: String = "",
    /** The core's `native_look` (palette, type, motion), read by TGTheme. */
    val look: Map<String, Any?> = emptyMap(),
    val qr: List<List<Boolean>>? = null,
    val started: Boolean = false,
    /** 5.1: a reconnection whose new server has not confirmed the owner yet. The screens stay composed under an
     *  opaque, input-blocking cover; before, `started` went false and the whole home (its navigation) was thrown away. */
    val verifying: Boolean = false,
    /** Local startup list only. It never gives the live conversation or menus access to a loading session. */
    val cachedChats: Boolean = false,
    val startupRows: List<TGChat> = emptyList(),
    val startupPeer: Long? = null,
    /** A step that is waiting for the core (sign-in, unlock, account choice). */
    val busy: Boolean = false,
    /** The last failure of an action of this interface, shown under the form. */
    val failure: String? = null,
    val toast: String? = null,
    /** 5.1: bumped with every toast, so the same text twice in a row shows again for its full time (it was cut short). */
    val toastSerial: Int = 0,
    /** Phase 3n: bumped when the texts change language, so the screens draw again. */
    val texts: Int = 0,
    /** Bumped on every account, stage or lock change: answers that arrive later are dropped. */
    val revision: Int = 0,
    val peerPalette: TGPeerPalette = TGPeerPalette(),
    /** A validated transport change invalidates resource addresses, not navigation or account data. */
    internal val resourceKey: Any? = null,
)

/** Public text search follows the owner of this window, including live Premium changes. */
internal val TGState.publicPostsOwner: String?
    get() = account?.takeIf { key ->
        key.isNotBlank() && stage == TGStage.READY && !locked && !verifying &&
            accounts.firstOrNull { it.key == key }?.premium == true
    }

internal fun tgPublicPostPage(page: String) = page == "posts" || page == "post_results" || page == "post_paid"

private val tgToolSpanish = mapOf(
    "Incoming bubble color source" to "Origen del color de las burbujas recibidas",
    "Original Telegram" to "Telegram original",
    "Adapt incoming bubbles to wallpaper" to "Adaptar las burbujas recibidas al fondo",
    "Light themes keep incoming bubbles opaque." to "En los temas claros, las burbujas recibidas se mantienen opacas.",
    "Pattern colors" to "Colores de las siluetas", "Dimming" to "Oscurecimiento",
    "Quote selection" to "Citar selección", "Quote" to "Citar", "Link preview" to "Vista previa del enlace", "Message effects" to "Efectos de mensaje",
    "Search with bot" to "Buscar con el bot", "Caption above" to "Texto encima", "Caption below" to "Texto debajo",
    "Saved GIFs" to "GIF guardados", "Member tags" to "Etiquetas de miembros", "Forum view" to "Vista del foro",
    "Invite links" to "Enlaces de invitación", "Moderation" to "Moderación",
    "Restrict saving content" to "Restringir guardar contenido", "Edit story" to "Editar historia",
    "Close friends" to "Mejores amigos", "Auto-delete messages" to "Autoeliminar mensajes",
)

internal class TGPanelRequest(val account: String, val revision: Int, val page: String, val peer: Long, val topic: Long?,
                              val args: JSONObject, val input: TGComposeInput? = null, val reply: Long? = null)

class TGStore(
    val client: TGClient,
    private val scope: CoroutineScope,
    private val locale: () -> String = { java.util.Locale.getDefault().toLanguageTag() },
    private val haptic: (TGHaptic) -> Unit = {},
) {
    private val mutable = MutableStateFlow(TGState())
    /** 4.2: a chat folder link (t.me/addlist/…) tapped in the app, shown as «Add folder»; null: none. */
    val folderLink = MutableStateFlow<String?>(null)
    /** 4.2: the QR code screen shown over everything (a person's or this account's); null: none. */
    val qrCode = MutableStateFlow<TGQRRequest?>(null)
    /** Only an active Saved Messages pane observes this counter. Never make a request in the event stream. */
    internal val savedRevision = MutableStateFlow(0L)
    internal val gifRevision = MutableStateFlow(0L)
    internal val panel = MutableStateFlow<TGPanelRequest?>(null)

    internal fun openPanel(page: String, peer: Long = 0, topic: Long? = null, args: JSONObject = JSONObject(),
                           input: TGComposeInput? = null, reply: Long? = null) {
        val shell = state.value
        val account = shell.account ?: return
        if (shell.locked || shell.stage != TGStage.READY || panel.value != null) return
        if (tgPublicPostPage(page) && shell.publicPostsOwner != account) return
        panel.value = TGPanelRequest(account, shell.revision, page, peer, topic, args, input, reply)
    }

    internal fun savedChanged(owner: String?) {
        val now = state.value
        if (owner != null && owner == now.account && now.stage == TGStage.READY && !now.locked)
            savedRevision.update { it + 1 }
    }

    /** A Telegram WebView result can close its own session only. */
    internal val miniAppClosed = MutableStateFlow<String?>(null)
    val state: StateFlow<TGState> = mutable.asStateFlow()
    private val api get() = client.api
    @Volatile private var strings: Map<String, String> = emptyMap()
    private var events: Job? = null
    private var resync: Job? = null
    private var startupLoad: Job? = null
    /** 5.1: the native look asked for after a settings or appearance event, apart from the event stream. */
    private var lookLoad: Job? = null
    private var lookText: String? = null
    /** 5.1: an unlock's synchronization, apart from the event stream. */
    private var unlockSync: Job? = null
    /** 5.1: the previous root's flush; this store starts once it is done (TGNativeRoot). */
    internal var startGate: Job? = null
    private var gated: Job? = null

    /** The chat list (phase 2a): follows the account and the lock of this store. */
    val peerPalette: TGPeerPalette get() = state.value.peerPalette
    val chats = TGChats(this, scope)
    val windows = TGWindows(this)
    /** News caches belong to this window. A model must never reuse another window's client. */
    internal val newsByAccount = mutableMapOf<String, TGNews>()

    /** The open chat (phase 2b). */
    val conversation = TGConversation(this, scope)

    /** The downloads of the account (phase 3a). */
    val downloads = TGDownloads(this, scope)

    /** The contacts and the forms that add people or create chats (phase 3b). */
    val contacts = TGContacts(this, scope)
    /** Choosing the chat that receives forwarded messages or contact cards (phase 3c). */
    val sharing = TGSharing(this)
    /** A group with topics: its list of topics and each topic's menu (phase 3e). */
    val forums = TGForums(this, scope)
    /** A secret chat's key and timer, and exporting a chat (phase 3k). */
    val secrets = TGSecrets(this)
    val exports = TGExports(this)
    /** Each chat's background and «Fondo del chat» (phase 3l). */
    val wallpapers = TGWallpapers(this)
    /** Phase 3n: Telegram's notification settings, of every chat and of one. */
    val notifications = TGNotifications(this)
    /** Phase 3s: the call on now, a group's voice chat, and their sheets. */
    val calls = TGCalls(this)
    /** Phase 3w: the notice of a new message while the app is open, and the chat of a tapped notification. */
    val notices = TGNotices(this)

    /** Work that must outlive the screen that asked for it (a sheet that is closing). */
    fun launch(work: suspend () -> Unit) {
        scope.launch { work() }
    }

    /** The same, as a job that can be called off. */
    fun launchJob(work: suspend () -> Unit): Job = scope.launch { work() }

    /** A text of the app's catalogues, by its key (the same keys as the web interface). */
    fun t(key: String): String = strings[key]?.takeUnless { it == key }
        ?: (if (state.value.language.startsWith("es")) tgToolSpanish[key] else null) ?: key

    /** Phase 3w: another app comes to the front (a link, the browser): the core does not lock the app
     *  meanwhile, as app.js keepUnlocked does for its pickers and viewers. */
    fun expectExternal(seconds: Int = 120) = launch { runCatching { api.expectExternal(seconds = seconds) } }

    fun start() {
        // 5.1: the interface is drawn at once; only the store waits for the previous root's flush (TGNativeRoot used
        // to wait before setContent, leaving a transparent view over the unloaded web view).
        startGate?.takeIf { it.isActive }?.let { gate ->
            if (gated?.isActive != true) gated = scope.launch {
                gate.join()
                startGate = null
                start()
            }
            return
        }
        if (events != null) return
        listen()
        resync = scope.launch { synchronize(first = true) }
    }

    /** A new listener takes its snapshot after subscribing, so a lock cannot fall into a gap
     * between the snapshot and the stream. Never wait for the old socket on the UI thread. */
    internal fun reconnect(port: Int, token: String) {
        if (!client.move(port, token, state.value.account) || events == null) return
        events?.cancel()
        startupLoad?.cancel()
        resynchronize(waitForEvents = true)
        listen(reconnecting = true)
    }

    private fun resynchronize(waitForEvents: Boolean = false) {
        resync?.cancel()
        resync = scope.launch {
            // Normally the stream's first event replaces this fallback immediately. A stalled
            // subscription must not prevent the store from learning about a lock or account change.
            if (waitForEvents) delay(500)
            var retry = 1_000L
            while (true) {
                synchronize(first = !state.value.started, reconnecting = true)
                if (!client.awaitingOwner) break
                delay(retry)
                retry = (retry * 2).coerceAtMost(15_000L)
            }
        }
    }

    private fun listen(reconnecting: Boolean = false) {
        val connection = client.connectionKey
        events = scope.launch {
            // A socket can accept the connection and then never answer state. Bound how long
            // unverified content is visible independently of HTTP retries and read timeouts.
            if (reconnecting) this.launch {
                delay(1_000)
                if (connection === client.connectionKey && client.awaitingOwner) unverified()
            }
            client.events(reconnecting).collect { event ->
                // 5.1: one event a model could not read ended the collection, and with it every later event (a lock,
                // a new message, the stage) until the app restarted. It is skipped and the stream goes on.
                if (connection === client.connectionKey) try {
                    receive(event)
                } catch (error: Exception) {
                    if (error is kotlinx.coroutines.CancellationException) throw error
                }
            }
        }
    }

    /** 5.1: content of a server that has not confirmed its owner is covered (TGRoot), not thrown away. */
    private fun unverified() = mutable.update { if (it.started) it.copy(verifying = true) else it }

    fun stop() {
        gated?.cancel()
        resync?.cancel()
        startupLoad?.cancel()
        lookLoad?.cancel()
        unlockSync?.cancel()
        lookText = null
        mutable.update { it.copy(cachedChats = false, startupRows = emptyList(), startupPeer = null) }
        events?.cancel()
        events = null
        windows.stop()
        conversation.close()
        chats.clear()
        notices.clear()
    }

    /** The whole state again: at start, after a reconnection and when the lock opens. */
    suspend fun synchronize(first: Boolean = false, reconnecting: Boolean = false) {
        val connection = client.connectionKey
        repeat(if (first && !reconnecting) 50 else 3) { attempt ->
            try {
                if (connection !== client.connectionKey) return
                val before = state.value
                val snapshot = api.state(locale = locale()) as? JSONObject ?: JSONObject()
                // A stage or lock event overtook the response. Ask for the new state, never reapply the old one.
                if (state.value.revision != before.revision) return@repeat
                adopt(snapshot)
                val current = state.value
                // Retire the previous account before the first suspension. The same account
                // keeps its open conversation, draft, list position and window registrations.
                if (reconnecting) chats.reconnected() else chats.follow()
                conversation.follow()
                if (reconnecting) conversation.reconnected()
                windows.follow(snapshot.optJSONObject("appearance"))
                wallpapers.update(snapshot.opt("appearance"))
                followAccount()
                downloads.update(snapshot.opt("downloads"))
                coroutineScope {
                    if (strings.isEmpty() || first || current.language != before.language) launch { loadStrings() }
                    loadLook()
                }
                if (connection !== client.connectionKey) return
                if (current.revision != state.value.revision) return@repeat
                mutable.update { it.copy(started = true, verifying = false) }
                if (reconnecting) {
                    windows.reconnected()
                    savedChanged(state.value.account)
                }
                // The first successful state after PIN or biometrics can now resolve a pending
                // home icon. route() still rejects locked, secondary or unready sessions.
                launch { notices.route() }
                return
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                if (attempt > 0) delay(200)
            }
        }
        // After repeated failures to verify a new server, fall back to the existing startup
        // screen until a valid snapshot arrives. Never show an unverified owner's chat.
        // 5.1: an app already started keeps its screens under the cover instead of losing them.
        if (connection === client.connectionKey) {
            if (client.awaitingOwner && state.value.started) unverified()
            else mutable.update { it.copy(started = !client.awaitingOwner) }
        }
    }

    private fun followAccount() {
        contacts.follow()
        sharing.follow()
        forums.follow()
        secrets.follow()
        exports.follow()
        wallpapers.follow()
        notifications.follow()
        calls.follow()
    }

    private suspend fun loadStrings() {
        val values = runCatching { api.strings(keys = KEYS, includeWeb = true) as? JSONObject }.getOrNull() ?: return
        strings = values.keys().asSequence().mapNotNull { key -> (values.opt(key) as? String)?.let { key to it } }.toMap()
    }

    internal val translationScope get() = TGTranslationTarget(state.value.look["presentation"]).direction

    private suspend fun loadLook(revision: Int? = null) {
        val look = runCatching { api.nativeLook() as? JSONObject }.getOrNull() ?: return
        // 5.1: toMap() keeps nested JSONObjects, which compare by identity, so every load published an unequal
        // state and recomposed the whole home (and rebuilt TGTheme) for the same look. An unchanged look is skipped.
        val text = look.toString()
        if (text == lookText) return
        if (revision != null && state.value.revision != revision) return
        val previousScope = translationScope
        lookText = text
        mutable.update { it.copy(look = look.toMap()) }
        if (previousScope != translationScope) {
            conversation.translationScopeChanged()
            windows.translationScopeChanged()
        }
    }

    /** 5.1: «settings» and «appearance» awaited the look inside the event stream, so the events after them
     *  arrived late and then in a burst. It is asked for apart; a newer request replaces an older one. */
    private fun refreshLookLater() {
        val revision = state.value.revision
        lookLoad?.cancel()
        lookLoad = scope.launch { loadLook(revision) }
    }

    private fun adopt(snapshot: JSONObject) {
        client.confirmed()
        val before = state.value.account
        val startupRows = state.value.startupRows
        if (snapshot.optBoolean("locked") || (if (snapshot.isNull("account")) null else snapshot.optString("account")) != before) {
            notices.clear()
            qrCode.value = null
            folderLink.value = null
        }
        mutable.update { old ->
            val stage = TGStage.from(snapshot.optString("stage"))
            val locked = snapshot.optBoolean("locked")
            val account = if (snapshot.isNull("account")) null else snapshot.optString("account")
            val error = if (snapshot.isNull("error")) "" else snapshot.optString("error")
            val cached = stage == TGStage.LOADING && snapshot.opt("cached_chats") == true &&
                snapshot.opt("account") is String && !account.isNullOrBlank() && snapshot.opt("locked") == false &&
                error.isBlank() && client.windowAccount == null
            val same = account == old.account && !locked && error.isBlank()
            val changed = stage != old.stage || locked != old.locked || account != old.account || cached != old.cachedChats
            val settings = snapshot.optJSONObject("settings")
            old.copy(
                stage = stage,
                locked = locked,
                account = account,
                lock = TGLockInfo.from(snapshot.opt("lock")),
                connection = snapshot.optString("connection"),
                resourceKey = client.connectionKey,
                toast = old.toast.takeIf { same },
                coreError = error,
                cachedChats = cached,
                startupRows = if (cached && same) old.startupRows else emptyList(),
                startupPeer = if (same && (cached || stage == TGStage.READY)) old.startupPeer else null,
                accounts = accounts(snapshot.opt("accounts")),
                askAccountAtStartup = settings?.optBoolean("ask_account_startup", true) ?: true,
                localPins = settings?.optBoolean("local_pins") ?: false,
                inlineMedia = settings?.let { it.optBoolean("inline_media", true) && it.optBoolean("photo_previews", true) } ?: true,
                featuresOff = settings?.optJSONObject("advanced_features")?.let { features ->
                    features.keys().asSequence().filter { features.opt(it) == false }.toSet()
                } ?: emptySet(),
                animatedEmoji = settings?.optBoolean("animated_emoji", true) ?: true,
                asciiText = settings?.optBoolean("ascii_text") ?: false,
                showSeconds = settings?.optBoolean("show_seconds") ?: false,
                quickReaction = (settings?.opt("quick_reaction") as? String)?.takeIf { it.isNotBlank() },
                rtl = snapshot.optBoolean("rtl"),
                language = snapshot.optString("language"),
                version = snapshot.optString("version"),
                qr = if (stage == TGStage.QR) old.qr else null,
                revision = if (changed) old.revision + 1 else old.revision,
                peerPalette = if (locked || account != old.account) TGPeerPalette() else old.peerPalette,
            )
        }
        tgDateLocale = tgLocaleOf(state.value.language)
        // 5.1: the cached rows went with the startup list and the live list started from «Cargando...»; the live
        // list of the same account now starts from them until its own rows arrive.
        val now = state.value
        if (now.stage == TGStage.READY && !now.locked && before != null && now.account == before && startupRows.isNotEmpty()) {
            chats.seed(before, startupRows)
        }
        followStartup()
    }

    private var startupRevision = -1

    private fun followStartup() {
        val snapshot = state.value
        if (!snapshot.cachedChats) {
            startupLoad?.cancel()
            return
        }
        val account = snapshot.account ?: return
        if (snapshot.startupRows.isNotEmpty() || (startupRevision == snapshot.revision && startupLoad?.isActive == true)) return
        startupLoad?.cancel()
        startupRevision = snapshot.revision
        startupLoad = scope.launch {
            val result = runCatching { client.forAccount(account).api.chats() }.getOrNull() as? JSONArray ?: return@launch
            val rows = withContext(Dispatchers.Default) {
                // Initials and text only. No avatar, online status, sticker or emoji requests before authorization.
                TGChat.list(result).distinctBy { it.id }.map { row ->
                    row.copy(photo = null, online = false, emojiStatus = null, nameEmoji = emptyList(),
                        previewEmoji = emptyList(), draftEmoji = emptyList())
                }
            }
            mutable.update { now ->
                if (now.cachedChats && now.revision == snapshot.revision && now.account == account && !now.locked)
                    now.copy(startupRows = rows) else now
            }
        }
    }

    internal fun selectStartupChat(revision: Int, peer: Long) {
        mutable.update { now ->
            if (now.revision == revision && now.stage == TGStage.LOADING && now.cachedChats &&
                !now.locked && now.startupRows.any { it.id == peer }) now.copy(startupPeer = peer) else now
        }
    }

    /** Consume once, against the new live list. A missing chat or a notification takes precedence. */
    internal fun takeStartupChat(): TGChat? {
        val now = state.value
        val peer = now.startupPeer ?: return null
        val live = chats.state.value
        if (now.locked || now.stage != TGStage.READY || now.account == null || live.account != now.account || !live.loaded) return null
        if (!mutable.compareAndSet(now, now.copy(startupPeer = null)) || notices.state.value.opening != null) return null
        return live.chats.firstOrNull { it.id == peer }
    }

    private suspend fun receive(event: TGEvent) {
        windows.receive(event)
        if (event.type == "draft") forums.receiveDraft(event)
        when (event.type) {
            "stage" -> {
                (event.data as? JSONObject)?.let { snapshot ->
                    adopt(snapshot)
                    windows.follow(snapshot.optJSONObject("appearance"))
                    wallpapers.update(snapshot.opt("appearance"))
                }
                mutable.update { it.copy(failure = null) }
                chats.follow()
                conversation.follow()
                downloads.follow()
                followAccount()
                // app.js: the chat of a tapped notification, once the account is ready.
                launch { notices.route() }
            }
            "lock" -> {
                val value = event.data as? Boolean ?: true
                if (value == state.value.locked) return
                mutable.update {
                    it.copy(locked = value, revision = it.revision + 1,
                        cachedChats = false, startupRows = emptyList(), startupPeer = null,
                        qr = if (value) null else it.qr, toast = if (value) null else it.toast)
                }
                downloads.follow()
                contacts.follow()
                sharing.follow()
                forums.follow()
                secrets.follow()
                exports.follow()
                wallpapers.follow()
                notifications.follow()
                windows.follow()
                // Unlocked, synchronize follows the calls again.
                if (value) calls.follow()
                startupLoad?.cancel()
                if (value) notices.clear()
                unlockSync?.cancel()
                if (value) {
                    qrCode.value = null
                    folderLink.value = null
                    conversation.close()
                    chats.clear()
                } else {
                    // 5.1: awaited here, it held every later event until the whole state had come back.
                    unlockSync = scope.launch { synchronize() }
                }
            }
            "accounts" -> mutable.update { it.copy(accounts = accounts(event.data)) }
            "saved_changed" -> savedChanged(event.account)
            "news_settings" -> {
                val owner = state.value.account ?: return
                if (event.account != owner || state.value.locked) return
                val settings = event.data as? JSONObject ?: return
                newsByAccount[owner]?.let { news -> launch { news.synchronize(settings) } }
            }
            "settings" -> {
                if (event.account != null && event.account != state.value.account) return
                (event.data as? JSONObject)?.let { settings ->
                    mutable.update {
                        it.copy(askAccountAtStartup = settings.optBoolean("ask_account_startup", true),
                            localPins = settings.optBoolean("local_pins"),
                            inlineMedia = settings.optBoolean("inline_media", true) && settings.optBoolean("photo_previews", true),
                            // Phase 3n: what Settings changes reaches the screens at once.
                            featuresOff = settings.optJSONObject("advanced_features")?.let { features ->
                                features.keys().asSequence().filter { features.opt(it) == false }.toSet()
                            } ?: it.featuresOff,
                            animatedEmoji = settings.optBoolean("animated_emoji", true),
                            asciiText = settings.optBoolean("ascii_text"),
                            quickReaction = (settings.opt("quick_reaction") as? String)?.takeIf { value -> value.isNotBlank() }
                                ?: it.quickReaction,
                            showSeconds = settings.optBoolean("show_seconds", it.showSeconds))
                    }
                }
                chats.follow()
                conversation.follow()
                refreshLookLater()
            }
            "appearance" -> {
                if (event.account == null || event.account == state.value.account) windows.follow(event.data as? JSONObject)
                // Phase 3l: the account's chat backgrounds come with it.
                if (event.account == null || event.account == state.value.account) (event.data as? JSONObject)?.let(wallpapers::update)
                refreshLookLater()
            }
            "connection" -> {
                val was = state.value.connection
                val now = event.data as? String ?: ""
                mutable.update { it.copy(connection = now) }
                // 5.0.1: back online, a News section whose first page failed asks again by itself.
                if (was != now && now == "online") TGNews.resume(this)
            }
            "qr" -> {
                val rows = (event.data as? JSONObject)?.optJSONArray("matrix") ?: return
                val matrix = (0 until rows.length()).map { y ->
                    val row = rows.optJSONArray(y) ?: JSONArray()
                    (0 until row.length()).map { x -> row.optBoolean(x) }
                }
                mutable.update { it.copy(qr = matrix) }
            }
            "toast" -> (event.data as? JSONObject)?.optString("text")?.takeIf { it.isNotEmpty() }?.let(::showToast)
            "status" -> (event.data as? JSONObject)?.optString("text")?.takeIf { it.isNotEmpty() }?.let(::showToast)
            "message_notice" -> notices.receive(event.data)
            "notice_revoked" -> notices.revoked(event.data)
            "notification_route" -> launch { notices.route() }
            "mini_app_closed" -> {
                val current = state.value
                if (current.locked || current.account == null || event.account != current.account) return
                (event.data as? JSONObject)?.optString("session")?.takeIf { it.isNotBlank() }?.let { miniAppClosed.value = it }
            }
            "reconnected" -> {
                // Keep processing lock/stage events while the new server answers.
                resynchronize()
                TGNews.resume(this)
            }
            "downloads" -> downloads.update(event.data)
            "companion_export_request" -> {
                val revision = state.value.revision
                scope.launch { exports.companion(event, revision) }
            }
            "chat_export" -> if (event.account == null || event.account == state.value.account) exports.update(event.data)
            "peer_palettes" -> {
                val current = state.value
                if (current.locked || current.account == null || event.account != current.account) return
                val palette = TGPeerPalette(event.data as? JSONObject ?: return)
                mutable.update { it.copy(peerPalette = palette) }
                chats.applyPeerPalette(palette)
                conversation.applyPeerPalette(palette)
            }
            "forum_topics" -> (event.data as? JSONObject)?.let { data ->
                if (event.account != null && event.account != state.value.account) return
                val peer = data.optLong("peer")
                val topic = if (data.isNull("topic_id") || !data.has("topic_id")) null else data.optLong("topic_id")
                forums.changed(peer, topic)
                // Not in the events' own turn: the core is asked about the topic.
                launch { conversation.refreshTopic(peer, topic) }
            }
            else -> if (!calls.receive(event) && !conversation.receive(event)) chats.receive(event)
        }
    }

    // ---- actions

    /**
     * Runs one step against the core: busy while it lasts, its error under the form, a haptic tap
     * when it fails. The answer is dropped if the account changed meanwhile. Null on failure.
     */
    suspend fun perform(work: suspend () -> Any?): Result<Any?> {
        val started = state.value.revision
        // 5.1: busy was set after the step had been dispatched, so two quick taps could send a sign-in or an
        // unlock twice. It is checked and set in one step; a second one while the first runs is dropped.
        var claimed = false
        mutable.update { if (it.busy) { claimed = false; it } else { claimed = true; it.copy(busy = true, failure = null) } }
        if (!claimed) return Result.failure(IllegalStateException("busy"))
        val current = { state.value.revision == started || state.value.stage != TGStage.READY }
        return try {
            val answer = work()
            mutable.update { it.copy(busy = false) }
            if (current()) Result.success(answer) else Result.failure(IllegalStateException("stale"))
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) {
                mutable.update { it.copy(busy = false) }
                throw error
            }
            val text = when (error) {
                is TGClientError.Core -> error.message
                is TGClientError.Reconnecting, is TGClientError.ServerChanged -> t("Conectando...")
                else -> null
            } ?: t("Error")
            mutable.update { if (current()) it.copy(busy = false, failure = text) else it.copy(busy = false) }
            if (current() && hapticsOn) haptic(TGHaptic.ERROR)
            Result.failure(error)
        }
    }

    fun dismissToast(text: String? = null) =
        mutable.update { if (text == null || it.toast == text) it.copy(toast = null) else it }

    /** A short note over the screens (the chat list's actions report here). */
    fun showToast(text: String) = mutable.update { it.copy(toast = text, toastSerial = it.toastSerial + 1) }

    /** A haptic tap of the interface (quiet when animations are off). */
    fun play(kind: TGHaptic) { if (hapticsOn) haptic(kind) }

    suspend fun submitPhone(phone: String) { perform { api.loginPhone(phone = phone.trim()) } }
    suspend fun submitCode(code: String) { perform { api.loginCode(code = code.trim()) } }
    suspend fun submitPassword(password: String) { perform { api.loginPassword(password = password) } }

    suspend fun startQR() {
        mutable.update { it.copy(qr = null) }
        if (perform { api.loginQr() }.isSuccess) mutable.update { it.copy(stage = TGStage.QR) }
    }

    suspend fun cancelQR() {
        runCatching { api.loginQrCancel() }
        mutable.update { it.copy(stage = TGStage.PHONE, qr = null) }
    }

    suspend fun signupHelp() { perform { api.loginSignupHelp() } }
    suspend fun signupBack() { perform { api.loginBack() } }
    suspend fun retry() { perform { api.retry() } }
    suspend fun select(account: TGAccount) { perform { api.accountSelect(key = account.key) } }

    /** 5.1: an account chosen from inside the app (Settings' «Usar», the Settings tab's menu): the new account opens on
     *  the bottom tab, and the section of Settings, that were on screen, instead of the chats and «Apariencia». A
     *  switch from anywhere else (a notification, the chooser at startup) still starts at the chats. */
    suspend fun switchKeepingPlace(account: TGAccount, settingsTab: TGSettingsTab? = null, pushed: Boolean = false) {
        keptPlace = TGKeptPlace(account.key, homeTab, settingsTab, pushed, System.currentTimeMillis() + 15_000)
        select(account)
    }

    /** 5.1: the bottom tab on screen (its name), kept up to date by the home screen. Main thread only. */
    internal var homeTab: String = ""
    private var keptPlace: TGKeptPlace? = null

    /** 5.1: where the home of [account] should open after [switchKeepingPlace] (for a few seconds, should the home be
     *  composed twice on the way): the tab's name; null otherwise. */
    internal fun keptTab(account: String?): String? {
        val place = keptPlace?.takeIf { it.account == account && it.until > System.currentTimeMillis() } ?: return null
        return place.tab.ifEmpty { null }
    }

    /** 5.1: the section of Settings to open on after [switchKeepingPlace] (taken once): of Settings as a bottom tab, or
     *  ([pushed]) of the Settings screen that was over the list, which the home opens again. */
    internal fun keptSettingsTab(account: String?, pushed: Boolean): TGSettingsTab? {
        val place = keptPlace?.takeIf { it.account == account && it.pushed == pushed && it.until > System.currentTimeMillis() }
            ?: return null
        keptPlace = place.copy(settingsTab = null)
        return place.settingsTab
    }

    suspend fun choose(account: TGAccount, ask: Boolean) {
        if (perform { api.chooseAccount(key = account.key, ask = ask) }.isSuccess) {
            mutable.update { it.copy(stage = TGStage.LOADING) }
        }
    }

    suspend fun unlock(pin: String) {
        if (perform { api.unlock(pin = pin) }.isSuccess) opened()
    }

    suspend fun unlockWithDevice() {
        if (perform { api.unlockBiometric() }.isSuccess) opened()
    }

    private fun opened() {
        play(TGHaptic.SUCCESS)
        mutable.update { it.copy(locked = false, revision = it.revision + 1) }
        // 5.1: synchronized in the lock screen's own scope, which goes with that screen on the next frame: the
        // synchronization was cancelled, and the core's «lock» event, arriving after, was ignored as already open.
        // It runs in the store's scope now, as the event's own does.
        unlockSync?.cancel()
        unlockSync = scope.launch { synchronize() }
    }

    // ---- 5.1: the bottom tabs' models

    /** 5.1: switching bottom tabs threw the tab's model away (key(shownTab)), so each return reloaded it from
     *  nothing. The models of the tabs live here per account, as [newsByAccount] does, and go with a lock or
     *  another account. Main thread only. */
    private val tabModels = mutableMapOf<String, Any>()
    private var tabOwner: String? = null

    @Suppress("UNCHECKED_CAST")
    internal fun <T : Any> tabModel(kind: String, make: () -> T): T {
        val now = state.value
        val owner = if (now.locked) null else now.account
        if (owner != tabOwner) {
            tabModels.clear()
            tabOwner = owner
        }
        if (owner == null) return make()
        // A lock or a reconnect may keep the same account but invalidate an invitation and its history.
        if ((tabModels[kind] as? TGCallHistory)?.current() == false) tabModels.remove(kind)
        return tabModels.getOrPut(kind, make) as T
    }

    /**
     * «Diseños»: web, classic or modern. Web makes app.py's hook swap the window back to the web
     * interface; classic and modern arrive as a new look through the appearance event.
     */
    suspend fun setDesign(id: String) { perform { api.design(design = id) } }

    /** Phase 3n: the native look again, after Settings saved the appearance (api_appearance sends no event). */
    suspend fun refreshLook() = loadLook()

    /** 5.1.1 (2): the «Archivados» row over the chat list hidden (from its menu) or shown again (from the list's), as
     *  in Telegram; kept with the rest of «Lista de chats» (presentation «archive_row»). */
    fun showArchiveRow(shown: Boolean) {
        val shell = state.value
        val owner = shell.account ?: return
        if (shell.locked) return
        launch {
            try {
                client.forAccount(owner).api.appearance(JSONObject().put("presentation_changes", JSONObject().put("archive_row", shown)), owner)
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                if (state.value.account == owner) showToast((error as? TGClientError.Core)?.message ?: t("Error"))
            }
            if (state.value.account == owner) loadLook()
        }
    }

    /** Phase 3p: the other native design, chosen in Settings, opens [reopen]'s screen again (if it comes soon). */
    var reopen: TGReopen? = null

    /** The section of Settings to open again in [design], once. */
    fun reopened(design: String): TGSettingsTab? {
        val found = reopen ?: return null
        reopen = null
        return if (found.design == design && found.until > System.currentTimeMillis()) found.tab else null
    }

    /** Phase 3o: the lock as Settings changed it (lock_set, lock_options and lock_remove send no event). */
    fun adoptLock(value: Any?) {
        if (value !is JSONObject) return
        mutable.update { it.copy(lock = TGLockInfo.from(value)) }
    }

    /** Phase 3o: the accounts as an alias or a new order left them (they send no event). */
    fun adoptAccounts(value: Any?) {
        if (value !is JSONArray) return
        mutable.update { it.copy(accounts = accounts(value)) }
    }

    /** Phase 3n: the texts in the language Settings just chose; the screens draw again with them. */
    suspend fun relocalize() {
        loadStrings()
        val snapshot = runCatching { api.state(locale = locale()) as? JSONObject }.getOrNull()
        mutable.update {
            it.copy(language = snapshot?.optString("language") ?: it.language, rtl = snapshot?.optBoolean("rtl") ?: it.rtl,
                texts = it.texts + 1)
        }
        tgDateLocale = tgLocaleOf(state.value.language)
    }

    /** «Vibración» (the native designs' options): off, the store plays no haptic taps. */
    private val hapticsOn: Boolean
        get() = (state.value.look["native"] as? JSONObject)?.optBoolean("haptics", true) ?: true

    private fun accounts(value: Any?): List<TGAccount> {
        val items = value as? JSONArray ?: return emptyList()
        return (0 until items.length()).map { TGAccount.from(items.opt(it)) }
    }

    companion object {
        /** The catalogue keys the native screens use (the same list as TGStore.swift). */
        val KEYS = listOf(
            "Unsupported draft. Changes stay on this device.",
            "Address (up to 96 characters)",
            "Next poll",
            "Unread poll votes",
            "Mark all poll votes as read",
            "Search filters",
            "Chat type",
            "Video messages",
            "Archived only",
            "From date",
            "To date",
            "Type at least two characters or choose a media type.",
            "Birthdays",
            "Tomorrow",
            "Telegram sounds",
            "Your system may use its own sound for some notifications.",
            "Add sound",
            "Save for notifications",
            "Play sound",
            "Stop playback",
            "Remove this sound from your account?",
            "Sound limit reached.",
            "Choose a shorter or smaller audio file.",
            "Maximum duration",
            "Maximum size",
            "Business hours",
            "Business location",
            "Time zone",
            "Open 24 hours",
            "Add interval",
            "Next day",
            "Opening time",
            "Closing time",
            "Address",
            "Include coordinates",
            "Latitude",
            "Longitude",
            "Remove business hours",
            "Remove business location",
            "Telegram Business is unavailable for this account.",
            "Enter valid coordinates.",
            "Check the opening and closing times.",
            "Next poll vote",
            "GIF",
            "Archived chats",
            "Archived chats only",
            "Clear",
            "Check the date range.",
            "Enter two characters or select a media type.",
            "Today",
            "Yesterday",
            "Contacts",
            "Remove location",
            "Use both coordinates or leave both blank.",
            "Check the address and coordinates.",
            "You need Telegram Business to edit this information.",
            "Remove interval",
            "Monday",
            "Tuesday",
            "Wednesday",
            "Thursday",
            "Friday",
            "Saturday",
            "Sunday",
            "Notification sounds",
            "Upload sound",
            "Remove sound",
            "Remove this notification sound from your Telegram account?",
            "Sound saved.",
            "This audio file is too large.",
            "Could not play this sound.",
            "Manage sounds",
            "Use this sound",
            "No notification sounds yet.",
            "System notification settings",
            "Sound settings",
            "Select a sound",
            "Choose a time zone",
            "Notification sound limits",
            "Saved",
            "My Notes",
            "Hidden Author",
            "No saved messages yet.",
            "No messages saved from this chat.",
            "Pin chat",
            "Unpin chat",
            "Tags",
            "Filter by tags",
            "Edit tag name",
            "Tag name",
            "Choose emoji",
            "Tag names can have up to 12 characters.",
            "Clear filters",
            "View as Chats",
            "View as Messages",
            "Saved Tags",
            "Edit tag",
            "Add tag",
            "Choose one or more tags to filter.",
            "Saved message tags require Telegram Premium.",
            "Remove the old reactions from this message before adding tags.",
            "Search Saved Messages",
            "All Messages",
            "Search by tags",
            "Edit tags",
            "Remove the old reactions before adding tags.",
            "Tags require Telegram Premium.",
            "Could not save changes.",
            "All saved chats",
            "Emoji or custom emoji ID",
            "Default video quality",
            "Default photo quality",
            "Media quality",
            "Next reaction",
            "Mark all reactions as read",
            "Accent gradient end",
            "Incoming bubble gradient end",
            "Adapt incoming bubbles to wallpaper", "Light themes keep incoming bubbles opaque.",
            "Incoming bubble color source", "Original Telegram",
            "Outgoing bubble gradient end",
            "Chat separator intensity (%)",
            "Add music",
            "Search music in your chats",
            "Sticker pack added",
            "Copied.",
            "Chat list header buttons",
            "The main menu stays available. Extra buttons are grouped when space is limited.",
            "When tabs do not fit",
            "The system bar fits five buttons, including Search. Choose how to show the rest.",
            "Use the custom bar only on overflow",
            "Use the system More tab",
            "Choose visible tabs",
            "Emojis",
            "Stickers and emojis",
            "Featured stickers",
            "Archived emojis",
            "Archived stickers",
            "Quick reaction",
            "Suggest stickers by emoji",
            "Large emojis",
            "Dynamic pack order",
            "Installed packs",
            "My sticker packs",
            "Suggest animated emojis",
            "When you type an emoji, you can replace it with an animated one.",
            "Recently used sticker packs appear above older ones.",
            "Create your own packs with @stickers",
            "Tap a pack to preview it.",
            "Older packs were archived.",
            "Search stickers",
            "Expand picker",
            "Collapse picker",
            "Add stickers",
            "Clear recent stickers",
            "Clear recent emoji",
            "Reminders",
            "No reminders yet.",
            "Invalid reminder.",
            "Check your reminders in Saved Messages.",
            "Sticker packs changed. Refresh and try again.",
            "Sticker pack update failed.",
            "None",
            "Archive",
            "Iniciar sesion", "Numero de telefono", "Continuar", "Entrar con codigo QR", "New account",
            "Include + and your country calling code. Example: +1 202 555 0123", "Codigo de Telegram",
            "Te hemos enviado el codigo a Telegram o por SMS.", "Contraseña de verificacion en dos pasos",
            "Create your account in the official Telegram app for iPhone or Android, then return here to sign in.",
            "Open", "Sign in again", "Escanea este codigo desde Telegram en otro dispositivo: Ajustes > Dispositivos > Vincular dispositivo.",
            "Volver", "Reintentar", "Error", "Cuentas", "Unlock your messages", "PIN o contraseña", "Unlock",
            "Use device authentication", "Choose account", "Choose account at startup when several are saved", "Conectando...",
            // phase 2a: the chat list
            "Buscar", "Todos los chats", "Archivados", "No hay chats.", "Cargando...", "Search in Telegram", "Sin resultados.",
            "Draft", "Tu", "Tú", "En linea", "Menú del chat", "Marcar como leído o no leído", "Archivar o desarchivar",
            "Fijar o desfijar", "Add to folder", "Profile", "Diseños", "Web", "Clásico", "Moderno", "Ajustes", "Marcar como leido", "Marcar como no leido", "Fijar", "Desfijar", "Silenciar", "Activar sonido",
            "Archivar", "Desarchivar", "For 1 hour", "For 8 hours", "For 1 day", "For 7 days", "Forever", "Nuevo chat",
            "Introduce un @usuario o telefono internacional.", "Saved Messages", "More options", "Reconnect", "Online", "Chats",
            "Cancelar", "Cerrar", "Move pin up", "Move pin down", "Typing…", "Accion guardada; se enviara al volver la conexion.",
            "Abrir chat", "Mensajes", "Listo", "Editar", "Preview",
            // Phase 2b: the open chat.
            "Responder", "Copy text", "Copiado.", "Eliminar", "Eliminar para todos", "Editando mensaje", "Respondiendo a", "editado", "reenviado", "Escribe un mensaje", "Enviar", "Mensaje", "No hay mensajes en este chat.", "Foto", "Vídeo",
            // Phase 2: the profile and shared media.
            "Copy", "Actualizar", "Unirse", "Unirse al grupo o canal", "Solicitud enviada. Un administrador debe aprobarla.", "Leave", "Block", "Unblock", "Confirm", "Deleted account", "Contact",
            "User", "Bot", "Group", "Channel", "Type", "Nombre de usuario", "Telefono internacional", "Birthday", "Joined Telegram", "Saved in your contacts", "First retained message", "Te tiene en sus contactos", "No te tiene en sus contactos", "Members",
            "Administrators", "Groups in common", "Biografia", "Description", "Status", "Link", "Note (only you can see it)",
            "Verified", "Scam", "Fake", "Shared media", "Media type", "Photos and videos", "Files", "Audio", "Voice messages",
            "Links", "All", "Photos", "Videos",
            // Phase 3a: the viewer, downloads and files.
            "Descargas", "En cola", "Descargando…", "Pausando…", "Pausada", "Descarga completada", "Descarga fallida",
            "Cancelando…", "Descarga cancelada", "Abriendo…", "Guardando…", "Preparando para compartir…",
            "Este archivo está protegido o la cuenta ya no está disponible.",
            "La descarga se interrumpió por falta de respuesta. Puedes reintentarla.",
            "La descarga se interrumpió. Comprueba la conexión y vuelve a intentarlo.",
            "No hay espacio suficiente para guardar el archivo.", "El archivo ya no está disponible.",
            "No se pudo completar la descarga. Puedes reintentarla.",
            "No se pudo abrir el archivo. Puedes guardarlo o compartirlo.",
            "Telegram ha limitado temporalmente las descargas. Espera antes de volver a intentarlo.", "Pausar",
            "Reanudar", "Reintentar desde el principio", "Save", "Share", "Quitar", "Eliminar archivo",
            "No hay descargas.", "No se pudo consultar la descarga. Vuelve a intentarlo.",
            "No se pudo iniciar la descarga. Comprueba la conexión y vuelve a intentarlo.",
            "No se pudo completar esta acción. Vuelve a intentarlo.", "Guardado en la galería.", "Archivo guardado.",
            "¿Eliminar el archivo descargado? No se puede deshacer.", "Guardar en archivos", "Guardar en galería",
            "Puedes cerrar este panel. Las descargas continuarán mientras la app esté activa.", "Close", "File",
            "Progreso de descarga", "Más", "Voice message", "Media unavailable.", "Open in system player",
            "Play", "Connect to go to the message.",
            "Previous page", "Next page",
            // Phase 3b: contacts and new groups and channels.
            "Contactos", "Search contacts", "Add contact", "Add by username", "Nuevo grupo", "Open chat", "Contact card",
            "Select", "Edit contact", "Delete contact", "Selected", "Select all", "Desmarcar todos",
            "Nuevo grupo con seleccionados", "Actions", "First name", "Last name", "Phone number", "Saved.",
            "Choose a person, not a channel or group.", "Selecciona participantes en la lista.", "Nombre del grupo:",
            "Grupo creado; algunos usuarios no pudieron ser invitados.", "New channel", "Title", "Organizar el grupo por temas",
            "Create",
            // Phase 3c: forwarding, selecting and pinning messages, and sharing contacts.
            "Reenviar", "Reenviar a...", "Forward message", "Save to Saved Messages", "Pinned messages", "Go to message",
            "This message is no longer available in this chat.", "Open link", "Copy link", "Share contact",
            "Contact shared.", "Enviado.", "Elegir tema", "Buscar temas", "Cargar más", "Delete for me",
            "Delete for everyone", "Delete this message for everyone?", "Delete this message for you?", "Bajar",
            // Phase 3d: attachments and voice messages.
            "Adjuntar", "Gallery", "Camera", "Archivo de audio", "Archivo", "Enviando...", "Photo quality",
            "SD · Standard", "HD · High quality", "Original as file", "Preparing the microphone…", "Recording…", "Saving…",
            "Stop", "Record again", "Delete",
            // Phase 3e: groups with topics.
            "Buscar temas", "Crear tema", "Nombre del tema", "Tema cerrado", "Oculto", "Abrir tema", "Cambiar nombre",
            "Cerrar tema", "Reabrir tema", "Mostrar tema", "Ocultar tema", "Eliminar tema", "Eliminar tema y todos sus mensajes",
            "No puedes enviar mensajes a este tema", "This topic is no longer available.",
            // Phase 3f: polls, checklists, articles, contact cards and messages for later.
            "Poll", "Checklist", "Article", "Question", "Quiz", "Answer", "Correct answer", "Add answer", "Remove last answer",
            "Quiz explanation", "Anonymous votes", "Multiple answers", "Participants can add answers", "Allow changing the vote",
            "Shuffle answer order", "Hide results until the poll closes", "Only eligible subscribers can vote",
            "Allowed country codes, comma-separated (optional)", "Close after this many seconds (optional)", "Tasks",
            "One task per line", "Format", "Right to left", "Do not turn addresses into links", "Text", "Bold", "Italic",
            "Send without sound", "Schedule message", "Scheduled messages", "No scheduled messages.", "Send now", "Send when online", "Vote",
            "Retract vote", "Close poll", "Attachment", "Read article",
            // Phase 3g: the message's menu and the outbox.
            "Automatic translation", "Translate entire chat", "Translate sent messages only", "Translate received messages only",
            "Select text", "Translation", "Translation language", "Ask every time", "Automatic (app language)", "Always translate to…",
            "Accessibility", "Gesture sensitivity", "Double tap interval", "Long press duration", "Drag detection distance",
            "Swipe action distance", "Edge gesture area", "App default", "System default", "Reset gestures",
            "Applies to gestures handled by TeleGraph. System controls keep their own settings.",
            "Action menus", "Tap to show or hide an action. Drag to reorder.", "Selected chats", "Selected messages",
            "Chat header", "Chat list header", "Selected contacts", "Featured actions", "Highlight action", "Remove highlight",
            "Bubble tails",
            "Double view by section", "All sections", "Choose sections", "Chats always uses double view when it is on.",
            "Recent calls", "All calls", "Missed calls", "Call details", "Clear call history",
            "Delete these call entries and their service messages?", "Delete the entire call history and its service messages?",
            "Create call link", "Call link", "Anyone with this link can join the call.", "Open call", "Join with camera on",
            "Revoke the link and end the call for everyone?", "Revoke call link", "Get QR code", "Missed call color", "Incoming", "Outgoing",
            "Calls are unavailable on this device.",
            "Expanded story alignment", "Left", "Centered", "Right",
            "Text and element alignment", "Chat names", "Chat previews", "Message text", "Message field",
            "Conversation title", "News text", "Menu items", "Panel titles",
            "Swipe on the chat list", "Chat actions", "Switch folders", "Mixed",
            "Read all", "Mute all", "Unmute all", "Show unread", "Reorder tabs",
            "Mute all chats in this folder?", "Unmute all chats in this folder?", "Mark all chats in this folder as read?",
            "Some chats could not be updated.", "Folder changed. Refresh and try again.",
            "Chats tab counter", "Counter background", "Counter number",
            "Counter shape", "Number only", "Pill",
            "Rounded square", "Custom bar only",
            "Animate gradient",
            "Animate custom gradients",
            "Reset the stream key? This disconnects external encoders.", "Start streaming now?", "Delete this comment?",
            "Microphone is unavailable.", "Stream unavailable.", "No camera on this device.",
            "Show stream key", "Hide stream key", "Discard collage?",
            "Photo", "Video", "Live",
            "Collage", "Dual camera", "Camera is unavailable.",
            "Allow camera access in Settings.", "Microphone", "Allow microphone access in Settings.",
            "Retake", "Post as", "Post to my profile",
            "Allow screenshots", "Exclude people", "Allow comments",
            "Stars per comment", "Start live stream", "Stream with another app",
            "Live settings", "Stream key", "Reset stream key",
            "End live stream", "End this live stream?", "Start live story as",
            "Story duration", "Available stories", "Weekly limit",
            "Monthly limit", "Story limits", "Photo library",
            "Personal account", "Video cover", "Mute video",
            "Add link", "Add reaction", "Add location",
            "Story unavailable.", "Story limit reached.", "Check your story settings.",
            "Delete comment", "Save draft", "Discard draft",
            "My story", "Grid", "Use this video",
            "Choose a photo or a video up to 60 seconds long.", "Allow access", "Start recording",
            "Stop recording", "Add weather", "Temperature",
            "Stream URL", "Reset the stream key?", "Anyone with the stream key can broadcast. Keep it private.",
            "Save on this device", "Resume draft", "The previous draft will be replaced.",
            "Active stories", "Allow replies", "Change layout",
            "Move elements by dragging them on the preview.", "Video duration", "Split into {count} stories and publish?",
            "Parts already published", "Part", "A live story is already active.",
            "Story posting requires Telegram Premium.", "Try again later.", "Live stream unavailable.",
            "A story can last up to 60 seconds.", "Your weekly story limit has been reached.", "Your monthly story limit has been reached.",
            "Live stream", "Selected people", "Stream ended.",
            "Active story limit", "Trim video", "Start time",
            "End time", "Split into %d stories", "Published parts",
            "There are not enough available stories for this video.", "Review the published parts before trying again.", "Temperature (°C)",
            "Move on the preview", "Preview story", "Story elements",
            "Story link", "Discard this story?", "Only photos and videos can be used in a story.",
            "Who can see your story?", "Caption formatting", "Video processing failed.",
            "Preparing video",
            "Summarize with Telegram AI", "Transcribe audio", "Open", "Save", "Share",
            "Denunciar mensaje", "Denuncia enviada a Telegram.", "Comentario", "Reactions", "Editado el", "Read time",
            "No enviado", "Pendiente de envio", "Guardar", "Copy", "Sin resultados.", "Cargando...",
            "Transcription pending. Open this action again later.",
            // Phase 3h: stickers and custom emoji.
            "Custom emoji", "Stickers", "Search packs, keywords or an emoji", "More", "Search results", "Recent", "Favorites",
            "Search failed.", "Some emoji require Telegram Premium.", "View pack", "Save pack", "Pack saved",
            "Telegram archived older packs to make room for this pack.", "Pack unavailable.",
            // Phase 3i: formatting, links and searching the chat.
            "Mono", "Code", "Remove overlapping formatting first.", "Add date",
            "Remove date",
            "Time",
            "Copy date",
            "Date copied to clipboard.",
            "Add to calendar",
            "Create a reminder",
            "Reminder",
            "Remind {date}",
            "You created a reminder in Saved Messages.",
            "Select up to 127 characters for a date.",
            "Choose a later time.",
            "Repeating reminders require Telegram Premium.",
            "Every day",
            "Every week",
            "Every two weeks",
            "Every month",
            "Every three months",
            "Every six months",
            "Every year",
            "Format bar position", "Selection menu only", "Above the message field", "Below the message field",
            "Show format bar", "Always", "When the message field has focus", "From the first character", "Only when selecting text",
            "Formatting", "Underline", "Strikethrough", "Spoiler", "Monospace", "Link", "Quote", "Collapsed quote",
            "Clear formatting", "Select the text to format first.", "Use an https://, http:// or tg:// link.",
            "Buscar en el chat", "Buscar", "Date", "Hoy", "Ayer", "Error",
            // Phase 3j: a bot's buttons, a post's comments, and clearing, leaving or deleting a chat.
            "Comments", "Leave a comment", "Debate vinculado", "Clear history", "Delete chat",
            // Phase 3k: secret chats and exporting a chat.
            "Iniciar chat secreto", "Iniciando chat secreto...", "Clave de cifrado y autodestrucción", "Cifrado de extremo a extremo",
            "Si estos 5 emojis y la cuadrícula coinciden con los del teléfono de {name}, el cifrado de extremo a extremo está garantizado.",
            "tu contacto", "Unavailable", "Temporizador de autodestrucción (TTL)", "Desactivado", "Rotar clave ahora (PFS)",
            "Rotación de clave solicitada (PFS).", "Enviar aviso de captura de pantalla", "Enviado.", "Cerrar chat secreto",
            "Exportar chat", "En los chats públicos solo se exportan tus mensajes.", "Formato", "Incluir archivos multimedia",
            "Tamaño máximo por archivo (MiB)", "Mensajes", "Archivos", "Omitidos", "Cancelado", "No disponible", "Compartir",
            "Guardar como…", "Descartar", "Cerrar", "No se pudo abrir el archivo. Puedes guardarlo o compartirlo.",
            "Este archivo está protegido o la cuenta ya no está disponible.", "Reintentar desde el principio", "Reintentar",
            "Chat background", "Automatic translation (Premium)", "Show original", "Preview and edit", "Image",
            "Color / gradient", "Telegram backgrounds", "Use the interface background", "Restore default", "Only on this device",
            "Also in Telegram", "On all my devices (Telegram)", "Save to my Telegram backgrounds", "Also for {name}", "No backgrounds available", "Color", "Rotation",
            "Intensity", "Motion", "Blur", "Apply to", "Apply",
            "Restricted", "Removed", "Administrator permissions", "Apply member permissions", "Remove restrictions",
            "Remove member", "Ban member", "Unban member", "Administrator", "Administrator title", "Duration", "Edit title",
            "Change photo", "Remove photo", "Change username", "Auto-delete messages", "Off", "1 day", "1 week", "1 month",
            "Permissions", "Slow mode", "Add members", "Invite link", "Manage linked chats", "Link discussion group",
            "Open linked group", "Unlink discussion group",
            "Linking makes the discussion history visible to new members. A basic group must be upgraded first.",
            "Link this discussion group and make its history visible?", "Activar temas", "Desactivar temas",
            "Volver a mostrar todos los mensajes juntos",
            "Organizar este grupo por temas. Un grupo básico se convertirá en supergrupo.", "Owner", "Member",
            // Phase 3n: «Ajustes» and Telegram's notification settings.
            "This section opens in the Web design.",
            "Apariencia", "Customization", "Notifications", "Cuenta", "Telegram Premium", "App logos", "Custom app icon",
            "Funciones complejas", "App data", "Original media in the viewer",
            "Show photos at the highest quality available from Telegram, without recompression. Previews stay small. Uses more data and memory.",
            "Native Liquid Glass",
            "Use native Apple glass controls on iOS 26 or later. Respects Reduce Transparency and Reduce Motion. Off by default.",
            "Encuestas y cuestionarios", "Crear, votar y consultar resultados.", "Listas de tareas",
            "Crear y editar listas compartidas; requiere Premium para crearlas.", "Compartir contactos",
            "Elegir los datos de contacto que se enviarán.", "Artículos", "Crear y abrir publicaciones largas.",
            "Estrellas y regalos", "Catálogo, regalos, reacciones de pago y enlaces oficiales de compra.",
            "Enlaces, menciones y etiquetas", "Abrir enlaces de Telegram, perfiles y búsquedas de hashtags.",
            "Historias y publicaciones del perfil", "Consultar y publicar historias sólo al abrir su sección.",
            "Traducción de chats", "Traducir el historial del chat seleccionado con Telegram Premium.",
            "Registro de llamadas", "Consultar el historial de llamadas al abrir su pestaña.", "Calls and video",
            "Enable calls in Complex features. Microphone and camera start only when you call or answer.",
            "Activity in the chat list",
            "Shows ● when a contact is online and ··· while someone is typing, between the chat name and its unread counter.",
            "Contact list details", "Shows profile photo, activity status and Premium emoji status in the contact list.",
            "Keep more loaded",
            "TeleGraph works like an installed messaging app: profile photos, recent messages, previews and contact details stay ready on this device and screens open from them at once. Only what is really new is asked again. Uses more storage and memory.",
            "Prepare content at startup",
            "Once the chat list loads, profile photos, the latest messages of your first chats, their previews and emoji are prepared in the background. Uses more data and battery at startup.",
            "Corners", "Backgrounds", "Disable all animations", "Usar más diálogos del sistema", "My profile", "Username",
            "Bio", "Añadir cuenta", "Cerrar sesion", "Emoji status", "Name color", "Profile color", "Privacy",
            "Hide read time", "Only contacts and Premium users can message me",
            "Archive and mute new chats from non-contacts", "Custom reactions", "Show folder tags (Premium)",
            "La interfaz de todas las versiones de TeleGraph, dibujada como una página web.", "Default", "Sistema",
            "Idioma", "Nombre visible de la app", "Restablecer nombre", "Tema", "Oscuro", "Claro", "Tamaño de letra",
            "Text color", "Background color", "Accent color", "Color de burbujas recibidas", "Color de burbujas enviadas",
            "Typeface", "Burbujas", "View", "Automatic", "Single view", "Double view", "Reset panel sizes", "Swap panels",
            "Restablecer ajustes de apariencia", "Composición de la interfaz", "Texto y legibilidad",
            "Cero hereda el tamaño general. Los tamaños independientes no cambian la fuente elegida.",
            "Tamaño de mensajes (px)", "Tamaño de cabecera (px)", "Tamaño de nombres (px)",
            "Tamaño de previsualización (px)", "Tamaño de metadatos (px)", "Interlineado de mensajes (%)",
            "Grosor de títulos", "Navegación y controles", "Estilo de controles", "Entre corchetes", "Sin corchetes",
            "Iconos", "Navegación", "Menú", "Pestañas inferiores", "Título de la lista de chats", "Acción de cabecera",
            "Alineación de cabecera", "Izquierda", "Centrada", "Altura mínima de botones (px)",
            "Mostrar estado en línea de la conexión", "Decoración de títulos y menús", "Lista de chats",
            "Altura mínima de chats (px)", "Tamaño de fotos en la lista (px)", "Líneas de previsualización",
            "Separadores de chats", "Discontinuos", "Continuos", "Ninguno", "Margen de separadores (px)",
            "Fotos en la lista de chats", "Horas en la lista de chats", "Contadores en la lista de chats",
            "Mensajes y burbujas", "Alineación de burbujas", "Según remitente", "Todas al inicio", "Todas al final",
            "Centradas", "Ancho máximo de burbujas (%)", "Separación entre mensajes (px)",
            "Relleno horizontal de mensajes (px)", "Relleno vertical de mensajes (px)",
            "Nombres de remitentes en chats privados", "Bordes de burbujas", "Colores de interfaz y mensajes",
            "Color de títulos", "Color secundario", "Color de paneles", "Color de separadores", "Color de contadores",
            "Color de controles", "Texto de mensajes recibidos", "Texto de mensajes enviados",
            "Metadatos de mensajes recibidos", "Metadatos de mensajes enviados",
            "Los fondos de las burbujas se cambian con los colores de Apariencia.",
            "Cero mantiene el tamaño habitual. Estas opciones solo cambian el aspecto en este dispositivo.",
            "Restablecer composición", "Sin acción", "Default reaction", "Mostrar el texto solo en ASCII",
            "Unlimited local pins (device only)", "Mostrar segundos en la hora", "Animated emoji",
            "Show media previews inside chats", "Previsualizar las fotos", "Al deslizar un chat hacia la derecha",
            "Al deslizar un chat hacia la izquierda", "Guardar una copia para usar sin conexion", "Notificaciones",
            "Play a sound", "Notify for the open chat", "Comprobar notificaciones", "Historial de notificaciones",
            "Keep histories", "7 days", "30 days", "90 days", "1 year", "Unlimited", "Telegram settings (synchronized)",
            "Keep connected in the background",
            "Android keeps TG-ASCII connected with a permanent notification, so new messages arrive with the app closed. Uses more battery.",
            "Watch with its own connection",
            "The watch connects to Telegram by itself, with its own session approved by this app, and keeps working with the phone off. Off: the watch shows what this app receives.",
            "Caché", "Borrar caché", "Historial de descargas", "Restart the app", "Quit Tg-As",
            "Restablecer todos los ajustes", "Borrar todos los datos", "Acerca de", "Política de privacidad",
            "Liberado: {size}", "¿Borrar todos los datos? Se cerraran todas las sesiones de este dispositivo.",
            "Se restablecerán todos los ajustes de esta app en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.",
            "Se restablecerán los ajustes de esta sección en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.",
            "This device", "No se pudo consultar el estado. Vuelve a intentarlo.",
            "Las notificaciones están desactivadas en esta app.", "Telegram ha aceptado el registro de {count} cuenta(s).",
            "La activación de las notificaciones no se ha completado. La app volverá a intentarlo automáticamente.",
            "Conecta una cuenta para comprobar el registro de notificaciones.",
            "No se pudo completar la activación de las notificaciones.",
            "Esperando a que se complete el registro de notificaciones.",
            "Cuentas registradas en Telegram: {registered}. Cuentas conectadas: {connected}.",
            "Pendiente de confirmar la privacidad de los avisos. La app volverá a intentarlo; esto no anula los registros que Telegram ya ha aceptado.",
            "Permiso denegado. Activa las notificaciones en Ajustes del sistema.",
            "Todavía no se ha concedido permiso para las notificaciones.",
            "Permiso de notificaciones concedido por el sistema.", "Permiso del sistema: sin comprobar.",
            "Entorno de Apple: desarrollo.", "Entorno de Apple: distribución.",
            "Si no aparecen avisos, revisa el permiso de notificaciones y los modos de concentración en Ajustes del sistema.",
            "La conexión falló durante la solicitud.", "La app no pudo preparar o procesar la solicitud.",
            "Telegram devolvió un error al procesar la solicitud.",
            "Telegram rechazó el identificador de notificaciones del dispositivo.",
            "Falta la configuración del proveedor de notificaciones de esta app en Telegram.",
            "Telegram no pudo validar la sesión de esta cuenta.", "Telegram ha limitado temporalmente estas solicitudes.",
            "El sistema no ha autorizado los avisos.", "Falta solicitar el permiso de notificaciones.",
            "No se pudo consultar el permiso de notificaciones del sistema.",
            "Telegram no confirmó los ajustes de privacidad de los avisos.",
            "Telegram no confirmó el registro de este dispositivo.", "La activación falló por un error no identificado.",
            "No se recibió a tiempo una respuesta a la solicitud.", "Paso: permiso de notificaciones del sistema.",
            "Paso: registro del dispositivo con Apple.", "Paso: registro del dispositivo con el sistema.",
            "Paso: privacidad de los avisos en Telegram.", "Paso: registro con Telegram.",
            "Paso: activación de las notificaciones.", "Apple no pudo registrar el dispositivo para recibir avisos.",
            "No hay un código de error disponible para esta comprobación.", "Código: {code}.", "Received",
            "Duplicate suppressed", "Not shown", "Shown in app", "Submitted to system", "Delivery failed",
            "Delete the entries of this period? Saved files are kept.", "Delete the whole history?",
            "La copia guardada ya no está disponible.", "Abrir Fotos", "Abrir en la galería", "Abrir la app Archivos",
            "Abrir la copia guardada", "Gestionar en Descargas", "Ir al mensaje", "Descargar de nuevo",
            "Reset every notification setting, exceptions included, to Telegram’s defaults?", "Settings", "Custom",
            "Invalid date", "Buscar en ajustes", "Restablecer",
            "Esta comprobación consulta el registro. No envía una notificación de prueba.", "Cancel", "Delete selected",
            "Delete by period…", "No hay notificaciones recientes.", "Ir a la descarga", "Last hour", "Last 24 hours",
            "Last 7 days", "Last 4 weeks", "All time", "Between two dates", "Delete by period", "From", "To",
            "Private chats", "Groups", "Channels", "Exceptions", "Reset all notifications", "Mute until", "Silent",
            "Mute stories", "Hide sender", "Sound", "Stories", "Contacts only", "Everyone", "Messages", "Polls",
            "Contact joined Telegram",
            // Phase 3o: «Dispositivos», the login QR code and Siri's chats
            "Devices", "Other sessions", "No other sessions.", "Accept calls", "Accept secret chats", "End session",
            "End all other sessions", "End inactive sessions after", "Scan QR code", "From a photo",
            "Scan the login QR code shown on another device to sign it in with this account.",
            "Sign in the device showing this code with {account}? Only scan codes from your own devices.",
            "This is not a Telegram login code.", "Device signed in.", "Nombres de chats para Siri",
            "Siri podrá usar los nombres de los chats que selecciones en esta cuenta.",
            // Phase 3q: «Historias».
            "Close friends", "edited", "New", "Seen", "Hidden stories", "Your stories", "1 story", "{count} stories", "1 new",
            "{count} new", "just now", "{count} min ago", "{count} h ago", "Stories hidden.", "Stories shown again.",
            "Hide stories from {name}? You can see them again under Hidden stories.", "Reaction removed.",
            "Reaction sent.", "Reply sent.", "{views} views · {reactions} reactions · {forwards} shares",
            "{count} views", "Kept on your profile.", "Removed from your profile.",
            "Delete this story for everyone?", "Story deleted.", "Report sent. Thank you.", "Story published.",
            "Publish story", "No hidden stories.", "No active stories.", "Show stories", "Hide stories", "Report",
            "Send", "Add a comment for Telegram", "Caption",
            "Visible for 24 hours. Telegram applies your account’s posting limits.", "Audience",
            "Nobody has seen this story yet.", "Viewers", "Remove from profile", "Keep on profile", "Delete story",
            "Next", "Previous", "Pause", "React", "Reply privately…", "Story shared.",
            // Phase 3r: «Noticias».
            "Noticias", "Añadidos", "Para ti", "Noticias requiere Telegram Premium.",
            "Noticias no está disponible en esta cuenta.", "Esta versión no admite Noticias de Telegram.",
            "Abrir publicación", "No hay publicaciones.", "Patrocinado", "Recomendado", "Información del patrocinador",
            "Mostrar en Apple TV", "¿Mostrar esta publicación en Apple TV?", "Publicación compartida con Apple TV.",
            "No se pudieron cargar las noticias.", "Abrir enlace externo",
            // Phase 3u: profile and chat-list tools.
            "Subir", "Unirse / salir", "Diseño del perfil",
            "Permitir avisos y respuestas para este chat mientras ambos dispositivos estén abiertos",
            "Compartir con Apple TV", "Búsquedas recientes", "Borrar búsquedas recientes", "Chats frecuentes",
            "Secciones", "Botones", "Densidad", "Compacta", "Normal", "Amplia", "Alineación", "Al inicio",
            "Ancho de la tarjeta (px)", "Tamaño del avatar (px)", "Grosor del borde (px)", "Avatar circular",
            "Fondo de cabecera", "Texto de cabecera", "Acento del avatar", "Borde de cabecera",
            "Restaurar ficha predeterminada", "Call", "Video call", "No folders yet. Create one in Folders.",
            "Downloading…", "Could not open the file.", "Saved to Downloads/TG-ASCII.", "Profile photo",
            "No photo.", "Editar mi perfil", "Informacion", "Personal channel", "Suggest a birthday",
            "Suggest a photo", "Set a photo for this contact", "Remove the photo you set", "Photo removed.",
            "Joined", "Gift", "Story", "No results.",
            "Suggest this photo to {name}? They decide whether to use it.",
            "Set this photo for {name}? Only you will see it.", "Suggest", "Photo suggested.", "Photo saved.",
            "Birthday suggested.", "Desconectar Apple TV",
            // Phase 3s: «Llamadas».
            "Calls", "All", "Missed", "Conference call", "Group call", "Outgoing call", "Incoming call",
            "Calling…", "Ringing…", "Connecting…", "Connected", "Answer", "Answer with video", "Decline", "Hang up",
            "Picture in Picture", "Picture in Picture is unavailable.", "Mute microphone", "Unmute microphone", "Start camera",
            "Stop camera", "Share screen", "Stop sharing screen", "Raise hand", "Lower hand", "Add members",
            "End call for everyone", "Participants", "Record call", "You", "Invited", "No active call", "Start now",
            "Remind me", "Disable reminder", "Join call", "Show", "View screen", "Volume (%)", "Send invitation again",
            "Search contacts", "Perdida", "This invitation is no longer available.", "More", "Save", "Profile",
            // Phase 3w: the notice of a new message and the rest of phase 3's parity (before the windows' block, which ends
            // the three catalogues).
            "Reply", "Sin conexion", "Accept", "End call for everyone?",
            // Phase 3t: chat windows.
            "Open chat in new window", "Windows", "Dock to the side", "Float", "Minimize", "Close chat",
            "Resize", "Close a window before opening another.", "Todos los temas", "Copiar", "The active account changed.",
            // Phase 3v: Telegram AI.
            "Telegram AI", "Proofread", "Add emojis", "Use in draft", "Draft changed. The result was not applied.",
            "News settings", "Reload feed", "Mark all as read", "Compact",
            "Expanded", "More like this", "Less like this", "Post hidden. Anything else?",
            "Don't show posts from {channel}", "Don't show posts like this", "What interests you?", "Interests",
            "Translate posts", "Do not translate posts in", "Include archived channels", "Channels from folders",
            "Hidden channels", "Show channel", "Show more", "Show translation",
            "All folders", "No hidden channels",
            "Writing tones", "New tone", "Edit tone", "Delete tone", "Remove tone", "Save tone", "Tone link",
            "Try once", "Instructions", "Show my name", "Example", "Another example", "Result", "Tone name",
            "Delete this tone?", "Enter a tone link", "Choose an emoji", "No tone", "Writing style",
            "Translate", "Style", "Prompt", "Emojify", "Always use in this chat",
            "Every message you send in this chat will be rewritten with these settings.", "Generate", "Regenerate",
            "New style", "Add a link to my account", "Style name", "Enter a prompt",
            "Neutral", "AI editor",
            // 4.1: Premium styles for the profile and replies.
            "Name", "Add icons to profile", "Add icons to replies", "Reset profile color",
            "Reset name color", "Use a gift", "My gifts", "Apply style", "Reply to your message",
            "Your name and replies to your messages will be shown in the selected color.",
            "Link preview", "Previews of links you send will also use this color.",
            "You can change your name color and customize replies to your messages.", "Change",
            "This color will be used for your name, links you send and replies to your messages.",
            "No gifts with a style yet.", "No icons available.", "Remove icon", "No colors available.",
            // 4.0.1: native chat and photo editor.
            "Continue recording", "Read at", "Edited at", "Read today at", "Edited today at", "Close picker after choosing an emoji or sticker",
            "Free crop", "Rotate", "Pencil", "Undo", "Red", "Blue", "Green",
            "Choose Text, then click the image to place it. Undo removes the last edit.",
            "Replace it in the message", "Send it as a new photo", "New call", "Hide tab", "Show hidden tabs", "Light", "Dark",
            // 4.1: «Edit profile», «Change photo» and «Use an emoji».
            "Edit profile", "Enter your name and add an optional profile photo.", "Number",
            "Chat automation", "Add a bot to reply to messages on your behalf.", "Add another account",
            "Choose photo", "Take photo", "Use an emoji", "You have no public channels", "Remove", "Add",
            "Everyone can see your bio.", "Only your contacts can see your bio.", "Nobody can see your bio.",
            "Everyone can see your birthday.", "Only your contacts can see your birthday.", "Nobody can see your birthday.",
            "(with exceptions)", "Change", "Nobody", "Show the year",
            "Remove birthday", "Remove bot", "Bot username", "More emoji", "Set",
            "You can choose a username on Telegram. People will be able to find you by it and contact you without knowing your phone number. You can use a–z, 0–9 and underscores; minimum length is 5 characters.",
            "Background",
            // 4.2: chat folders, QR codes and the scanner (strings.NATIVE_CHAT_KEYS).
            "%d chats", "1 chat", "Add chats", "Add chats to exclude", "Add chats to folder", "Add emoji",
            "Add folder", "Add this folder and join the checked chats?", "Add with QR code",
            "Anyone with this link can add the folder and join the chats you choose.", "Back", "Chat types",
            "Choose chats or types of chats that will appear in this folder.",
            "Choose chats or types of chats that will never appear in this folder.", "Colors", "Copied",
            "Create a folder", "Create an invite link",
            "Create folders for different groups of chats and quickly switch between them.", "Delete link",
            "Disable animations", "Display folder names for each chat in the chat list.", "Done", "Edit",
            "Edit folder", "Eliminar carpeta", "Eliminar esta carpeta de Telegram? Los chats se conservan.", "Emoji",
            "Enable animations", "Excluded chats", "Explore gifts", "Folder color", "Folder icon", "Folder name",
            "Folders", "Gifts", "Image saved to Photos.", "Included chats", "Join chats", "Join folder link",
            "Join the checked chats and add them to the folder?", "Leave folder", "Leave folder and its chats",
            "Leave folder, keep the chats", "Link copied.", "Link name", "New chats in this folder", "No color",
            "No gifts yet", "No new accessible chats in this folder.", "Not now", "Nueva carpeta",
            "Only groups and channels you can invite others to can be shared.", "QR code", "Remove emoji",
            "Remove gift", "Reorder", "Search",
            "Share access to some of this folder's groups and channels with others.", "Share folder", "Share…",
            "Show %d more chats", "Suggested folders", "Tap “Edit” to reorder or delete folders.",
            "The folder name must have 1 to 12 characters.", "This QR code does not belong to a Telegram account.",
            "This color will be used for the folder's tag in the chat list.",
            "Use any collectible gift you own to design your QR code.",
            // 4.2: chat themes and the emoji and sticker picker.
            "Telegram chat themes", "Visible to everyone in this chat.", "Keep the emoji and sticker picker open",
            "New theme", "Edit theme", "Theme name", "Pattern", "Accent", "Animated", "Colors", "Brightness", "Play gradient",
            // 4.2: photo editor and video notes.
            "Crop", "Original", "Square", "Mirror", "Straighten", "Horizontal perspective",
            "Vertical perspective", "Draw", "Marker", "Highlighter", "Neon", "Arrow", "Eraser", "Thickness",
            "Clear all", "Emoji", "Outline", "Font", "Alignment", "Adjust", "Enhance", "Contrast", "Exposure",
            "Saturation", "Warmth", "Fade", "Highlights", "Shadows", "Vignette", "Grain", "Sharpen", "Tint",
            "Radial", "Linear", "Curves", "Add a caption", "Reset", "Done", "Size", "Video message",
            "Switch camera", "Flash", "Lock recording", "Slide to cancel", "Mute", "Unmute", "Hold to record",
            "Allow camera and microphone access", "Trim start", "Trim end", "Playback speed", "Could not start recording.", "Nothing was recorded.",
            // 4.3: sticker editor.
            "Create sticker", "Cut out object", "Erase", "Restore", "Add outline", "Choose emoji for your sticker",
            "Send sticker", "Add to Favorites", "Add to pack", "New pack", "Pack name",
            "Duplicate", "Opacity", "Edit folders", "Select {count} items",
            // Telegram Mini Apps and cloud themes.
            "Business introduction", "Full screen", "Exit full screen", "Mini app",
            "Add to profile", "No messages yet", "Send a message or tap the sticker", "Music",
            "monthly users", "Open in Telegram", "Showing saved news", "Shuffle",
            "Repeat", "Packs", "View {count} packs",
            "Chat header gradient", "App name", "Account name", "Custom text", "Show my emoji status in the chat list header", "Stories in the chat list header",
            "Open profile instead of chat when tapping a story author",
            "Top gradient", "Gray background for pinned chats", "Telegram blur", "Show peer colors",
            "Bottom bar style", "Search bubble", "Show tab labels", "Tab color",
            "Tab order", "Third-party verification", "Colored silhouettes",
            "Move up", "Move down", "Música del perfil",
            "Open app", "Open mini app?", "Expand", "Close mini app?", "Mini app unavailable.",
            "My themes", "Edit a copy", "Save to Telegram", "Update Android System WebView to open mini apps.", "Open link?",
            // 4.3: albums and the writing bar.
            "Preview: not marked as read", "Mark as read", "Reply to photo", "Hide keyboard", "This reaction is from the pack", "Chats you haven't joined", "Save to Photos", "Maximum video size", "Never", "Delete all exceptions", "Delete all exceptions?",
        "Add exception", "Last seen and online", "Forwarded messages", "Peer-to-peer calls", "Groups and channels", "Find me by phone", "Always allow", "Never allow", "Automatic media download", "Other private chats", "Maximum file size",
            // 5.3.1: Telegram tools.
            "Quote selection", "Quote", "Link preview", "Message effects", "Search with bot", "Caption above", "Caption below",
            "Saved GIFs", "Member tags", "Forum view", "Invite links", "Moderation", "Restrict saving content",
            "Edit story", "Close friends", "Auto-delete messages", "Pattern colors", "Dimming",
            "Telegram tools", "Mentions", "Mark all mentions as read", "Media calendar", "Send as", "Send anonymously", "Use channel colors in News", "Story albums",
            "Public posts", "Telegram Business", "Quick replies", "Requests and recent actions", "Statistics", "Next mention",
            // Phase 4b: accessibility.
            "Move to next corner",
            // 4.0.1: strings.NATIVE_LIST_KEYS.
            "typing…", "recording a voice message…", "recording a video message…", "sending a video…", "sending a photo…",
            "sending a file…", "choosing a sticker…", "playing a game…", "sending a location…", "choosing a contact…",
            "sending media…", "Folder tags in the chat list", "Bottom tabs", "Transparent mode (Modern)",
            // 5.0.1: the top of a chat.
            "Loading earlier messages…", "Beginning of the conversation", "Compact chat list", "Reload", "Retry",
            // 5.1: the chat list's spoken labels.
            "Secret chat", "1 unread message", "%d unread messages", "Unread mentions", "Unread reactions",
            // 5.1: why a chat has no composer (send_rules.py).
            "Only admins can post in this channel.", "Sending messages is not allowed in this group.",
            "The admins of this group restricted you from writing here.", "You cannot send messages to this chat.",
            // 5.1: where a chat opens when it has unread messages.
            "Unread messages",
            // 5.1: a bot's reply keyboard under the composer.
            "Bot keyboard",
            // 5.1.1: «Tamaño de los chats» and the margin bands.
            "Chat size (%)", "Margin bands", "No bands", "Top", "Bottom", "Top and bottom",
            // 5.1.1: Telegram's search in the chat and the option that keeps the old one.
            "Classic in-chat search", "{current} of {total}", "No results", "Previous result", "Next result",
            "Show results as a list", "Show results in the chat", "Jump to date",
            // 5.1.1: what TalkBack says a forwarded message's «Reenviado de» header does.
            "Open the original message",
            // 5.1.1 (2): «Tamaño de las fotos» and the «Archivados» row that can be hidden.
            "Photo size (%)", "Archived chats in the chat list", "Hide archived chats", "Show archived chats",
        )
    }
}

private fun JSONObject.toMap(): Map<String, Any?> =
    keys().asSequence().associateWith { key -> opt(key).takeUnless { it == JSONObject.NULL } }
