// Independent chat windows. The main TGConversation never changes its reading position here.
package org.tgas.nativeui

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import org.json.JSONArray
import org.json.JSONObject

/** A cloud draft belongs to a single account and thread. A malformed thread must not clear the main draft. */
internal fun JSONObject.draftFor(owner: String?, thread: Long?): JSONObject? {
    if (owner == null || (!isNull("account") && optString("account") != owner)) return null
    val root = if (isNull("thread_root")) null else when (val raw = opt("thread_root")) {
        is Int -> raw.toLong()
        is Long -> raw
        else -> return null
    }
    if (root != thread) return null
    // A clear is an ordinary record with empty text. Ignore malformed or missing records.
    return optJSONObject("record")?.takeIf { it.opt("text") is String }
}

data class TGWindowDraft(val text: String = "", val reply: Long? = null, val files: List<TGAttachment> = emptyList(),
                         val quality: String? = null, val formats: List<TGDraftFormat> = emptyList(),
                         val emojis: List<TGDraftEmoji> = emptyList()) {
    fun edit(value: String) = copy(text = value, formats = TGDraftFormat.follow(formats, value),
        emojis = TGDraftEmoji.follow(emojis, text, value))
    fun spans() = TGDraftFormat.spans(formats, text)
    fun custom() = TGDraftEmoji.spans(emojis, text)
    companion object {
        fun from(record: JSONObject?): TGWindowDraft {
            record ?: return TGWindowDraft()
            val text = record.optString("text")
            val files = record.optJSONArray("files")
            return TGWindowDraft(text, (record.opt("reply") as? Number)?.toLong(),
                (0 until (files?.length() ?: 0)).mapNotNull { i ->
                    when (val file = files!!.opt(i)) {
                        is JSONObject -> file.optString("key").takeIf(String::isNotBlank)?.let { key ->
                            TGAttachment(key, file.optString("name", key), file.optLong("size"))
                        }
                        is String -> file.takeIf(String::isNotBlank)?.let { TGAttachment(it, it, 0) }
                        else -> null
                    }
                }, record.opt("photo_quality") as? String,
                TGDraftFormat.list(record.opt("formats"), text), TGDraftEmoji.list(record.opt("custom"), text))
        }
    }
}

/** Replay only events that arrived while an auxiliary page was in flight. A newer
 *  history replaces it, while edits and deletions also apply to rows not loaded yet. */
internal class TGWindowPage(val topic: Long?) {
    private val changed = mutableMapOf<Long, TGMessage>()
    private val added = mutableSetOf<Long>()
    val deleted = mutableSetOf<Long>()
    var history = false
    var readThrough = 0L

    fun change(message: TGMessage, edit: Boolean) {
        if (message.id in deleted || (topic != null && message.topicId != topic)) return
        if (!edit) added.add(message.id)
        changed[message.id] = message
    }

    fun merge(rows: List<TGMessage>, now: List<TGMessage>): List<TGMessage> {
        if (history) return now
        val base = rows.ifEmpty { now }
        if (changed.isEmpty() && deleted.isEmpty() && readThrough == 0L) return base
        val result = base.associateByTo(mutableMapOf()) { it.id }
        for ((key, message) in changed) if (key in result || key in added) result[key] = message
        for (key in deleted) result.remove(key)
        return result.values.sortedBy { it.id }.takeLast(200).map {
            if (it.out && it.id <= readThrough && !it.read) it.copy(read = true) else it
        }
    }

    fun changedIds(): Set<Long> = deleted + changed.keys
}

