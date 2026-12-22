package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.json.JSONArray
import org.json.JSONObject

internal fun TGChat.managementItems(): List<Pair<String, String>> = buildList {
    if (kind == "secret") return@buildList
    if (isSelf) {
        add("story_editor" to "Edit story")
        add("friends" to "Close friends")
        add("ttl" to "Auto-delete messages")
        return@buildList
    }
    if (forum) add("forum_view" to "Forum view")
    if (kind == "group") add("tags" to "Member tags")
    if (canAdmin && (kind == "group" || kind == "channel")) {
        add("invites" to "Invite links")
        add("moderation" to "Moderation")
    }
    if (kind == "user" || canAdmin && (kind == "group" || kind == "channel")) add("protect" to "Restrict saving content")
}

internal fun TGStore.openManagement(chat: TGChat, page: String) = openPanel(page, if (chat.isSelf) 0L else chat.id)

/** A tap on an inline query is deliberate. Neither typing it nor showing suggestions contacts the bot. */
private val inlineQuery = Regex("""^@[a-zA-Z][a-zA-Z0-9_]{2,31} .*$""", RegexOption.DOT_MATCHES_ALL)
internal fun tgInlineQuery(text: String): Boolean = text.length <= 2048 && inlineQuery.matches(text)

internal fun tgQuoteRange(text: String, start: Int, end: Int): String? {
    if (start !in 0 until end || end > text.length || text[start].isLowSurrogate() || text[end - 1].isHighSurrogate()) return null
    return text.substring(start, end).takeIf { it.isNotBlank() }
}

/** Emoji offsets and quote offsets are UTF-16. Never transplant an emoji after its source was edited. */
internal fun tgQuotedEmoji(original: TGMessage, quote: String, offset: Int?): List<TGDraftEmoji> {
    if (offset == null || offset < 0 || quote.isBlank() || !original.body.startsWith(quote, offset)) return emptyList()
    return original.emoji.mapNotNull { item ->
        if (item.at < offset || item.alt.isEmpty() || !quote.startsWith(item.alt, item.at - offset)) null
        else item.copy(at = item.at - offset)
    }
}

internal fun TGStore.composePanel(mode: String, source: TGMessage? = null, start: Int = 0, end: Int = 0) {
    val peer = conversation.state.value.peer ?: return
    val chat = chats.state.value.chat(peer) ?: return
    val input = conversation.composeInput(chat) ?: return
    val current = conversation.state.value
    if (current.discussion != null || current.preview || current.draftUnsupported || current.editing != null ||
        current.attachments.isNotEmpty() || current.uploading != 0) return
    val args = JSONObject().put("mode", mode).put("text", input.text)
        .put("custom", TGDraftEmoji.spans(input.emoji, input.text))
        .put("spans", TGDraftFormat.spans(input.formats, input.text))
    if (mode == "quote") {
        if (source == null || chat.protected || source.protected || source.service ||
            current.message(source.id)?.let { !it.protected && it.body == source.body } != true) return
        val quote = tgQuoteRange(source.body, start, end) ?: return
        args.put("message_id", source.id).put("quote", quote).put("quote_offset", start)
    } else current.replyTo?.let { args.put("reply_to", it) }
    openPanel("compose", peer, current.topic?.id, args, input, current.replyTo)
}

internal fun TGChat.panelItems(): List<Pair<String, String>> = buildList {
    if (kind == "secret") return@buildList
    add("tools" to "Telegram tools")
    if (!isSelf) addAll(managementItems())
    add("calendar" to "Media calendar")
    if (canSendAs) add("identity" to "Send as")
    if (kind == "user" && !isSelf) add("shortcuts" to "Quick replies")
    if (canAdmin) add("admin" to "Requests and recent actions")
    // Telegram can grant administration without granting access to statistics.
    if (canViewStats && (kind == "group" || kind == "channel")) add("stats" to "Statistics")
}

internal fun JSONObject.panelList(key: String): List<JSONObject> {
    val items = optJSONArray(key) ?: return emptyList()
    return (0 until items.length()).mapNotNull { items.optJSONObject(it) }
}

internal fun JSONObject.panelText(key: String) = opt(key) as? String ?: ""

/** Only ordinary writable groups and channels. The advanced panel has its
 * own capabilities and remains available through the conversation menu. */
internal fun TGConversationState.offersSender(chat: TGChat): Boolean =
    peer == chat.id && chat.canSendAs && (chat.kind == "group" || chat.kind == "channel") &&
        !preview && discussion == null && !loading && !openFailed && !canJoin && !topicGone &&
        sendBlocked == null && canWrite

