// 4.0 phase 2a: the chat list of the native interface on Android, fed by `chats`, `folders`,
// `archived` and the `chats` / `chat` / `chat_patch` / `typing` events, as app.js's EVENTS and
// drawChatList() do (and native/ios/App/TGChats.swift on iOS). No Compose here either, so it runs
// (and is tested) on a desktop JVM beside TGStore.
package org.tgas.nativeui

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.text.BreakIterator
import kotlin.math.roundToInt

data class TGEmojiStatus(val id: String, val until: Long?) {
    fun active(): TGEmojiStatus? = takeIf { until == null || until > System.currentTimeMillis() / 1000 }

    companion object {
        fun from(item: JSONObject, event: Boolean = false): TGEmojiStatus? {
            val id = item.optString(if (event) "status" else "emoji_status")
            if ((id.toLongOrNull() ?: 0L) <= 0L) return null
            val key = if (event) "until" else "emoji_status_until"
            return TGEmojiStatus(id, if (item.isNull(key)) null else item.optLong(key)).active()
        }
    }
}

/** Independent Telegram name/reply and profile palettes, including server-selected dark variants. */
data class TGPeerStyle(
    val color: Int? = null,
    val icon: String? = null,
    val profileColor: Int? = null,
    val profileIcon: String? = null,
    val light: List<String> = emptyList(),
    val dark: List<String> = emptyList(),
    val profileLight: List<String> = emptyList(),
    val profileDark: List<String> = emptyList(),
) {
    val isEmpty: Boolean get() = color == null && icon == null && profileColor == null && profileIcon == null &&
        light.isEmpty() && dark.isEmpty() && profileLight.isEmpty() && profileDark.isEmpty()

    companion object {
        private val hex = Regex("#[0-9a-fA-F]{6}")
        fun from(item: JSONObject?): TGPeerStyle {
            if (item == null) return TGPeerStyle()
            fun id(key: String) = item.optInt(key, -1).takeIf { it >= 0 }
            fun document(key: String) = item.optString(key).takeIf { (it.toLongOrNull() ?: 0L) > 0 }
            fun colors(key: String): List<String> {
                val list = item.optJSONArray(key) ?: return emptyList()
                return (0 until minOf(3, list.length())).mapNotNull { list.optString(it).takeIf(hex::matches) }
            }
            return TGPeerStyle(id("color"), document("icon"), id("profile_color"), document("profile_icon"),
                colors("light"), colors("dark"), colors("profile_light"), colors("profile_dark"))
        }
    }
}

/** Update already visible rows when the server palette arrives after the first page. */
class TGPeerPalette(data: JSONObject? = null) {
    private fun entries(list: JSONArray?) = (0 until (list?.length() ?: 0)).map { TGPeerStyle.from(list?.optJSONObject(it)) }
    private val names = entries(data?.optJSONArray("styles")).filter { it.color != null }.associateBy { it.color }
    private val profiles = entries(data?.optJSONArray("profiles")).filter { it.profileColor != null }.associateBy { it.profileColor }

    fun apply(style: TGPeerStyle): TGPeerStyle {
        val name = names[style.color]
        val profile = profiles[style.profileColor]
        if (name == null && profile == null) return style
        return style.copy(light = name?.light ?: style.light, dark = name?.dark ?: style.dark,
            profileLight = profile?.profileLight ?: style.profileLight, profileDark = profile?.profileDark ?: style.profileDark)
    }

    fun apply(chat: TGChat): TGChat {
        val style = apply(chat.peerStyle)
        return if (style == chat.peerStyle) chat else chat.copy(peerStyle = style)
    }
}