data class TGWindowRect(val x: Int = 12, val y: Int = 70, val w: Int = 400, val h: Int = 560)
data class TGWindow(val chat: TGChat, val account: String, val token: Long, val rect: TGWindowRect,
    val system: Boolean = false, val docked: Boolean = false, val minimized: Boolean = false,
    val opened: Boolean = false, val error: String? = null, val messages: List<TGMessage> = emptyList(),
    val draft: TGWindowDraft = TGWindowDraft(), val dirty: Boolean = false, val sending: Boolean = false,
    val captionAbove: Boolean = false,
    val draftUnsupported: Boolean = false,
    val topic: TGForumTopic? = null, val topics: List<TGForumTopic> = emptyList(), val next: Any? = null,
    val language: String? = null, val translations: Map<Long, TGTranslation> = emptyMap(),
    val busy: Boolean = false, val translationRound: Long = 0,
    val canSend: Boolean = true, val permissionEpoch: Long = 0L) {
    val composes get() = canSend && (!forum || topic?.canSend == true)
    val peer get() = chat.id
    val movableCaption get() = chat.kind != "secret" && draft.files.isNotEmpty() && draft.quality != "original" &&
        draft.text.isNotBlank() && draft.files.all { it.isPhoto || it.name.substringAfterLast('.', "").lowercase() in listOf("mp4", "mov", "m4v") }
    val forum get() = chat.forum

    fun withTranslation(data: JSONObject, direction: String): TGWindow {
        if (!data.has("translate")) return this
        val language = data.opt("translate") as? String
        val found = TGTranslation.map(data.opt("translated"))
        val merged = if (this.language == language) translations + found else found
        return copy(language = language, translationRound = if (this.language != language) translationRound + 1 else translationRound,
            translations = if (language == null) emptyMap() else merged.eligibleTranslations(messages, direction))
    }
}
/** [sideWidth]: phase 4a, the list's width beside the chat (`side_width`): 0 by default, 1 hidden, else dp. */
data class TGWindowsState(val items: List<TGWindow> = emptyList(), val listing: Boolean = false, val layout: String = "auto",
                          val sideWidth: Double = 0.0)

class TGWindows(private val store: TGStore) {
    private val mutable = MutableStateFlow(TGWindowsState())
    val state = mutable.asStateFlow()

    internal fun translationScopeChanged() {
        val direction = store.translationScope
        mutable.update { layout ->
            layout.copy(items = layout.items.map { item ->
                item.copy(translationRound = item.translationRound + 1,
                    translations = item.translations.eligibleTranslations(item.messages, direction))
            })
        }
    }

    /** «Vista» changed in Settings (api_appearance sends no event): docking and the list beside the chat
     *  follow it at once, and «Restablecer tamaños de paneles» puts the divider back. */
    fun adopt(look: JSONObject) {
        val layout = look.optString("layout")
        mutable.update {
            it.copy(layout = layout.ifEmpty { it.layout }, sideWidth = if (look.has("side_width")) look.optDouble("side_width", 0.0) else it.sideWidth)
        }
    }

    /** Phase 4a: the divider was dragged (resizePanes): its place, for this account. */
    fun saveSide(width: Double) {
        mutable.update { it.copy(sideWidth = width) }
        val shell = store.state.value
        val owner = shell.account ?: return
        if (store.client.windowAccount != null || shell.locked) return
        store.launch {
            try { store.client.forAccount(owner).api.appearance(JSONObject().put("side_width", width), owner) }
            catch (error: Exception) { val text = problem(error); if (store.state.value.account == owner) store.showToast(text) }
        }
    }
    private var revision = -1
    private var restored = false
    private var sequence = 0L
    private var viewport = 420 to 760
    private val opening = mutableSetOf<Long>()
    private val writing = Mutex()
    private val savingLayout = Mutex()
    private val draftJobs = mutableMapOf<Long, Job>()
    private val echoes = mutableMapOf<Long, MutableList<Pair<Long?, TGWindowDraft>>>()
    private val openingLists = mutableMapOf<Long, TGTopicChanges>()
    private class OpeningDraft(val topic: Long, var latest: JSONObject? = null)
    private val openingPages = mutableMapOf<Long, TGWindowPage>()
    private val openingDrafts = mutableMapOf<Long, OpeningDraft>()
    private var layoutChange = 0L
    private val sending = mutableMapOf<Long, CompletableDeferred<Unit>>()
    private val closing = mutableMapOf<Long, CompletableDeferred<Boolean>>()
    private val loads = mutableMapOf<Long, CompletableDeferred<Unit>>()
    private val retiring = mutableMapOf<Pair<String, Long>, Job>()
    private var stopping = false
    private var drain: CompletableDeferred<Unit>? = null
    private var layoutJob: Job? = null

