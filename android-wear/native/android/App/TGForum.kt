// 4.0 phase 3e: a group with topics on Android, as forums.js: the list of its topics (openForumList,
// forumListView: search, «Cargar más», «Crear tema») and each topic's menu (forumTopicMenu: rename,
// close, hide, pin, delete). A topic's messages are TGConversation's (`open(peer, topic)`), drawn by the
// chat screens. As native/ios/App/TGForum.swift. Plain Kotlin like TGContacts: it runs (and is tested)
// on a desktop JVM; TGForumViews.kt draws it.
package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONObject

data class TGForumsState(
    /** Chats the core answered «forum» for though their row did not say so (a group in common, a search). */
    val known: Set<Long> = emptySet(),
    /** The forum whose topics are on screen, and those topics (null until they arrive). */
    val peer: Long? = null,
    val topics: List<TGForumTopic>? = null,
    val more: Boolean = false,
    val canCreate: Boolean = false,
    val busy: Boolean = false,
    val failed: String? = null,
    /** The search, as it was last asked. */
    val query: String = "",
) {
    /** Whether [chat] opens as a list of topics. */
    fun isForum(chat: TGChat): Boolean = chat.forum || chat.id in known

    /** The topics of [forum], when they are the ones here. */
    fun topicsOf(forum: Long): List<TGForumTopic>? = if (peer == forum) topics else null
}

/** What a topic's menu asks for before it acts. */
sealed interface TGTopicPrompt {
    data object Create : TGTopicPrompt
    data class Rename(val topic: TGForumTopic) : TGTopicPrompt
    data class Delete(val topic: TGForumTopic) : TGTopicPrompt
}

/** One choice of a topic's menu: its text (already translated), whether it destroys, and what it does. */
data class TGTopicChoice(val text: String, val icon: String, val danger: Boolean, val action: () -> Unit)

/** Only events newer than a given page request overlay that page. No drafts survive a later refresh. */
internal class TGTopicChanges {
    private val drafts = mutableMapOf<Long, TGForumTopic>()
    private val votes = mutableMapOf<Long, Int>()
    private val reactions = mutableMapOf<Long, Int>()
    private val mentions = mutableMapOf<Long, Int>()

    fun draft(id: Long, record: JSONObject) { drafts[id] = TGForumTopic(id, "").withDraft(record) }
    fun count(id: Long, value: Int, polls: Boolean) { (if (polls) votes else reactions)[id] = value }
    fun mentions(id: Long, value: Int) { mentions[id] = value }

    fun apply(row: TGForumTopic): TGForumTopic {
        val draft = drafts[row.id]
        if (draft == null && row.id !in votes && row.id !in reactions && row.id !in mentions) return row
        return row.copy(draft = draft?.draft ?: row.draft, hasDraft = draft?.hasDraft ?: row.hasDraft,
            mentions = mentions[row.id] ?: row.mentions,
            pollVotes = votes[row.id] ?: row.pollVotes, reactions = reactions[row.id] ?: row.reactions)
    }

    fun rows(value: Any?) = TGForumTopic.list(value).map(::apply)
}

class TGForums(private val store: TGStore, private val scope: CoroutineScope) {
    private val reads = mutableSetOf<TGTopicChanges>()

    private suspend fun <T> read(work: suspend () -> T): Pair<T, TGTopicChanges> {
        val events = TGTopicChanges()
        reads.add(events)
        return try { work() to events } finally { reads.remove(events) }
    }
    private val mutable = MutableStateFlow(TGForumsState())
    val state: StateFlow<TGForumsState> = mutable.asStateFlow()
    private val api get() = store.client.api
    @Volatile private var account: String? = null
    @Volatile private var cursor: Any? = null
    /** Later pages were added: a refresh keeps them after the first one. */
    @Volatile private var paged = false
    @Volatile private var revision = 0
    /** 5.1: the refreshes' own count, and the search the latest load asked for. A refresh used to bump [revision]:
     *  a search or «Cargar más» on its way then returned without clearing `busy` (a spinner for ever and a dead
     *  «Cargar más»), and the refresh could bring the previous search's topics. */
    @Volatile private var refreshes = 0
    @Volatile private var asking = ""

    private fun message(error: Exception): String = (error as? TGClientError.Core)?.message ?: store.t("Error")

    private fun current(peer: Long, token: Int): Boolean {
        val shell = store.state.value
        return mutable.value.peer == peer && revision == token && account == shell.account && !shell.locked
    }

    private fun next(page: JSONObject?): Any? = page?.opt("next_cursor")?.takeIf { it != JSONObject.NULL }

    internal fun receiveDraft(event: TGEvent) {
        val data = event.data as? JSONObject ?: return
        val owner = account ?: return
        val topic = (data.opt("thread_root") as? Number)?.toLong() ?: return
        val peer = data.optLong("peer")
        if ((event.account != null && event.account != owner) || !current(peer, revision)) return
        val record = data.draftFor(owner, topic) ?: return
        reads.forEach { it.draft(topic, record) }
        mutable.update { state ->
            if (state.peer != peer || owner != account) state else state.copy(topics = state.topics?.map {
                if (it.id == topic) it.withDraft(record) else it
            })
        }
    }