internal data class TGSendAsRow(val id: Long, val title: String, val detail: String, val args: JSONObject)
internal data class TGSendAsState(val rows: List<TGSendAsRow> = emptyList(), val selected: Long? = null,
                                  val busy: Boolean = false, val retry: Boolean = false) {
    val author: TGSendAsRow? get() = if (rows.size < 2) null else rows.firstOrNull { it.id == selected }
    fun anonymous(kind: String, peer: Long): Boolean = kind == "group" && peer < 0 && author?.id == peer
}

/** One picker per chat opening. Actions are single-use: never repeat a submission
 * or reuse a row from the previous page after a new response. */
internal class TGSendAsPicker(
    private val current: () -> Boolean,
    private val request: suspend (JSONObject) -> JSONObject,
    private val applied: (Long, String) -> Unit,
    private val failed: (String?) -> Unit,
) {
    private val mutable = MutableStateFlow(TGSendAsState())
    val state = mutable.asStateFlow()
    private var requested = false
    private var original: Long? = null

    private fun parse(body: JSONObject, selected: Long? = null): TGSendAsState {
        val raw = body.panelList("rows")
        val rows = raw.mapNotNull { item ->
            val action = item.optJSONObject("action") ?: return@mapNotNull null
            if (action.panelText("page") != "identity" || action.panelText("confirm").isNotBlank()) return@mapNotNull null
            val args = action.optJSONObject("args") ?: return@mapNotNull null
            val id = item.optLong("avatar")
            val title = item.panelText("title")
            if (id == 0L || title.isBlank() || args.opt("picker") != true || args.panelText("token").isBlank() || args.has("pending")) return@mapNotNull null
            TGSendAsRow(id, title, item.panelText("detail"), args)
        }.distinctBy { it.id }
        val author = selected ?: raw.firstOrNull { it.optBoolean("selected") }?.optLong("avatar")
        return TGSendAsState(rows, author)
    }

    suspend fun load() {
        if (requested || !current()) return
        requested = true
        try {
            val result = request(JSONObject().put("picker", true))
            if (current()) {
                mutable.value = parse(result)
                original = mutable.value.selected
            }
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            // Eligibility is opportunistic. A failure must not disturb ordinary writing.
        }
    }

    /** The server consumes the token even if the permission check fails.
     * Only the user's Retry reloads the list, never the action itself. */
    suspend fun retry() {
        val old = mutable.value
        if (!old.retry || old.busy || !current()) return
        mutable.value = old.copy(busy = true)
        requested = false
        try {
            load()
        } finally {
            if (mutable.value.busy) mutable.value = old
        }
    }

    /** Follow the existing one-message/default tools and outbox updates without a new lookup. */
    fun follow(id: Long?) {
        val old = mutable.value
        if (!old.busy && old.rows.isNotEmpty() && current()) mutable.value = old.copy(selected = id ?: original)
    }

    suspend fun choose(row: TGSendAsRow): Boolean {
        val old = mutable.value
        if (!current() || old.busy || old.retry || old.author == null || old.rows.none { it === row }) return false
        if (old.selected == row.id) return true
        mutable.value = old.copy(busy = true)
        try {
            val reply = request(row.args)
            if (!current()) return false
            if (!reply.optBoolean("done") || reply.optLong("sender_id") != row.id) {
                failed(reply.panelText("error").ifBlank { reply.panelText("notice") }.ifBlank { null })
                return false
            }
            original = row.id
            mutable.value = parse(reply, row.id)
            applied(row.id, reply.panelText("sender_name").ifBlank { row.title })
            return true
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            if (current()) failed((e as? TGClientError.Core)?.message)
            return false
        } finally {
            if (mutable.value.busy) mutable.value = old.copy(retry = true)
        }
    }
}

/** Leave each day tappable even with increased system font size or in a narrow secondary window. */
internal fun tgCalendarCellWidth(scale: Float) = if (scale.isFinite()) 48f * scale.coerceIn(1f, 2.5f) else 48f

/** Consecutive pages of a busy topic can split one day. Keep its original thumbnail and open action. */
internal fun tgCalendarDays(days: List<JSONObject>): Map<Int, JSONObject> =
    days.filter { it.optInt("day") in 1..31 }.groupBy { it.optInt("day") }.mapValues { (_, entries) ->
        if (entries.size == 1) entries.first() else {
            val first = entries.first()
            val result = JSONObject()
            first.keys().forEach { key -> result.put(key, first.get(key)) }
            result.put("detail", entries.sumOf { it.panelText("detail").toIntOrNull() ?: 0 }.toString())
        }
    }

internal data class TGPanelQuery(val page: String, val args: JSONObject = JSONObject())

/** The whole contact list is local to this visit. Only visible rows observe their own switch. */
internal class TGPanelFriend(val key: String, val label: String, selected: Boolean) {
    val name = tgSearchWords(label).joinToString(" ")
    val checked = MutableStateFlow(selected)
}