    private fun window(peer: Long) = state.value.items.find { it.peer == peer }
    private fun alive(item: TGWindow) = window(item.peer)?.token == item.token && store.state.value.let {
        it.account == item.account && !it.locked && it.stage == TGStage.READY && it.revision == revision
    }
    internal fun liveWindow(item: TGWindow): TGWindow? = window(item.peer)?.takeIf {
        alive(item) && it.topic?.id == item.topic?.id
    }
    private fun update(peer: Long, change: (TGWindow) -> TGWindow) = mutable.update { state ->
        state.copy(items = state.items.map { if (it.peer == peer) change(it) else it })
    }
    private fun client(item: TGWindow) = store.client.forAccount(item.account)
    private fun problem(error: Exception): String {
        if (error is CancellationException) throw error
        return (error as? TGClientError.Core)?.message ?: store.t("Error")
    }

    /** Synchronization and stage/lock events reset account-owned content immediately. Only the main host restores its layout. */
    fun follow(appearance: JSONObject? = null) {
        val shell = store.state.value
        if (revision != shell.revision) {
            val previous = state.value.items
            clear()
            // The core can still persist an already-open draft during lock. Never display it under a new owner.
            previous.forEach { old ->
                val key = old.account to old.peer
                val earlier = retiring[key]
                val registering = loads[old.token]
                retiring[key] = store.launchJob {
                    earlier?.join()
                    registering?.await()
                    if (old.dirty && !old.sending) runCatching { writing.withLock { write(old) } }
                    unregister(old)
                }
            }
            revision = shell.revision
        }
        if (stopping || shell.stage != TGStage.READY || shell.locked || appearance == null) return
        mutable.update { it.copy(layout = appearance.optString("layout", it.layout), sideWidth = appearance.optDouble("side_width", 0.0)) }
        if (store.client.windowAccount != null || restored) return
        restored = true
        val owner = shell.account ?: return
        val rows = appearance.optJSONArray("windows") ?: return
        for (i in 0 until rows.length()) {
            val row = rows.optJSONObject(i) ?: continue
            if (row.optString("account") != owner) continue
            val peer = row.optLong("peer")
            if (peer == 0L || window(peer) != null || state.value.items.size == 8) continue
            val item = add(store.chats.state.value.chat(peer) ?: TGChat(peer, row.optString("name")), owner,
                TGWindowRect(row.optInt("x", 12), row.optInt("y", 70), row.optInt("w", 400), row.optInt("h", 560)),
                docked = row.optBoolean("docked"), minimized = row.optBoolean("minimized"))
            store.launch { load(item, read = false) }
        }
    }

    private fun clear() {
        draftJobs.values.forEach { it.cancel() }
        draftJobs.clear()
        echoes.clear()
        openingLists.clear()
        openingDrafts.clear()
        openingPages.clear()
        opening.clear()
        restored = false
        layoutChange++
        mutable.value = TGWindowsState()
    }

    fun stop() {
        stopping = true
        store.launch { stopAndFlush() }
    }

    /** The system Activity waits for in-flight sends and drafts before disposing its scope. */
    suspend fun stopAndFlush() {
        drain?.let { it.await(); return }
        val finished = CompletableDeferred<Unit>()
        drain = finished
        stopping = true
        try {
            layoutJob?.join()
            closing.values.toList().forEach { it.await() }
            loads.values.toList().forEach { it.await() }
            sending.values.toList().forEach { it.await() }
            state.first { all -> all.items.none { it.busy } }
            retiring.values.toList().forEach { it.join() }
            retiring.clear()
            val previous = state.value.items
            clear()
            previous.forEach { item ->
                if (item.dirty) runCatching { writing.withLock { write(item) } }
                unregister(item)
            }
        } finally { finished.complete(Unit) }
    }

    /** Try the OS first. A refusal, timeout or unsupported device leaves the chat inside TeleGraph. */
    suspend fun open(chat: TGChat) {
        val owner = store.state.value.account ?: return
        val stamp = store.state.value.revision
        if (stopping || store.state.value.stage != TGStage.READY || store.state.value.locked || !opening.add(chat.id)) return
        try {
            window(chat.id)?.let { raise(chat.id); return }
            val connection = store.client.forAccount(owner)
            val system = try { connection.callOnce("system_window", params("peer" to chat.id, "account" to owner)) as? JSONObject }
                catch (error: Exception) { if (error is CancellationException) throw error; null }
            if (system?.optBoolean("opened") == true || stopping || store.state.value.revision != stamp || store.state.value.locked) return
            val index = state.value.items.size
            if (index >= 8) {
                listing(true)
                store.showToast(store.t("Close a window before opening another."))
                return
            }
            val (screenW, screenH) = viewport
            val w = minOf(400, screenW - 24).coerceAtLeast(160)
            val h = minOf(560, screenH - 90).coerceAtLeast(120)
            val item = add(chat, owner, TGWindowRect(maxOf(8, screenW - w - 24 - 28 * index), 70 + 28 * index, w, h))
            saveLayout()
            load(item, read = true)
        } finally { if (store.state.value.revision == stamp) opening.remove(chat.id) }
    }