    internal fun reactionCount(peer: Long, topic: Long, count: Int, polls: Boolean = false) {
        if (mutable.value.peer == peer) reads.forEach { it.count(topic, count, polls) }
        mutable.update { old ->
            if (old.peer != peer) old else old.copy(topics = old.topics?.map {
                if (it.id != topic) it else if (polls) it.copy(pollVotes = count) else it.copy(reactions = count)
            })
        }
    }

    internal fun mentionCount(peer: Long, topic: Long, count: Int) {
        if (!current(peer, revision)) return
        reads.forEach { it.mentions(topic, count) }
        mutable.update { old -> old.copy(topics = old.topics?.map {
            if (it.id == topic) it.copy(mentions = count) else it
        }) }
    }

    fun remember(peer: Long) = mutable.update { it.copy(known = it.known + peer) }

    /** Follows the shell: another account, the lock or signing out empties everything. */
    fun follow() {
        val now = mutable.value
        if (now.peer == null && now.known.isEmpty()) return
        val shell = store.state.value
        if (shell.locked || shell.stage != TGStage.READY || shell.account != account) {
            clear()
            mutable.update { it.copy(known = emptySet()) }
        }
    }

    private fun clear() {
        reads.clear()
        cursor = null
        paged = false
        asking = ""
        revision += 1
        mutable.update { TGForumsState(known = it.known) }
    }

    /** The forum's screen came: its topics, from the first page (the core then knows its list is open). */
    suspend fun show(peer: Long) {
        val now = mutable.value
        if (now.peer == peer && now.topics != null && account == store.state.value.account) {
            // Back from one of its topics: what changed meanwhile, keeping the pages already here.
            refresh()
            return
        }
        clear()
        account = store.state.value.account
        mutable.update { it.copy(peer = peer) }
        load("", opening = true)
    }

    /** The first page for [query]; [opening] tells the core the list itself is on screen. */
    suspend fun load(query: String, opening: Boolean = false) {
        val peer = mutable.value.peer ?: return
        revision += 1
        val token = revision
        asking = query
        mutable.update { it.copy(busy = true) }
        try {
            val (page, events) = read {
                api.forumTopics(peer = peer, query = query.trim(), account = account ?: Unset,
                    openView = if (opening) true else Unset) as? JSONObject
            }
            if (!current(peer, token)) return
            cursor = next(page)
            paged = false
            mutable.update {
                it.copy(topics = events.rows(page?.optJSONArray("topics")), more = cursor != null,
                    canCreate = page?.optBoolean("can_create") ?: false, query = query, failed = null, busy = false)
            }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (!current(peer, token)) return
            mutable.update { it.copy(failed = message(error), topics = it.topics ?: emptyList(), busy = false) }
        } finally {
            // 5.1: an answer that came too late (the lock, another account) still ends its own wait; a newer
            // request, if there is one, owns `busy`.
            if (token == revision) mutable.update { if (it.busy) it.copy(busy = false) else it }
        }
    }

    /** «Cargar más»: the next page, after the ones already here. */
    suspend fun loadMore() {
        val now = mutable.value
        val peer = now.peer ?: return
        val from = cursor ?: return
        if (!now.more || now.busy) return
        revision += 1
        val token = revision
        mutable.update { it.copy(busy = true) }
        try {
            val (page, events) = read {
                api.forumTopics(peer = peer, query = now.query.trim(), cursor = from, account = account ?: Unset) as? JSONObject
            }
            if (!current(peer, token)) return
            cursor = next(page)
            paged = true
            mutable.update { old ->
                val seen = old.topics.orEmpty().map { it.id }.toSet()
                old.copy(topics = old.topics.orEmpty() + events.rows(page?.optJSONArray("topics")).filter { it.id !in seen },
                    more = cursor != null, busy = false)
            }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (!current(peer, token)) return
            mutable.update { it.copy(busy = false) }
            store.showToast(message(error))
        } finally {
            if (token == revision) mutable.update { if (it.busy) it.copy(busy = false) else it }
        }
    }

    /** Something changed in the forum (the core's `forum_topics`): the first page again, keeping the
     *  later ones that were loaded (forums.js refreshTopics). */
    suspend fun refresh() {
        val now = mutable.value
        val peer = now.peer ?: return
        if (now.topics == null) return
        // A search or a page asked for since then wins over this refresh; a newer refresh replaces it.
        val token = revision
        refreshes += 1
        val mine = refreshes
        val query = asking
        val (page, events) = try {
            read { api.forumTopics(peer = peer, query = query.trim(), account = account ?: Unset) as? JSONObject }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            null
        } ?: return
        if (page == null || !current(peer, token) || mine != refreshes) return
        val fresh = events.rows(page.optJSONArray("topics"))
        val ids = fresh.map { it.id }.toSet()
        val following = next(page)
        val older = if (paged && following != null) mutable.value.topics.orEmpty().filter { it.id !in ids } else emptyList()
        if (older.isEmpty()) {
            cursor = following
            paged = false
        }
        mutable.update { old ->
            old.copy(topics = fresh + older, more = if (older.isEmpty()) following != null else old.more, query = query,
                canCreate = if (page.has("can_create")) page.optBoolean("can_create") else old.canCreate)
        }
    }

