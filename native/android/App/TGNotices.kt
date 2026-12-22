// 4.0, phase 3w: the notice of a new message while the app is open (app.js EVENTS.message_notice and
// #message-notice): who wrote and what, at the top over every screen. A tap opens the chat, in its
// account; «Reply» answers from the notice (reply_to_notice) when the core offers it. It leaves alone
// after 5.5 s unless a reply is being written (a newer notice then waits behind it), and goes when the
// app locks, the account changes or the core withdraws its reply (notice_revoked).
// Also the chat of a tapped Android notification (app.js openAndroidNotification): notification_route
// and take_notification_chat, switching or choosing the account first.
package org.tgas.nativeui

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import org.json.JSONObject

/** One notice as core.py sends it: the account and chat, the title, the text and, in groups, the
 *  conversation and the sender (for the photo); [reply] is the token reply_to_notice takes. */
data class TGNotice(
    val serial: Int,
    val account: String,
    val peer: Long,
    val title: String,
    val body: String,
    val emoji: List<TGDraftEmoji> = emptyList(),
    val conversation: String,
    val sender: Long?,
    val reply: String?,
) {
    companion object {
        fun from(value: Any?, serial: Int): TGNotice? {
            val data = value as? JSONObject ?: return null
            val account = data.optString("account")
            if (account.isEmpty() || !data.has("peer") || data.isNull("peer")) return null
            return TGNotice(
                serial = serial,
                account = account,
                peer = data.optLong("peer"),
                title = data.optString("title").ifEmpty { "TeleGraph" },
                body = data.optString("body"),
                emoji = TGDraftEmoji.placed(data.optJSONArray("emojis"), data.optString("body")),
                conversation = data.optString("conversation"),
                sender = if (data.isNull("sender") || !data.has("sender")) null else data.optLong("sender"),
                reply = if (data.isNull("reply")) null else data.optString("reply").ifEmpty { null },
            )
        }
    }
}

/** A chat a tapped notice (or notification) asks the main list to open, once [account] is the list's. */
data class TGNoticeOpening(val account: String, val chat: TGChat)

data class TGNoticeState(
    val current: TGNotice? = null,
    /** «Reply» was pressed: the field takes the place of the text until it is sent or cancelled. */
    val editing: Boolean = false,
    val text: String = "",
    /** Under the field after a reply that did not go: «Sin conexion» or «No disponible». */
    val status: String? = null,
    val sending: Boolean = false,
    /** After the first try the text stays as it was: a timeout may follow acceptance, so only the same
     *  text with the same token may go again, and only when the try failed for the connection. */
    val tried: Boolean = false,
    val canSend: Boolean = true,
    val opening: TGNoticeOpening? = null,
)

class TGNotices(private val store: TGStore) {
    private val mutable = MutableStateFlow(TGNoticeState())
    val state: StateFlow<TGNoticeState> = mutable.asStateFlow()
    private var waiting: TGNotice? = null
    private var serial = 0
    /** The chat of a tapped notification, kept until its account is chosen or selected. */
    private var route: Pair<String, Long>? = null
    private var routing = false

    /** A chat window of its own (Android's multiwindow task) shows no notices and takes no notification. */
    private val main get() = store.client.windowAccount == null

    /** The `message_notice` event. */
    fun receive(data: Any?) {
        if (store.state.value.locked || !main) return
        val notice = TGNotice.from(data, ++serial) ?: return
        val now = mutable.value
        if (now.editing && now.current != null) waiting = notice else show(notice)
    }

    private fun show(notice: TGNotice) = mutable.update { TGNoticeState(current = notice, opening = it.opening) }

    /** The `notice_revoked` event: the reply tokens that no longer work. */
    fun revoked(data: Any?) {
        val list = data as? org.json.JSONArray ?: return
        val tokens = (0 until list.length()).mapNotNull { list.opt(it) as? String }.toSet()
        if (waiting?.reply in tokens) waiting = null
        if (mutable.value.current?.reply in tokens) dismiss()
    }