    suspend fun openSystem(peer: Long, account: String) {
        if (stopping || store.client.windowAccount != account || store.state.value.account != account || store.state.value.locked ||
            store.state.value.stage != TGStage.READY || window(peer) != null) return
        follow()
        val chat = store.chats.state.value.chat(peer) ?: TGChat(peer, peer.toString())
        load(add(chat, account, TGWindowRect(), system = true), read = true)
    }

    private fun add(chat: TGChat, owner: String, rect: TGWindowRect, docked: Boolean = false, system: Boolean = false, minimized: Boolean = false): TGWindow {
        val item = TGWindow(chat, owner, ++sequence, rect, docked = docked, system = system, minimized = minimized)
        mutable.update { it.copy(items = it.items + item, listing = false) }
        return item
    }

    private suspend fun load(item: TGWindow, read: Boolean, refresh: Boolean = false) {
        val key = item.account to item.peer
        retiring[key]?.let { previous ->
            previous.join()
            if (retiring[key] === previous) retiring.remove(key)
        }
        if (stopping || !alive(item) || window(item.peer)?.busy == true || item.token in closing) return
        if (item.token in loads) return
        val finished = CompletableDeferred<Unit>()
        loads[item.token] = finished
        val opening = TGWindowPage(item.topic?.id)
        openingPages[item.token] = opening
        val connection = store.client.connectionKey
        update(item.peer) { it.copy(busy = !refresh || item.forum, error = null) }
        try {
            val api = client(item).api
            val result = (if (item.system) api.open(item.peer, read, window = true, account = item.account)
                else api.windowOpen(item.peer, item.account, read)) as JSONObject
            if (!alive(item)) return
            val chat = TGChat.from(result.opt("chat")) ?: item.chat
            if (result.has("can_send")) update(item.peer) {
                if (it.permissionEpoch == item.permissionEpoch) it.copy(canSend = result.optBoolean("can_send", false)) else it
            }
            if (result.optBoolean("forum") || chat.forum) {
                if (!item.system) api.open(item.peer, read = false, window = true, account = item.account)
                if (!alive(item)) return
                update(item.peer) { it.copy(chat = chat.copy(forum = true), busy = false) }
                if (refresh && item.topic != null) topic(item.peer, item.topic) else topics(item.peer)
            } else {
                val rows = TGMessage.list(result.opt("messages"))
                val draft = TGWindowDraft.from(result.optJSONObject("draft"))
                update(item.peer) { now -> now.copy(
                    chat = if (now.chat == item.chat) chat else now.chat, opened = true, busy = false,
                    messages = opening.merge(rows, now.messages),
                    draft = if (item.dirty || now.dirty || now.sending || now.draft != item.draft) now.draft else draft,
                    draftUnsupported = false).let {
                    if (opening.history || now.language != item.language) it
                    else it.withTranslation(result, store.translationScope).let { enriched ->
                        enriched.copy(translations = enriched.translations - opening.changedIds())
                    }
                } }
            }
        } catch (error: Exception) { val text = problem(error); if (alive(item)) update(item.peer) { it.copy(error = text, busy = false) } }
        finally {
            if (openingPages[item.token] === opening) openingPages.remove(item.token)
            loads.remove(item.token)
            finished.complete(Unit)
            // A cancelled read must not leave the window busy forever (close waits for it).
            // If synchronization already ran while busy, recover only this window's read.
            if (connection !== store.client.connectionKey && alive(item)) {
                update(item.peer) { it.copy(busy = false) }
                refreshAfterMove(item)
            }
        }
    }

    private fun refreshAfterMove(item: TGWindow) {
        if (stopping || store.client.awaitingOwner || item.token in closing) return
        store.launch {
            val now = window(item.peer) ?: return@launch
            if (item.token == now.token && !now.sending) load(now, read = false, refresh = now.opened)
        }
    }