/** One row of the list: the fields of `Core.chat_json` the native screens show. */
data class TGChat(
    val id: Long,
    val name: String,
    val unread: Int = 0,
    val pinned: Boolean = false,
    val kind: String = "",
    val muted: Boolean = false,
    val archived: Boolean = false,
    val forum: Boolean = false,
    val color: Int? = null,
    val photo: String? = null,
    val online: Boolean = false,
    /** 4.3: Telegram offers «Send when online» here: a person offline whose last seen shows (not a bot, not you). */
    val sendWhenOnline: Boolean = false,
    val unreadMark: Boolean = false,
    val preview: String = "",
    val out: Boolean = false,
    /** Seconds since 1970 of the last message, or null. */
    val date: Long? = null,
    /** pending, failed, sent, read or "" (the ticks of the last own message). */
    val status: String = "",
    val isSelf: Boolean = false,
    val draft: String = "",
    /** «Delete for me» and «Eliminar para todos» on received messages (app.js deleteChoices). */
    val deleteLocal: Boolean = true,
    val deleteReceived: Boolean = false,
    /** The folder whose pins this row follows (folder tab without local pins), else null. */
    val pinFolder: Long? = null,
    /** Phase 3j: a channel with a discussion group, or a group with a channel (app.js «Debate vinculado»). */
    val hasLink: Boolean = false,
    val emojiStatus: TGEmojiStatus? = null,
    val nameEmoji: List<TGDraftEmoji> = emptyList(),
    val draftEmoji: List<TGDraftEmoji> = emptyList(),
    val previewEmoji: List<TGDraftEmoji> = emptyList(),
    val peerStyle: TGPeerStyle = TGPeerStyle(),
    /** 5.1: who wrote the last message of a group («Ana: …»); null in private chats and channels, for one's own
     *  message ([out]) and for service lines. */
    val author: String? = null,
    /** 5.1: unread @-mentions of this account and unread reactions to its messages (the «@» and «♥» badges). */
    val mentions: Int = 0,
    val reactions: Int = 0,
    val pollVotes: Int = 0,
    /** 5.1: Telegram's marks after the name. */
    val verified: Boolean = false,
    val scam: Boolean = false,
    val fake: Boolean = false,
    val verificationIcon: String? = null,
    val activeUsers: Long? = null,
    val mainApp: Boolean = false,
    val senderId: Long? = null,
    val senderName: String = "",
    val canSendAs: Boolean = false,
    val canAdmin: Boolean = false,
    val canViewStats: Boolean = false,
    val protected: Boolean = false,
    val forumAsMessages: Boolean = false,
    val previewId: Long = 0L,
    val previewRevision: String = "",
    val previewMedia: String = "",
    val previewThumb: Boolean = false,
    val previewFormats: List<TGFormat> = emptyList(),
) {
    val hasUnread: Boolean get() = unread > 0 || unreadMark

    /** 5.1: the sender before a group's preview («Ana: …»), as Telegram's list (one's own already says «Tú: »). */
    val previewAuthor: String? get() = if (!out && preview.isNotEmpty()) author else null

    /** The first letter of the first and the last word, as app.js's initials(). */
    val initials: String get() {
        // 5.1: the pattern was compiled again for every avatar drawn without a photo.
        val words = name.trim().split(SPACES).filter { it.isNotEmpty() }
        val first = { word: String ->
            val breaks = BreakIterator.getCharacterInstance().apply { setText(word) }
            word.substring(0, breaks.next().coerceAtLeast(1))
        }
        val text = (words.firstOrNull()?.let(first) ?: "") + (if (words.size > 1) first(words.last()) else "")
        return text.uppercase().ifEmpty { "?" }
    }

    /** Which of the seven avatar gradients (TGChats.PALETTE), as app.js's avatarBackground(). */
    val palette: Int get() = palette(true)
    fun palette(peerColors: Boolean): Int {
        if (peerColors) color?.takeIf { it in PALETTE.indices }?.let { return it }
        val raw = if (id <= -1_000_000_000_000L) -id - 1_000_000_000_000L else kotlin.math.abs(id)
        return (raw % PALETTE.size).toInt()
    }

    companion object {
        private val SPACES = Regex("\\s+")

        val PALETTE = listOf(
            "#ff845e" to "#d45246", "#febb5b" to "#f68136", "#b694f9" to "#6c61df", "#9ad164" to "#46ba43",
            "#5bcbe3" to "#359ad4", "#5caffa" to "#408acf", "#ff8aac" to "#d95574",
        )

        fun from(value: Any?): TGChat? {
            val item = value as? JSONObject ?: return null
            if (!item.has("id")) return null
            fun text(key: String) = if (item.isNull(key)) "" else item.optString(key)
            return TGChat(
                id = item.optLong("id"),
                name = text("name"),
                unread = item.optInt("unread"),
                pinned = item.optBoolean("pinned"),
                kind = text("kind"),
                muted = item.optBoolean("muted"),
                archived = item.optBoolean("archived"),
                forum = item.optBoolean("forum"),
                protected = item.optBoolean("protected"),
                forumAsMessages = item.optBoolean("forum_as_messages"),
                color = if (item.isNull("color") || !item.has("color")) null else item.optInt("color"),
                photo = if (item.isNull("photo") || !item.has("photo")) null else item.optString("photo"),
                online = item.optBoolean("online"),
                sendWhenOnline = item.optBoolean("send_when_online"),
                unreadMark = item.optBoolean("unread_mark"),
                preview = text("preview"),
                previewId = item.optLong("preview_id"),
                previewRevision = item.optString("preview_revision"),
                previewMedia = text("preview_media"),
                previewThumb = item.opt("preview_thumb") == true,
                previewFormats = TGFormat.list(item.opt("preview_formats")),
                out = item.optBoolean("out"),
                date = if (item.isNull("date") || !item.has("date")) null else item.optDouble("date").toLong(),
                status = text("status"),
                isSelf = item.optBoolean("self"),
                draft = text("draft"),
                draftEmoji = TGDraftEmoji.placed(item.optJSONArray("draft_emojis"), text("draft")),
                deleteLocal = item.optBoolean("delete_local", true),
                deleteReceived = item.optBoolean("delete_received"),
                hasLink = item.optBoolean("has_link"),
                peerStyle = TGPeerStyle.from(item.optJSONObject("peer_style")),
                emojiStatus = TGEmojiStatus.from(item),
                nameEmoji = TGDraftEmoji.placed(item.optJSONArray("name_emojis"), text("name")),
                previewEmoji = TGDraftEmoji.placed(item.optJSONArray("emojis"), text("preview")),
                author = text("author").ifEmpty { null },
                mentions = item.optInt("mentions"),
                senderId = item.optLong("sender_id").takeIf { it != 0L },
                senderName = text("sender_name"),
                canSendAs = item.optBoolean("can_send_as"),
                canAdmin = item.optBoolean("can_admin"),
                canViewStats = item.opt("can_view_stats") == true,
                reactions = item.optInt("reactions"),
                pollVotes = item.optInt("poll_votes").coerceAtLeast(0),
                verified = item.optBoolean("verified"),
                scam = item.optBoolean("scam"),
                fake = item.optBoolean("fake"),
                verificationIcon = text("bot_verification_icon").takeIf { it.toLongOrNull() != null && it != "0" },
                activeUsers = item.optLong("bot_active_users").takeIf { it > 0 },
                mainApp = item.optBoolean("bot_has_main_app"),
            )
        }

        fun list(value: Any?): List<TGChat> {
            val items = value as? JSONArray ?: return emptyList()
            // 5.1: the lists key their rows by chat id, and a chat sent twice (a global search that merges your
            // results with Telegram's, a list patched while it was read) closed the app; the first one stays.
            return (0 until items.length()).mapNotNull { from(items.opt(it)) }.distinctBy { it.id }
        }
    }
}

/** 5.1: what TalkBack says for a row's counter: «3 unread messages», not a bare «3». */
internal fun tgUnreadLabel(chat: TGChat, t: (String) -> String): String =
    if (chat.unread > 1) t("%d unread messages").replace("%d", chat.unread.toString()) else t("1 unread message")

/** 5.1: the archive's news, for its row at the top of the list: how many archived chats have something unread, and
 *  whether any of them is unmuted (the count in colour; grey when they are all muted, as in Telegram). */
data class TGArchiveSummary(
    val chats: Int = 0,
    val unmuted: Boolean = false,
    /** How many chats the archive holds, when the core says it (null: an older core, which only told the news). */
    val total: Int? = null,
) {
    /** The row shows while the archive holds chats, as in Telegram; without [total], only while it has news. */
    val shown: Boolean get() = (total ?: chats) > 0

    companion object {
        /** null when the answer is not an object (an old core): the row keeps what it had. */
        fun from(value: Any?): TGArchiveSummary? {
            val item = value as? JSONObject ?: return null
            val total = if (item.has("total") && !item.isNull("total")) item.optInt("total") else null
            return TGArchiveSummary(item.optInt("chats"), item.optBoolean("unmuted"), total)
        }
    }
}

/** 5.1: a colour (ARGB) nudged toward black or white until it reads on [background] (WCAG contrast 4.5:1), so a fixed
 *  hue (Telegram's green for secret chats) holds in every palette, light or dark. Plain integers, so this file still
 *  builds on the desktop JVM of the store's tests (Compose's colours broke it); tgReadable wraps it for the screens. */
internal fun tgReadableArgb(color: Int, background: Int): Int {
    fun channel(argb: Int, shift: Int): Double {
        val value = ((argb shr shift) and 0xFF) / 255.0
        return if (value <= 0.04045) value / 12.92 else Math.pow((value + 0.055) / 1.055, 2.4)
    }
    fun luminance(argb: Int): Float = (0.2126 * channel(argb, 16) + 0.7152 * channel(argb, 8) + 0.0722 * channel(argb, 0)).toFloat()
    fun mix(from: Int, to: Int, fraction: Float): Int {
        fun part(shift: Int): Int {
            val a = (from shr shift) and 0xFF
            val b = (to shr shift) and 0xFF
            return (a + (b - a) * fraction).roundToInt().coerceIn(0, 255) shl shift
        }
        return part(24) or part(16) or part(8) or part(0)
    }
    val back = luminance(background)
    val target = if ((back + 0.05f) / 0.05f >= 1.05f / (back + 0.05f)) 0xFF000000.toInt() else 0xFFFFFFFF.toInt()
    var current = color
    for (step in 1..10) {
        val front = luminance(current)
        if ((maxOf(front, back) + 0.05f) / (minOf(front, back) + 0.05f) >= 4.5f) break
        current = mix(color, target, step / 10f)
    }
    return current
}