internal class TGPanelFriends(fields: List<JSONObject>) {
    private val byKey = fields.associate { field ->
        val key = field.panelText("key")
        require(key.toLongOrNull()?.let { it > 0L && it.toString() == key } == true)
        require(field.panelText("kind") == "toggle" && field.opt("value") is Boolean)
        key to TGPanelFriend(key, field.panelText("label").ifBlank { key }, field.getBoolean("value"))
    }
    val contacts = byKey.values.toList()

    init {
        require(contacts.size == fields.size)
    }

    fun matching(query: String): List<TGPanelFriend> {
        val wanted = tgSearchWords(query).joinToString(" ")
        return if (wanted.isEmpty()) contacts else contacts.filter { wanted in it.name }
    }

    fun choose(key: String?, checked: Boolean) {
        if (key == null) contacts.forEach { it.checked.value = checked }
        else byKey[key]?.checked?.value = checked
    }

    fun selected() = JSONArray(contacts.mapNotNull { if (it.checked.value) it.key else null })
}

internal data class TGPanelPage(
    val query: TGPanelQuery,
    val body: JSONObject,
    val rows: List<JSONObject> = body.panelList("rows"),
    val fields: List<JSONObject> = body.panelList("fields"),
    val friends: TGPanelFriends? = if (query.page == "friends") TGPanelFriends(fields) else null,
    val values: Map<String, Any> = if (friends != null) emptyMap() else fields.associate {
        val key = it.getString("key")
        key to if (it.panelText("kind") == "toggle") it.optBoolean("value")
            else if (it.isNull("value")) "" else it.optString("value")
    },
    val more: JSONObject? = body.optJSONObject("more"),
    val position: Long,
)

internal data class TGPanelPrompt(val action: JSONObject, val submit: Boolean, val append: Boolean)
internal data class TGPanelState(
    val history: List<TGPanelPage> = emptyList(),
    val busy: Boolean = false,
    val error: String? = null,
    val prompt: TGPanelPrompt? = null,
    val finished: Boolean = false,
) {
    val top get() = history.lastOrNull()
}