    /** Recover missed events without changing the window or the main chat's selection. */
    fun reconnected() {
        for (item in state.value.items) {
            if (!alive(item) || item.busy || item.sending || item.token in closing) continue
            store.launch { load(item, read = false, refresh = item.opened) }
        }
    }

    suspend fun retry(peer: Long) {
        val item = window(peer) ?: return
        if (item.forum && item.topic != null) topic(peer, item.topic) else load(item, read = true)
    }

    suspend fun topics(peer: Long, more: Boolean = false) {
        val item = window(peer) ?: return
        if (stopping || item.token in closing || !alive(item) || item.busy || item.sending || (more && item.next == null)) return
        update(peer) { it.copy(busy = true, error = null) }
        try {
            if (item.dirty && !flush(item)) return
            val changes = TGTopicChanges()
            openingLists[item.token] = changes
            val data = client(item).api.forumTopics(peer, cursor = if (more) item.next else Unset,
                account = item.account, openView = !more, windowPeer = peer) as JSONObject
            if (!alive(item)) return
            val rows = changes.rows(data.opt("topics"))
            update(peer) { it.copy(topics = ((if (more) it.topics else emptyList()) + rows).distinctBy { topic -> topic.id },
                next = data.opt("next_cursor").takeUnless { cursor -> cursor == JSONObject.NULL }, opened = true,
                topic = null, messages = emptyList(), draft = TGWindowDraft(), dirty = false, draftUnsupported = false) }
        } catch (error: Exception) { val text = problem(error); if (alive(item)) update(peer) { it.copy(error = text) } }
        finally {
            openingLists.remove(item.token)
            if (alive(item)) update(peer) { it.copy(busy = false) }
        }
    }

    suspend fun topic(peer: Long, topic: TGForumTopic) {
        val item = window(peer) ?: return
        if (stopping || item.token in closing || !alive(item) || item.busy || item.sending) return
        val opening = OpeningDraft(topic.id)
        openingDrafts[item.token] = opening
        val page = TGWindowPage(topic.id)
        openingPages[item.token] = page
        update(peer) { it.copy(busy = true, error = null) }
        try {
            val data = client(item).api.forumOpen(peer, topic.id, account = item.account, windowPeer = peer) as JSONObject
            if (!alive(item)) return
            val same = item.topic?.id == topic.id
            update(peer) { now ->
                val keepDraft = same && (item.dirty || now.dirty || now.draft != item.draft)
                val record = opening.latest ?: data.optJSONObject("draft")
                now.copy(topic = TGForumTopic.from(data.opt("topic")) ?: topic, opened = true,
                    messages = page.merge(TGMessage.list(data.opt("messages")), if (same) now.messages else emptyList()),
                    draft = if (keepDraft) now.draft else TGWindowDraft.from(record),
                    draftUnsupported = record?.optBoolean("unsupported") == true,
                    dirty = keepDraft && now.dirty)
            }
        } catch (error: Exception) { val text = problem(error); if (alive(item)) update(peer) { it.copy(error = text) } }
        finally {
            openingPages.remove(item.token)
            openingDrafts.remove(item.token)
            if (alive(item)) update(peer) { it.copy(busy = false) }
        }
    }

    private fun editing(peer: Long, change: (TGWindowDraft) -> TGWindowDraft) {
        val item = window(peer) ?: return
        if (stopping || item.token in closing || !alive(item) || !item.opened || item.busy || item.sending || !item.composes) return
        val draft = change(item.draft)
        if (draft == item.draft) return
        update(peer) { it.copy(draft = draft, dirty = true) }
        draftJobs.remove(peer)?.cancel()
        draftJobs[peer] = store.launchJob { delay(300); window(peer)?.let { flush(it) } }
    }
    fun edit(peer: Long, text: String) { if (text.length <= 4096) editing(peer) { it.edit(text) } }
    fun reply(peer: Long, message: Long?) = editing(peer) { it.copy(reply = message) }

    fun toggleCaption(peer: Long) = update(peer) {
        if (it.movableCaption && !it.sending) it.copy(captionAbove = !it.captionAbove) else it
    }

    fun quality(peer: Long, quality: String) {
        if (TGAttachment.QUALITIES.any { it.first == quality }) editing(peer) { it.copy(quality = quality) }
    }