    /** The core's `forum_topics` event for this forum, about one of its topics or all of them. */
    fun changed(peer: Long, topic: Long? = null) {
        if (mutable.value.peer != peer) return
        scope.launch {
            refresh()
            if (topic != null) recheck(peer, topic)
        }
    }

    /** [id] changed and may be in a later page, which the refresh leaves as it was: that topic again,
     *  or gone when Telegram no longer has it. */
    private suspend fun recheck(peer: Long, id: Long) {
        if (mutable.value.peer != peer || mutable.value.topics?.any { it.id == id } != true) return
        val token = revision
        val (info, events) = try {
            read { api.forumTopicInfo(peer = peer, topicId = id, account = account ?: Unset) }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            return
        }
        if (!current(peer, token)) return
        val fresh = TGForumTopic.from(info)?.let(events::apply)
        if (fresh == null && info != null && info != JSONObject.NULL) return
        mutable.update { old ->
            old.copy(topics = old.topics?.let { rows -> if (fresh == null) rows.filter { it.id != id } else rows.map { if (it.id == id) fresh else it } })
        }
    }

    /** «Crear tema»: the new topic, or null (and why as a notice). */
    suspend fun create(title: String): TGForumTopic? {
        val peer = mutable.value.peer ?: return null
        return try {
            val result = api.forumManage(peer = peer, action = "create", title = title, account = account ?: Unset)
            store.play(TGHaptic.SUCCESS)
            TGForumTopic.from(result)
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            store.showToast(message(error))
            store.play(TGHaptic.ERROR)
            null
        }
    }

    /** A change to a topic (forums.js forumTopicMenu): `edit` with a title, closed or hidden; `pin`; `delete`. */
    suspend fun manage(topic: TGForumTopic, action: String, title: String? = null, closed: Boolean? = null,
                       hidden: Boolean? = null, pinned: Boolean? = null, peer: Long? = null): Boolean {
        val forum = peer ?: mutable.value.peer ?: return false
        return try {
            api.forumManage(peer = forum, action = action, topicId = topic.id, title = title ?: Unset, closed = closed ?: Unset,
                hidden = hidden ?: Unset, pinned = pinned ?: Unset, account = store.state.value.account ?: Unset)
            store.play(TGHaptic.SUCCESS)
            adoptChange(topic.id, action, title, closed, hidden, pinned, forum)
            true
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            store.showToast(message(error))
            store.play(TGHaptic.ERROR)
            false
        }
    }

    /** What was just changed, in the topics already here: the refresh only brings the first page again,
     *  and a topic of a later page would otherwise stay as it was (or stay after being deleted). */
    private fun adoptChange(id: Long, action: String, title: String?, closed: Boolean?, hidden: Boolean?, pinned: Boolean?, forum: Long) =
        mutable.update { old ->
            val rows = old.topics
            if (old.peer != forum || rows == null || rows.none { it.id == id }) return@update old
            old.copy(topics = if (action == "delete") rows.filter { it.id != id } else rows.map { row ->
                if (row.id != id) row
                else if (action == "pin") row.copy(pinned = pinned ?: row.pinned)
                else row.copy(title = title ?: row.title, closed = closed ?: row.closed, hidden = hidden ?: row.hidden)
            })
        }

    /** The choices of a topic's menu, in the web's order, with what each one does. */
    fun choices(topic: TGForumTopic, open: () -> Unit, ask: (TGTopicPrompt) -> Unit): List<TGTopicChoice> {
        val items = mutableListOf(TGTopicChoice(store.t("Abrir tema"), "chat", false, open))
        if (topic.canEdit) {
            items += TGTopicChoice(store.t("Cambiar nombre"), "edit", false) { ask(TGTopicPrompt.Rename(topic)) }
            items += TGTopicChoice(store.t(if (topic.closed) "Reabrir tema" else "Cerrar tema"), if (topic.closed) "unlock" else "lock", false) {
                scope.launch { manage(topic, "edit", closed = !topic.closed) }
            }
        }
        if (topic.canHide) {
            items += TGTopicChoice(store.t(if (topic.hidden) "Mostrar tema" else "Ocultar tema"), if (topic.hidden) "show" else "hide", false) {
                scope.launch { manage(topic, "edit", hidden = !topic.hidden) }
            }
        }
        if (topic.canPin) {
            items += TGTopicChoice(store.t(if (topic.pinned) "Desfijar" else "Fijar"), if (topic.pinned) "unpin" else "pin", false) {
                scope.launch { manage(topic, "pin", pinned = !topic.pinned) }
            }
        }
        if (topic.canDelete) items += TGTopicChoice(store.t("Eliminar tema"), "delete", true) { ask(TGTopicPrompt.Delete(topic)) }
        return items
    }
}
