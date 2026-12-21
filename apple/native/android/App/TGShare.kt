// 4.0 phase 3c: choosing the chat that receives something, as app.js's forward view
// (chooseForwardTarget, forwardTo): messages being forwarded or contact cards being shared, with
// the topic of a forum (forums.js chooseForumTarget). As native/ios/App/TGShare.swift. Plain Kotlin
// like TGContacts: it runs (and is tested) on a desktop JVM; TGShareViews.kt draws it.
package org.tgas.nativeui

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import org.json.JSONArray
import org.json.JSONObject

/** What goes to the chosen chat (app.js state.forwarding). */
sealed interface TGShareRequest {
    /** Messages of [peer], by their ids. */
    data class Messages(val peer: Long, val ids: List<Long>) : TGShareRequest

    /** The contact cards of these people. */
    data class Contacts(val people: List<Long>) : TGShareRequest

    /** Phase 3q: a story of [peer] (stories.js shareStory): to a chat, never to a forum's topic. */
    data class Story(val peer: Long, val id: Long) : TGShareRequest
}

/** A forum's topic (forums.js topicRow): its name, state, colour and what this account may do with it. */
data class TGForumTopic(
    val id: Long,
    val title: String,
    val closed: Boolean = false,
    val hidden: Boolean = false,
    val pinned: Boolean = false,
    val unread: Int = 0,
    /** Its colour (0xRRGGBB) and, when it has one, the custom emoji it shows instead of «#». */
    val iconColor: Int? = null,
    val iconEmoji: String? = null,
    val canSend: Boolean = true,
    val canEdit: Boolean = false,
    val canHide: Boolean = false,
    val canPin: Boolean = false,
    val canDelete: Boolean = false,
    val reactions: Int = 0,
    val pollVotes: Int = 0,
    val draft: String = "",
    val hasDraft: Boolean = draft.isNotBlank(),
    val mentions: Int = 0,
) {
    /** Replies, attachments and unsupported cloud drafts can have no text. */
    fun withDraft(record: JSONObject): TGForumTopic {
        val text = (record.opt("text") as? String).orEmpty().trim()
        val present = record.optBoolean("has_draft") || record.optBoolean("unsupported") || text.isNotEmpty() ||
            !record.isNull("reply") || (record.optJSONArray("files")?.length() ?: 0) > 0
        return copy(draft = text, hasDraft = present)
    }

    /** «Tema cerrado · Oculto», by the catalogue's keys; empty for an ordinary topic. */
    val statusKeys: List<String> get() = listOfNotNull(if (closed) "Tema cerrado" else null, if (hidden) "Oculto" else null)

    companion object {
        fun from(value: Any?): TGForumTopic? {
            val item = value as? JSONObject ?: return null
            if (!item.has("id") || item.isNull("id")) return null
            fun flag(key: String) = item.optBoolean(key)
            return TGForumTopic(
                id = item.optLong("id"),
                title = if (item.isNull("title")) "" else item.optString("title"),
                closed = flag("closed"),
                hidden = flag("hidden"),
                pinned = flag("pinned"),
                unread = item.optInt("unread_count"),
                reactions = item.optInt("reactions"),
                pollVotes = item.optInt("poll_votes").coerceAtLeast(0),
                mentions = item.optInt("mentions").coerceAtLeast(0),
                draft = item.opt("draft") as? String ?: "",
                hasDraft = flag("has_draft") || (item.opt("draft") as? String)?.isNotBlank() == true,
                iconColor = if (item.isNull("icon_color") || !item.has("icon_color")) null else item.optInt("icon_color"),
                iconEmoji = if (item.isNull("icon_emoji_id") || !item.has("icon_emoji_id")) null
                    else item.optString("icon_emoji_id").takeIf { it.isNotEmpty() },
                canSend = item.optBoolean("can_send", true),
                canEdit = flag("can_edit"),
                canHide = flag("can_hide"),
                canPin = flag("can_pin"),
                canDelete = flag("can_delete"),
            )
        }

        fun list(value: Any?): List<TGForumTopic> {
            val rows = value as? JSONArray ?: return emptyList()
            return (0 until rows.length()).mapNotNull { from(rows.opt(it)) }
        }
    }
}

data class TGSharingState(
    /** The sheet shows while there is something to send. */
    val request: TGShareRequest? = null,
    /** The search of the chats, or of the topics once a forum was chosen. */
    val query: String = "",
    /** The forum whose topic is being chosen, its topics (null until they arrive) and whether there are more. */
    val forum: TGChat? = null,
    val topics: List<TGForumTopic>? = null,
    val moreTopics: Boolean = false,
    val busy: Boolean = false,
    /** Why the last try failed: the app's short notice would stay under the sheet. */
    val problem: String? = null,
) {
    /** The chats to choose from: the list's, then the archived ones already loaded, by the search. */
    fun candidates(chats: TGChatsState, saved: String): List<TGChat> {
        val known = chats.chats.map { it.id }.toSet()
        val all = chats.chats + chats.archived.orEmpty().filter { it.id !in known }
        val needle = query.trim().lowercase()
        return if (needle.isEmpty()) all
        else all.filter { needle in it.name.lowercase() || (it.isSelf && needle in saved.lowercase()) }
    }
}