    private suspend fun write(item: TGWindow) {
        val draft = item.draft
        client(item).api.draft(item.peer, item.account, draft.text, formats = draft.spans(), custom = draft.custom(),
            reply = draft.reply, files = JSONArray(draft.files.map { it.key }), threadRoot = item.topic?.id ?: Unset,
            windowPeer = if (item.system || item.forum) item.peer else Unset, photoQuality = draft.quality ?: Unset)
    }
    private suspend fun flush(item: TGWindow): Boolean = writing.withLock {
        val live = window(item.peer) ?: return@withLock false
        if (!alive(item) || live.topic?.id != item.topic?.id) return@withLock false
        if (!live.dirty) return@withLock true
        val sent = live.draft
        val pending = echoes.getOrPut(item.peer) { mutableListOf() }
        val echo = live.topic?.id to sent
        pending.add(echo)
        if (pending.size > 32) pending.removeAt(0)
        try {
            kotlinx.coroutines.withContext(kotlinx.coroutines.NonCancellable) { write(live) }
            if (alive(live) && window(live.peer)?.draft == sent) update(live.peer) { it.copy(dirty = false) }
            alive(live)
        } catch (error: Exception) {
            val text = problem(error)
            pending.remove(echo)
            if (alive(live)) store.showToast(text)
            false
        }
    }

    suspend fun send(peer: Long) {
        val item = window(peer) ?: return
        val d = item.draft
        if (stopping || item.token in closing || !alive(item) || !item.opened || item.busy || item.sending || !item.composes ||
            (d.text.isBlank() && d.files.isEmpty())) return
        val completed = CompletableDeferred<Unit>()
        sending[item.token] = completed
        val connection = store.client.connectionKey
        update(peer) { it.copy(sending = true, error = null) }
        try {
            if (!flush(item) || liveWindow(item)?.composes != true) return
            val args = params("peer" to peer, "account" to item.account, "reply_to" to d.reply,
                "spans" to d.spans(), "custom" to d.custom()).toMutableMap()
            val method = when {
                item.topic == null -> {
                    args["text"] = d.text; args["keys"] = JSONArray(d.files.map { it.key })
                    "window_send"
                }
                d.files.isEmpty() -> { args["text"] = d.text; "send" }
                else -> { args["caption"] = d.text; args["keys"] = JSONArray(d.files.map { it.key }); "send_files" }
            }
            item.topic?.let { args["thread_root"] = it.id; args["topic_id"] = it.id }
            if (item.captionAbove && item.movableCaption) args["caption_above"] = true
            if (d.quality != null && (d.files.isNotEmpty() || method == "window_send")) args["photo_quality"] = d.quality
            val result = client(item).callOnce(method, args)
            if (!alive(item)) return
            if ((result as? JSONObject)?.optBoolean("forum") == true) {
                update(peer) { it.copy(sending = false) }
                load(item.copy(chat = item.chat.copy(forum = true)), read = true)
                return
            }
            update(peer) { it.copy(draft = TGWindowDraft(), dirty = false, captionAbove = false) }
        } catch (error: Exception) { val text = problem(error); if (alive(item)) store.showToast(text) }
        finally {
            if (alive(item)) update(peer) { it.copy(sending = false) }
            sending.remove(item.token)
            completed.complete(Unit)
            // A send may already have succeeded. Refresh the draft and messages, never replay it.
            if (connection !== store.client.connectionKey && alive(item)) refreshAfterMove(item)
        }
    }

    suspend fun close(peer: Long): Boolean {
        val item = window(peer) ?: return true
        if (!alive(item) || item.sending) return false
        closing[item.token]?.let { return it.await() }
        val finished = CompletableDeferred<Boolean>()
        closing[item.token] = finished
        var closed = false
        try {
            loads[item.token]?.await()
            state.first { all -> all.items.none { it.token == item.token && it.busy } }
            val current = window(peer) ?: return false
            if (!alive(item) || !flush(current)) return false
            unregister(current)
            if (!alive(item)) return false
            mutable.update { it.copy(items = it.items.filterNot { win -> win.token == item.token }) }
            draftJobs.remove(peer)?.cancel()
            echoes.remove(peer)
            if (!item.system) saveLayout()
            closed = true
            return true
        } finally {
            closing.remove(item.token)
            finished.complete(closed)
        }
    }

    private suspend fun unregister(item: TGWindow) {
        try {
            val api = client(item).api
            if (item.system || item.forum) api.close(peer = item.peer, window = true, account = item.account)
            if (!item.system) api.windowClose(item.peer, item.account)
        } catch (error: Exception) { if (error is CancellationException) throw error }
    }