internal data class TGListExcerpt(val text: String, val formats: List<TGFormat>, val emoji: List<TGDraftEmoji>)

/** Never put hidden text into Compose semantics or render a hidden custom emoji as its original image. */
internal fun TGChat.excerpt(): TGListExcerpt {
    if (previewFormats.isEmpty()) return TGListExcerpt(preview, emptyList(), previewEmoji)
    val formats = previewFormats.filter { it.start in preview.indices && it.start < it.end }
        .map { if (it.end <= preview.length) it else it.copy(end = preview.length) }
    val spoilers = formats.filter { it.style == "spoiler" }
    if (spoilers.isEmpty()) return TGListExcerpt(preview, formats, previewEmoji)
    val visible = preview.toCharArray()
    for (hidden in spoilers) visible.fill('•', hidden.start, hidden.end)
    return TGListExcerpt(visible.concatToString(), formats.filter { it.style != "spoiler" },
        previewEmoji.filter { item -> spoilers.none { item.at < it.end && item.at + item.alt.length > it.start } })
}

/** Only preview data, never the active conversation or its read/played state. */
internal fun TGChat.peekRows(data: JSONObject): List<TGChat> {
    if (protected || kind == "secret") return emptyList()
    val rows = data.optJSONArray("messages") ?: return emptyList()
    return ((rows.length() - 3).coerceAtLeast(0) until rows.length()).mapNotNull { i ->
        val message = TGMessage.from(rows.optJSONObject(i)) ?: return@mapNotNull null
        if (message.id <= 0 || message.protected) return@mapNotNull null
        val media = if (message.voice) "voice" else message.kind.orEmpty()
        if (message.body.isBlank() && media.isEmpty()) return@mapNotNull null
        val limited = message.body.take(240).dropLastWhile { it.isHighSurrogate() }
        copy(preview = limited, previewId = message.id, previewRevision = "", previewMedia = media, out = message.out, date = message.date,
            previewEmoji = message.emoji.filter { it.at in limited.indices }, previewFormats = message.formats,
            author = message.sender.takeIf { kind == "group" && it.isNotBlank() },
            previewThumb = message.visual && message.formats.none { it.style == "spoiler" })
    }
}

internal data class TGFolderBadge(val count: Int, val active: Boolean)

/** One chat counts once per matching folder. Telegram has already applied the folder exclusions. */
internal fun tgFolderBadges(state: TGChatsState): Map<Long, TGFolderBadge> {
    if (state.folders.isEmpty()) return emptyMap()
    val unread = HashMap<Long, Boolean>()
    for (chat in state.archived.orEmpty().asSequence() + state.chats.asSequence()) {
        if (chat.hasUnread || chat.mentions > 0) unread[chat.id] = !chat.muted || chat.mentions > 0
        else unread.remove(chat.id)
    }
    return state.folders.associate { folder ->
        var active = false
        var count = 0
        for (peer in folder.chats) {
            val alerts = unread[peer] ?: continue
            active = active || alerts
            count++
        }
        folder.id to TGFolderBadge(count, active)
    }
}

/** A Telegram folder: the chats it shows and its own pinned order. */
data class TGFolder(val id: Long, val title: String, val chats: Set<Long>, val pins: List<Long>,
                    /** 4.0.1: the folder's tag colour, 0-6 (Telegram's peer colours), or null when it has none. */
                    val color: Int? = null,
                    /** 4.0.2: «No colour» chosen in Telegram (-1): the folder shows no tag in the list. */
                    val hidesTag: Boolean = false, val emoji: List<TGDraftEmoji> = emptyList(),
                    /** 4.2: the folder's icon (Telegram's emoticon) and whether it is a shared folder (a chat folder link). */
                    val icon: String = "", val shared: Boolean = false,
                    val allChats: Int = 0, val excludeRead: Boolean = false, val canShare: Boolean = false,
                    val mutedAll: Boolean = false, val unreadCount: Int = -1) {
    val canMuteAll: Boolean get() = chats.size in 1..200
    // Keep the original text so custom emoji offsets still refer to the unmodified UTF-16 title.
    val tag: String get() = title

    companion object {
        /** 4.0.1: the tag colours (red, orange, violet, green, cyan, blue, pink), as Telegram draws folder tags. */
        val tagColors = longArrayOf(0xFFE15052, 0xFFE0802B, 0xFFA05FF3, 0xFF27A910, 0xFF27ACCE, 0xFF3391D4, 0xFFDD4371)

        fun list(value: Any?): List<TGFolder> {
            val items = value as? JSONArray ?: return emptyList()
            return (0 until items.length()).mapNotNull { index ->
                val item = items.optJSONObject(index) ?: return@mapNotNull null
                TGFolder(item.optLong("id"), item.optString("title"), longs(item.optJSONArray("chats")).toSet(),
                    longs(item.optJSONArray("pins")),
                    tagColor(item.optLong("id"), if (item.isNull("color")) null else item.optInt("color")),
                    hidesTag = !item.isNull("color") && item.optInt("color") == -1,
                    emoji = TGDraftEmoji.placed(item.optJSONArray("emojis"), item.optString("title")),
                    icon = item.optString("icon"), shared = item.optBoolean("shared"),
                    allChats = item.optInt("all_chats").coerceIn(0, items.length()),
                    excludeRead = item.optBoolean("exclude_read"), canShare = item.optBoolean("can_share"),
                    mutedAll = item.optBoolean("muted_all"), unreadCount = item.optInt("unread_count", -1))
            }
        }

        /** 4.2: only a colour chosen in Telegram is used; a folder without one (unset, as Telegram leaves it without
         *  Premium) has none here either and its tag is drawn in the theme's grey (Miguel: «se muestren con un gris»). */
        @Suppress("UNUSED_PARAMETER")
        fun tagColor(id: Long, raw: Int?): Int? = raw?.takeIf { it in tagColors.indices }

        private fun longs(array: JSONArray?): List<Long> =
            if (array == null) emptyList() else (0 until array.length()).map { array.optLong(it) }
    }
}

/** A message found by the global search. */
data class TGFoundMessage(val peer: Long, val name: String, val text: String, val date: Long?,
                          val emoji: List<TGDraftEmoji> = emptyList(), val id: Long = 0, val topic: Long? = null)