class TGSharing(private val store: TGStore) {
    private val mutable = MutableStateFlow(TGSharingState())
    val state: StateFlow<TGSharingState> = mutable.asStateFlow()
    private val api get() = store.client.api
    private var account: String? = null
    private var cursor: Any? = null
    private var topicQuery = ""

    private fun current(request: TGShareRequest): Boolean =
        mutable.value.request == request && store.state.value.let { it.account == account && !it.locked }

    private fun message(error: Exception): String = (error as? TGClientError.Core)?.message ?: store.t("Error")

    /** Opens the sheet for [request]. */
    fun show(request: TGShareRequest) {
        account = store.state.value.account
        cursor = null
        topicQuery = ""
        mutable.value = TGSharingState(request = request)
    }

    fun cancel() {
        cursor = null
        topicQuery = ""
        mutable.value = TGSharingState()
    }

    /** Follows the shell: another account, the lock or signing out closes the sheet. */
    fun follow() {
        if (mutable.value.request == null) return
        val shell = store.state.value
        if (shell.locked || shell.stage != TGStage.READY || shell.account != account) cancel()
    }

    fun search(text: String) = mutable.update { it.copy(query = text) }

    /** A chat was chosen: a forum asks for the topic first; anything else receives it now. True once sent. */
    suspend fun choose(chat: TGChat): Boolean {
        val old = mutable.value
        val request = old.request ?: return false
        if (old.busy) return false
        if (chat.forum && request !is TGShareRequest.Story) {
            mutable.update { it.copy(forum = chat, query = "", topics = null, moreTopics = false, problem = null) }
            loadTopics(reset = true)
            return false
        }
        return send(request, chat.id, null)
    }

    suspend fun choose(topic: TGForumTopic): Boolean {
        val old = mutable.value
        val request = old.request ?: return false
        val forum = old.forum ?: return false
        if (old.busy) return false
        return send(request, forum.id, topic.id)
    }

    /** Back from the topics to the chats. */
    fun leaveForum() = mutable.update { it.copy(forum = null, topics = null, moreTopics = false, query = "", problem = null) }

    /** The forum's topics: the first page (again when the search changed), or the next one. */
    suspend fun loadTopics(reset: Boolean = false) {
        val old = mutable.value
        val request = old.request ?: return
        val forum = old.forum ?: return
        if (old.busy) return
        if (reset) {
            cursor = null
            topicQuery = old.query.trim()
        }
        mutable.update { it.copy(busy = true) }
        try {
            val result = api.forumTopics(peer = forum.id, query = topicQuery, cursor = cursor ?: JSONObject.NULL, account = account) as? JSONObject
            if (!current(request)) return
            // 5.1: «Volver» while the topics came left the sheet busy for good: no chat could be chosen any more.
            if (mutable.value.forum != forum) return mutable.update { it.copy(busy = false) }
            val page = TGForumTopic.list(result?.optJSONArray("topics")).filter { it.canSend }
            cursor = result?.opt("next_cursor")?.takeIf { it != JSONObject.NULL }
            mutable.update { now ->
                val known = now.topics.orEmpty()
                now.copy(busy = false, moreTopics = cursor != null,
                    topics = if (reset) page else known + page.filter { new -> known.none { it.id == new.id } })
            }
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            if (current(request)) mutable.update {
                if (it.forum != forum) it.copy(busy = false)
                else it.copy(busy = false, problem = message(error), topics = it.topics ?: emptyList())
            }
        }
    }

    /** 5.1: the topics for what the search says, once the page on its way has arrived (a search typed meanwhile
     *  was dropped, and the list kept answering the old one). */
    suspend fun searchTopics() {
        val now = mutable.first { !it.busy || it.forum == null }
        if (now.forum == null || (now.topics != null && now.query.trim() == topicQuery)) return
        loadTopics(reset = true)
    }

    private suspend fun send(request: TGShareRequest, target: Long, topic: Long?): Boolean {
        mutable.update { it.copy(busy = true, problem = null) }
        val topicValue: Any = topic ?: JSONObject.NULL
        return try {
            val notice = when (request) {
                is TGShareRequest.Contacts -> {
                    api.shareContacts(target = target, people = JSONArray(request.people), account = account, topicId = topicValue)
                    "Contact shared."
                }
                is TGShareRequest.Story -> {
                    api.storyShare(account = account, peer = request.peer, id = request.id, target = target)
                    "Story shared."
                }
                is TGShareRequest.Messages -> {
                    val result = if (request.ids.size == 1) {
                        api.forward(peer = request.peer, id = request.ids[0], destination = target, account = account, topicId = topicValue)
                    } else {
                        api.forwardMany(peer = request.peer, ids = JSONArray(request.ids.sorted()), destination = target,
                            account = account, topicId = topicValue)
                    }
                    if ((result as? JSONObject)?.optBoolean("queued") == true) "Accion guardada; se enviara al volver la conexion."
                    else "Enviado."
                }
            }
            if (!current(request)) return false
            cancel()
            store.showToast(store.t(notice))
            store.play(TGHaptic.SUCCESS)
            true
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            if (current(request)) {
                mutable.update { it.copy(busy = false, problem = message(error)) }
                store.play(TGHaptic.ERROR)
            }
            false
        }
    }
}