    fun listing(show: Boolean) = mutable.update { it.copy(listing = show) }
    fun front(peer: Long) = mutable.update { state ->
        val item = state.items.find { it.peer == peer } ?: return@update state
        state.copy(items = state.items.filterNot { it.peer == peer } + item)
    }
    fun raise(peer: Long) {
        front(peer)
        update(peer) { it.copy(minimized = false) }
        listing(false)
        saveLayout()
    }

    suspend fun setLanguage(item: TGWindow, language: String?) {
        if (!alive(item) || item.forum || item.chat.kind == "secret") return
        try {
            val result = client(item).api.setChatTranslation(item.peer, language ?: Unset) as JSONObject
            if (alive(item)) update(item.peer) { it.withTranslation(result, store.translationScope) }
        } catch (error: Exception) { val text = problem(error); if (alive(item)) store.showToast(text) }
    }

    /** At most 60 messages per translation request, retaining only unchanged source text. */
    suspend fun translateMissing(item: TGWindow) {
        val language = item.language ?: return
        if (!alive(item) || item.forum || item.chat.kind == "secret" || "chat_translation" in store.state.value.featuresOff) return
        val direction = store.translationScope
        fun stillHere() = alive(item) && direction == store.translationScope && window(item.peer)?.let {
            it.language == language && it.translationRound == item.translationRound
        } == true
        val latest = window(item.peer) ?: return
        val missing = latest.messages.filter {
            it.matchesTranslation(direction) && !it.service && it.body.isNotBlank() && it.id !in latest.translations
        }
        for (page in missing.asReversed().chunked(60)) {
            if (!stillHere()) return
            try {
                val data = client(item).api.translate(item.peer, ids = JSONArray(page.map { it.id }),
                    language = language, chat = true) as JSONObject
                if (!stillHere()) return
                update(item.peer) { now ->
                    if (!stillHere()) return@update now
                    val added = page.filter { msg -> now.messages.any {
                        it.id == msg.id && it.body == msg.body && it.matchesTranslation(direction)
                    } }
                        .associate { it.id to (TGTranslation.from(data.opt(it.id.toString())) ?: TGTranslation.NONE) }
                    now.copy(translations = now.translations + added)
                }
            } catch (error: Exception) { val text = problem(error); if (stillHere()) store.showToast(text); return }
        }
    }

    suspend fun react(item: TGWindow, id: Long, value: String) {
        if (liveWindow(item)?.messages?.none { it.id == id } != false) return
        try { client(item).callOnce("react", params("peer" to item.peer, "id" to id, "value" to value)) }
        catch (error: Exception) { val text = problem(error); if (alive(item)) store.showToast(text) }
    }
    suspend fun delete(item: TGWindow, id: Long, everyone: Boolean) {
        val current = liveWindow(item) ?: return
        val message = current.messages.firstOrNull { it.id == id } ?: return
        if (everyone && !current.chat.deletesForEveryone(message) || !everyone && !current.chat.deletesForMe()) return
        try { client(item).callOnce("delete", params("peer" to item.peer, "id" to id, "everyone" to everyone, "account" to item.account)) }
        catch (error: Exception) { val text = problem(error); if (alive(item)) store.showToast(text) }
    }

    fun minimize(peer: Long) { update(peer) { it.copy(minimized = !it.minimized) }; saveLayout() }
    fun dock(peer: Long) { update(peer) { it.copy(docked = !it.docked, minimized = false) }; saveLayout() }
    fun viewport(w: Int, h: Int) { viewport = w to h }
    fun geometry(peer: Long, rect: TGWindowRect, done: Boolean) { update(peer) { it.copy(rect = rect) }; if (done) saveLayout() }

    private fun saveLayout() {
        val owner = store.state.value.account ?: return
        if (store.client.windowAccount != null) return
        val stamp = store.state.value.revision
        val change = ++layoutChange
        layoutJob = store.launchJob { savingLayout.withLock {
            if (stamp != store.state.value.revision || change != layoutChange) return@withLock
            val rows = JSONArray()
            state.value.items.filterNot { it.system }.forEach {
                rows.put(JSONObject().put("peer", it.peer).put("name", it.chat.name).put("docked", it.docked).put("minimized", it.minimized)
                    .put("x", it.rect.x).put("y", it.rect.y).put("w", it.rect.w).put("h", it.rect.h))
            }
            try { store.client.forAccount(owner).api.appearance(JSONObject().put("windows", rows), owner) }
            catch (error: Exception) { val text = problem(error); if (store.state.value.revision == stamp) store.showToast(text) }
        } }
    }