    /** Gone (its time, «Cancelar», a swipe, sent): the notice that waited behind a reply comes next. */
    fun dismiss(serial: Int? = null) {
        val current = mutable.value.current ?: return
        if (serial != null && current.serial != serial) return
        mutable.update { TGNoticeState(opening = it.opening) }
        waiting?.let { next ->
            waiting = null
            show(next)
        }
    }

    /** Locked, another account or the store stopped: nothing stays. */
    fun clear() {
        waiting = null
        route = null
        mutable.value = TGNoticeState()
    }

    fun startReply() = mutable.update { if (it.current?.reply != null) it.copy(editing = true) else it }

    fun edit(text: String) = mutable.update { if (it.tried) it else it.copy(text = text) }

    /** The list opened the chat. */
    fun opened() = mutable.update { it.copy(opening = null) }

    /** A tap: the chat, switching first to the notice's account as the web does. */
    suspend fun open() {
        val notice = mutable.value.current ?: return
        waiting = null
        mutable.update { TGNoticeState(opening = it.opening) }
        go(notice.account, notice.peer, notice.title)
    }

    private suspend fun go(account: String, peer: Long, title: String): Boolean {
        if (store.state.value.locked) return false
        if (store.state.value.account != account) {
            if (store.state.value.accounts.none { it.key == account }) return false
            try {
                store.client.api.accountSelect(key = account)
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
                return false
            }
            store.synchronize()
        }
        val now = store.state.value
        if (now.locked || now.stage != TGStage.READY || now.account != account) return false
        val chat = store.chats.state.value.chat(peer) ?: TGChat(id = peer, name = title)
        mutable.update { it.copy(opening = TGNoticeOpening(account, chat)) }
        return true
    }

    suspend fun send() {
        val now = mutable.value
        val notice = now.current ?: return
        val token = notice.reply ?: return
        if (!now.canSend || now.sending || now.text.isBlank() || store.state.value.locked) return
        mutable.update { it.copy(sending = true, tried = true) }
        val result = try {
            store.client.api.replyToNotice(token = token, text = now.text) as? String ?: ""
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            "offline"
        }
        if (mutable.value.current?.serial != notice.serial) return
        if (result == "sent") {
            store.play(TGHaptic.SUCCESS)
            dismiss()
            return
        }
        store.play(TGHaptic.ERROR)
        mutable.update {
            it.copy(sending = false, status = store.t(if (result == "offline") "Sin conexion" else "No disponible"),
                canSend = result == "offline")
        }
    }

    /**
     * app.js openAndroidNotification: on `notification_route`, after each `stage` event, at start and
     * when the app comes back. The chat waits while the person chooses the account at startup.
     */
    suspend fun route() {
        val now = store.state.value
        if (!main || !now.started || now.locked || now.accounts.isEmpty() || routing || now.stage !in setOf(TGStage.CHOOSE_ACCOUNT, TGStage.READY)) return
        routing = true
        try {
            (runCatching { store.client.api.takeNotificationChat() }.getOrNull() as? JSONObject)?.let { found ->
                val account = found.optString("account")
                if (found.optBoolean("home_icon")) {
                    // A home icon chooses a saved account. It never opens a conversation.
                    route = null
                    val live = store.state.value
                    val target = live.accounts.firstOrNull { it.key == account } ?: return
                    if (live.locked) return
                    if (live.stage == TGStage.CHOOSE_ACCOUNT) {
                        store.choose(target, live.askAccountAtStartup)
                    } else if (live.stage == TGStage.READY && live.account != account) {
                        store.select(target)
                    }
                    return
                }
                if (account.isNotEmpty() && found.has("peer")) route = account to found.optLong("peer")
            }
            val (account, peer) = route ?: return
            if (store.state.value.locked) return
            val known = store.state.value.accounts.firstOrNull { it.key == account }
            if (known == null) {
                route = null
                return
            }
            if (store.state.value.stage == TGStage.CHOOSE_ACCOUNT) {
                store.choose(known, store.state.value.askAccountAtStartup)
                return
            }
            if (go(account, peer, store.chats.state.value.chat(peer)?.name ?: "")) route = null
        } finally {
            routing = false
        }
    }
}