/** One visit, one bound account and one action at a time. A write is never replayed on an ambiguous failure. */
internal class TGPanelMachine(
    private val initial: TGPanelQuery,
    private val active: () -> Boolean,
    private val request: suspend (TGPanelQuery) -> JSONObject,
    private val notify: (JSONObject) -> Unit,
    private val finish: (JSONObject?) -> Unit,
    private val problem: (Exception) -> String,
) {
    private val mutable = MutableStateFlow(TGPanelState())
    val state = mutable.asStateFlow()
    private var serial = 0L
    private fun current() = active() && !mutable.value.finished

    fun edit(page: TGPanelPage, key: String, value: Any) {
        val old = mutable.value
        if (!current() || old.busy || old.prompt != null || page.position != old.top?.position || key !in page.values) return
        val top = old.top ?: return
        val item = top.fields.first { it.panelText("key") == key }
        val allowed = when (item.panelText("kind")) {
            "toggle" -> value is Boolean
            "choice" -> item.panelList("options").any { it.panelText("value") == value }
            else -> value is String
        }
        if (allowed) mutable.value = old.copy(history = old.history.dropLast(1) + top.copy(values = top.values + (key to value)), error = null)
    }

    fun chooseFriends(page: TGPanelPage, checked: Boolean, key: String? = null) {
        val old = mutable.value
        if (!current() || old.busy || old.prompt != null || page !== old.top) return
        page.friends?.choose(key, checked)
    }

    private fun end(destination: JSONObject? = null) {
        mutable.value = TGPanelState(finished = true)
        finish(destination)
    }

    fun back() {
        val old = mutable.value
        if (!current()) return
        if (old.prompt != null) mutable.value = old.copy(prompt = null)
        else if (old.busy || old.history.size < 2) end()
        else mutable.value = old.copy(history = old.history.dropLast(1), error = null)
    }

    suspend fun start() {
        if (current() && !mutable.value.busy && mutable.value.history.isEmpty()) execute(initial, null)
    }

    suspend fun moveTopics(page: TGPanelPage, ids: List<Long>) {
        val token = page.body.panelText("reorder_token").takeIf(String::isNotBlank) ?: return
        val before = page.rows.map { it.optLong("topic_id") }
        if (before == ids || before.size != ids.size || ids.toSet().size != ids.size || ids.any { it <= 0L } ||
            before.toSet() != ids.toSet()) return
        val args = JSONObject().put("token", token).put("order", JSONArray(ids))
        press(page, JSONObject().put("page", "forum_order").put("replace", true).put("args", args))
    }

    suspend fun press(page: TGPanelPage, action: JSONObject) {
        val old = mutable.value
        if (!current() || old.busy || old.prompt != null || page !== old.top) return
        // A paid lookup must always carry a quote and require a distinct affirmative gesture.
        if (action.panelText("page") == "post_paid" && action.panelText("confirm").isBlank()) return
        val prompt = TGPanelPrompt(action, action === page.body.optJSONObject("submit"), action === page.more)
        if (action.panelText("confirm").isNotBlank()) mutable.value = old.copy(prompt = prompt)
        else runAction(page, prompt)
    }

    suspend fun confirm(prompt: TGPanelPrompt) {
        val old = mutable.value
        if (!current() || old.busy || old.prompt !== prompt) return
        val page = old.top ?: return
        mutable.value = old.copy(prompt = null)
        runAction(page, prompt)
    }

    private suspend fun runAction(page: TGPanelPage, prompt: TGPanelPrompt) {
        val action = prompt.action
        val name = action.panelText("page").takeIf { it.isNotBlank() } ?: return
        val args = if (name == "friends_set" || page.friends != null) {
            // Never send the search, unchecked IDs or arbitrary action fields with a contact list.
            val picker = page.friends ?: return
            if (!prompt.submit || name != "friends_set" || picker.contacts.isEmpty()) return
            val token = action.optJSONObject("args")?.panelText("token")?.takeIf(String::isNotBlank) ?: return
            JSONObject().put("token", token).put("selected", picker.selected())
        } else {
            val fields = action.optJSONObject("args")?.let { JSONObject(it.toString()) } ?: JSONObject()
            if (prompt.submit) page.values.forEach { (key, value) -> fields.put(key, value) }
            fields
        }
        execute(TGPanelQuery(name, args), prompt)
    }

    private suspend fun execute(query: TGPanelQuery, prompt: TGPanelPrompt?) {
        val old = mutable.value
        mutable.value = old.copy(busy = true, error = null)
        try {
            val result = request(query)
            if (!current()) return
            notify(result)
            if (result.optBoolean("sent")) return end()
            result.optJSONObject("open")?.let { end(it); return }
            val action = prompt?.action
            val history = old.history
            val top = old.top
            val next = when {
                query.page == "friends_set" && result.optBoolean("done") -> {
                    // A nested story editor may contain unsaved changes. Keep its exact page and scroll state.
                    if (history.size < 2) return end()
                    history.dropLast(1)
                }
                result.optBoolean("done") || action?.optBoolean("refresh") == true -> {
                    val parent = if (action?.optBoolean("refresh") == true) history else history.dropLast(1)
                    val target = parent.lastOrNull() ?: return end()
                    if (target.query.page == "post_paid") {
                        mutable.value = TGPanelState(parent)
                        return
                    }
                    // Remove the completed form immediately even if the parent's reload later fails.
                    mutable.value = old.copy(history = parent, busy = true, error = null)
                    val fresh = request(target.query)
                    if (!current()) return
                    parent.dropLast(1) + TGPanelPage(target.query, fresh, position = target.position)
                }
                prompt?.append == true && top != null -> {
                    // Refresh quota and wait notices without reissuing a lookup or dropping the previous results.
                    val body = if (query.page == "post_results" && result.has("info"))
                        JSONObject().also { copy -> top.body.keys().forEach { key -> copy.put(key, top.body.get(key)) } }
                            .put("info", result.get("info")) else top.body
                    history.dropLast(1) + top.copy(body = body, rows = top.rows + result.panelList("rows"),
                        more = result.optJSONObject("more"))
                }
                query.page == "friends" -> {
                    val position = ++serial
                    // Build the accent-insensitive index once, off the UI thread, even for large address books.
                    history + withContext(Dispatchers.Default) { TGPanelPage(query, result, position = position) }
                }
                query.page == "forum_order" || query.page == "forum_move" ->
                    history.dropLast(1) + TGPanelPage(TGPanelQuery("forum_view"), result, position = ++serial)
                action?.optBoolean("replace") == true || result.optBoolean("replace") ->
                    history.dropLast(1) + TGPanelPage(query, result, position = ++serial)
                else -> history + TGPanelPage(query, result, position = ++serial)
            }
            if (current()) mutable.value = TGPanelState(next)
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current()) mutable.value = mutable.value.copy(busy = false, error = problem(error))
        }
    }
}

internal fun tgPanelMatrix(body: JSONObject): List<List<Boolean>> {
    val rows = body.optJSONArray("matrix") ?: return emptyList()
    val n = rows.length()
    if (n !in 21..185) return emptyList()
    return List(n) { row ->
        val cells = rows.optJSONArray(row)?.takeIf { it.length() == n } ?: return emptyList()
        List(n) { col -> cells.opt(col) as? Boolean ?: return emptyList() }
    }
}