data class TGGlobalFilters(val kind: String = "all", val scope: String = "all", val minDate: Long = 0,
                           val maxDate: Long = 0, val archived: Boolean = false) {
    val active: Boolean get() = kind != "all" || scope != "all" || minDate > 0 || maxDate > 0 || archived
    fun accepts(query: String) = query.trim().length >= 2 || (query.isBlank() && kind != "all")
}

data class TGSearchResults(val query: String, val chats: List<TGChat>, val messages: List<TGFoundMessage>,
                           val next: String = "", val filters: TGGlobalFilters = TGGlobalFilters())

data class TGChatsState(
    /** The account these chats belong to; null when nothing is loaded. */
    val account: String? = null,
    val chats: List<TGChat> = emptyList(),
    val loaded: Boolean = false,
    /** The archive, once opened (null: not loaded). */
    val archived: List<TGChat>? = null,
    val folders: List<TGFolder> = emptyList(),
    /** The folder tab chosen (null: all chats). */
    val folder: Long? = null,
    /** Peer → until when (ms) someone is typing there. */
    val typing: Map<Long, Long> = emptyMap(),
    /** 4.0.1: peer → what is being done there (chat_activity.py's codes: typing, voice, photo…). */
    val actions: Map<Long, String> = emptyMap(),
    val query: String = "",
    val archiveQuery: String = "",
    /** Telegram's answer for [query] (2 letters or more), null while it is on its way. */
    val global: TGSearchResults? = null,
    val filters: TGGlobalFilters = TGGlobalFilters(),
    val searchError: String? = null,
    val searching: Boolean = false,
    val localPins: Boolean = false,
    /** 5.1: the archive's unread chats (the core's `archived_unread`), for the «Archivados» row. */
    val archiveSummary: TGArchiveSummary = TGArchiveSummary(),
    /** Local to this account and list, never changes Telegram's folder rules. */
    val unreadOnly: Boolean = false,
) {
    val folderIds: List<Long?> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        buildList {
            addAll(folders.map { it.id })
            add((folders.firstOrNull()?.allChats ?: 0).coerceIn(0, size), null)
        }
    }

    /** Do not keep a sticky filter on an already filtered or empty tab. */
    fun supportsUnread(id: Long?): Boolean {
        val tab = id?.let { folders.firstOrNull { f -> f.id == id } ?: return false }
        if (tab?.excludeRead == true) return false
        return chats.any { (it.hasUnread || it.mentions > 0) && (tab == null || it.id in tab.chats) }
    }

    fun selecting(id: Long?, onlyUnread: Boolean = unreadOnly): TGChatsState {
        if (id !in folderIds) return this
        return copy(folder = id, unreadOnly = onlyUnread && supportsUnread(id))
    }

    /** Never send a stale order or move «All» for a non-Premium account. */
    fun orderForTelegram(order: List<Long?>, premium: Boolean): List<Long>? {
        if (order.size != folderIds.size || order.toSet() != folderIds.toSet()) return null
        if (!premium && order.indexOf(null) != folderIds.indexOf(null)) return null
        return if (premium) order.map { it ?: 0L } else order.filterNotNull()
    }

    // 5.1: the list asked for its rows on every recomposition (a menu, the search's focus), filtering and sorting
    // every chat each time; the rows of the folder open are made once per state, and the same list comes back.
    private val listRows by lazy(LazyThreadSafetyMode.PUBLICATION) { makeRows(false, folder) }
    private val archiveRows by lazy(LazyThreadSafetyMode.PUBLICATION) { makeRows(true, folder) }

    /** The rows of the main list or the archive: folder, folder pins and the search filter. */
    fun rows(archive: Boolean = false, folderId: Long? = folder): List<TGChat> =
        if (folderId != folder) makeRows(archive, folderId) else if (archive) archiveRows else listRows

    private fun makeRows(archive: Boolean, folderId: Long?): List<TGChat> {
        if (!archive && filters.active) return emptyList()
        var source = if (archive) archived.orEmpty() else chats
        val folder = if (archive) null else folders.firstOrNull { it.id == folderId }
        if (folder != null) {
            source = source.filter { it.id in folder.chats }
            if (!localPins) {
                val rank = folder.pins.withIndex().associate { it.value to it.index }
                source = source.map { it.copy(pinFolder = folder.id, pinned = it.id in rank) }
                    .sortedBy { rank[it.id] ?: rank.size }
            }
        }
        val needle = (if (archive) archiveQuery else query).trim().lowercase()
        if (unreadOnly && !archive && needle.isEmpty() && folder?.excludeRead != true)
            return source.filter { it.hasUnread || it.mentions > 0 }
        return if (needle.isEmpty()) source else source.filter { it.name.lowercase().contains(needle) }
    }

    fun typing(peer: Long, now: Long = System.currentTimeMillis()): Boolean = (typing[peer] ?: 0) > now

    /** 4.0.1: what someone is doing in [peer] right now, as the list says it («escribiendo…»), or null. */
    fun activity(peer: Long, t: (String) -> String, now: Long = System.currentTimeMillis()): String? =
        if (typing(peer, now)) t(activityKey(actions[peer] ?: "typing")) else null

    /** 4.0.1: the folders [peer] is in, as Telegram's folder tags show them: not the folder open, three at most. */
    fun tags(peer: Long): List<TGFolder> =
        folders.asSequence().filter { it.id != folder && !it.hidesTag && peer in it.chats && it.tag.isNotEmpty() }.take(3).toList()

    companion object {
        /** The translation key of a chat_activity.py code. */
        fun activityKey(action: String): String = when (action) {
            "voice" -> "recording a voice message…"
            "round" -> "recording a video message…"
            "video" -> "sending a video…"
            "photo" -> "sending a photo…"
            "file" -> "sending a file…"
            "sticker" -> "choosing a sticker…"
            "game" -> "playing a game…"
            "location" -> "sending a location…"
            "contact" -> "choosing a contact…"
            "media" -> "sending media…"
            else -> "typing…"
        }
    }

    /** 5.1: every chat by its id, made once per state (on first use) instead of a search of the whole list for each
     *  row that asks (contacts, members, profiles: thousands of rows times thousands of chats on every change). A
     *  chat of the list wins over the same one in the archive, as before. */
    private val byId: Map<Long, TGChat> by lazy(LazyThreadSafetyMode.PUBLICATION) {
        HashMap<Long, TGChat>(chats.size + (archived?.size ?: 0)).also { index ->
            chats.forEach { index.putIfAbsent(it.id, it) }
            archived?.forEach { index.putIfAbsent(it.id, it) }
        }
    }

    fun chat(peer: Long): TGChat? = byId[peer]
}