    fun receive(event: TGEvent) {
        val data = event.data as? JSONObject ?: return
        if (event.type == "appearance") {
            if (event.account == null || event.account == store.state.value.account) adopt(data)
            return
        }
        val peer = data.optLong(if (event.type == "chat") "id" else "peer")
        val item = window(peer) ?: return
        if (!alive(item) || (event.account != null && event.account != item.account)) return
        val topic = item.topic?.id
        val page = openingPages[item.token]
        when (event.type) {
            "header" -> if (data.has("can_send")) update(peer) {
                it.copy(canSend = data.optBoolean("can_send", false), permissionEpoch = it.permissionEpoch + 1)
            }
            "chat_translation" -> if (topic == null && data.isNull("thread_root")) update(peer) { it.withTranslation(data, store.translationScope) }
            "history" -> if (!item.forum) {
                page?.history = true
                val messages = TGMessage.list(data.opt("messages"))
                update(peer) { old ->
                    val bodies = old.messages.associate { it.id to it.body }
                    old.copy(messages = messages, translations = old.translations - messages.filter { bodies[it.id] != it.body }.map { it.id })
                        .withTranslation(data, store.translationScope)
                }
            }
            "message", "edit" -> TGMessage.from(data.opt("message"))?.let { msg ->
                page?.change(msg, event.type == "edit")
                if ((!item.forum || (topic != null && msg.topicId == topic)) &&
                    (event.type != "edit" || item.messages.any { it.id == msg.id })) update(peer) {
                    it.copy(messages = (it.messages.filterNot { old -> old.id == msg.id } + msg).sortedBy { row -> row.id }.takeLast(200),
                        translations = if (event.type == "edit") it.translations - msg.id else it.translations)
                }
            }
            "delete" -> {
                val ids = data.optJSONArray("ids") ?: return
                val gone = (0 until ids.length()).map(ids::optLong).toSet()
                page?.deleted?.addAll(gone)
                update(peer) { it.copy(messages = it.messages.filterNot { m -> m.id in gone }, translations = it.translations - gone) }
                if (item.draft.reply in gone) reply(peer, null)
            }
            "read" -> {
                val last = data.optLong("max_id")
                if (page != null) page.readThrough = maxOf(page.readThrough, last)
                update(peer) { it.copy(messages = it.messages.map { m -> if (m.out && m.id <= last) m.copy(read = true) else m }) }
            }
            "draft" -> {
                val root = (data.opt("thread_root") as? Number)?.toLong()
                val record = data.draftFor(item.account, root) ?: return
                if (item.forum) {
                    if (root == null) return
                    openingLists[item.token]?.draft(root, record)
                    openingDrafts[item.token]?.takeIf { it.topic == root }?.latest = record
                    if (topic == null) update(peer) { current ->
                        current.copy(topics = current.topics.map { if (it.id == root) it.withDraft(record) else it })
                    }
                }
                if (root != topic) return
                val incoming = TGWindowDraft.from(record)
                val echoed = echoes[peer]?.remove(root to incoming) == true
                update(peer) { now ->
                    now.copy(draft = if (echoed || now.sending || now.dirty) now.draft else incoming,
                        draftUnsupported = record.optBoolean("unsupported"))
                }
            }
            "chat" -> TGChat.from(data)?.let { chat ->
                update(peer) { it.copy(chat = chat) }
                if (chat.forum && !item.forum) store.launch { load(item, read = false) }
            }
            "forum_topics" -> if (item.forum && !item.busy) {
                if (item.topic == null) store.launch { topics(peer) }
                else if (data.optLong("topic_id") == item.topic.id) store.launch {
                    try {
                        val changed = TGForumTopic.from(client(item).api.forumTopicInfo(peer, item.topic.id, item.account))
                        if (alive(item) && window(peer)?.topic?.id == item.topic.id) {
                            if (changed == null) topics(peer) else update(peer) { it.copy(topic = changed) }
                        }
                    } catch (error: Exception) { if (error is CancellationException) throw error }
                }
            }
        }
    }
}