class TGChats(
    private val store: TGStore,
    private val scope: CoroutineScope,
    private val now: () -> Long = System::currentTimeMillis,
) {
    /** 5.0.1: when each peer's «typing» runs out, and the job that clears it (main thread only). */
    private val typingUntil = HashMap<Long, Long>()
    private val typingWatch = HashMap<Long, kotlinx.coroutines.Job>()
    private val mutable = MutableStateFlow(TGChatsState())
    val state: StateFlow<TGChatsState> = mutable.asStateFlow()
    private val api get() = mutable.value.account?.let(store.client::forAccount)?.api ?: store.client.api
    private var loading: Job? = null
    private var searchJob: Job? = null
    private var searchTicket = 0
    private var foldersAt = 0L

    /** The account whose list should be shown now, or null (signed out, locked, not ready). */
    private fun wanted(): String? {
        val shell = store.state.value
        return if (shell.stage == TGStage.READY && !shell.locked) shell.account else null
    }

    /** Follows the shell: loads the list of a new account, forgets it when locked or signed out. */
    fun follow() {
        val account = wanted()
        val localPins = store.state.value.localPins
        if (account == null) {
            if (mutable.value.account != null) clear()
            return
        }
        mutable.update { it.copy(localPins = localPins) }
        if (mutable.value.account == account && (mutable.value.loaded || loading?.isActive == true)) return
        val rows = seeded?.takeIf { it.first == account }?.second.orEmpty()
        clear()
        mutable.update { it.copy(account = account, localPins = localPins, chats = rows.map(store.peerPalette::apply)) }
        loading = scope.launch { load(account) }
    }

    /** 5.1: the startup list's rows of [account], shown by the live list until its first answer (see TGStore.adopt). */
    private var seeded: Pair<String, List<TGChat>>? = null

    internal fun seed(account: String, rows: List<TGChat>) {
        seeded = account to rows
    }

    fun clear() {
        listVersion++
        listRequestId++
        foldersVersion++
        archiveRequestId++
        archiveVersion++
        foldersAt = 0L
        typingWatch.values.forEach { it.cancel() }
        typingWatch.clear()
        typingUntil.clear()
        loading?.cancel()
        searchTicket++
        searchJob?.cancel()
        retry?.cancel()
        retry = null
        seeded = null
        mutable.value = TGChatsState()
    }

    /** Refresh missed rows in place. A first load from the old server may still be blocked. */
    internal fun reconnected() {
        loading?.cancel()
        retry?.cancel()
        retry = null
        val account = wanted()
        if (account == null || mutable.value.account != account || !mutable.value.loaded) {
            follow()
            return
        }
        mutable.update { it.copy(localPins = store.state.value.localPins) }
        val state = mutable.value
        if (state.searching || state.searchError != null) {
            val page = state.global?.takeIf { it.query == state.query.trim().lowercase() && it.filters == state.filters }
            searchPage(state.query, state.filters, page)
        }
        loading = scope.launch {
            load(account)
            if (current(account) && mutable.value.archived != null) loadArchived()
        }
    }

    private fun current(account: String) = wanted() == account && mutable.value.account == account

    internal fun applyPeerPalette(palette: TGPeerPalette) {
        mutable.update { it.copy(chats = it.chats.map(palette::apply), archived = it.archived?.map(palette::apply)) }
    }

    /** 5.1: a first load that failed asks again by itself (it was an endless «Cargando...»). */
    private var retry: Job? = null
    /** 5.1: bumped by every event that replaces or patches rows, so a list parsed meanwhile does not undo them. */
    private var listVersion = 0
    private var archiveVersion = 0L

    private var listRequestId = 0L
    private var foldersVersion = 0L
    private var archiveRequestId = 0L

    private suspend fun loadRows(account: String) {
        val request = ++listRequestId
        val version = listVersion
        val chats = try { api.chats() as? JSONArray } catch (e: Exception) {
            if (e is kotlinx.coroutines.CancellationException) throw e
            null
        } ?: return
        fun valid() = current(account) && request == listRequestId && version == listVersion
        if (!valid()) return
        val palette = store.peerPalette
        val rows = withContext(Dispatchers.Default) { TGChat.list(chats).map(palette::apply) }
        if (valid()) mutable.update { it.copy(chats = rows, loaded = true) }
    }

    private suspend fun load(account: String) {
        if (!current(account)) return
        val revision = store.state.value.revision
        fun active() = current(account) && store.state.value.revision == revision
        loadRows(account)
        if (!active()) return
        // A slow archive/folders response must not consume the only retry of the initial list.
        if (!mutable.value.loaded && retry?.isActive != true) retry = scope.launch {
            var wait = 1_000L
            while (active() && !mutable.value.loaded) {
                delay(wait)
                if (!active() || mutable.value.loaded) break
                loadRows(account)
                wait = (wait * 2).coerceAtMost(30_000L)
            }
        }
        val request = ++archiveVersion
        TGArchiveSummary.from(runCatching { api.archivedUnread() }.getOrNull())?.let { summary ->
            if (request == archiveVersion && active()) mutable.update { it.copy(archiveSummary = summary) }
        }
        kotlinx.coroutines.currentCoroutineContext().ensureActive()
        if (active()) refreshFolders(account, refresh = true)
    }

    private suspend fun refreshFolders(account: String, refresh: Boolean) {
        if (!current(account)) return
        val version = ++foldersVersion
        foldersAt = now()
        val folders = runCatching { api.folders(refresh = refresh, account = account) }.getOrNull()
        if (version == foldersVersion && current(account)) adoptFolders(folders)
    }

    /** Pull to refresh: the list and the folders again. */
    suspend fun refresh() {
        load(mutable.value.account ?: return)
    }

    suspend fun loadArchived() {
        val account = mutable.value.account ?: return
        val request = ++archiveRequestId
        val rows = runCatching { api.archived() }.getOrNull()
        if (request != archiveRequestId || !current(account) || rows !is JSONArray) return
        // 5.1: parsed apart from the main thread, as the main list.
        val palette = store.peerPalette
        val list = withContext(Dispatchers.Default) { TGChat.list(rows).map(palette::apply) }
        if (request == archiveRequestId && current(account)) mutable.update { it.copy(archived = list) }
    }

    fun closeArchive() {
        archiveRequestId++
        mutable.update { it.copy(archived = null, archiveQuery = "") }
    }

    /** The list's events. True when the event was one of them. */
    fun receive(event: TGEvent): Boolean {
        val state = mutable.value
        val mine = state.account != null && (event.account == null || event.account == state.account)
        if (mine && (event.type == "chats" || event.type == "chat" || event.type == "chat_patch" || event.type == "emoji_status")) {
            listVersion++
            if (state.archived != null) archiveRequestId++
        }
        when (event.type) {
            // 4.2: folders made, changed, deleted or reordered in another Telegram app, in Telegram's order.
            "folders" -> if (mine) adoptFolders(event.data)
            "archived_unread" -> {
                if (!mine) return true
                val summary = TGArchiveSummary.from(event.data) ?: return true
                archiveVersion++  // A push replaces even an in-flight answer for the same account.
                mutable.update { if (it.archiveSummary == summary) it else it.copy(archiveSummary = summary) }
            }
            "chats" -> {
                if (!mine) return true
                val rows = event.data as? JSONArray ?: return true
                mutable.update { it.copy(chats = TGChat.list(rows).map(store.peerPalette::apply), loaded = true) }
                val account = state.account!!
                if (state.archived != null) scope.launch { if (current(account) && mutable.value.archived != null) loadArchived() }
                if (state.folders.isNotEmpty() && now() - foldersAt > 4000) {
                    scope.launch { refreshFolders(account, refresh = false) }
                }
            }
            // A chat changed without moving (read receipts, pending messages).
            "emoji_status" -> {
                if (!mine) return true
                val item = event.data as? JSONObject ?: return true
                val peer = item.optLong("peer")
                val status = TGEmojiStatus.from(item, event = true)
                fun patch(chat: TGChat) = if (chat.id == peer) chat.copy(emojiStatus = status) else chat
                mutable.update { it.copy(chats = it.chats.map(::patch), archived = it.archived?.map(::patch)) }
            }
            "chat_patch" -> {
                if (!mine) return true
                val chat = TGChat.from(event.data) ?: return true
                mutable.update { old ->
                    old.copy(chats = old.chats.map { if (it.id == chat.id) chat else it },
                        archived = old.archived?.map { if (it.id == chat.id) chat else it })
                }
            }
            // A chat with news: to the top (after the pinned ones), or out of the list if archived.
            "chat" -> {
                if (!mine) return true
                val chat = TGChat.from(event.data) ?: return true
                mutable.update { old ->
                    val list = old.chats.toMutableList()
                    val index = list.indexOfFirst { it.id == chat.id }
                    if (index >= 0) list.removeAt(index)
                    val pinned = list.count { it.pinned }
                    if (!chat.archived) list.add(if (chat.pinned) (if (index >= 0) index else 0).coerceAtMost(list.size) else pinned, chat)
                    // 5.1: with the archive open its row kept the old message and counter, and a chat that Telegram
                    // took out of the archive (news in an unmuted chat) showed in both lists; it follows here too.
                    val archived = old.archived?.let { rows ->
                        val kept = rows.toMutableList()
                        val at = kept.indexOfFirst { it.id == chat.id }
                        if (at >= 0) kept.removeAt(at)
                        if (chat.archived) {
                            val top = kept.count { it.pinned }
                            kept.add(if (chat.pinned) (if (at >= 0) at else 0).coerceAtMost(kept.size) else top, chat)
                        }
                        kept
                    }
                    old.copy(chats = list, archived = archived)
                }
            }
            "typing" -> {
                if (!mine) return true
                val data = event.data as? JSONObject ?: return true
                val peer = data.optLong("peer")
                val typing = !data.isNull("status") && data.optString("status").isNotEmpty()
                val until = now() + 6000
                val action = data.optString("action").ifEmpty { null }
                // 5.0.1: a busy group repeats «typing» several times a second; each one published a new state and
                // redrew every visible row and the open chat. The deadline is kept here, and the state changes
                // only when someone starts or stops, or does something else (as iOS since 5.0).
                if (!typing) {
                    typingUntil.remove(peer)
                    typingWatch.remove(peer)?.cancel()
                    mutable.update { old -> if (peer in old.typing) old.copy(typing = old.typing - peer) else old }
                    return true
                }
                typingUntil[peer] = until
                mutable.update { old ->
                    val doing = action ?: old.actions[peer] ?: "typing"
                    if (peer in old.typing && old.actions[peer] == doing) old
                    else old.copy(typing = old.typing + (peer to Long.MAX_VALUE), actions = old.actions + (peer to doing))
                }
                if (typingWatch[peer]?.isActive != true) typingWatch[peer] = scope.launch {
                    while (true) {
                        val left = (typingUntil[peer] ?: 0) - now()
                        if (left <= 0) break
                        delay(left)
                    }
                    typingUntil.remove(peer)
                    typingWatch.remove(peer)
                    mutable.update { old -> if (peer in old.typing) old.copy(typing = old.typing - peer) else old }
                }
            }
            else -> return false
        }
        return true
    }

    // ---- what the screen asks

    fun selectFolder(id: Long?, onlyUnread: Boolean? = null) =
        mutable.update { it.selecting(id, onlyUnread ?: it.unreadOnly) }

    /** Operations initiated by a list sheet keep the account that opened it. */
    private suspend fun <T> listRequest(account: String, work: suspend () -> T): T? {
        if (!current(account)) return null
        val revision = store.state.value.revision
        return try {
            work().takeIf { current(account) && store.state.value.revision == revision }
        } catch (error: java.io.IOException) {
            // 5.1: a server change mid-request is a TGClientError (it was a CancellationException that skipped this
            // and left the folder dialog on «Cargando...»); the store reconnects by itself, so it says nothing.
            if (current(account) && error !is TGClientError.ServerChanged) {
                store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
            }
            null
        }
    }

    suspend fun folderChoices(account: String) = listRequest(account) {
        TGFolder.list(api.folders(account = account, refresh = true))
    }

    suspend fun changeFolder(account: String, peers: List<Long>, folder: TGFolder): Boolean {
        val peer = peers.singleOrNull() ?: return batch(account, peers, "folder", folder.id)
        val rows = listRequest(account) {
            api.folderMembership(account = account, folder = folder.id, peer = peer, include = peer !in folder.chats)
        } ?: return false
        adoptFolders(rows)
        return true
    }

    suspend fun batch(account: String, peers: List<Long>, action: String, value: Any): Boolean {
        if (peers.isEmpty()) return false
        var done = 0
        for (page in peers.distinct().chunked(200)) {
            val result = listRequest(account) { api.chatsBatch(peers = page, account = account, action = action, value = value) }
            if (result !is JSONObject) break
            done += result.optInt("done")
        }
        if (!current(account)) return false
        load(account)
        if (current(account) && mutable.value.archived != null) loadArchived()
        if (!current(account)) return false
        val complete = done == peers.distinct().size
        store.showToast(if (complete) store.t("Saved.") else "${store.t("Error")} · $done/${peers.size}")
        return complete
    }

    suspend fun recent(account: String, section: String, clear: Boolean = false): List<String> = listRequest(account) {
        val values = api.recentSearches(account = account, scope = section, clear = clear) as? JSONArray
        (0 until (values?.length() ?: 0)).mapNotNull { values?.optString(it) }
    }.orEmpty()

    suspend fun frequent(account: String): List<TGChat> = listRequest(account) {
        TGChat.list(api.frequentPeers(account = account) as? JSONArray).map { mutable.value.chat(it.id) ?: it }
    }.orEmpty()

    fun rememberSearch(query: String = mutable.value.query, section: String = "chats") {
        val account = mutable.value.account ?: return
        if (query.isNotBlank()) scope.launch {
            listRequest(account) { api.recentSearches(account = account, scope = section, query = query) }
        }
    }

    fun searchArchive(query: String) = mutable.update { it.copy(archiveQuery = query) }

    fun search(query: String) = searchPage(query, mutable.value.filters, wait = true)
    fun clearSearch() = searchPage("", TGGlobalFilters())
    fun filterSearch(filters: TGGlobalFilters) = searchPage(mutable.value.query, filters)
    fun nextSearchPage() {
        val old = mutable.value
        if (!old.searching && (old.searchError != null || !old.global?.next.isNullOrEmpty()))
            searchPage(old.query, old.filters, old.global)
    }

    /** One request per cursor. A new search invalidates old pages even if the text is changed back. */
    private fun searchPage(query: String, filters: TGGlobalFilters, previous: TGSearchResults? = null, wait: Boolean = false) {
        val old = mutable.value
        val needle = query.trim().lowercase()
        val account = old.account
        val ticket = ++searchTicket
        searchJob?.cancel()
        if (account == null || !filters.accepts(needle)) {
            mutable.update { it.copy(query = query, filters = filters, global = null, searching = false, searchError = null) }
            return
        }
        if (previous == null && old.global?.query == needle && old.global.filters == filters) {
            mutable.update { it.copy(query = query, filters = filters, searching = false, searchError = null) }
            return
        }
        val revision = store.state.value.revision
        // Keep the last complete rows while typing, but never mix pages from different filters.
        val visible = previous ?: old.global?.takeIf { it.filters == filters && it.messages.isNotEmpty() }
        mutable.update { it.copy(query = query, filters = filters, searching = true, global = visible, searchError = null) }
        searchJob = scope.launch {
            if (wait) delay(480)
            fun live() = ticket == searchTicket && current(account) && store.state.value.revision == revision
            if (!live()) return@launch
            var base = previous
            try {
                suspend fun fetch(offset: String) = store.client.forAccount(account).api.globalPage(account, needle, offset, filters.kind, filters.scope,
                    filters.minDate, filters.maxDate, filters.archived) as JSONObject
                val answer = try {
                    fetch(base?.next.orEmpty())
                } catch (e: TGClientError.Core) {
                    // The server can evict a cursor or lose it on restart. Restart this search once,
                    // discarding the old page chain even if the new first page also fails.
                    if (base?.next.isNullOrEmpty() || e.message != "Invalid search cursor.") throw e
                    if (!live()) return@launch
                    base = null
                    fetch("")
                }
                val page = base
                val result = withContext(Dispatchers.Default) {
                    val entries = answer.getJSONArray("messages")
                    val found = (0 until entries.length()).mapNotNull { index ->
                        val item = entries.optJSONObject(index) ?: return@mapNotNull null
                        val message = TGMessage.from(item.optJSONObject("message")) ?: return@mapNotNull null
                        val peer = item.optLong("peer")
                        if (peer == 0L || message.id <= 0) return@mapNotNull null
                        TGFoundMessage(peer, item.optString("name"), message.body.ifBlank {
                            message.filename ?: message.kind?.let { "[$it]" }.orEmpty()
                        }, message.date, message.emoji, message.id, message.topicId)
                    }
                    val cursor = answer.opt("next") as? String ?: ""
                    check(cursor.isEmpty() || cursor != page?.next)
                    TGSearchResults(needle, (page?.chats.orEmpty() + TGChat.list(answer.optJSONArray("chats"))).distinctBy { it.id },
                        (page?.messages.orEmpty() + found).distinctBy { it.peer to it.id }, cursor, filters)
                }
                if (live()) mutable.update { it.copy(global = result, searching = false) }
            } catch (e: Exception) {
                if (e is kotlinx.coroutines.CancellationException) throw e
                if (live()) mutable.update { it.copy(searching = false, global = base,
                    searchError = (e as? TGClientError.Core)?.message ?: store.t("Error")) }
            }
        }
    }

    /** One action on a chat: its local change at once, the core's answer later; undone if it fails. */
    private suspend fun act(change: (TGChatsState) -> TGChatsState, work: suspend () -> Any?): Boolean {
        val account = mutable.value.account ?: return false
        val revision = store.state.value.revision
        fun valid() = current(account) && store.state.value.revision == revision
        if (!valid()) return false
        listVersion++
        if (mutable.value.archived != null) archiveRequestId++
        mutable.update(change)
        return try {
            val result = work()
            if (!valid()) return false
            if ((result as? JSONObject)?.optBoolean("queued") == true) {
                store.showToast(store.t("Accion guardada; se enviara al volver la conexion."))
            }
            true
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            if (valid()) {
                store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
                store.play(TGHaptic.ERROR)
                load(account)
                if (valid() && mutable.value.archived != null) loadArchived()
            }
            false
        }
    }

    private fun patch(peer: Long, change: (TGChat) -> TGChat): (TGChatsState) -> TGChatsState = { old ->
        old.copy(chats = old.chats.map { if (it.id == peer) change(it) else it },
            archived = old.archived?.map { if (it.id == peer) change(it) else it })
    }

    internal fun reactionCount(peer: Long, count: Int, polls: Boolean = false) {
        mutable.update(patch(peer) { if (polls) it.copy(pollVotes = count) else it.copy(reactions = count) })
    }

    internal fun mentionCount(peer: Long, count: Int) = mutable.update(patch(peer) { it.copy(mentions = count) })

    internal fun panelChanged(peer: Long, body: JSONObject) {
        if (body.opt("protected") !is Boolean && body.opt("forum_as_messages") !is Boolean) return
        mutable.update(patch(peer) {
            it.copy(protected = body.opt("protected") as? Boolean ?: it.protected,
                forumAsMessages = body.opt("forum_as_messages") as? Boolean ?: it.forumAsMessages)
        })
    }

    internal fun sendingAs(peer: Long, id: Long?, name: String) = mutable.update(patch(peer) {
        it.copy(senderId = id, senderName = name, canSendAs = true)
    })

    suspend fun markRead(chat: TGChat) =
        act(patch(chat.id) { it.copy(unread = 0, unreadMark = false) }) { api.markReadChat(peer = chat.id) }

    suspend fun markUnread(chat: TGChat) =
        act(patch(chat.id) { it.copy(unreadMark = true) }) { api.markUnread(peer = chat.id, unread = true) }

    /** null: until turned back on; otherwise seconds (1 h, 8 h, 1 day, 7 days as Desktop). */
    suspend fun mute(chat: TGChat, muted: Boolean, duration: Long? = null) =
        act(patch(chat.id) { it.copy(muted = muted) }) {
            if (muted) api.muteChat(peer = chat.id, muted = true, duration = duration) else api.muteChat(peer = chat.id, muted = false)
        }

    suspend fun archive(chat: TGChat, archived: Boolean) = act({ old ->
        if (archived) old.copy(chats = old.chats.filter { it.id != chat.id },
            archived = old.archived?.let { list -> listOf(chat.copy(archived = true)) + list.filter { it.id != chat.id } })
        else old.copy(archived = old.archived?.filter { it.id != chat.id },
            chats = old.chats.filter { it.id != chat.id }.let { list ->
                val pinned = list.count { it.pinned }
                list.take(pinned) + chat.copy(archived = false) + list.drop(pinned)
            })
    }) { api.archiveChat(peer = chat.id, archived = archived) }

    suspend fun pin(chat: TGChat, pinned: Boolean) {
        val folder = chat.pinFolder
        if (folder != null) {
            val account = mutable.value.account ?: return
            val version = ++foldersVersion
            act({ old ->
                old.copy(folders = old.folders.map { f ->
                    if (f.id != folder) f else f.copy(pins = if (pinned) listOf(chat.id) + (f.pins - chat.id) else f.pins - chat.id)
                })
            }) {
                val rows = api.folderPin(folder = folder, peer = chat.id, account = account, pinned = pinned)
                if (current(account) && version == foldersVersion) adoptFolders(rows)
            }
            return
        }
        act({ old ->
            val list = old.chats.filter { it.id != chat.id }
            val count = list.count { it.pinned }
            val moved = chat.copy(pinned = pinned)
            old.copy(chats = if (pinned) listOf(moved) + list else list.take(count) + moved + list.drop(count))
        }) { api.pinChat(peer = chat.id, pinned = pinned) }
    }

    /**
     * Moves a pinned chat [steps] places (negative: up) among the pinned ones of the list or of its
     * folder: the new order at once, then one `move_pin` / `folder_pin` per place, as the web's arrows.
     */
    suspend fun movePin(chat: TGChat, steps: Int) {
        if (steps == 0 || !chat.pinned) return
        val folder = chat.pinFolder
        val direction = if (steps < 0) -1 else 1
        val account = mutable.value.account ?: return
        val revision = store.state.value.revision
        val bound = store.client.forAccount(account).api
        val version = if (folder != null) ++foldersVersion else foldersVersion
        act({ old ->
            if (folder != null) old.copy(folders = old.folders.map { f -> if (f.id == folder) f.copy(pins = shifted(f.pins, chat.id, steps)) else f })
            else if (chat.archived) old.copy(archived = old.archived?.let { reordered(it, chat.id, steps) })
            else old.copy(chats = reordered(old.chats, chat.id, steps))
        }) {
            var rows: Any? = null
            repeat(kotlin.math.abs(steps)) {
                if (!current(account) || store.state.value.revision != revision) return@act null
                if (folder != null) rows = bound.folderPin(folder = folder, peer = chat.id, account = account, direction = direction)
                else bound.movePin(peer = chat.id, direction = direction, account = account)
            }
            if (!current(account) || store.state.value.revision != revision) return@act null
            if (folder != null && version == foldersVersion) adoptFolders(rows)
            if (chat.archived && mutable.value.archived != null) loadArchived()
        }
    }

    /** 4.2: the folders as a call of the folder editor (or Telegram, from another app) gave them. */
    fun adoptFolders(value: Any?) {
        if (value !is JSONArray) return
        foldersVersion++
        val list = TGFolder.list(value)
        mutable.update { it.copy(folders = list, folder = it.folder?.takeIf { id -> list.any { f -> f.id == id } }) }
    }

    /** A chat by @username or phone (Nuevo chat); null when the core cannot find it. */
    suspend fun resolve(value: String): TGChat? {
        val account = mutable.value.account ?: return null
        return try {
            val chat = TGChat.from(api.resolve(value = value.trim()))
            if (current(account)) chat else null
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            if (current(account)) {
                store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
                store.play(TGHaptic.ERROR)
            }
            null
        }
    }

    // ---- phase 3j: clear, leave or delete a chat (app.js leaveItems), and its linked discussion

    /**
     * What a chat's menu offers to end it: «Leave» a group or channel, «Cerrar chat secreto» a secret one
     * (phase 3k), «Delete chat» any other.
     */
    fun leaveLabel(chat: TGChat): String = when (chat.kind) {
        "secret" -> "Cerrar chat secreto"
        "group", "channel" -> "Leave"
        else -> "Delete chat"
    }

    /** «Clear history»: its messages go (the row stays); the open chat empties at once. */
    suspend fun clearHistory(chat: TGChat): Boolean {
        val ok = act({ it }) { api.clearChat(peer = chat.id) }
        if (ok) store.conversation.cleared(chat.id)
        return ok
    }

    /** «Leave» a group or channel, «Delete chat», or close a secret chat (both ends, with its history): its row goes at once. */
    suspend fun leave(chat: TGChat): Boolean = act({ old ->
        old.copy(chats = old.chats.filter { it.id != chat.id }, archived = old.archived?.filter { it.id != chat.id })
    }) {
        when (chat.kind) {
            "secret" -> api.secretDiscard(peer = chat.id, deleteHistory = true)
            "group", "channel" -> api.leaveChat(peer = chat.id)
            else -> api.deleteChat(peer = chat.id)
        }
    }

    /** «Debate vinculado»: a channel's discussion group, or a group's channel; null when it has none. */
    suspend fun linkedDiscussion(chat: TGChat): TGChat? {
        val account = mutable.value.account ?: return null
        val linked = try {
            api.linkedDiscussion(peer = chat.id, account = account) as? JSONObject
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            if (current(account)) store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
            return null
        }
        if (linked == null || !current(account)) return null
        val id = linked.optLong("peer").takeIf { it != 0L } ?: return null
        return mutable.value.chat(id) ?: TGChat(id = id, name = linked.optString("title"), kind = linked.optString("kind"),
            forum = linked.optBoolean("forum"))
    }

    /** The person's own chat (Saved Messages). */
    suspend fun savedMessages(): TGChat? {
        val account = mutable.value.account ?: return null
        val me = runCatching { api.savedMessages() as? JSONObject }.getOrNull() ?: return null
        if (!current(account)) return null
        val id = me.optLong("id")
        return mutable.value.chat(id) ?: TGChat(id = id, name = store.t("Saved Messages"), isSelf = true)
    }

    suspend fun reconnect() {
        runCatching { api.reconnect() }
    }

    companion object {
        private fun shifted(order: List<Long>, peer: Long, steps: Int): List<Long> {
            val index = order.indexOf(peer)
            if (index < 0) return order
            val list = order.toMutableList()
            list.removeAt(index)
            list.add((index + steps).coerceIn(0, list.size), peer)
            return list
        }

        /** [peer] moved among the pinned rows of [chats] (the pinned ones come first). */
        fun reordered(chats: List<TGChat>, peer: Long, steps: Int): List<TGChat> {
            val pinned = chats.filter { it.pinned }
            val order = shifted(pinned.map { it.id }, peer, steps)
            val byId = pinned.associateBy { it.id }
            return order.mapNotNull { byId[it] } + chats.filter { !it.pinned }
        }
    }
}
