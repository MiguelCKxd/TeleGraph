// 4.0 phase 2b: the open chat of the native interface on Android, fed by `open` and `older` and by the
// `history` / `message` / `edit` / `delete` / `read` / `outbox` / `draft` / `header` / `typing`
// events, as app.js's chatView and EVENTS do (and native/ios/App/TGConversation.swift on iOS). Plain
// Kotlin like TGChats: it runs (and is tested) on a desktop JVM.
// Phase 3c: selecting several messages, the pinned ones and going to a message (`context`).
// Phase 3d: the files attached to the next message (`pick_files`, `send_files`, kept in the draft).
// Phase 3e: the conversation of a forum's topic (`forum_open`, `forum_older`, `thread_root`, `topic_id`).
// Phase 3f: polls (`send_poll`, `vote`, `poll_answer`, `poll_close`), checklists, articles, contact
// cards, sending without sound or later (`scheduled`, `scheduled_action`) and reading an article.
// Phase 3l: the chat translated automatically (Premium): `set_chat_translation`, `translate` with `chat`,
// «Mostrar original» and the `chat_translation` event (app.js translateChat and translatePending).
package org.tgas.nativeui

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.util.Date

/** One reaction under a message: its emoji (or custom emoji id), how many and whether it is mine. */
data class TGReaction(val value: String, val count: Int, val chosen: Boolean)

/** One answer of a poll: its option (base64, as the core names it), its text and its votes. */
data class TGPollAnswer(val option: String, val text: String, val voters: Int = 0, val chosen: Boolean = false,
                        val correct: Boolean = false)

/** A poll in a message, as app.js pollNode reads it. */
data class TGPoll(
    val question: String = "",
    val answers: List<TGPollAnswer> = emptyList(),
    val total: Int = 0,
    val closed: Boolean = false,
    val multiple: Boolean = false,
    val quiz: Boolean = false,
    val revoting: Boolean = false,
    val openAnswers: Boolean = false,
    val hiddenResults: Boolean = false,
    val shuffle: Boolean = false,
    val creator: Boolean = false,
    val solution: String = "",
    /** What goes with the question and with the explanation: "photo", "video" or null. */
    val attachedMedia: String? = null,
    val solutionMedia: String? = null,
    val voted: Boolean = false,
) {
    /** Once voted (and the results are not hidden until it closes) or closed, the shares show. */
    val showsResults: Boolean get() = closed || (voted && !hiddenResults)

    /** A vote can no longer be cast: voted already or closed. */
    val settled: Boolean get() = voted || closed

    /** An answer's share of the voters, in whole percents (app.js: Math.round). */
    fun share(answer: TGPollAnswer): Int = if (total > 0) Math.round(answer.voters * 100.0 / total).toInt() else 0

    companion object {
        fun from(value: Any?): TGPoll? {
            val item = value as? JSONObject ?: return null
            fun text(key: String) = if (item.isNull(key)) "" else item.optString(key)
            fun media(key: String) = if (item.isNull(key) || !item.has(key)) null else item.optString(key).takeIf { it.isNotEmpty() }
            val answers = item.optJSONArray("answers") ?: JSONArray()
            return TGPoll(
                question = text("question"),
                answers = (0 until answers.length()).mapNotNull { index ->
                    val entry = answers.optJSONObject(index) ?: return@mapNotNull null
                    if (entry.isNull("option") || !entry.has("option")) return@mapNotNull null
                    TGPollAnswer(entry.optString("option"), if (entry.isNull("text")) "" else entry.optString("text"),
                        entry.optInt("voters"), entry.optBoolean("chosen"), entry.optBoolean("correct"))
                },
                total = item.optInt("total"),
                closed = item.optBoolean("closed"),
                multiple = item.optBoolean("multiple"),
                quiz = item.optBoolean("quiz"),
                revoting = item.optBoolean("revoting"),
                openAnswers = item.optBoolean("open_answers"),
                hiddenResults = item.optBoolean("hidden_results"),
                shuffle = item.optBoolean("shuffle"),
                creator = item.optBoolean("creator"),
                solution = text("solution"),
                attachedMedia = media("attached_media"),
                solutionMedia = media("solution_media"),
                voted = item.optBoolean("voted"),
            )
        }
    }
}

/** What «Poll» fills in before it is sent (app.js pollSheet). */
data class TGPollDraft(
    val question: String = "",
    val answers: List<String> = listOf("", ""),
    /** The right answers of a quiz, by their place. */
    val correct: Set<Int> = emptySet(),
    val quiz: Boolean = false,
    val solution: String = "",
    val anonymous: Boolean = true,
    val multiple: Boolean = false,
    val openAnswers: Boolean = false,
    val revoting: Boolean = true,
    val shuffle: Boolean = false,
    val hiddenResults: Boolean = false,
    val subscribersOnly: Boolean = false,
    val countries: String = "",
    val closePeriod: String = "",
) {
    /** A question, two answers at least and, in a quiz, a right one. */
    val ready: Boolean get() = question.isNotBlank() && answers.count { it.isNotBlank() } >= 2 && (!quiz || correct.isNotEmpty())
}

/** Only display previews supplied by Telegram, using the same URL filter as text links. */
data class TGLinkPreview(val url: String, val site: String, val title: String, val summary: String, val photo: Boolean) {
    companion object {
        fun from(item: JSONObject?): TGLinkPreview? {
            item ?: return null
            val url = TGTextLink.browserUrl(item.optString("url")) ?: return null
            fun text(key: String) = if (item.isNull(key)) "" else item.optString(key)
            return TGLinkPreview(url, text("site").ifEmpty { url.substringAfter("://").substringBefore('/') },
                text("title"), text("description"), item.optBoolean("photo"))
        }
    }
}

/** One message: the fields of `Core.message_json` the native screens show. */
data class TGMessage(
    val id: Long,
    val sender: String = "",
    val senderId: Long? = null,
    val color: Int? = null,
    val text: String = "",
    val caption: String? = null,
    val kind: String? = null,
    val visual: Boolean = false,
    val width: Int = 0,
    val height: Int = 0,
    val filename: String? = null,
    val size: Long? = null,
    /** An audio's length in seconds, whether it is a voice message, its title and performer. */
    val duration: Int? = null,
    val voice: Boolean = false,
    /** 4.3: the transcription of a voice or round video message, whether Telegram is still writing it, and
     *  whether it is open under the player (Telegram's «→A» toggles it). */
    val transcript: String? = null,
    val transcriptPending: Boolean = false,
    val transcriptOpen: Boolean = false,
    /** 4.3: the album the photo or video belongs to (Telegram's `grouped_id`), and, on an album's first
     *  message as the chat draws it, every message of the album in order (TGChatLines). */
    val album: String? = null,
    val albumItems: List<TGMessage> = emptyList(),
    val title: String? = null,
    val performer: String? = null,
    val time: String = "",
    val date: Long? = null,
    val out: Boolean = false,
    val read: Boolean = true,
    val replyTo: Long? = null,
    /** The forum topic it belongs to, when its chat is a forum. */
    val topicId: Long? = null,
    val service: Boolean = false,
    val forwarded: String? = null,
    val edited: Boolean = false,
    /** Phase 3g: when it was edited (seconds since 1970), and whether it is a round video message. */
    val editedAt: Long? = null,
    val round: Boolean = false,
    val protected: Boolean = false,
    val reactions: List<TGReaction> = emptyList(),
    val savedTags: List<String> = emptyList(),
    val legacyReactions: Boolean = false,
    /** Phase 3f: the poll it carries, and when a message for later goes (seconds since 1970). */
    val poll: TGPoll? = null,
    val scheduled: Long? = null,
    /** 4.3: a message for later's words, its text or caption, that an edit starts from (null: it has none). */
    val words: String? = null,
    /** 4.3: a message for later that waits for the other person to come online («Send when online»). */
    val whenOnline: Boolean = false,
    /** Phase 3h: a sticker's document, so «View pack» can find its pack. */
    val stickerId: String? = null,
    /** Phase 3i: the formatting of [body] (bold, links, quotes…), in UTF-16. */
    val formats: List<TGFormat> = emptyList(),
    val emoji: List<TGDraftEmoji> = emptyList(),
    /** Phase 3j: the discussion it answers in (a post's comments), a channel post's comments (0: none yet;
     *  null: it has no discussion) and a bot's buttons under it, row by row. */
    val threadRoot: Long? = null,
    val comments: Int? = null,
    val keyboard: List<List<TGBotKey>> = emptyList(),
    val peerStyle: TGPeerStyle = TGPeerStyle(color = color),
    val replyStyle: TGPeerStyle = TGPeerStyle(),
    val replySender: String? = null,
    val webpage: TGLinkPreview? = null,
    /** 5.1: who a forwarded message came from (the core's `forward_from`); null when Telegram hid it or did not say. */
    val forwardFrom: String? = null,
    /** Null explicitly denies editing. A photo or file can have an empty caption. */
    val editText: String? = null,
    val editUntil: Long? = null,
    val editMedia: String? = null,
    val editFormats: List<TGFormat> = formats,
    val editEmoji: List<TGDraftEmoji> = emoji,
    val stickerEffect: Boolean = false,
    val mediaUnread: Boolean = false,
    val unseenReaction: Boolean = false,
    val unreadPollVotes: Boolean = false,
    val memberTag: String = "",
    val gif: Boolean = false,
    val viaUsername: String = "",
    val effectId: String = "",
    val effectEmoji: String = "",
    val previewSize: String = "auto",
    val captionAbove: Boolean = false,
    val replyQuote: String = "",
    val quotePeer: Long? = null,
    val expiresAt: Long? = null,
    val quoteOffset: Int? = null,
    val unseenMention: Boolean = false,
) {
    /** Use the peer itself only for the corresponding sender, never an unrelated group member. */
    fun authorStyle(chat: TGChat): TGPeerStyle = when {
        !peerStyle.isEmpty -> peerStyle
        color != null -> TGPeerStyle(color = color)
        senderId == chat.id || (!out && senderId == null && chat.kind != "group") -> chat.peerStyle
        else -> TGPeerStyle()
    }

    val attribution: String get() = listOf(memberTag, viaUsername.takeIf { it.isNotBlank() }?.let { "@$it" }.orEmpty())
        .filter(String::isNotBlank).joinToString(" · ")

    /** What a bubble says: the text, or the caption and a label for the media. */
    val body: String get() = if (visual) caption.orEmpty() else text
    /** 4.3: an album's text, shown under its photos (Telegram: the first photo with a caption, else the first). */
    val albumCarrier: TGMessage get() = albumItems.firstOrNull { it.body.isNotEmpty() } ?: albumItems.firstOrNull() ?: this
    /** Where the album's reactions are: the photo that already has some, else the carrier. */
    val albumReactor: TGMessage get() = albumItems.firstOrNull { it.reactions.isNotEmpty() } ?: albumCarrier
    /** The messages an action on the whole album covers (one for an ordinary message). */
    val albumIds: List<Long> get() = if (albumItems.isEmpty()) listOf(id) else albumItems.map { it.id }
    /** An album of photos and videos, drawn as a grid; an album of files is drawn as their list. */
    val visualAlbum: Boolean get() = albumItems.size > 1 && albumItems.all { it.visual }

    val editable: Boolean get() = !service && forwarded == null && editText != null && (editUntil == null || System.currentTimeMillis() / 1000 < editUntil)
    val canReplacePhoto: Boolean get() = editable && (editMedia == "all" || editMedia == "visual")

    /** Incoming style offsets are already UTF-16. Only the outgoing RPC takes code points. */
    fun draftFormats(words: String): List<TGDraftFormat> = editFormats.mapNotNull { span ->
        if (span.start < 0 || span.end > words.length || span.end <= span.start) null
        else TGDraftFormat(span.start, span.end, span.style, span.argument, words.substring(span.start, span.end))
    }

    /** The media's label in the bubble while thumbnails do not come yet ([Foto], [Video]…), or null. */
    val mediaLabel: String? get() = when {
        kind == null || kind == "webpage" || !visual -> null
        kind == "video" || kind == "round" -> "Vídeo"
        else -> "Foto"
    }

    companion object {
        fun from(value: Any?): TGMessage? {
            val item = value as? JSONObject ?: return null
            if (!item.has("id")) return null
            fun text(key: String) = if (item.isNull(key)) "" else item.optString(key)
            fun long(key: String) = if (item.isNull(key) || !item.has(key)) null else item.optLong(key)
            val color = long("color")?.toInt()
            val reactions = item.optJSONArray("reactions") ?: JSONArray()
            val formats = TGFormat.list(item.opt("formats"))
            val body = text(if (item.optBoolean("visual")) "caption" else "text")
            val emoji = item.optJSONArray("custom_spans")?.takeIf { it.length() > 0 }?.let { TGDraftEmoji.list(it, body) }
                ?: TGDraftEmoji.placed(item.optJSONArray("custom_emojis"), body)
            return TGMessage(
                id = item.optLong("id"),
                sender = if (item.has("scheduled")) text("sender_name").ifBlank { text("sender") } else text("sender"),
                senderId = long("sender_id"),
                color = color,
                peerStyle = TGPeerStyle.from(item.optJSONObject("peer_style")).let { if (it.isEmpty) TGPeerStyle(color = color) else it },
                replyStyle = TGPeerStyle.from(item.optJSONObject("reply_style")),
                replySender = text("reply_sender").ifEmpty { null },
                webpage = TGLinkPreview.from(item.optJSONObject("webpage")),
                text = text("text"),
                caption = if (item.isNull("caption")) null else item.optString("caption"),
                kind = text("kind").takeIf { it.isNotEmpty() },
                visual = item.optBoolean("visual"),
                album = if (item.isNull("album") || !item.has("album")) null else item.optString("album").ifEmpty { null },
                width = item.optInt("w"),
                height = item.optInt("h"),
                filename = if (item.isNull("filename")) null else item.optString("filename"),
                size = long("size"),
                duration = long("duration")?.toInt(),
                voice = item.optBoolean("voice"),
                transcript = if (item.isNull("transcript") || !item.has("transcript")) null else item.optString("transcript"),
                transcriptPending = item.optBoolean("transcript_pending"),
                title = text("title").takeIf { it.isNotEmpty() },
                performer = text("performer").takeIf { it.isNotEmpty() },
                time = text("time"),
                date = if (item.isNull("date") || !item.has("date")) null else item.optDouble("date").toLong(),
                out = item.optBoolean("out"),
                read = item.optBoolean("read", true),
                memberTag = text("member_tag"),
                gif = item.optBoolean("gif") || text("kind") == "gif",
                viaUsername = text("via_username").ifEmpty { text("via_bot") }.removePrefix("@"),
                effectId = text("effect_id"),
                effectEmoji = text("effect_emoji"),
                previewSize = text("preview_size").takeIf { it == "small" || it == "large" } ?: "auto",
                captionAbove = item.optBoolean("caption_above"),
                replyQuote = text("quote_text").ifEmpty { text("reply_quote") },
                quotePeer = long("quote_peer")?.takeUnless { it == 0L },
                expiresAt = long("expires_at")?.takeIf { it > 0 },
                quoteOffset = long("quote_offset")?.takeIf { it in 0L..Int.MAX_VALUE.toLong() }?.toInt(),
                replyTo = long("reply_to"),
                topicId = long("topic_id"),
                service = item.optBoolean("service"),
                forwarded = text("forwarded").takeUnless { it.isEmpty() || item.opt("forwarded") == false },
                edited = item.optBoolean("edited"),
                editedAt = if (item.isNull("edited_at") || !item.has("edited_at")) null else item.optDouble("edited_at").toLong(),
                round = item.optBoolean("round"),
                protected = item.optBoolean("protected"),
                savedTags = item.optJSONArray("saved_tags")?.let { values ->
                    (0 until values.length()).mapNotNull { values.opt(it) as? String }.distinct()
                }.orEmpty(),
                legacyReactions = item.optBoolean("legacy_reactions"),
                reactions = (0 until reactions.length()).mapNotNull { index ->
                    val entry = reactions.optJSONArray(index) ?: return@mapNotNull null
                    TGReaction(entry.optString(0), entry.optInt(1), entry.optBoolean(2))
                },
                poll = TGPoll.from(item.opt("poll")),
                scheduled = if (item.isNull("scheduled") || !item.has("scheduled")) null else item.optDouble("scheduled").toLong(),
                words = if (item.isNull("words") || !item.has("words")) null else item.optString("words"),
                whenOnline = item.optBoolean("when_online"),
                stickerId = item.opt("sticker_id")?.takeIf { it != JSONObject.NULL }?.let { if (it is Number) it.toLong().toString() else it.toString() }
                    ?.takeIf { it.isNotEmpty() },
                formats = formats, emoji = emoji,
                editText = item.opt("edit_text") as? String, editUntil = long("edit_until"),
                editMedia = item.opt("edit_media") as? String,
                editFormats = item.optJSONArray("edit_formats")?.let { TGFormat.list(it) } ?: formats,
                editEmoji = item.optJSONArray("edit_custom")?.let { TGDraftEmoji.list(it, text("edit_text")) } ?: emoji,
                stickerEffect = item.optBoolean("sticker_effect"),
                mediaUnread = item.optBoolean("media_unread"),
                unseenReaction = item.optBoolean("unseen_reaction"),
                unreadPollVotes = item.optBoolean("unread_poll_votes"),
                unseenMention = item.optBoolean("unseen_mention"),
                threadRoot = long("thread_root"),
                comments = if (item.isNull("comments") || !item.has("comments")) null else item.optInt("comments"),
                keyboard = TGBotKey.rows(item.opt("keyboard")),
                forwardFrom = text("forward_from").ifEmpty { null },
            )
        }

        fun list(value: Any?): List<TGMessage> {
            val rows = value as? JSONArray ?: return emptyList()
            return (0 until rows.length()).mapNotNull { from(rows.opt(it)) }
        }
    }
}

/** Phase 3j: one of a bot's buttons under a message (core keyboard_json); [supported] is false for the ones
 *  this app cannot do (the web leaves them disabled). */
data class TGBotKey(val text: String, val kind: String, val row: Int, val column: Int, val signature: String, val supported: Boolean) {
    companion object {
        fun rows(value: Any?): List<List<TGBotKey>> {
            val rows = value as? JSONArray ?: return emptyList()
            return (0 until rows.length()).mapNotNull { r ->
                val row = rows.optJSONArray(r) ?: return@mapNotNull null
                (0 until row.length()).mapNotNull { c ->
                    val key = row.optJSONObject(c) ?: return@mapNotNull null
                    TGBotKey(key.optString("text"), key.optString("kind"), key.optInt("row", r), key.optInt("column", c),
                        key.optString("signature"), key.optBoolean("supported"))
                }.takeIf { it.isNotEmpty() }
            }
        }
    }
}

/** Phase 3j: what a bot's button answered (core api_bot_button): a notice (in a window when [alert]),
 *  words to copy, an address to open, a profile to open. */
data class TGBotAnswer(val notice: String?, val alert: Boolean, val copy: String?, val url: String?, val profile: Long?)

/** Phase 3j: a channel post's comments, read in its discussion group (app.js loadComments): the channel
 *  ([source], named [channel]) and its [post]; [root] is the post's copy in the group, null until the core answers. */
data class TGDiscussion(val source: Long, val post: Long, val channel: String, val root: Long? = null)

/** A mention of an unplayed voice or round note must never produce a listening receipt. */
internal val TGMessage.mentionCanBeSeen: Boolean get() = !out && !(mediaUnread && (voice || round))

/** A message on its way (the core's outbox): shown under the conversation until it arrives. */
data class TGPending(
    val key: String, val text: String, val state: String, val error: String, val replyTo: Long?,
    /** It carries files (photos, a voice message…). */
    val files: Boolean = false,
    /** The forum topic (or the discussion) it goes to; null in the chat itself. */
    val threadRoot: Long? = null,
    /** Phase 3g: its whole text (`text` is cut), and when it was written (seconds since 1970). */
    val full: String = text,
    val created: Long? = null,
    val senderId: Long? = null,
    val senderName: String = "",
) {
    val failed: Boolean get() = state == "failed"

    /** Waiting or failed: it can be sent again, changed or taken back (app.js drawOutbox). */
    val settled: Boolean get() = state != "sending"

    companion object {
        /** The outbox as the core sends it (`{items: […]}`, or the items alone), for one thread of the chat. */
        fun list(value: Any?, thread: Long? = null): List<TGPending> {
            val items = (value as? JSONObject)?.optJSONArray("items") ?: value as? JSONArray ?: return emptyList()
            return (0 until items.length()).mapNotNull { index ->
                val item = items.optJSONObject(index) ?: return@mapNotNull null
                TGPending(item.optString("key"), item.optString("text"), item.optString("state"),
                    if (item.isNull("error")) "" else item.optString("error"),
                    if (item.isNull("reply_to") || !item.has("reply_to")) null else item.optLong("reply_to"),
                    item.optBoolean("files"),
                    if (item.isNull("thread_root") || !item.has("thread_root")) null else item.optLong("thread_root"),
                    if (item.isNull("full") || !item.has("full")) item.optString("text") else item.optString("full"),
                    if (item.isNull("created") || !item.has("created")) null else item.optDouble("created").toLong(),
                    item.optLong("sender_id").takeIf { it != 0L }, item.opt("sender_name") as? String ?: "")
            }.filter { it.threadRoot == thread }
        }
    }
}

/** Phase 3g: one reason Telegram offers to report a message: its words and the option it stands for (hex). */
data class TGReportReason(val text: String, val option: String)

/** Phase 3g: a sheet raised over the chat by a message's menu or by the outbox (TGMessageTools.kt shows it). */
sealed class TGMessageTool {
    data class SelectText(val text: String, val quote: TGMessage? = null) : TGMessageTool()
    data class Languages(val message: TGMessage) : TGMessageTool()
    data class Result(val title: String, val text: String) : TGMessageTool()
    data class ReportReasons(val id: Long, val title: String, val reasons: List<TGReportReason>) : TGMessageTool()
    data class ReportComment(val id: Long, val option: String, val optional: Boolean) : TGMessageTool()
    /** Every reaction the chat allows, and (phase 3h) the custom emoji ones used lately. */
    data class SavedTags(val peer: Long, val message: TGMessage) : TGMessageTool()
    data class Reactions(val id: Long, val values: List<String>, val custom: List<String> = emptyList()) : TGMessageTool()
    data class EditPending(val pending: TGPending) : TGMessageTool()
    /** 4.3 (point 10): who reacted to a message, starting on one of its reactions. */
    data class Reactors(val id: Long, val value: String, val reactions: List<TGReaction>) : TGMessageTool()
    data class CreateSticker(val peer: Long, val account: String, val photo: TGMessage? = null,
                             val selectedImage: String? = null) : TGMessageTool()
    /** Phase 3h: the composer's picker (or, with [reactTo], a custom emoji to react with) and «View pack».
     *  [at] is where the composer's cursor was (UTF-16), where an emoji goes in. */
    data class Stickers(val custom: Boolean, val reactTo: Long? = null, val at: Int? = null) : TGMessageTool()
    data class Pack(val id: String, val custom: Boolean, val at: Int? = null,
                    val ids: List<String> = listOf(id), val loaded: List<TGPackInfo> = emptyList()) : TGMessageTool()
    /** Phase 3i: «Buscar en el chat» (a #hashtag's search starts with it), and the address of a link over
     *  the composer's [start, end). */
    data class Search(val query: String = "") : TGMessageTool()
    data class FormatLink(val start: Int, val end: Int) : TGMessageTool()
    /** Phase 3l: the language «Traducción automática (Premium)» translates the chat into. */
    object ChatLanguages : TGMessageTool()
    /** 4.3: «Scheduled messages», from the chat's «⋮» or from its menu in the chat list (no longer from «Enviar»). */
    object Scheduled : TGMessageTool()

    companion object {
        /** The languages Telegram translates to (app.js TRANSLATE_LANGS), each in its own words. */
        val languages: List<Pair<String, String>> = listOf(
            "es" to "Español", "en" to "English", "ca" to "Català", "gl" to "Galego", "eu" to "Euskara",
            "pt" to "Português", "fr" to "Français", "it" to "Italiano", "nl" to "Nederlands",
            "pl" to "Polski", "ru" to "Русский", "uk" to "Українська", "ro" to "Română", "el" to "Ελληνικά",
            "tr" to "Türkçe", "ar" to "العربية", "he" to "עברית", "hi" to "हिन्दी", "zh" to "中文", "ja" to "日本語",
            "ko" to "한국어", "vi" to "Tiếng Việt", "th" to "ไทย", "id" to "Bahasa Indonesia",
        )
    }
}

/** Shared by settings, single messages, chat windows, AI composition and news.
 *  Decoding a preference never starts translation. A missing or malformed target asks instead. */
internal class TGTranslationTarget(private val presentation: Any?) {
    private fun field(key: String) = when (presentation) {
        is JSONObject -> presentation.optString(key)
        is Map<*, *> -> presentation[key] as? String
        else -> null
    }
    val language = code(field("translation_language")).orEmpty()
    val direction = field("translation_scope")?.takeIf { it == "sent" || it == "received" } ?: "all"
    val mode = when (field("translation_mode")) {
        "auto" -> "auto"
        "fixed" -> if (language.isNotEmpty()) "fixed" else "ask"
        else -> "ask"
    }

    fun resolve(appLanguage: String): String? = when (mode) {
        "fixed" -> language
        "auto" -> code(appLanguage) ?: "en"
        else -> null
    }

    companion object {
        fun code(language: String?): String? {
            val base = language?.trim()?.substringBefore('-')?.substringBefore('_')?.lowercase() ?: return null
            if (base == "de" || base.length !in 2..3 || base.any { it !in 'a'..'z' }) return null
            return when (base) { "oc" -> "ca"; "an" -> "es"; else -> base }
        }
    }
}

/** Telegram's outgoing flag is authoritative, also for channels, anonymous authors and comments. */
internal fun TGMessage.matchesTranslation(direction: String): Boolean = when (direction) {
    "sent" -> out
    "received" -> !out
    else -> true
}

internal fun Map<Long, TGTranslation>.eligibleTranslations(messages: List<TGMessage>, direction: String): Map<Long, TGTranslation> {
    if (isEmpty() || direction == "all") return this
    val eligible = messages.asSequence().filter { it.matchesTranslation(direction) }.map { it.id }.toHashSet()
    return filterKeys { it in eligible }
}

/** Phase 3l: a message as the chat's automatic translation says it (Core.display_translation). An empty
 *  [text] means there is none: the message shows as it is. */
data class TGTranslation(val text: String, val formats: List<TGFormat> = emptyList()) {
    companion object {
        val NONE = TGTranslation("")

        fun from(value: Any?): TGTranslation? {
            val item = value as? JSONObject ?: return null
            return TGTranslation(item.optString("text"), TGFormat.list(item.opt("formats")))
        }

        /** `translated`: each message's translation by its id. */
        fun map(value: Any?): Map<Long, TGTranslation> {
            val items = value as? JSONObject ?: return emptyMap()
            return items.keys().asSequence().mapNotNull { key ->
                val id = key.toLongOrNull() ?: return@mapNotNull null
                from(items.opt(key))?.let { id to it }
            }.toMap()
        }
    }
}

/** A file waiting to go with the next message: staged in the core by its key (app.js state.attachments). */
data class TGAttachment(val key: String, val name: String, val size: Long) {
    /** A picture Telegram can send as a photo, so «Photo quality» applies (app.js isPhotoAttachment). */
    val isPhoto: Boolean get() = name.substringAfterLast('.', "").lowercase() in setOf("jpg", "jpeg", "png", "webp")

    companion object {
        /** The choices of «Photo quality» and their names (app.js PHOTO_QUALITY_CHOICES). */
        val QUALITIES = listOf("sd" to "SD · Standard", "hd" to "HD · High quality", "original" to "Original as file")

        fun list(value: Any?): List<TGAttachment> {
            val rows = value as? JSONArray ?: return emptyList()
            return (0 until rows.length()).mapNotNull { index ->
                val item = rows.optJSONObject(index) ?: return@mapNotNull null
                val key = item.optString("key")
                if (key.isEmpty()) null else TGAttachment(key, item.optString("name").ifEmpty { key }, item.optLong("size"))
            }
        }
    }
}

internal data class TGComposeInput(
    val owner: String, val revision: Int, val session: Long, val editing: Long?,
    val text: String, val emoji: List<TGDraftEmoji>, val formats: List<TGDraftFormat>,
)

internal data class TGComposeResult(val text: String, val emoji: List<TGDraftEmoji>, val formats: List<TGFormat>)

/** 4.3: how many files a message can take; the core sends them as albums of 10 (core.MAX_ATTACHMENTS). */
internal const val MAX_ATTACHMENTS = 100

/** The core's format: local time, «YYYY-MM-DDTHH:MM» (core.py scheduled_at). */
internal fun tgScheduleStamp(date: Date): String =
    java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm", java.util.Locale.US).format(date)

/** 4.3: the time «Send when online» gives a message for later (Telegram's own date for it, in the core). */
internal const val SCHEDULE_WHEN_ONLINE = "online"

/** 4.3: how long after opening a chat from the list its «Scheduled messages» rise, once the screen has come in. */
private const val SCHEDULED_DELAY_MS = 450L

/** An unsuccessful send displaced by newer input. Kept only in this open chat. */
data class TGUnsentDraft(val words: TGWindowDraft, val captions: Map<String, String>, val above: Boolean)

data class TGConversationState(
    /** The open chat; null when none is. */
    val peer: Long? = null,
    val account: String? = null,
    /** The forum topic whose messages these are; null in an ordinary chat. */
    val topic: TGForumTopic? = null,
    /** Phase 3j: the channel post whose comments these are ([peer] is then its discussion group). */
    val discussion: TGDiscussion? = null,
    /** The topic is gone (deleted while it was open): nothing can be written to it. */
    val topicGone: Boolean = false,
    /** Oldest first, as the core keeps them. */
    val messages: List<TGMessage> = emptyList(),
    /** True until the first page arrives. */
    val loading: Boolean = false,
    /** 5.1: opening failed (the local server restarted while it was asked, for one): the screen offers «Retry»,
     *  and a reconnection opens it again. It said «No messages» for ever. */
    val openFailed: Boolean = false,
    /** A cache miss at open is not an authoritative empty history. */
    val historyConfirmed: Boolean = false,
    /** 5.1: the first unread message when the chat opened (the core's `first_unread`), under «Unread messages»
     *  until the chat is left, and whether the list was already brought to it (once per opening). */
    val firstUnread: Long? = null,
    val unreadPlaced: Boolean = false,
    /** 4.3: «Vista previa» from the chat list: open without marking anything as read until «Mark as read». */
    val preview: Boolean = false,
    val loadingOlder: Boolean = false,
    /** 5.1: how many times in a row the page before failed; the top of the chat then offers «Retry» instead of
     *  spinning for ever (nothing asked again until the number of messages changed). */
    val olderFailed: Int = 0,
    /** No earlier messages to ask for. */
    val reachedStart: Boolean = false,
    val pending: List<TGPending> = emptyList(),
    /** The header's line under the name («online», «last seen…», «3 members»). */
    val status: String = "",
    /** 5.1: the core's `header` came: until then the header keeps the line of [status] (it grew when it came). */
    val headed: Boolean = false,
    /** 5.0.1: a group or channel the account is not in: «Join» takes the composer's place. */
    val canJoin: Boolean = false,
    val joining: Boolean = false,
    /** 5.1: why the chat cannot be written in (the core's `send_restriction`, a translation key; empty when it gave
     *  none), null when it can (`can_send`). A channel one only reads showed a composer whose messages all failed. */
    val sendBlocked: String? = null,
    /** The draft as the core keeps it: the composer starts from it. */
    val draft: String = "",
    val draftUnsupported: Boolean = false,
    val unsent: List<TGUnsentDraft> = emptyList(),
    val draftReply: Long? = null,
    /** The message the next one answers, and the one being edited. */
    val replyTo: Long? = null,
    val editing: Long? = null,
    val savingEdit: Boolean = false,
    /** 4.3: the message for later being edited in the composer, as a new one (its [editing] id is not a sent one's). */
    val scheduledEditing: TGMessage? = null,
    /** Bumped when the composer's text must be replaced (opening, editing, after sending). */
    val composerRevision: Int = 0,
    val composerText: String = "",
    /** Phase 3h: the custom emoji in the composer's text and in the saved draft (app.js state.customEmoji). */
    val composerEmoji: List<TGDraftEmoji> = emptyList(),
    val draftEmoji: List<TGDraftEmoji> = emptyList(),
    /** Phase 3i: the formatting in the composer's text and in the saved draft (app.js state.formats). */
    val composerFormats: List<TGDraftFormat> = emptyList(),
    val draftFormats: List<TGDraftFormat> = emptyList(),
    /** Bumped when the composer should take the focus (an emoji went in). */
    val composerFocus: Int = 0,
    /** Where the cursor goes for one [composerRevision]: after the emoji that went in (revision, UTF-16
     *  offset); any other revision puts it at the end. */
    val composerCaret: Pair<Int, Int>? = null,
    /** The reactions offered in the message menu. */
    val reactionChoices: List<String> = listOf("👍", "❤️", "😂", "😮", "😢", "🙏", "🔥"),
    val doubleTapReaction: String = "👍",
    /** The messages chosen with «Select»; null while not selecting (app.js state.selection). */
    val selection: Set<Long>? = null,
    /** The chat's pinned messages, the latest first (app.js loadPinned). */
    val pinned: List<TGMessage> = emptyList(),
    /** The message to bring into view; [focusRevision] changes each time one is asked for. */
    val focus: Long? = null,
    val focusRevision: Int = 0,
    /** Showing the messages around one that was gone to, not the newest ones (app.js jumpTo). */
    val detached: Boolean = false,
    /** Highest contiguous message in the page opened by a jump. A live message
     * arriving while detached must not skip the gap between the two pages. */
    val newerAfter: Long? = null,
    val loadingNewer: Boolean = false,
    val newerFailed: Int = 0,
    /** The files that go with the next message (ten at most), how many are still being chosen or on
     *  their way to the core, and how its photos are sent: sd, hd or original. */
    val attachments: List<TGAttachment> = emptyList(),
    /** 4.3: the own text of photos of an album that are not the first, by attachment key (the photo editor). */
    val photoCaptions: Map<String, String> = emptyMap(),
    val uploading: Int = 0,
    val captionAbove: Boolean = false,
    val photoQuality: String = "sd",
    /** Phase 3f: the article being read whole, over the chat. */
    val reading: TGMessage? = null,
    /** Phase 3g: the sheet a message's menu or the outbox raised over the chat. */
    val tool: TGMessageTool? = null,
    /** Phase 3l: the language the chat is translated into automatically (null: it is not), each message's
     *  translation so far by id, and the ones shown in their own words again («Mostrar original»). */
    val translate: String? = null,
    val translated: Map<Long, TGTranslation> = emptyMap(),
    val originals: Set<Long> = emptySet(),
) {
    /** Phase 3l: the translation a message shows while the chat is translated; null when it has none (yet). */
    fun translation(message: TGMessage): TGTranslation? =
        if (translate == null || message.service) null else translated[message.id]?.takeIf { it.text.isNotBlank() }

    /** Whether the composer shows: always in a chat; in a topic, when it can be written to. */
    val canWrite: Boolean get() = !awaitingThread && (topic == null || (topic.canSend && !topicGone))

    /** 5.1: what takes the composer's place in a chat one cannot write in («Join» goes first). */
    val readOnly: String? get() = sendBlocked?.takeIf { topic == null && discussion == null && !canJoin }

    /** 5.1: the composer shows, so a swipe can answer a message (not «Join», a closed topic or a read-only chat). */
    val composes: Boolean get() = canWrite && !(canJoin && topic == null) && readOnly == null

    /** The thread the messages belong to (`thread_root`): the topic's, or the post's copy in its group. */
    val threadRoot: Long? get() = topic?.id ?: discussion?.root

    /** Comments asked for and not answered yet: [peer] is still the channel's, none of its events count. */
    val awaitingThread: Boolean get() = discussion != null && discussion.root == null

    /** How many more files fit. 4.3: up to 100; the core sends them as albums of 10 (core.MAX_ATTACHMENTS). */
    val attachmentRoom: Int get() = maxOf(0, attachmentLimit - attachments.size - uploading)

    /** 4.3: the edit of a message for later replaces one photo, video or file. */
    val attachmentLimit: Int get() = if (editing == null) MAX_ATTACHMENTS else 1
    val editsSent: Boolean get() = editing != null && scheduledEditing == null
    val replacement: String? get() = if (editsSent) message(editing)?.editMedia else "all"
    val composesAttachments: Boolean get() = composes && !savingEdit && replacement != null
    val hasCaption: Boolean get() = (scheduledEditing ?: message(editing))?.kind?.let { it != "webpage" } == true

    /** 4.3: whether the photo editor writes this attachment's own text rather than the composer's: any photo of
     *  several but the first (the first's text is the composer's, the others' stay on their photo). */
    fun ownsCaption(key: String?): Boolean =
        key != null && attachments.size > 1 && editing == null && attachments.indexOfFirst { it.key == key } > 0

    /** The composer has something to send: text or files, and none of them still on its way. */
    fun hasContent(text: String): Boolean = text.isNotBlank() || hasCaption || (composesAttachments && attachments.isNotEmpty())
    val movableCaption: Boolean get() = editing == null && attachments.isNotEmpty() && photoQuality != "original" &&
        (composerText.isNotBlank() || photoCaptions.values.any { it.isNotBlank() }) &&
        attachments.all { it.isPhoto || it.name.substringAfterLast('.', "").lowercase() in listOf("mp4", "mov", "m4v") }
    val canSubmit: Boolean get() = composes && !savingEdit && uploading == 0 && hasContent(composerText)

    fun visibleEmoji(text: String): List<TGDraftEmoji> = TGDraftEmoji.follow(composerEmoji, composerText, text)

    /** History is kept in strictly increasing ID order, even after jumping to an old message. */
    fun message(id: Long?): TGMessage? = if (id == null) null else messages.getOrNull(messages.binarySearchBy(id) { it.id })

    /** The chosen messages, oldest first. */
    val selected: List<TGMessage> get() = selection?.let { chosen -> messages.filter { it.id in chosen } }.orEmpty()

    fun isPinned(id: Long): Boolean = pinned.any { it.id == id }
}

/** «Reenviar» and «Save to Saved Messages»: not from a secret chat, nor what its author protected. */
fun TGChat.forwards(messages: List<TGMessage>): Boolean =
    kind != "secret" && !protected && messages.isNotEmpty() && messages.none { it.protected || it.service }

/** The pressed photo, never a different member of the album or a protected message. */
internal fun TGChat.stickerSource(message: TGMessage, picture: Long?, conversation: TGConversationState?): TGMessageTool.CreateSticker? {
    val account = conversation?.account ?: return null
    if (conversation.peer != id || conversation.awaitingThread) return null
    val item = if (message.visualAlbum) message.albumItems.firstOrNull { it.id == picture } ?: return null else message
    if (item.kind != "image" || !forwards(listOf(item))) return null
    return TGMessageTool.CreateSticker(id, account, item)
}

/** The first link in what a message says, for «Open link» and «Copy link». */
val TGMessage.link: String?
    get() = TG_LINK.find(body)?.value?.trimEnd('.', ',', ';', ':', '!', '?', ')', '»', '"', '\'')
        ?.let { if (it.startsWith("www.", ignoreCase = true)) "https://$it" else it }

private val TG_LINK = Regex("(?i)\\b(?:https?://|tg://|www\\.)[^\\s<>\"]+")

private val dateLanguages by lazy { java.text.DateFormat.getAvailableLocales().mapTo(HashSet()) { it.language } }

/** The app's language (an app code such as es or zh-Hans) as a locale the system has, else the device's: for
 *  the dates the app writes itself (a message's menu, the outbox, «Joined Telegram»). */
fun tgLocale(language: String): java.util.Locale {
    val wanted = java.util.Locale.forLanguageTag(language)
    if (wanted.language.isEmpty()) return java.util.Locale.getDefault()
    return if (wanted.language in dateLanguages) java.util.Locale.Builder().setLanguage(wanted.language).setScript(wanted.script).build()
    else java.util.Locale.getDefault()
}

class TGConversation(
    private val store: TGStore,
    private val scope: CoroutineScope,
) {
    private val mutable = MutableStateFlow(TGConversationState())
    val state: StateFlow<TGConversationState> = mutable.asStateFlow()
    /** 5.1.1: Telegram's search in the open chat (TGChatSearch.kt); it ends when the chat closes or changes. */
    val finder = TGChatFinder(store, this, scope)
    private val api get() = store.client.api
    // Changing the message being edited must not invalidate an in-flight history page.
    private var composeSession = 0L
    internal var chatSession = 0L
        private set
    /** Play an effect once for an actual arrival, never for a page of history or on a redraw. */
    private val arrivals = linkedSetOf<Long>()
    internal fun takeArrival(peer: Long, id: Long): Boolean =
        mutable.value.peer == peer && synchronized(arrivals) { arrivals.remove(id) }
    private var loading: Job? = null
    private var openingConnection: Any? = null
    private var firstPageWait: Job? = null
    private var cacheRead: Job? = null
    private var pinLookup = 0L
    // Suggestions are account-wide. The current double tap comes from the live settings
    // snapshot and must take effect even if Telegram is slow to return recent emoji.
    private class Defaults(val owner: String, val revision: Int, val connection: Any?,
                           val quick: List<String>, val reaction: String, val fetched: Long)
    private var defaults: Defaults? = null

    private fun cachedDefaults(shell: TGState) = defaults?.takeIf {
        it.owner == shell.account && it.revision == shell.revision && !shell.locked &&
            it.connection === store.client.connectionKey && System.nanoTime() - it.fetched in 0L until 60_000_000_000L
    }
    private val previewActions = Mutex()
    // A server move can interrupt the reply even before the first outbox event arrives.
    private var sendingOn: Any? = null
    // close(peer) clears the core's active peer. Only reopening a peer whose
    // final draft and close are still in flight needs to wait for them.
    private val closing = java.util.concurrent.ConcurrentHashMap<Long, Job>()
    // A section transition releases the *main* pane, including an unresolved discussion, so even
    // opening a different peer must wait for that release. Auxiliary windows keep their own peers.
    private var sectionRelease: Job? = null
    private var typingJob: Job? = null
    // A long outage can exhaust the local HTTP retries after leaving the chat.
    // Keep only draft fields in memory, scoped to this unlocked account and thread.
    private data class DraftKey(val account: String, val peer: Long, val root: Long?)
    private class ClosingDraft(val key: DraftKey, val words: TGWindowDraft, val revision: Int)
    private val interruptedDrafts = mutableMapOf<DraftKey, ClosingDraft>()

    private fun discardStaleDrafts() {
        val shell = store.state.value
        interruptedDrafts.entries.removeAll { (key, item) ->
            shell.locked || shell.stage != TGStage.READY || shell.account != key.account || shell.revision != item.revision
        }
    }

    private fun supersedeDraft(old: TGConversationState) {
        if (interruptedDrafts.isEmpty()) return
        val owner = old.account ?: return
        interruptedDrafts.remove(DraftKey(owner, old.peer ?: return, old.threadRoot))
    }

    /** Serialized with newer drafts and sends. Only the idempotent draft endpoint can be repeated. */
    private suspend fun writeClosingDraft(item: ClosingDraft, bound: TGApi) {
        val key = item.key
        val words = item.words
        val error = runCatching {
            bound.draft(peer = key.peer, account = key.account, text = words.text, formats = words.spans(),
                custom = words.custom(), reply = words.reply ?: JSONObject.NULL, files = JSONArray(words.files.map { it.key }),
                threadRoot = key.root ?: Unset, photoQuality = words.quality ?: Unset)
        }.exceptionOrNull()
        if (error !is TGClientError.Reconnecting && error !is TGClientError.ServerChanged &&
            interruptedDrafts[key] === item) interruptedDrafts.remove(key)
        if (error is kotlinx.coroutines.CancellationException) throw error
    }

    private fun recoverDrafts() {
        discardStaleDrafts()
        for ((key, item) in interruptedDrafts.toMap()) {
            val previous = closing[key.peer]
            val job = scope.launch {
                previous?.join()
                writes.withLock {
                    discardStaleDrafts()
                    if (interruptedDrafts[key] === item) writeClosingDraft(item, store.client.forAccount(key.account).api)
                }
            }
            closing[key.peer] = job
            job.invokeOnCompletion { closing.remove(key.peer, job) }
        }
    }

    private var typingSent = 0L
    private var draftJob: Job? = null
    private var receivedDraft = false
    private var receivedOutbox = false
    /** 4.0.1: the composer's text while it is being typed, newer than the state's. Each key made a new state
     *  and every message on screen was drawn again; the state takes it at the pause (the draft), when what
     *  the screen shows from it changes (something to send or not, emoji, formatting), or before it is read. */
    private var typed: String? = null

    /** The text being typed goes into the state (see [typed]). */
    private fun settle() {
        val text = typed ?: return
        typed = null
        mutable.update { if (it.composerText == text) it else it.copy(composerText = text) }
    }
    /** Drafts and sends reach the core one at a time, in order: a draft still on its way is never
     *  saved after the message went (it would come back into the composer and stay as the draft). */
    private val writes = Mutex()
    /** Drafts this chat saved whose own `draft` event has not come back yet: those events change nothing. */
    private val echoes = ArrayDeque<TGWindowDraft>()
    /** 4.0.2: messages that left the outbox because Telegram took them, still drawn until Telegram's copy arrives,
     *  so the chat swaps one for the other instead of shrinking and growing again (a bounce on send). */
    private val lingering = ArrayDeque<String>()

    /** 4.0.2: the outbox as the core sends it, except what was being sent and is now gone: Telegram took it and its
     *  copy is on the way, so its line stays (a second and a half at most) until that copy replaces it. */
    private fun adoptOutbox(next: List<TGPending>) {
        val kept = next.map { it.key }.toSet()
        val delivered = mutable.value.pending.filter { it.state == "sending" && it.key !in kept }.map { it.key }
        if (delivered.isEmpty()) {
            mutable.update { it.copy(pending = next) }
            return
        }
        synchronized(lingering) { lingering.addAll(delivered) }
        mutable.update { current ->
            val known = current.pending.map { it.key }.toSet()
            current.copy(pending = current.pending.mapNotNull { old -> next.firstOrNull { it.key == old.key } ?: old.takeIf { it.key in delivered } } +
                next.filter { it.key !in known })
        }
        scope.launch {
            delay(1_500)
            val late = synchronized(lingering) { delivered.filter { lingering.remove(it) } }
            if (late.isNotEmpty()) mutable.update { current -> current.copy(pending = current.pending.filter { it.key !in late }) }
        }
    }
    /** The newest messages were asked for again after going to an old one: the next `history` replaces all. */
    @Volatile private var wantsLatest = false
    /** 5.1: the newest `history` event; one parsed after a newer one is not applied. */
    private var historySerial = 0L
    private var jumpSerial = 0L
    /** The attachments and their quality as the core keeps them in the draft. */
    @Volatile private var draftFiles: List<String> = emptyList()
    @Volatile private var draftQuality = "sd"
    /** Where the page before starts in a topic (`forum_older`'s `before`). */
    @Volatile private var cursor: Any? = null

    /** Only audible playback consumes a voice/round note. Never mark a preview, download or failed start. */
    internal fun played(peer: Long, id: Long, owner: String?) {
        val message = mutable.value.message(id) ?: return
        if (owner == null || !current(peer, owner) || store.state.value.locked || mutable.value.preview ||
            message.out || !message.mediaUnread || !(message.voice || message.round)) return
        mutable.update { state ->
            if (state.peer != peer || state.account != owner) state
            else state.copy(messages = state.messages.map { if (it.id == id) it.copy(mediaUnread = false) else it })
        }
        scope.launch {
            try {
                if (store.state.value.account == owner && !store.state.value.locked)
                    store.client.forAccount(owner).api.played(peer, id, owner)
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
            }
        }
    }

    internal fun applyMentionRead(peer: Long, owner: String, topic: Long?, remaining: Int, all: Boolean, ids: List<Long>) {
        val before = mutable.value
        if (!current(peer, owner) || before.topic?.id != topic || before.preview || before.discussion != null ||
            store.state.value.locked || remaining < 0) return
        mutable.update { old ->
            if (old.account != owner || old.peer != peer || old.topic?.id != topic) old
            else old.copy(topic = old.topic?.copy(mentions = remaining),
                messages = if (!all && ids.isEmpty()) old.messages else old.messages.map {
                    if (it.unseenMention && (all || it.id in ids)) it.copy(unseenMention = false) else it
                })
        }
        if (topic != null) store.forums.mentionCount(peer, topic, remaining)
        else store.chats.mentionCount(peer, remaining)
    }

    internal fun applyReactionRead(peer: Long, owner: String, topic: Long?, remaining: Int,
                                   all: Boolean, ids: List<Long>, polls: Boolean = false) {
        if (!current(peer, owner) || mutable.value.topic?.id != topic || store.state.value.locked) return
        val read = ids.toSet()
        mutable.update { state ->
            if (state.account != owner || state.peer != peer || state.topic?.id != topic) state
            else state.copy(topic = if (polls) state.topic?.copy(pollVotes = remaining) else state.topic?.copy(reactions = remaining),
                messages = if (!all && read.isEmpty()) state.messages else state.messages.map {
                    when {
                        !all && it.id !in read -> it
                        polls && it.unreadPollVotes -> it.copy(unreadPollVotes = false)
                        !polls && it.unseenReaction -> it.copy(unseenReaction = false)
                        else -> it
                    }
                })
        }
        if (topic != null) store.forums.reactionCount(peer, topic, remaining, polls)
        // The core emits the absolute forum total, so a topic must never decrement it a second time.
        else store.chats.reactionCount(peer, remaining, polls)
    }

    private fun current(peer: Long, account: String?) =
        mutable.value.peer == peer && mutable.value.account == account && store.state.value.account == account

    /** Where in the chat: the topic's id, the channel post whose comments these are, or null in the chat itself. */
    private fun place(state: TGConversationState = mutable.value): Any? =
        state.topic?.id ?: state.discussion?.let { it.source to it.post }

    /** The same, and still in the same place ([place]: a topic's id, a post's comments, or null). */
    private fun current(peer: Long, account: String?, place: Any?) =
        current(peer, account) && place(mutable.value) == place

    /** The topic or the discussion as the API's `thread_root`: [Unset] (left out) in an ordinary chat. */
    private fun thread(state: TGConversationState = mutable.value): Any = state.threadRoot ?: Unset

    /** The topic as the API's `topic_id`: [Unset] outside a forum's topic (a post's comments have none). */
    private fun topicOf(state: TGConversationState = mutable.value): Any = state.topic?.id ?: Unset

    /** Follows the shell: another account, the lock or signing out closes the chat. */
    fun follow() {
        discardStaleDrafts()
        val shell = store.state.value
        defaults = cachedDefaults(shell)
        if (mutable.value.peer == null) return
        if (shell.locked || shell.stage != TGStage.READY || shell.account != mutable.value.account) close()
        else shell.quickReaction?.let { reaction ->
            mutable.update { if (it.doubleTapReaction == reaction) it else it.copy(doubleTapReaction = reaction) }
        }
    }

    /** Keep the composer and its session intact. Never repeat a send on the new server. */
    internal fun reconnected() {
        recoverDrafts()
        val old = mutable.value
        val peer = old.peer ?: return
        if (old.editing == null && old.uploading == 0 && draftJob?.isCompleted == true) saveDraftSoon()
        val connection = store.client.connectionKey
        if (openingConnection === connection) {
            // A dropped SSE subscription does not change the local server's port or token.
            if (firstPageWait != null) recoverFirstPage()
            return
        }
        val discussion = old.discussion
        // 5.1: an opening that failed (the server moved while it was asked) is asked again too.
        if (old.loading || old.openFailed) {
            loading?.cancel()
            if (old.openFailed) mutable.update { it.copy(loading = true, openFailed = false) }
            if (discussion != null) loadComments(discussion, old.account)
            else loadChat(peer, old.topic, old.account, old.preview)
            return
        }
        openingConnection = connection
        // The outbox and delivery events may both have fallen between the two listeners.
        // Refresh just that page, preserving the read mode and any newer events or edits.
        val interrupted = sendingOn != null && sendingOn !== connection
        if (interrupted) sendingOn = null
        if (old.detached || (!interrupted && old.pending.none { it.state == "sending" })) return
        val owner = old.account ?: return
        val session = chatSession
        loading = scope.launch {
            if (connection !== store.client.connectionKey || session != chatSession) return@launch
            val bound = store.client.forAccount(owner).api
            val answer = try {
                when {
                    discussion != null -> bound.comments(peer = discussion.source, id = discussion.post)
                    old.topic != null -> bound.forumOpen(peer = peer, topicId = old.topic.id, account = owner)
                    else -> bound.open(peer = peer, read = !old.preview, account = owner)
                } as? JSONObject ?: return@launch
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                return@launch
            }
            if (!answer.has("outbox") || !answer.has("messages")) return@launch
            val page = answer.chatPage()
            if (connection !== store.client.connectionKey || session != chatSession || !current(peer, owner, place(old))) return@launch
            val pending = TGPending.list(answer.opt("outbox"), old.threadRoot)
            mutable.update {
                if (it.detached) it else it.copy(messages = mergeOrdered(page, it.messages),
                    pending = if (it.pending === old.pending) pending else it.pending)
            }
        }
    }

    /** Parse and order only the incoming page off the UI thread, never the existing history.
     * The caller checks the conversation again once back on its dispatcher. */
    private suspend fun JSONObject.chatPage(): List<TGMessage> {
        val page = optJSONArray("messages") ?: return emptyList()
        return withContext(Dispatchers.Default) { ordered(TGMessage.list(page)) }
    }

    /** Opening may finish after a draft or outbox event, or after the user started typing. */
    private fun TGConversationState.openingData(answer: JSONObject, root: Long?): TGConversationState {
        val loaded = if (receivedOutbox) this else copy(pending = TGPending.list(answer.opt("outbox"), root))
        if (receivedDraft) return loaded
        val draft = answer.optJSONObject("draft")
        val opened = loaded.copy(draftUnsupported = draft?.optBoolean("unsupported") == true)
        if (draftJob != null || typed != null || composerRevision != 0 || composerText.isNotEmpty() ||
            editing != null || replyTo != null || uploading != 0 || attachments.isNotEmpty()) return opened
        val text = draft?.optString("text").orEmpty()
        val reply = draft?.takeIf { it.has("reply") && !it.isNull("reply") }?.optLong("reply")
        val (files, quality) = filesOf(draft)
        val emoji = TGDraftEmoji.list(draft?.opt("custom"), text)
        val formats = TGDraftFormat.list(draft?.opt("formats"), text)
        draftFiles = files.map { it.key }
        draftQuality = quality
        return opened.copy(draft = text, draftReply = reply, replyTo = reply, composerText = text, composerEmoji = emoji,
            draftEmoji = emoji, composerFormats = formats, draftFormats = formats, composerRevision = composerRevision + 1,
            attachments = files, photoQuality = quality)
    }

    /** 4.3: the chat the next [open] shows as a preview; the list sets it right before going to the chat. */
    @Volatile var previewNext: Long? = null
    /** 4.3: the chat whose «Scheduled messages» rise once it is open (its menu in the chat list). */
    @Volatile var scheduledNext: Long? = null

    /** 4.3: ends the preview: the core marks the chat as read now (and from here on, as a normal opening). */
    fun endPreview() {
        val now = mutable.value
        val peer = now.peer ?: return
        if (!now.preview) return
        val owner = now.account ?: return
        val session = chatSession
        fun valid() = chatSession == session && current(peer, owner, null) && mutable.value.preview &&
            !store.state.value.locked && store.state.value.stage == TGStage.READY
        scope.launch {
            if (now.loading) state.first { session != chatSession || !it.loading }
            previewActions.withLock {
                if (!valid()) return@withLock
                try {
                    // A read belongs only to the owner's currently open preview. Never replay it
                    // after an ambiguous response, or dismiss the strip if the core declined.
                    val accepted = store.client.forAccount(owner).callOnce("read", params("peer" to peer))
                    if (!valid()) return@withLock
                    if (accepted == true || accepted is JSONObject) mutable.update { it.copy(preview = false) }
                    else store.showToast(store.t("Error"))
                } catch (error: Exception) {
                    if (error is kotlinx.coroutines.CancellationException) throw error
                    if (valid()) store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
                }
            }
        }
    }

    /** Opens [peer] (or one of its topics): the cached messages at once, the fresh ones by the `history` event. */
    fun open(peer: Long, topic: TGForumTopic? = null) {
        if (mutable.value.peer == peer && mutable.value.topic?.id == topic?.id && mutable.value.discussion == null) return
        close()
        synchronized(lingering) { lingering.clear() }
        val account = store.state.value.account
        val previewing = topic == null && previewNext == peer
        previewNext = null
        val scheduledFirst = topic == null && scheduledNext == peer
        scheduledNext = null
        val shell = store.state.value
        val cached = cachedDefaults(shell)
        val opening = TGConversationState(peer = peer, account = account, topic = topic, loading = true, preview = previewing,
            doubleTapReaction = shell.quickReaction ?: cached?.reaction ?: "👍")
        mutable.value = if (cached == null) opening else opening.copy(reactionChoices = cached.quick)
        if (scheduledFirst) scope.launch {
            // Once the screen has come in, over the chat that is still the one open.
            kotlinx.coroutines.delay(SCHEDULED_DELAY_MS)
            if (current(peer, account, null)) showTool(TGMessageTool.Scheduled)
        }
        loadChat(peer, topic, account, previewing)
    }

    private fun loadChat(peer: Long, topic: TGForumTopic?, account: String?, previewing: Boolean) {
        val connection = store.client.connectionKey
        cancelRecovery()
        openingConnection = connection
        val previous = closing[peer]
        val session = chatSession
        val release = sectionRelease
        loading = scope.launch {
            release?.join()
            previous?.join()
            if (session != chatSession || connection !== store.client.connectionKey || account == null ||
                store.state.value.account != account || store.state.value.locked) return@launch
            val api = store.client.forAccount(account).api
            val answer = if (topic != null) {
                // A topic's messages come with its answer; no `history` follows.
                try {
                    api.forumOpen(peer = peer, topicId = topic.id, account = account ?: Unset) as? JSONObject
                } catch (error: Exception) {
                    if (error is kotlinx.coroutines.CancellationException) throw error
                    if (current(peer, account, topic.id)) {
                        store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
                        mutable.update { it.copy(loading = false, openFailed = it.messages.isEmpty()) }
                    }
                    return@launch
                }
            } else try {
                api.open(peer = peer, read = if (previewing) false else Unset, account = account) as? JSONObject
            } catch (error: Exception) {
                // 5.1: a cancelled opening ends here (runCatching went on with it as a failure).
                if (error is kotlinx.coroutines.CancellationException) throw error
                null
            }
            if (connection !== store.client.connectionKey || session != chatSession || !current(peer, account, topic?.id)) return@launch
            if (answer == null) {
                // 5.1: with nothing to show, «Retry» instead of «No messages» (a `history` event still fills it).
                mutable.update { it.copy(loading = false, openFailed = it.messages.isEmpty()) }
                return@launch
            }
            if (topic == null && answer.optBoolean("forum")) {
                // A group with topics that its row did not announce: the screen shows its topics instead.
                store.forums.remember(peer)
                mutable.value = TGConversationState()
                return@launch
            }
            // 5.1: parsed off the UI thread (up to a full page of messages), then checked again.
            val page = answer.chatPage()
            if (connection !== store.client.connectionKey || session != chatSession || !current(peer, account, topic?.id)) return@launch
            val reached = if (topic != null) {
                cursor = answer.opt("next")?.takeIf { it != JSONObject.NULL }
                !answer.optBoolean("more")
            } else null
            val fresh = if (topic != null) TGForumTopic.from(answer.opt("topic")) else null
            // 5.1: where reading stopped, when this page shows it (the core's `first_unread`; a topic has none).
            val unread = if (topic == null) answer.optLong("first_unread", 0L).takeIf { it > 0L } else null
            mutable.update {
                // A fresh history already delivered during open is authoritative, even if empty.
                val messages = if (!it.historyConfirmed) mergeOrdered(page, it.messages) else it.messages
                it.copy(messages = messages, topic = fresh ?: it.topic, reachedStart = reached ?: it.reachedStart,
                    loading = false, openFailed = (it.openFailed && messages.isEmpty()),
                    historyConfirmed = it.historyConfirmed || topic != null,
                    firstUnread = if (unread != null && !it.unreadPlaced && it.firstUnread == null) unread else it.firstUnread,
                    // A header that came meanwhile is newer than the opening's answer.
                    sendBlocked = if (topic == null && !it.headed) answer.sendBlocked(it.sendBlocked) else it.sendBlocked)
                    .openingData(answer, topic?.id)
                    // Match cached translations to the actual messages, including history already received.
                    .let { merged -> if (topic == null && !it.historyConfirmed) adoptTranslation(merged, answer, fresh = true) else merged }
            }
            if (topic == null && waitingForHistory() && !mutable.value.openFailed) {
                // A cold open returns before the core publishes history. If the event was
                // lost, recover the in-memory page once. Only a deliberate Retry reopens.
                firstPageWait = scope.launch {
                    delay(3_000)
                    recoverFirstPage()
                    delay(3_000)
                    if (session == chatSession && waitingForHistory()) mutable.update { it.copy(openFailed = true) }
                }
            }
            translatePending()
            // Pinned messages determine the height of the chat. Never hold them behind
            // the two suggestions lookups, including when those lookups are offline.
            val shell = store.state.value
            if (cachedDefaults(shell) == null) launch {
                val data = try {
                    api.defaultReactionChoices() as? JSONObject
                } catch (error: Exception) {
                    if (error is kotlinx.coroutines.CancellationException) throw error
                    null
                }
                val live = store.state.value
                if (data != null && session == chatSession && connection === store.client.connectionKey &&
                    live.revision == shell.revision && !live.locked && current(peer, account, topic?.id)) {
                    val choices = data.optJSONArray("quick") ?: data.optJSONArray("standard") ?: JSONArray()
                    val quick = (0 until choices.length()).map { choices.optString(it) }.filter { it.isNotBlank() }.take(7)
                    if (quick.isNotEmpty()) {
                        val reaction = live.quickReaction ?: data.optString("current", "👍")
                        defaults = Defaults(account, live.revision, connection, quick, reaction, System.nanoTime())
                        mutable.update { it.copy(reactionChoices = quick, doubleTapReaction = reaction) }
                    }
                }
            }
            loadPinned()
        }
    }

    /**
     * Phase 3j: the comments of the channel [source]'s [post] (app.js loadComments): the core opens its
     * discussion group, and the post's copy there comes first, then its comments, the draft and the outbox
     * of that thread. Their events come as the group's; `history` never does.
     */
    fun openComments(source: Long, post: Long, channel: String) {
        val now = mutable.value.discussion
        if (now != null && now.source == source && now.post == post) return
        close()
        val account = store.state.value.account
        val asked = TGDiscussion(source, post, channel)
        mutable.value = TGConversationState(peer = source, account = account, discussion = asked, loading = true)
        loadComments(asked, account)
    }

    private fun loadComments(asked: TGDiscussion, account: String?) {
        val (source, post) = asked
        val spot = source to post
        val connection = store.client.connectionKey
        openingConnection = connection
        val previous = closing[source]
        val session = chatSession
        val release = sectionRelease
        loading = scope.launch {
            release?.join()
            previous?.join()
            if (session != chatSession || connection !== store.client.connectionKey || account == null ||
                store.state.value.account != account || store.state.value.locked) return@launch
            val api = store.client.forAccount(account).api
            val answer = try {
                api.comments(peer = source, id = post) as? JSONObject
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                if (session == chatSession && current(source, account, spot)) {
                    store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
                    mutable.update { it.copy(loading = false, openFailed = it.messages.isEmpty()) }
                }
                return@launch
            }
            if (session != chatSession || !current(source, account, spot)) return@launch
            val group = answer?.optLong("peer")?.takeIf { it != 0L }
            val root = answer?.optLong("root_id")?.takeIf { it > 0L }
            if (answer == null || group == null || root == null) {
                mutable.update { it.copy(loading = false, openFailed = true) }
                return@launch
            }
            // 5.1: parsed off the UI thread, then checked again.
            val page = answer.chatPage()
            if (session != chatSession || !current(source, account, spot)) return@launch
            cursor = answer.opt("next")?.takeIf { it != JSONObject.NULL }
            val messages = mergeOrdered(listOfNotNull(TGMessage.from(answer.opt("root"))), page)
            mutable.update {
                val opened = it.copy(peer = group, discussion = asked.copy(root = root), messages = messages,
                    loading = false, openFailed = false, reachedStart = !answer.optBoolean("more")).openingData(answer, root)
                adoptTranslation(opened, answer, fresh = true)
            }
            translatePending()
            loadPinned()
        }
    }

    /**
     * Phase 3j: one of a bot's buttons under [message] (app.js pressButton). What it answers comes back for
     * the screen to show; a message it brings joins the chat. Null when it failed (said as a notice).
     */
    suspend fun pressButton(message: TGMessage, key: TGBotKey): TGBotAnswer? {
        val old = mutable.value
        val peer = old.peer ?: return null
        val result = answer(peer, old.account) {
            api.botButton(peer = peer, id = message.id, row = key.row, column = key.column, signature = key.signature)
        }
        if (result === FAILED || !current(peer, old.account, place(old))) return null
        val data = result as? JSONObject ?: return null
        TGMessage.from(data.opt("message"))?.let { fresh ->
            mutable.update { it.copy(messages = if (it.message(fresh.id) != null) it.messages.map { m -> if (m.id == fresh.id) fresh else m }
                else mergeOrdered(it.messages, listOf(fresh))) }
        }
        fun text(name: String) = data.opt(name)?.takeIf { it != JSONObject.NULL }?.toString()?.takeIf { it.isNotEmpty() }
        return TGBotAnswer(notice = text("notice"), alert = data.optBoolean("alert"), copy = text("copy"), url = text("url"),
            profile = text("profile")?.toLongOrNull())
    }

    /** Phase 3j: «Clear history» went through: nothing of this chat stays on the screen (app.js leaveItems). */
    fun cleared(peer: Long) {
        if (mutable.value.peer != peer || mutable.value.threadRoot != null) return
        if (mutable.value.editsSent) finishEdit(discardFiles = !mutable.value.savingEdit)
        mutable.update { it.copy(messages = emptyList(), pinned = emptyList(), selection = null, replyTo = null, editing = it.scheduledEditing?.id,
            detached = false, reachedStart = true) }
    }

    private fun cancelRecovery() {
        firstPageWait?.cancel()
        firstPageWait = null
        cacheRead?.cancel()
        cacheRead = null
    }

    private fun waitingForHistory(): Boolean {
        val page = mutable.value
        val shell = store.state.value
        return page.peer != null && page.account != null && page.account == shell.account &&
            shell.stage == TGStage.READY && !shell.locked && !page.loading && !page.detached &&
            page.topic == null && page.discussion == null && !page.historyConfirmed && page.messages.isEmpty()
    }

    /** Restore only the current ordinary page, including a non-reading preview. The cached
     * response must never replace a newer history already being parsed on Dispatchers.Default. */
    private fun recoverFirstPage() {
        if (!waitingForHistory() || cacheRead?.isActive == true) return
        val peer = mutable.value.peer ?: return
        val owner = mutable.value.account ?: return
        val session = chatSession
        val serial = historySerial
        val connection = store.client.connectionKey
        fun valid() = session == chatSession && serial == historySerial && connection === store.client.connectionKey &&
            current(peer, owner, null) && waitingForHistory()
        cacheRead = scope.launch {
            if (!valid()) return@launch
            val data = try {
                store.client.forAccount(owner).api.historyCached(account = owner, peer = peer) as? JSONObject
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                null
            } ?: return@launch
            if (!valid() || data.optLong("peer") != peer || data.optJSONArray("messages") == null) return@launch
            cacheRead = null
            receive(TGEvent("history", data, owner))
        }
    }

    /** 5.1: «Retry» where opening failed: the same chat, topic or comments are asked for again. */
    fun retryOpen() {
        val old = mutable.value
        val peer = old.peer ?: return
        if (!old.openFailed || old.loading || old.account != store.state.value.account) return
        loading?.cancel()
        mutable.update { it.copy(loading = true, openFailed = false) }
        val discussion = old.discussion
        if (discussion != null) loadComments(discussion, old.account) else loadChat(peer, old.topic, old.account, old.preview)
    }

    /** 5.1: the list was brought to the first unread message (or the reader moved it first): only once per opening. */
    fun placedUnread() {
        if (!mutable.value.unreadPlaced) mutable.update { it.copy(unreadPlaced = true) }
    }

    /** Leaves the chat: the composer's text stays as its draft. */
    fun close() = close(releaseSection = false)

    internal fun closeForSection() {
        previewNext = null
        scheduledNext = null
        close(releaseSection = true)
    }

    private fun close(releaseSection: Boolean) {
        discardStaleDrafts()
        // 5.1.1: a search belongs to the chat it began in.
        finder.end()
        if (mutable.value.editing != null) finishEdit(discardFiles = !mutable.value.savingEdit, save = false)
        settle()
        val old = mutable.value
        val peer = old.peer ?: return
        cancelRecovery()
        chatSession++
        composeSession++
        synchronized(arrivals) { arrivals.clear() }
        sendingOn = null
        loading?.cancel()
        typingJob?.cancel()
        typingJob = null
        draftJob?.cancel()
        draftJob = null
        receivedDraft = false
        receivedOutbox = false
        cancelTranslationBatch()
        synchronized(echoes) { echoes.clear() }
        wantsLatest = false
        // What the composer holds and the core has not saved yet (typed or attached a moment ago)
        // still becomes the draft, after the writes that were on their way.
        val files = old.attachments.map { it.key }
        val unsaved = old.composes && old.editing == null && old.uploading == 0 && old.account != null &&
            (old.composerText != old.draft || old.replyTo != old.draftReply || files != draftFiles ||
                old.composerFormats != old.draftFormats || old.composerEmoji != old.draftEmoji || (files.isNotEmpty() && old.photoQuality != draftQuality))
        draftFiles = emptyList()
        draftQuality = "sd"
        cursor = null
        val shell = store.state.value
        val finalDraft = if (unsaved && old.account != null) {
            val key = DraftKey(old.account, peer, old.threadRoot)
            val words = TGWindowDraft(old.composerText, old.replyTo, old.attachments,
                old.photoQuality.takeIf { files.isNotEmpty() }, old.composerFormats, old.composerEmoji)
            ClosingDraft(key, words, shell.revision).also {
                if (!shell.locked && shell.account == old.account && shell.stage == TGStage.READY) interruptedDrafts[key] = it
            }
        } else null
        mutable.value = TGConversationState()
        val peers = setOfNotNull(peer, old.discussion?.source)
        val previous = peers.mapNotNull { closing[it] }.distinct()
        val release = if (!releaseSection) null else {
            // Do not wait for an outstanding draft, attachment or send to release read activity.
            // A null peer advances the core's revision even before a discussion resolves its group.
            val prior = sectionRelease
            scope.launch {
                prior?.join()
                val owner = old.account ?: return@launch
                val current = store.state.value
                if (current.account == owner && current.revision == shell.revision && !current.locked)
                    runCatching { store.client.forAccount(owner).api.close(account = owner) }
            }.also { sectionRelease = it }
        }
        val task = scope.launch {
            previous.forEach { it.join() }
            // Neither a delayed write nor close may target this peer in a newly selected account.
            val original = store.client.forAccount(old.account ?: return@launch).api
            if (finalDraft != null) writes.withLock { writeClosingDraft(finalDraft, original) }
            if (release == null) runCatching { original.close(peer = peer, account = old.account) } else release.join()
        }
        peers.forEach { closing[it] = task }
        task.invokeOnCompletion { peers.forEach { closing.remove(it, task) } }
    }

    /** The page before the oldest message shown; nothing when one is on its way or none is left. */
    suspend fun older() {
        val old = mutable.value
        val peer = old.peer ?: return
        if (old.loadingOlder || old.reachedStart || old.loading) return
        val first = old.messages.firstOrNull()?.id ?: return
        if (old.awaitingThread) return
        val session = chatSession
        val asked = cursor
        val root = old.discussion?.root
        val topic = old.topic
        fun stillHere() = session == chatSession && current(peer, old.account, place(old))
        mutable.update { it.copy(loadingOlder = true) }
        try {
            val answer = try {
                when {
                    root != null -> api.commentsOlder(peer = peer, rootId = root, offset = asked ?: 0)
                    topic != null -> api.forumOlder(peer = peer, topicId = topic.id, before = asked ?: 0, account = old.account ?: Unset)
                    else -> api.older(peer = peer, before = first, account = old.account)
                } as? JSONObject
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                null
            }
            if (answer == null) {
                if (stillHere()) mutable.update { it.copy(loadingOlder = false, olderFailed = it.olderFailed + 1) }
                return
            }
            if (!stillHere()) return
            val page = answer.chatPage()
            // Jumping to another window or returning to the newest messages replaces the anchor.
            // New messages and edits during the request, on the other hand, must survive the merge.
            if (!stillHere() || cursor != asked || old.detached != mutable.value.detached ||
                (old.focusRevision != mutable.value.focusRevision && mutable.value.messages.firstOrNull()?.id != first)) return
            val next = answer.opt("next")?.takeIf { it != JSONObject.NULL }
            val reached = when {
                root != null -> !answer.optBoolean("more") || next == asked
                topic != null -> !answer.optBoolean("more")
                else -> page.isEmpty() || page.first().id >= first
            }
            if (root != null || topic != null) cursor = next
            mutable.update {
                val joined = it.copy(loadingOlder = false, olderFailed = 0, reachedStart = reached, messages = mergeOrdered(page, it.messages))
                if (topic != null) joined else adoptTranslation(joined, answer)
            }
            if (topic == null) translatePending()
        } finally {
            // Leaving a LazyColumn cancels the caller. A resumed chat must still be able to page.
            if (stillHere() && mutable.value.loadingOlder) mutable.update { it.copy(loadingOlder = false) }
        }
    }

    /** Read toward the present from a search result or a reaction. The normal
     * history endpoint does not take a topic or a discussion thread. */
    suspend fun newer() {
        val old = mutable.value
        val peer = old.peer ?: return
        val account = old.account ?: return
        val after = old.newerAfter ?: return
        if (!old.detached || old.loadingNewer || old.loading || old.topic != null || old.discussion != null ||
            old.preview || !current(peer, account) || store.state.value.locked || wantsLatest) return
        val session = chatSession
        fun valid(state: TGConversationState) = session == chatSession && state.detached &&
            state.focusRevision == old.focusRevision && state.newerAfter == after && !wantsLatest &&
            !store.state.value.locked && current(peer, account, null)
        if (!mutable.compareAndSet(old, old.copy(loadingNewer = true))) return
        try {
            val answer = api.newer(peer = peer, after = after, account = account) as? JSONObject
            if (!valid(mutable.value)) return
            val page = answer?.chatPage().orEmpty().filter { it.id > after }
            if (!valid(mutable.value)) return
            val more = answer?.optBoolean("more") == true
            if (answer?.optJSONArray("messages") == null || (more && page.isEmpty())) {
                mutable.update { if (valid(it)) it.copy(newerFailed = it.newerFailed + 1) else it }
                return
            }
            mutable.update {
                if (!valid(it)) it else {
                    // The live edit of an overlapping ID wins over the downloaded page.
                    val messages = if (page.isEmpty()) it.messages else if (it.messages.isEmpty() ||
                        it.messages.last().id < page.first().id) mergeOrdered(it.messages, page)
                    else mergeOrdered(page, it.messages)
                    adoptTranslation(it.copy(messages = messages, detached = more,
                        newerAfter = if (more) page.last().id else null, newerFailed = 0), answer)
                }
            }
            if (session == chatSession && current(peer, account, null)) translatePending()
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            mutable.update { if (valid(it)) it.copy(newerFailed = it.newerFailed + 1) else it }
        } finally {
            if (session == chatSession) mutable.update { it.copy(loadingNewer = false) }
        }
    }

    // ---- the composer

    /** Commit pending keystrokes only when the menu is requested. Both layouts then observe
     * the same composer text, without copying the conversation on every edit. */
    internal fun prepareSendOptions(chat: TGChat): Boolean {
        val old = mutable.value
        val shell = store.state.value
        if (old.peer != chat.id || old.account != shell.account || shell.locked || shell.stage != TGStage.READY) return false
        settle()
        return true
    }

    internal fun toggleCaption() {
        settle()
        mutable.update { if (it.movableCaption) it.copy(captionAbove = !it.captionAbove) else it }
    }

    /** Only clear the very draft that opened this panel. Typing, switching sessions, receiving a
     * synchronized draft or changing a reply while the request is in flight must win. */
    internal fun panelSent(input: TGComposeInput, peer: Long, topic: Long?, reply: Long?) {
        if (!composeCurrent(input)) return
        settle()
        val old = mutable.value
        if (old.peer != peer || old.topic?.id != topic || old.replyTo != reply || old.attachments.isNotEmpty() ||
            old.uploading != 0 || old.editing != null || old.composerText != input.text ||
            old.composerEmoji != input.emoji || old.composerFormats != input.formats || old.draftUnsupported) return
        draftJob?.cancel()
        supersedeDraft(old)
        mutable.update { it.copy(composerText = "", replyTo = null, composerRevision = it.composerRevision + 1,
            composerFormats = emptyList(), composerEmoji = emptyList()) }
        draftJob = scope.launch { saveDraft() }
    }

    internal fun composeInput(chat: TGChat): TGComposeInput? {
        settle()
        val old = mutable.value
        val owner = old.account ?: return null
        val shell = store.state.value
        if (chat.kind == "secret" || old.peer != chat.id || owner != shell.account || shell.locked || shell.stage != TGStage.READY) return null
        return TGComposeInput(owner, shell.revision, composeSession, old.editing, old.composerText, old.composerEmoji, old.composerFormats)
    }

    internal fun composeCurrent(input: TGComposeInput): Boolean {
        val shell = store.state.value
        val old = mutable.value
        return shell.revision == input.revision && !shell.locked && shell.account == input.owner &&
            composeSession == input.session && old.editing == input.editing
    }

    internal suspend fun composeAI(input: TGComposeInput, mode: String, language: String = interfaceLanguage): TGComposeResult? {
        if (!composeCurrent(input) || input.text.isBlank()) return null
        val spans = TGDraftEmoji.spans(input.emoji, input.text)
        val pairs = JSONArray((0 until spans.length()).map { i ->
            val span = spans.getJSONArray(i)
            listOf(span.getString(2), span.getString(3))
        })
        val result = store.client.forAccount(input.owner).api.composeAi(input.text, mode, language, pairs) as? JSONObject ?: return null
        if (!composeCurrent(input)) return null
        val text = result.opt("text") as? String ?: return null
        val returned = result.optJSONArray("emojis")
        val emoji = buildList {
            var start = 0
            for (i in 0 until (returned?.length() ?: 0)) {
                val pair = returned?.optJSONArray(i) ?: continue
                val id = pair.optString(0).takeIf { it.toLongOrNull() != null } ?: continue
                val alt = pair.opt(1) as? String ?: continue
                val at = text.indexOf(alt, start)
                if (alt.isNotEmpty() && at >= 0) {
                    add(TGDraftEmoji(id, alt, at))
                    start = at + alt.length
                }
            }
        }
        return TGComposeResult(text, emoji, TGFormat.list(result.opt("formats")))
    }

    internal fun applyComposeAI(input: TGComposeInput, result: TGComposeResult) {
        if (!composeCurrent(input)) return
        settle()
        val old = mutable.value
        if (old.composerText != input.text || old.composerEmoji != input.emoji || old.composerFormats != input.formats) {
            store.showToast(store.t("Draft changed. The result was not applied."))
            return
        }
        changed(result.text, result.emoji, revision = true, caret = result.text.length)
    }

    /** Apply exactly the previewed text and entities together. An edit does not own the saved draft. */
    internal fun applyAIWriter(chat: TGChat, input: TGComposeInput, text: String,
                               emoji: List<TGDraftEmoji>, formats: List<TGDraftFormat>): Boolean {
        // composeInput settles pending keystrokes, checks the account, lock and chat, and includes the session.
        if (text.isBlank() || composeInput(chat) != input || mutable.value.savingEdit) return false
        mutable.update {
            it.copy(composerText = text, composerEmoji = emoji, composerFormats = formats,
                composerRevision = it.composerRevision + 1, composerFocus = it.composerFocus + 1,
                composerCaret = it.composerRevision + 1 to text.length)
        }
        saveDraftSoon()
        return true
    }

    /** The text changed: «typing…» for the other side (at most every 5 s) and the draft after a pause. */
    fun edited(text: String) {
        val old = mutable.value
        val shown = typed ?: old.composerText
        if (old.peer == null || !old.composes || text == shown) return
        changed(text, TGDraftEmoji.follow(old.composerEmoji, shown, text))
    }

    /** The composer now holds [text], with [emoji] in it ([revision]: its text is replaced, the cursor at [caret]).
     *  Its formatting follows its words (app.js refreshFormats). */
    private fun changed(text: String, emoji: List<TGDraftEmoji>, revision: Boolean = false, caret: Int? = null) {
        val old = mutable.value
        val peer = old.peer ?: return
        if (!old.composes) return
        val formats = if (old.composerFormats.isNotEmpty())
            TGDraftFormat.follow(old.composerFormats, text) else old.composerFormats
        val shown = typed ?: old.composerText
        typed = null
        if (!revision && emoji == old.composerEmoji && formats == old.composerFormats && formats.isEmpty() &&
            text.isBlank() == shown.isBlank()) {
            // Nothing the screen draws changes: the state follows at the pause (see [typed]).
            typed = text
        } else mutable.update {
            if (!revision) it.copy(composerText = text, composerEmoji = emoji, composerFormats = formats)
            else it.copy(composerText = text, composerEmoji = emoji, composerFormats = formats, composerRevision = it.composerRevision + 1,
                composerFocus = it.composerFocus + 1, composerCaret = caret?.let { at -> it.composerRevision + 1 to at })
        }
        if (old.editing != null) return
        supersedeDraft(old)
        val now = System.currentTimeMillis()
        if (text.isNotBlank() && now - typingSent > 5000) {
            typingSent = now
            val session = chatSession
            val owner = old.account
            typingJob?.cancel()
            typingJob = scope.launch {
                if (owner != null && session == chatSession && current(peer, owner))
                    runCatching { store.client.forAccount(owner).api.typing(peer = peer) }
            }
        }
        draftJob?.cancel()
        draftJob = scope.launch {
            delay(800)
            settle()
            saveDraft()
        }
    }

    private suspend fun saveDraft() = writes.withLock {
        settle()
        val session = composeSession
        val old = mutable.value
        val peer = old.peer ?: return@withLock
        val account = old.account ?: return@withLock
        val files = old.attachments.map { it.key }
        val quality = old.photoQuality
        if (!old.composes || old.editing != null) return@withLock
        if (old.composerText == old.draft && old.replyTo == old.draftReply && files == draftFiles &&
            old.composerFormats == old.draftFormats && old.composerEmoji == old.draftEmoji && (files.isEmpty() || quality == draftQuality)) return@withLock
        supersedeDraft(old)
        val text = old.composerText
        val reply = old.replyTo
        val emoji = old.composerEmoji
        val custom = TGDraftEmoji.spans(emoji, text)
        val formatting = old.composerFormats
        val formats = TGDraftFormat.spans(formatting, text)
        val thread = thread(old)
        val echo = TGWindowDraft(text, reply, old.attachments, quality.takeIf { files.isNotEmpty() }, formatting, emoji)
        synchronized(echoes) {
            echoes.addLast(echo)
            while (echoes.size > 8) echoes.removeFirst()  // the core says nothing when the draft did not change
        }
        // Once asked, the core saves it whatever happens here: it finishes, and a send waits for it.
        val saved = withContext(NonCancellable) {
            runCatching {
                if (files.isEmpty()) api.draft(peer = peer, account = account, text = text, formats = formats, custom = custom,
                    reply = reply ?: JSONObject.NULL, files = JSONArray(), threadRoot = thread)
                else api.draft(peer = peer, account = account, text = text, formats = formats, custom = custom,
                    reply = reply ?: JSONObject.NULL, files = JSONArray(files), threadRoot = thread, photoQuality = quality)
            }.isSuccess
        }
        // A non-cancellable save may finish after closing and reopening the
        // very same chat. Its event belongs to the new screen, its bookkeeping
        // to the old one. Don't mark the new draft's attachments as saved.
        if (session != composeSession) return@withLock
        if (!saved) synchronized(echoes) { echoes.remove(echo) }
        if (saved && current(peer, account, place(old))) {
            draftFiles = files
            draftQuality = quality
            mutable.update { it.copy(draft = text, draftReply = reply, draftEmoji = emoji, draftFormats = formatting) }
        }
    }

    // ---- attachments

    /** The draft's files and their quality, as the core answers them. */
    private fun firstQuality(current: TGConversationState, added: List<TGAttachment>): String {
        if (current.attachments.isNotEmpty() && (current.photoQuality == "original" || current.attachments.any { it.isPhoto })) {
            return current.photoQuality
        }
        if (added.none { it.isPhoto }) return "sd"
        return defaultPhotoQuality()
    }

    private fun defaultPhotoQuality(): String {
        val options = store.state.value.look["presentation"]
        val quality = when (options) {
            is JSONObject -> options.optString("default_photo_quality")
            is Map<*, *> -> options["default_photo_quality"] as? String
            else -> null
        }
        return quality?.takeIf { value -> TGAttachment.QUALITIES.any { it.first == value } } ?: "sd"
    }

    private fun filesOf(record: JSONObject?): Pair<List<TGAttachment>, String> {
        val quality = record?.optString("photo_quality").orEmpty()
        val files = TGAttachment.list(record?.optJSONArray("files"))
        return files to (quality.takeIf { value -> TGAttachment.QUALITIES.any { it.first == value } }
            ?: if (files.any { it.isPhoto }) defaultPhotoQuality() else "sd")
    }

    private fun saveDraftSoon() {
        draftJob?.cancel()
        draftJob = scope.launch { saveDraft() }
    }

    /**
     * «Adjuntar»: the core raises the system's picker ([kind]: gallery, camera, audio or any) and stages
     * what was chosen; it then waits over the composer. «any» sends photos untouched, as app.js does.
     */
    suspend fun pick(kind: String): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        if (old.attachmentRoom == 0 || !old.composesAttachments) return false
        val session = composeSession
        mutable.update { it.copy(uploading = it.uploading + 1) }
        val answer = answer(peer, old.account) { api.pickFiles(kind = kind) }
        val chosen = if (answer === FAILED) emptyList() else TGAttachment.list(answer)
        if (!current(peer, old.account) || session != composeSession) {
            discard(chosen.map { it.key })
            return false
        }
        var kept = emptyList<TGAttachment>()
        mutable.update { now ->
            kept = chosen.filter { new -> now.attachments.none { it.key == new.key } }.take(maxOf(0, now.attachmentLimit - now.attachments.size))
            now.copy(uploading = maxOf(0, now.uploading - 1), attachments = now.attachments + kept,
                photoQuality = if (kept.isEmpty()) now.photoQuality else if (kind == "any") "original"
                    else firstQuality(now, kept))
        }
        discard(chosen.filter { it !in kept }.map { it.key })
        if (kept.isNotEmpty()) saveDraftSoon()
        return kept.isNotEmpty()
    }

    private fun discard(keys: List<String>) {
        if (keys.isNotEmpty()) scope.launch { runCatching { api.discardFiles(keys = JSONArray(keys)) } }
    }

    /** Stage first. A failure, removed photo or changed chat never replaces another draft's file. */
    suspend fun replacePhoto(original: TGAttachment, file: java.io.File): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        val session = composeSession
        if (store.state.value.locked || original !in old.attachments || !old.composesAttachments) return false
        mutable.update { it.copy(uploading = it.uploading + 1) }
        val answer = try {
            store.client.upload(file, original.name.substringBeforeLast('.') + ".png") as? JSONObject
        } finally {
            if (session == composeSession) mutable.update { it.copy(uploading = (it.uploading - 1).coerceAtLeast(0)) }
        }
        val photo = TGAttachment.list(JSONArray().put(answer?.optJSONObject("result"))).firstOrNull() ?: return false
        if (!current(peer, old.account) || session != composeSession || store.state.value.locked ||
            original !in mutable.value.attachments) {
            discard(listOf(photo.key))
            return false
        }
        mutable.update { now ->
            val own = now.photoCaptions[original.key]
            now.copy(attachments = now.attachments.map { if (it == original) photo else it },
                photoCaptions = if (own == null) now.photoCaptions else now.photoCaptions - original.key + (photo.key to own))
        }
        saveDraftSoon()
        discard(listOf(original.key))
        return true
    }

    /**
     * 4.0.2: a file made here (a photo of the chat edited again) waits over the composer as if picked, for a caption
     * and «Send». False when it could not be staged or the chat changed meanwhile.
     */
    suspend fun attachFile(file: java.io.File, name: String): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        if (store.state.value.locked || old.attachmentRoom == 0 || !old.composesAttachments) return false
        val session = composeSession
        mutable.update { it.copy(uploading = it.uploading + 1) }
        val answer = try {
            store.client.upload(file, name) as? JSONObject
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            null
        } finally {
            if (session == composeSession) mutable.update { it.copy(uploading = (it.uploading - 1).coerceAtLeast(0)) }
        }
        val added = TGAttachment.list(JSONArray().put(answer?.optJSONObject("result"))).firstOrNull() ?: return false
        var kept = false
        if (current(peer, old.account) && session == composeSession && !store.state.value.locked) {
            mutable.update { now ->
                kept = now.attachmentRoom > 0 && now.composesAttachments && now.attachments.none { it.key == added.key }
                if (!kept) now else now.copy(attachments = now.attachments + added,
                    photoQuality = firstQuality(now, listOf(added)))
            }
        }
        if (!kept) {
            discard(listOf(added.key))
            return false
        }
        saveDraftSoon()
        return true
    }

    /**
     * 4.0.2: one's own photo message gets the edited picture in place of its own; its caption stays (Telegram's edit
     * of one's own photo). False when it could not be sent.
     */
    suspend fun replaceMedia(message: TGMessage, file: java.io.File): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        if (store.state.value.locked || !message.canReplacePhoto) return false
        val key = try {
            (store.client.upload(file, "photo.png") as? JSONObject)?.optJSONObject("result")?.optString("key")?.ifEmpty { null }
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            null
        }
        if (key == null) {
            store.showToast(store.t("Error"))
            return false
        }
        if (!current(peer, old.account) || store.state.value.locked) {
            discard(listOf(key))
            return false
        }
        val done = run(peer, old.account) { api.edit(peer = peer, id = message.id, media = key) }
        if (!done) discard(listOf(key))
        return done
    }

    /** «x» on an attachment: it leaves the message and the core forgets the file. */
    fun removeAttachment(key: String) {
        if (mutable.value.attachments.none { it.key == key }) return
        mutable.update { old -> old.copy(attachments = old.attachments.filter { it.key != key }, photoCaptions = old.photoCaptions - key) }
        saveDraftSoon()
        discard(listOf(key))
    }

    /** The editor shares the draft's caption. Include a still-pending keystroke, preserve any
     * custom emoji and reject stale edits, including a return to the same chat in another session. */
    internal fun photoInput(): TGComposeInput? {
        settle()
        val old = mutable.value
        val owner = old.account ?: return null
        val shell = store.state.value
        if (old.peer == null || old.editing != null || shell.account != owner || shell.locked) return null
        return TGComposeInput(owner, shell.revision, composeSession, null, old.composerText, old.composerEmoji, old.composerFormats)
    }

    internal fun photoCaption(input: TGComposeInput, text: String, quality: String, sending: Boolean): Boolean {
        if (photoInput() != input) return false
        if (text != input.text) {
            changed(text, TGDraftEmoji.follow(input.emoji, input.text, text), revision = !sending, caret = text.length)
        }
        setPhotoQuality(quality)
        return true
    }

    /** 4.3: the text of one photo of an album that is not the first, set in the photo editor. */
    fun setOwnCaption(key: String, text: String) {
        if (!mutable.value.ownsCaption(key)) return
        val kept = text.take(4096)
        mutable.update { it.copy(photoCaptions = if (kept.isBlank()) it.photoCaptions - key else it.photoCaptions + (key to kept)) }
    }

    fun setPhotoQuality(value: String) {
        if (TGAttachment.QUALITIES.none { it.first == value } || mutable.value.photoQuality == value) return
        mutable.update { it.copy(photoQuality = value) }
        saveDraftSoon()
    }

    fun reply(id: Long?) {
        if (mutable.value.savingEdit) return
        if (id != null && !mutable.value.composes) return
        if (mutable.value.editing != null) cancelEditing()
        mutable.update { it.copy(replyTo = id, editing = null) }
        draftJob?.cancel()
        draftJob = scope.launch { saveDraft() }
    }

    /** Editing never overwrites the draft, even if its debounced save has not run yet. */
    private var beforeEdit: TGWindowDraft? = null
    private var captionsBeforeEdit = emptyMap<String, String>()

    fun startEditing(id: Long) {
        settle()
        val message = mutable.value.message(id)?.takeIf { it.editable } ?: return
        beginEdit(message, message.editText ?: return, scheduled = false)
    }

    fun startEditingScheduled(message: TGMessage) {
        settle()
        beginEdit(message, message.words.orEmpty(), scheduled = true)
    }

    private fun beginEdit(message: TGMessage, words: String, scheduled: Boolean) {
        if (mutable.value.savingEdit || mutable.value.uploading > 0) return
        val old = mutable.value
        if (old.editing == null) {
            beforeEdit = TGWindowDraft(old.composerText, old.replyTo, old.attachments, old.photoQuality,
                old.composerFormats, old.composerEmoji)
            captionsBeforeEdit = old.photoCaptions
        } else discard(old.attachments.map { it.key })
        draftJob?.cancel()
        composeSession++
        mutable.update {
            it.copy(editing = message.id, scheduledEditing = message.takeIf { scheduled }, replyTo = null,
                attachments = emptyList(), photoCaptions = emptyMap(), composerText = words,
                composerEmoji = if (!scheduled || message.body == words) message.editEmoji else emptyList(),
                composerFormats = if (!scheduled || message.body == words) message.draftFormats(words) else emptyList(),
                composerRevision = it.composerRevision + 1, composerFocus = it.composerFocus + 1)
        }
    }

    fun cancelEditing() {
        if (!mutable.value.savingEdit) finishEdit(discardFiles = true)
    }

    private fun finishEdit(discardFiles: Boolean, save: Boolean = true) {
        val draft = beforeEdit ?: return
        beforeEdit = null
        typed = null
        composeSession++
        if (discardFiles) discard(mutable.value.attachments.map { it.key })
        mutable.update { it.copy(editing = null, scheduledEditing = null, savingEdit = false, uploading = 0,
            attachments = draft.files, photoQuality = draft.quality ?: "sd", photoCaptions = captionsBeforeEdit,
            replyTo = draft.reply, composerText = draft.text, composerEmoji = draft.emojis,
            composerFormats = draft.formats, composerRevision = it.composerRevision + 1) }
        captionsBeforeEdit = emptyMap()
        if (save) saveDraftSoon()
    }

    private suspend fun submitEdit(old: TGConversationState, id: Long, text: String, formats: JSONArray, custom: JSONArray): Boolean {
        val peer = old.peer ?: return false
        val owner = old.account ?: return false
        val message = old.message(id) ?: return false
        if (!message.editable || !old.canSubmit || store.state.value.locked) return false
        val file = old.attachments.singleOrNull()
        if (file != null && old.replacement == null) return false
        if (file == null && text == message.editText && old.composerEmoji == message.editEmoji &&
            old.composerFormats == message.draftFormats(text)) {
            cancelEditing()
            return true
        }
        val session = composeSession
        mutable.update { it.copy(savingEdit = true) }
        val done = try {
            writes.withLock {
                if (session != composeSession || !current(peer, old.account)) return@withLock false
                run(peer, old.account) {
                    store.client.forAccount(owner).api.edit(peer = peer, id = id, text = text,
                        custom = custom, formats = formats, media = file?.key ?: Unset)
                }
            }
        } finally {
            if (session == composeSession) mutable.update { it.copy(savingEdit = false) }
        }
        if (session != composeSession) {
            if (!done && file != null) discard(listOf(file.key))
            return false
        }
        if (done) {
            finishEdit(discardFiles = false)
            store.play(TGHaptic.SUCCESS)
        }
        return done
    }

    private fun TGConversationState.freeForRestore() = editing == null && uploading == 0 &&
        composerText.isEmpty() && attachments.isEmpty() && replyTo == null && !draftUnsupported

    private fun TGConversationState.restore(item: TGUnsentDraft) = copy(
        composerText = item.words.text, composerRevision = composerRevision + 1,
        replyTo = item.words.reply, attachments = item.words.files, photoCaptions = item.captions,
        photoQuality = item.words.quality ?: photoQuality, captionAbove = item.above,
        composerEmoji = item.words.emojis, composerFormats = item.words.formats)

    /** Explicit recovery never sends anything and never overwrites newer input. */
    fun resumeUnsent(expected: TGUnsentDraft) {
        settle()
        val now = mutable.value
        if (now.unsent.firstOrNull() !== expected || !now.freeForRestore() ||
            !current(now.peer ?: return, now.account) || store.state.value.locked) return
        mutable.value = now.restore(expected).copy(unsent = now.unsent.drop(1))
        saveDraftSoon()
    }

    /**
     * Sends the composer's text (or saves the edit). False when nothing was done. [silent] sends it
     * without sound; [schedule] («YYYY-MM-DDTHH:MM», local time) sends it then (app.js sendOptions).
     */
    suspend fun submit(silent: Boolean = false, schedule: String? = null, reminder: Long? = null, period: Int = 0): Boolean {
        settle()
        val old = mutable.value
        val peer = old.peer ?: return false
        if (!old.composes || old.uploading > 0 || old.savingEdit) return false
        if (reminder != null && (old.editing != null || old.attachments.isNotEmpty() || old.account == null)) return false
        val text = old.composerText.trimEnd()
        val editing = old.editing
        val emoji = old.composerEmoji
        val custom = TGDraftEmoji.spans(old.visibleEmoji(text), text)
        val formatting = old.composerFormats
        val formats = TGDraftFormat.spans(formatting, text)
        old.scheduledEditing?.let { return submitScheduled(old, it, text, formats, custom) }
        if (editing != null) return submitEdit(old, editing, text, formats, custom)
        val files = old.attachments
        // 4.3: each photo's own text (from the editor) goes with it; none when no photo has one.
        val own = files.map { old.photoCaptions[it.key].orEmpty() }
        val captions: Any = if (own.any { it.isNotEmpty() }) JSONArray(own) else Unset
        if (text.isBlank() && files.isEmpty()) return false
        val session = chatSession
        val version = old.composerRevision + 1
        fun sameChat() = session == chatSession && current(peer, old.account, place(old))
        supersedeDraft(old)
        draftJob?.cancel()
        mutable.update {
            it.copy(composerText = "", composerRevision = it.composerRevision + 1, replyTo = null,
                draft = "", draftReply = null, composerEmoji = emptyList(), draftEmoji = emptyList(),
                composerFormats = emptyList(), draftFormats = emptyList(), attachments = emptyList(), photoCaptions = emptyMap(), captionAbove = false)
        }
        // 5.1: the local server moved while the message was on its way: the core may have sent it, and the reconnection
        // refreshes the page (reconnected). The text no longer comes back into the composer, where sending it again
        // made it twice, and no «Error» is shown for it.
        var ambiguous = false
        val done = writes.withLock {
            val thread = thread(old)
            val topic = topicOf(old)
            if (sameChat()) sendingOn = store.client.connectionKey
            run(peer, old.account) {
                val quiet: Any = if (silent) true else Unset
                val later: Any = schedule ?: Unset
                try {
                    if (reminder != null) api.noteReminder(old.account, peer, text, reminder.toString(), period, silent,
                        formats, custom, old.replyTo ?: JSONObject.NULL, clearDraft = true)
                    else if (files.isEmpty()) api.send(peer = peer, text = text, replyTo = old.replyTo ?: JSONObject.NULL, silent = quiet,
                        schedule = later, spans = formats, custom = custom, account = old.account, threadRoot = thread, topicId = topic)
                    else api.sendFiles(peer = peer, keys = JSONArray(files.map { it.key }), caption = text,
                        replyTo = old.replyTo ?: JSONObject.NULL, silent = quiet, schedule = later, account = old.account,
                        threadRoot = thread, spans = formats, custom = custom, topicId = topic, photoQuality = old.photoQuality,
                        captions = captions, captionAbove = if (old.captionAbove && old.movableCaption) true else Unset)
                } catch (error: TGClientError.ServerChanged) {
                    ambiguous = true
                    null
                }
            }
                // The core clears the draft with the message (a save that was on its way went first).
                .also { sent ->
                    // An ambiguous send stays marked for reconnected(), which refreshes the page to show it.
                    if (!ambiguous && sameChat()) sendingOn = null
                    if (sent && !ambiguous && sameChat()) {
                        draftFiles = emptyList()
                        mutable.update { it.copy(draft = "", draftReply = null) }
                    }
                }
        }
        if (!done && sameChat() && !store.state.value.locked) {
            // Text may still be in the fast typing buffer. Keep both drafts separate. Never
            // concatenate a failed message with a new one or restore it in another forum topic.
            settle()
            val failed = TGUnsentDraft(TGWindowDraft(old.composerText, old.replyTo, files,
                old.photoQuality, formatting, emoji), old.photoCaptions, old.captionAbove)
            mutable.update { now ->
                if (now.composerRevision == version && now.freeForRestore()) now.restore(failed)
                else now.copy(unsent = now.unsent + failed)
            }
        }
        if (ambiguous) return false
        if (done) {
            store.play(TGHaptic.SUCCESS)
            if (schedule != null && sameChat())
                store.showToast(store.t(if (schedule == SCHEDULE_WHEN_ONLINE) "Send when online" else "Schedule message") + " ✓")
        }
        return done
    }

    suspend fun delete(id: Long, everyone: Boolean): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        return run(peer, old.account) { api.delete(peer = peer, id = id, everyone = everyone, account = old.account) }
    }

    /** 4.3: a whole album at once. */
    suspend fun delete(ids: List<Long>, everyone: Boolean): Boolean {
        val first = ids.firstOrNull() ?: return false
        if (ids.size == 1) return delete(first, everyone)
        val old = mutable.value
        val peer = old.peer ?: return false
        return run(peer, old.account) {
            api.deleteMany(peer = peer, ids = JSONArray(ids.sorted()), everyone = everyone, account = old.account)
        }
    }

    /** Apply the confirmed set to a visible chronological row, including a member of an album. */
    internal fun savedTagsChanged(owner: String, peer: Long, id: Long, values: List<String>) {
        if (!current(peer, owner)) return
        val message = mutable.value.message(id) ?: return
        replace(message.copy(savedTags = values, reactions = values.map { TGReaction(it, 1, true) }))
    }

    /** Toggles [value] on a message: shown at once, the core's `edit` confirms it. */
    suspend fun react(id: Long, value: String): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        val message = old.message(id) ?: return false
        val mine = message.reactions.firstOrNull { it.chosen && it.value == value }
        val tags = message.savedTags.isNotEmpty() && !message.legacyReactions
        var list = message.reactions.map { if (it.chosen && ((!tags && mine == null) || it.value == value)) it.copy(count = it.count - 1, chosen = false) else it }
        if (mine?.value != value) {
            list = if (list.any { it.value == value }) list.map { if (it.value == value) it.copy(count = it.count + 1, chosen = true) else it }
            else list + TGReaction(value, 1, true)
        }
        val optimistic = message.copy(reactions = list.filter { it.count > 0 },
            savedTags = if (tags) list.filter { it.chosen }.map { it.value } else message.savedTags)
        replace(optimistic)
        val done = run(peer, old.account) { api.react(peer = peer, id = id, value = value) }
        // 5.1: a reaction Telegram refused stayed on screen as if it had gone. It goes back to what it was, unless
        // the message changed meanwhile (an `edit` event, another reaction): that copy is newer.
        if (!done && current(peer, old.account)) mutable.update { now ->
            if (now.message(id) !== optimistic) now
            else now.copy(messages = now.messages.map { if (it.id == id) message else it })
        }
        return done
    }

    /** 5.0.1: joins the open group or channel from its own screen. A channel that asks an admin to approve keeps
     * the bar and says so; an action queued while offline joins when the connection returns. */
    fun join() {
        val state = mutable.value
        val peer = state.peer ?: return
        val account = state.account
        if (!state.canJoin || state.joining || state.topic != null) return
        mutable.update { it.copy(joining = true) }
        scope.launch {
            val result = answer(peer, account) { api.join(peer = peer) }
            if (!current(peer, account)) return@launch
            val answer = result as? JSONObject
            when {
                result === FAILED -> Unit
                queued(result) -> store.showToast(store.t("Accion guardada; se enviara al volver la conexion."))
                answer?.optBoolean("requested") == true ->
                    store.showToast(store.t("Solicitud enviada. Un administrador debe aprobarla."))
                else -> store.play(TGHaptic.SUCCESS)
            }
            mutable.update {
                if (it.peer != peer) it
                else {
                    val still = it.canJoin && (result === FAILED || queued(result) || answer?.optBoolean("requested") == true)
                    // 5.1: «left» (an empty reason) is what joining ends; the header that follows says the rest.
                    it.copy(joining = false, canJoin = still, sendBlocked = if (!still && it.sendBlocked == "") null else it.sendBlocked)
                }
            }
        }
    }

    private suspend fun run(peer: Long, account: String?, work: suspend () -> Any?): Boolean =
        answer(peer, account, work) !== FAILED

    /** The core's answer, or [FAILED] (and the error as a notice) when it failed. */
    private suspend fun answer(peer: Long, account: String?, work: suspend () -> Any?): Any? = try {
        work()
    } catch (error: Exception) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        if (current(peer, account)) {
            store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
            store.play(TGHaptic.ERROR)
        }
        FAILED
    }

    private fun queued(result: Any?): Boolean = (result as? JSONObject)?.optBoolean("queued") == true

    // ---- phase 3f: polls, checklists, articles, contact cards and messages for later

    /**
     * Sends what a sheet made (app.js sendDestination): to this chat or topic, answering what the
     * composer answers, which is then used up (consumeReply). The poll or card that comes back shows at once.
     */
    private suspend fun compose(work: suspend (peer: Long, reply: Any, account: String?, thread: Any, topic: Any) -> Any?): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        if (!old.composes) return false
        val reply = old.replyTo
        val result = answer(peer, old.account) { work(peer, reply ?: JSONObject.NULL, old.account, thread(old), topicOf(old)) }
        if (result === FAILED) return false
        if (current(peer, old.account, place(old))) {
            adopt(result, adding = true)
            if (reply != null && mutable.value.replyTo == reply) reply(null)
        }
        store.play(TGHaptic.SUCCESS)
        return true
    }

    /** A message the core answered with (app.js queuedNote): it replaces its old copy, or joins. */
    private fun adopt(result: Any?, adding: Boolean = false) {
        if (queued(result)) store.showToast(store.t("Accion guardada; se enviara al volver la conexion."))
        val message = TGMessage.from((result as? JSONObject)?.opt("message")) ?: return
        val topic = mutable.value.topic
        if (adding && (topic == null || message.topicId == topic.id)) mutable.update { it.copy(messages = mergeOrdered(it.messages, listOf(message))) }
        else replace(message)
    }

    /** «Poll» (app.js pollSheet → send_poll). */
    suspend fun sendPoll(draft: TGPollDraft): Boolean {
        val countries = draft.countries.split(',').map { it.trim() }.filter { it.isNotEmpty() }
        val period = draft.closePeriod.trim().toIntOrNull()
        return compose { peer, reply, account, thread, topic ->
            api.sendPoll(peer = peer, question = draft.question, answers = JSONArray(draft.answers.map { it.trim() }),
                multiple = draft.multiple, quiz = draft.quiz, correct = JSONArray(draft.correct.sorted()),
                anonymous = draft.anonymous, replyTo = reply, threadRoot = thread, account = account ?: Unset,
                solution = draft.solution, openAnswers = !draft.quiz && draft.openAnswers,
                revoting = !draft.quiz && draft.revoting, shuffle = draft.shuffle, hiddenResults = draft.hiddenResults,
                subscribersOnly = draft.subscribersOnly, countries = JSONArray(countries),
                closePeriod = period ?: JSONObject.NULL, topicId = topic)
        }
    }

    /** «Checklist»: a title and one task per line (app.js checklistSheet). */
    suspend fun sendChecklist(title: String, tasks: String): Boolean {
        val items = tasks.lines().map { it.trim() }.filter { it.isNotEmpty() }
        if (title.isBlank() || items.isEmpty()) return false
        return compose { peer, reply, account, thread, topic ->
            api.sendChecklist(peer = peer, title = title, items = JSONArray(items), replyTo = reply, account = account ?: Unset,
                threadRoot = thread, topicId = topic)
        }
    }

    /** «Article»: Markdown or HTML (app.js articleSheet). */
    suspend fun sendArticle(source: String, html: Boolean, rtl: Boolean, noLinks: Boolean): Boolean {
        if (source.isBlank()) return false
        return compose { peer, reply, account, thread, topic ->
            api.sendArticle(peer = peer, source = source, format = if (html) "html" else "markdown", rtl = rtl, noautolink = noLinks,
                replyTo = reply, account = account ?: Unset, threadRoot = thread, topicId = topic)
        }
    }

    /** «Share contact»: a card with a name and a phone number (app.js shareContactSheet). */
    suspend fun sendContact(first: String, last: String, phone: String): Boolean = compose { peer, reply, account, thread, topic ->
        api.sendContact(peer = peer, first = first, last = last, phone = phone, replyTo = reply, threadRoot = thread,
            account = account ?: Unset, topicId = topic)
    }

    /**
     * A vote (one answer, several, or none to take it back), an answer added or the poll closed: the
     * poll the core answers with shows at once (app.js pollNode's apply).
     */
    suspend fun vote(id: Long, options: List<String>): Boolean =
        pollCall { peer, account -> api.vote(peer = peer, id = id, options = JSONArray(options), account = account ?: Unset) }

    suspend fun addPollAnswer(id: Long, text: String): Boolean {
        if (text.isBlank()) return false
        return pollCall { peer, account -> api.pollAnswer(peer = peer, id = id, answer = text, account = account ?: Unset) }
    }

    suspend fun closePoll(id: Long): Boolean =
        pollCall { peer, account -> api.pollClose(peer = peer, id = id, account = account ?: Unset) }

    private suspend fun pollCall(work: suspend (peer: Long, account: String?) -> Any?): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        val result = answer(peer, old.account) { work(peer, old.account) }
        if (result === FAILED) return false
        if (current(peer, old.account)) adopt(result)
        return true
    }

    /** The chat's (or topic's) messages for later, soonest first (app.js scheduledList); null when it failed. */
    suspend fun scheduledMessages(): List<TGMessage>? {
        val old = mutable.value
        val peer = old.peer ?: return null
        val list = answer(peer, old.account) { api.scheduled(peer = peer, threadRoot = thread(old)) }
        if (list === FAILED || !current(peer, old.account)) return null
        return TGMessage.list(list)
    }

    /** «Send now» or «Delete» for a message for later: the list that is left, or null when it failed. */
    suspend fun scheduledAction(id: Long, sendNow: Boolean): List<TGMessage>? {
        val old = mutable.value
        val peer = old.peer ?: return null
        val list = answer(peer, old.account) { api.scheduledAction(peer = peer, id = id, sendNow = sendNow) }
        if (list === FAILED || !current(peer, old.account)) return null
        store.play(TGHaptic.SUCCESS)
        store.showToast(store.t(if (sendNow) "Enviado." else "Saved."))
        val topic = mutable.value.topic
        return TGMessage.list(list).filter { topic == null || it.topicId == topic.id }
    }

    /**
     * 4.3: saves the edit of a message for later made in the composer, then shows the list again. Only what
     * changed goes: the same words keep their formatting and custom emoji; a new file takes the place of its
     * photo, video or file; its time stays.
     */
    private suspend fun submitScheduled(old: TGConversationState, scheduled: TGMessage, text: String, spans: Any, custom: Any): Boolean {
        val peer = old.peer ?: return false
        val file = old.attachments.firstOrNull()
        val words = scheduled.words.orEmpty()
        val changed = text != words || old.composerFormats != (if (scheduled.body == words) scheduled.draftFormats(words) else emptyList()) ||
            old.composerEmoji != (if (scheduled.body == words) scheduled.emoji else emptyList())
        if (!changed && file == null) {
            cancelEditing()
            showTool(TGMessageTool.Scheduled)
            return true
        }
        // A text alone cannot become empty; a photo's or a file's caption can.
        val media = scheduled.kind != null && scheduled.kind != "webpage"
        if (text.isBlank() && file == null && !media) return false
        draftJob?.cancel()
        val done = writes.withLock {
            run(peer, old.account) {
                api.scheduledEdit(peer = peer, id = scheduled.id, schedule = keptTime(scheduled),
                    text = if (changed) text else Unset, spans = if (changed) spans else Unset,
                    custom = if (changed) custom else Unset, media = file?.key ?: Unset)
            }
        }
        if (!done || !current(peer, old.account)) return false
        finishEdit(discardFiles = false)
        store.play(TGHaptic.SUCCESS)
        store.showToast(store.t("Saved."))
        showTool(TGMessageTool.Scheduled)
        return true
    }

    /** 4.3: what a message for later keeps as its time: «online» for one that waits, or its date and time. */
    internal fun keptTime(message: TGMessage): String =
        if (message.whenOnline) SCHEDULE_WHEN_ONLINE else tgScheduleStamp(Date((message.scheduled ?: (System.currentTimeMillis() / 1000)) * 1000))

    /** 4.3: new words (null keeps them), a new time or both for a message for later: the list that is left, or
     *  null when it failed (the reason is the toast). */
    suspend fun scheduledEdit(id: Long, text: String?, whenStamp: String): List<TGMessage>? {
        val old = mutable.value
        val peer = old.peer ?: return null
        val list = answer(peer, old.account) {
            if (text == null) api.scheduledEdit(peer = peer, id = id, schedule = whenStamp)
            else api.scheduledEdit(peer = peer, id = id, schedule = whenStamp, text = text)
        }
        if (list === FAILED || !current(peer, old.account)) return null
        store.play(TGHaptic.SUCCESS)
        store.showToast(store.t("Saved."))
        val topic = mutable.value.topic
        return TGMessage.list(list).filter { topic == null || it.topicId == topic.id }
    }

    /** An article whole (app.js articleView): its text and how many photos its carousel has. */
    suspend fun article(id: Long): Pair<String, Int>? {
        val old = mutable.value
        val peer = old.peer ?: return null
        val data = answer(peer, old.account) { api.article(peer = peer, id = id) }
        if (data === FAILED || !current(peer, old.account)) return null
        val item = data as? JSONObject ?: return null
        return (if (item.isNull("text")) "" else item.optString("text")) to item.optInt("photos")
    }

    /** Opens an article over the chat, or closes it (null). */
    fun read(message: TGMessage?) = mutable.update { it.copy(reading = message) }

    // ---- phase 3g: the message's tools and the outbox

    /** Raises one of the tools over the chat, or closes it (null). */
    fun showTool(tool: TGMessageTool?) = mutable.update { it.copy(tool = tool) }

    /**
     * 5.1.1: «Buscar en el chat» from the chat's menu, its header or a #hashtag: Telegram's search in the chat itself,
     * or with [classic] («Classic in-chat search») the sheet of 5.1. [query] is searched at once.
     */
    fun findInChat(query: String = "", classic: Boolean) {
        if (classic) {
            showTool(TGMessageTool.Search(query))
            return
        }
        if (mutable.value.peer == null) return
        // The composer leaves while searching: what was just typed is kept for when it comes back.
        settle()
        mutable.update { if (it.selection == null && it.tool == null) it else it.copy(selection = null, tool = null) }
        finder.start(query)
    }

    // ---- phase 3l: the chat translated automatically (app.js translateChat, translatePending, toggleOriginal)

    /** The batch of messages being translated (one at a time), started a moment after what asked for it. */
    private var translating: Job? = null
    private var translationRound = 0L

    private fun cancelTranslationBatch() {
        translationRound++
        translating?.cancel()
        translating = null
    }

    /** Do not change the chat's translation language, nor cancel a manual translation. */
    internal fun translationScopeChanged() {
        cancelTranslationBatch()
        val direction = store.translationScope
        mutable.update { old ->
            val keep = old.translated.eligibleTranslations(old.messages, direction)
            old.copy(translated = keep, originals = old.originals.intersect(keep.keys))
        }
        translatePending()
    }

    /** «Traducción automática (Premium)» is offered here: in a chat or a post's comments, never a secret chat's
     *  (a topic's is not: its menu is the topic's). */
    val offersTranslation: Boolean
        get() = mutable.value.let { it.peer != null && it.topic == null && !it.awaitingThread } &&
            store.state.value.featuresOff.let { "chat_translation" !in it }

    /**
     * What an answer or an event says of the translation (`translate`, `translated`): another language (or the
     * first answer, [fresh]) starts over; the same one adds what it brings (app.js applyChatTranslation).
     */
    private fun adoptTranslation(state: TGConversationState, data: JSONObject?, fresh: Boolean = false): TGConversationState {
        if (data == null || !data.has("translate")) return state
        val language = data.optString("translate").takeIf { !data.isNull("translate") && it.isNotEmpty() }
        val found = TGTranslation.map(data.opt("translated"))
        val reset = fresh || language != state.translate
        val merged = if (reset) found else state.translated + found
        val keep = if (language == null) emptyMap() else merged.eligibleTranslations(state.messages, store.translationScope)
        return state.copy(translate = language, translated = keep,
            originals = if (reset) emptySet() else state.originals.intersect(keep.keys))
    }

    /** The translations of [fresh] messages that no longer say the same go (they are asked for again). */
    private fun retranslate(state: TGConversationState, fresh: List<TGMessage>): TGConversationState {
        if (state.translate == null) return state
        val changed = fresh.filter { new -> state.message(new.id)?.let { it.body != new.body || it.out != new.out } == true }.map { it.id }.toSet()
        return if (changed.isEmpty()) state else state.copy(translated = state.translated - changed)
    }

    /**
     * Asks for the translations still missing: the newest 60 messages with words and none yet, a moment after
     * (app.js translatePending), then the next ones. A failure is said once; nothing more is asked until the
     * chat changes.
     */
    fun translatePending() {
        val state = mutable.value
        val language = state.translate ?: return
        val peer = state.peer ?: return
        if (!offersTranslation || translating?.isActive == true) return
        val direction = store.translationScope
        val round = translationRound
        val session = chatSession
        val account = state.account
        val spot = place(state)
        val root = state.discussion?.root
        fun stillHere() = round == translationRound && session == chatSession && current(peer, account, spot) &&
            mutable.value.translate == language && !store.state.value.locked && store.state.value.stage == TGStage.READY &&
            direction == store.translationScope && offersTranslation
        translating = scope.launch {
            delay(300)
            val now = mutable.value
            if (!stillHere()) return@launch
            val wanted = now.messages.filter {
                it.matchesTranslation(direction) && !it.service && it.body.isNotBlank() && it.id !in now.translated
            }.takeLast(60)
            if (wanted.isEmpty()) return@launch
            val result = try {
                api.translate(peer = peer, ids = JSONArray(wanted.map { it.id }), language = language, chat = true,
                    threadRoot = root ?: Unset) as? JSONObject
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                if (stillHere())
                    store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
                return@launch
            }
            if (result == null || !stillHere()) return@launch
            mutable.update { latest ->
                if (!stillHere()) return@update latest
                // Only what still says the same as when it was asked for (the rest is asked for again).
                val added = wanted.mapNotNull { asked ->
                    latest.message(asked.id)?.takeIf { it.matchesTranslation(direction) && it.body == asked.body }?.let {
                        asked.id to (TGTranslation.from(result.opt(asked.id.toString())) ?: TGTranslation.NONE)
                    }
                }
                latest.copy(translated = latest.translated + added)
            }
            if (stillHere()) {
                translating = null
                translatePending()
            }
        }
    }

    /**
     * «Traducción automática (Premium)»: the chat (or the post's comments) into [language], or back to the
     * messages' own words when null (app.js translateChat). Without Telegram Premium the core says so.
     */
    suspend fun translateChat(language: String?) {
        val old = mutable.value
        val peer = old.peer ?: return
        if (!offersTranslation) return
        val session = chatSession
        val root = old.discussion?.root
        val result = answer(peer, old.account) {
            api.setChatTranslation(peer = peer, language = language ?: Unset, threadRoot = root ?: Unset)
        }
        if (result === FAILED || session != chatSession || !current(peer, old.account, place(old))) return
        cancelTranslationBatch()
        mutable.update { adoptTranslation(it, result as? JSONObject, fresh = true) }
        translatePending()
    }

    /** «Mostrar original» under a translated message, and «Traducción» to see the translation again. */
    fun toggleOriginal(id: Long) = mutable.update { old ->
        if (id !in old.translated || old.translate == null) old else old.copy(originals = if (id in old.originals) old.originals - id else old.originals + id)
    }

    /** «Reintentar» a message the outbox could not send; the `outbox` event shows it going. */
    suspend fun retryPending(key: String): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        return run(peer, old.account) { api.outboxRetry(peer = peer, key = key) }
    }

    /** «Eliminar» a message still in the outbox: it is not sent. */
    suspend fun removePending(key: String): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        return run(peer, old.account) { api.outboxRemove(peer = peer, key = key) }
    }

    /** «Editar» a message waiting to be sent (app.js editPending); false, and why as a notice, when it could not change. */
    suspend fun editPending(key: String, text: String): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        if (text.isBlank()) return false
        return run(peer, old.account) { api.outboxEdit(peer = peer, key = key, text = text.trim()) }
    }

    /** The app's language as Telegram takes it (app.js interfaceLanguage): its base, Occitan as Catalan,
     *  Aragonese as Spanish. */
    val interfaceLanguage: String
        get() = TGTranslationTarget.code(store.state.value.language) ?: "en"

    internal val translationTarget: String?
        get() = store.state.value.let { TGTranslationTarget(it.look["presentation"]).resolve(it.language) }

    /** Recheck the lifted chat when its closing animation finishes. */
    internal suspend fun requestTranslation(message: TGMessage, from: TGConversationState) {
        val peer = from.peer ?: return
        if (!current(peer, from.account, place(from)) || store.state.value.locked) return
        val language = translationTarget
        if (language == null) showTool(TGMessageTool.Languages(message)) else translate(message, language)
    }

    internal suspend fun toggleTranslation(from: TGConversationState) {
        val peer = from.peer ?: return
        if (!current(peer, from.account, place(from)) || store.state.value.locked || !offersTranslation) return
        val language = translationTarget
        when {
            mutable.value.translate != null -> translateChat(null)
            language == null -> showTool(TGMessageTool.ChatLanguages)
            else -> translateChat(language)
        }
    }

    /** The languages «Translation» offers, the app's own first. */
    val translationLanguages: List<Pair<String, String>>
        get() = TGMessageTool.languages.sortedBy { it.first != interfaceLanguage }

    /** «Translation» of one message (app.js translateMessage): shown in a sheet, or «Sin resultados.». */
    suspend fun translate(message: TGMessage, language: String) {
        val old = mutable.value
        val peer = old.peer ?: return
        val result = answer(peer, old.account) { api.translate(peer = peer, ids = JSONArray().put(message.id), language = language) }
        if (result === FAILED || !current(peer, old.account, place(old))) return
        val value = (result as? JSONObject)?.optJSONObject(message.id.toString())
        if (value == null) store.showToast(store.t("Sin resultados."))
        else showTool(TGMessageTool.Result(store.t("Translation"), value.optString("text")))
    }

    /** «Summarize with Telegram AI» (app.js summarizeMessage), in the app's language. */
    suspend fun summarize(message: TGMessage) {
        val old = mutable.value
        val peer = old.peer ?: return
        val loading = store.t("Cargando...")
        store.showToast(loading)
        val result = answer(peer, old.account) { api.summarize(peer = peer, id = message.id, language = interfaceLanguage) }
        if (result === FAILED || !current(peer, old.account)) return
        store.dismissToast(loading)
        showTool(TGMessageTool.Result(store.t("Summarize with Telegram AI"), (result as? JSONObject)?.optString("text").orEmpty()))
    }

    private fun updateMessage(id: Long, change: (TGMessage) -> TGMessage) = mutable.update { old ->
        old.copy(messages = old.messages.map { if (it.id == id) change(it) else it })
    }

    /** «Transcribe audio» of a voice or round video message: as Telegram, the text opens under the player
     *  (pending while Telegram writes it; the `transcript` event brings the rest). A second tap closes it. */
    suspend fun transcribe(message: TGMessage) {
        val old = mutable.value
        val peer = old.peer ?: return
        val shown = old.messages.firstOrNull { it.id == message.id } ?: return
        if (shown.transcriptOpen) {
            updateMessage(message.id) { it.copy(transcriptOpen = false) }
            return
        }
        updateMessage(message.id) { it.copy(transcriptOpen = true) }
        if (!shown.transcript.isNullOrEmpty() && !shown.transcriptPending) return
        updateMessage(message.id) { it.copy(transcriptPending = true) }
        val result = answer(peer, old.account) { api.transcribe(peer = peer, id = message.id) }
        if (result === FAILED || !current(peer, old.account)) {
            updateMessage(message.id) { it.copy(transcriptOpen = false, transcriptPending = false) }
            return
        }
        val data = result as? JSONObject
        updateMessage(message.id) {
            it.copy(transcript = data?.optString("text").orEmpty(), transcriptPending = data?.optBoolean("pending") == true)
        }
    }

    /** «Denunciar mensaje» (app.js reportMessage): Telegram answers with reasons to choose, a comment to
     *  write or that it was reported. True once reported. */
    suspend fun report(id: Long, option: String = "", comment: String = ""): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        val account = old.account ?: return false
        val result = answer(peer, account) {
            api.reportMessage(account = account, peer = peer, id = id, option = option, comment = comment)
        }
        if (result === FAILED || !current(peer, account)) return false
        val data = result as? JSONObject ?: return false
        if (data.optBoolean("reported")) {
            showTool(null)
            store.showToast(store.t("Denuncia enviada a Telegram."))
            store.play(TGHaptic.SUCCESS)
            return true
        }
        val options = data.optJSONArray("options")
        if (options != null) {
            showTool(TGMessageTool.ReportReasons(id, if (data.isNull("title")) "" else data.optString("title"),
                (0 until options.length()).mapNotNull { index ->
                    val item = options.optJSONObject(index) ?: return@mapNotNull null
                    TGReportReason(item.optString("text"), item.optString("option"))
                }))
        } else if (data.optBoolean("comment")) {
            showTool(TGMessageTool.ReportComment(id, data.optString("option", option), data.optBoolean("optional")))
        }
        return false
    }

    suspend fun quickReactions(message: TGMessage): List<String>? {
        val old = mutable.value
        val peer = old.peer ?: return null
        val values = runCatching { (api.reactions(peer = peer, id = message.id) as? JSONObject)?.optJSONArray("quick") }
            .getOrNull() ?: return null
        return if (!current(peer, old.account)) null else (0 until values.length()).map { values.optString(it) }
    }

    /** «Reactions»: every reaction this chat allows and the custom emoji ones used lately (app.js reactionPicker). */
    suspend fun showReactions(message: TGMessage) {
        val old = mutable.value
        val peer = old.peer ?: return
        val data = answer(peer, old.account) { api.reactions(peer = peer, id = message.id) }
        if (data === FAILED || !current(peer, old.account)) return
        val standard = (data as? JSONObject)?.optJSONArray("standard") ?: JSONArray()
        val custom = (data as? JSONObject)?.optJSONArray("custom") ?: JSONArray()
        showTool(TGMessageTool.Reactions(message.id, (0 until standard.length()).mapNotNull { standard.opt(it) as? String },
            (0 until custom.length()).mapNotNull { index -> custom.opt(index)?.takeIf { it != JSONObject.NULL }?.toString() }))
    }

    /** 4.3 (point 10): a long press on a reaction lists who reacted, starting on that reaction. */
    fun showReactors(message: TGMessage, value: String) {
        if (mutable.value.peer == null || message.reactions.isEmpty()) return
        showTool(TGMessageTool.Reactors(message.id, value, message.reactions))
    }

    /** A page of who reacted to message [id] (with [value], or with anything when null) and where the next starts. */
    suspend fun reactors(id: Long, value: String?, offset: String?): Pair<List<TGReactor>, String?> {
        val old = mutable.value
        val peer = old.peer ?: throw kotlinx.coroutines.CancellationException()
        val account = old.account ?: throw kotlinx.coroutines.CancellationException()
        val answer = api.reactionList(account = account, peer = peer, id = id, value = value ?: Unset, offset = offset ?: Unset) as? JSONObject
        if (!current(peer, account)) throw kotlinx.coroutines.CancellationException()
        val people = answer?.optJSONArray("people") ?: JSONArray()
        val next = answer?.optString("next")?.takeIf { !answer.isNull("next") && it.isNotEmpty() }
        return (0 until people.length()).mapNotNull { TGReactor.from(people.optJSONObject(it)) } to next
    }

    /** The account the open chat belongs to (for pictures of people in it). */
    val accountKey: String? get() = mutable.value.account

    private val menuTimeStyle: Int
        get() = if (store.state.value.showSeconds) java.text.DateFormat.MEDIUM else java.text.DateFormat.SHORT

    /** A date as a message's menu writes it: «10 dic 2026, 12:30». */
    fun longDate(seconds: Long): String {
        return java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, menuTimeStyle,
            tgLocale(store.state.value.language))
            .format(java.util.Date(seconds * 1000))
    }

    private fun menuDate(seconds: Long): String {
        val locale = tgLocale(store.state.value.language)
        val date = java.util.Date(seconds * 1000)
        val time = java.text.DateFormat.getTimeInstance(menuTimeStyle, locale).format(date)
        val day = java.text.DateFormat.getDateInstance(java.text.DateFormat.MEDIUM, locale)
        return if (day.format(date) == day.format(java.util.Date())) time else time + " · " + day.format(date)
    }

    fun editedLine(message: TGMessage): String? = message.editedAt?.let {
        val date = menuDate(it)
        store.t(if (" · " in date) "Edited at" else "Edited today at") + " " + date
    }

    /** Whether Telegram can tell when a message was read (mobile_controls.js showMessageDates): a recent
     *  message of mine in a private chat (once read) or in a group. */
    fun knowsReadTime(message: TGMessage, chat: TGChat): Boolean {
        val date = message.date ?: return false
        if (!message.out || message.service || chat.isSelf || chat.kind !in setOf("user", "group")) return false
        return System.currentTimeMillis() / 1000 - date <= 7 * 86_400 && (chat.kind != "user" || message.read)
    }

    /** «✓✓ Read time · 12:32», or for a group when its first reader read it and how many did; null (and why as
     *  a notice unless [quiet]) when Telegram does not say. */
    suspend fun readLine(message: TGMessage, chat: TGChat, quiet: Boolean = true): String? {
        val old = mutable.value
        val peer = old.peer ?: return null
        val account = old.account ?: return null
        if (!knowsReadTime(message, chat)) return null
        val work: suspend () -> Any? = {
            api.messageReadDetails(account = account, peer = peer, id = message.id, group = chat.kind == "group")
        }
        val details = if (quiet) runCatching { work() }.getOrNull() else answer(peer, account, work).takeIf { it !== FAILED }
        if (!current(peer, account)) return null
        val data = details as? JSONObject ?: return null
        val prefix = "✓✓ " + store.t("Read at") + " "
        val today = "✓✓ " + store.t("Read today at") + " "
        if (!data.isNull("today") && data.optString("today").isNotEmpty()) return today + data.optString("today")
        if (!data.isNull("read") && data.optString("read").isNotEmpty()) return prefix + data.optString("read")
        val readers = data.optJSONArray("readers") ?: return null
        val first = readers.optJSONObject(0) ?: return null
        val date = menuDate(first.optDouble("date").toLong())
        return (if (" · " in date) prefix else today) + date + " (" + readers.length() + ")"
    }

    // ---- phase 3h: stickers and custom emoji

    /**
     * Puts [alt] in the composer at [at] (UTF-16; where the cursor was, or after the text); with [id] it is a
     * custom emoji, which goes with the message and the draft. The cursor goes after it and the composer takes the focus.
     */
    fun insertEmoji(alt: String, id: String? = null, at: Int? = null) {
        settle()
        val old = mutable.value
        if (old.peer == null || alt.isEmpty() || old.savingEdit) return
        val text = old.composerText
        var place = (at ?: text.length).coerceIn(0, text.length)
        // Not between the two halves of a character.
        if (place in 1 until text.length && text[place - 1].isHighSurrogate() && text[place].isLowSurrogate()) place++
        var emoji = TGDraftEmoji.inserted(old.composerEmoji, place, alt)
        if (id != null) emoji = emoji + TGDraftEmoji(id, alt, place)
        changed(text.substring(0, place) + alt + text.substring(place), emoji, revision = true, caret = place + alt.length)
    }

    /** Attach a suggested custom emoji to the existing grapheme. Retaining its text
     * and UTF-16 extent keeps other custom emoji, formatting and the cursor intact. */
    internal fun applyEmojiSuggestion(expected: String, start: Int, end: Int, id: String) {
        settle()
        val old = mutable.value
        if (old.peer == null || old.savingEdit || old.composerText != expected ||
            start < 0 || end <= start || end > expected.length || !tgCustomReaction(id)) return
        if (old.composerEmoji.any { it.at < end && it.at + it.alt.length > start }) return
        val emoji = TGDraftEmoji(id, expected.substring(start, end), start)
        changed(expected, (old.composerEmoji + emoji).sortedBy { it.at }, revision = true, caret = end)
    }

    /** Clear the trigger only if the same draft still contains just this emoji
     * after the send. A reply entered during a slow request must survive. */
    internal suspend fun sendSuggestedSticker(source: TGConversationState, expected: String, id: String) {
        val peer = source.peer ?: return
        fun sameDraft(): Boolean {
            settle()
            val draft = mutable.value
            return current(peer, source.account, place(source)) && draft.editing == null && draft.attachments.isEmpty() &&
                draft.composerRevision == source.composerRevision && draft.composerText == expected
        }
        if (sameDraft() && sendSticker(id) && sameDraft()) changed("", emptyList(), revision = true, caret = 0)
    }

    /** Sends a sticker (app.js send_sticker): to this chat or topic, answering what the composer answers. */
    suspend fun sendSticker(id: String): Boolean = compose { peer, reply, account, thread, topic ->
        api.sendSticker(peer = peer, id = id, replyTo = reply, threadRoot = thread, account = account ?: Unset, topicId = topic)
    }

    /** «View pack»: the pack of a sticker or custom emoji (it fails with the core's reason). */
    suspend fun packOf(id: String): TGPackInfo {
        val answer = api.stickerPackOf(id = id) as? JSONObject
        val pack = TGStickerPack.from(answer?.opt("pack")) ?: throw TGClientError.Core(store.t("Pack unavailable."))
        return TGPackInfo(pack, answer!!.optBoolean("installed"), TGStickerDoc.list(answer.opt("documents")))
    }

    suspend fun messagePacks(ids: List<String>): List<TGPackInfo> {
        val account = mutable.value.account ?: return emptyList()
        val rows = store.client.forAccount(account).api.messagePacks(JSONArray(ids)) as? JSONArray ?: return emptyList()
        return (0 until rows.length()).mapNotNull { index ->
            val item = rows.optJSONObject(index) ?: return@mapNotNull null
            val pack = TGStickerPack.from(item.opt("pack")) ?: return@mapNotNull null
            TGPackInfo(pack, item.optBoolean("installed"), TGStickerDoc.list(item.opt("documents")))
        }.distinctBy { it.pack.id }
    }

    /** «Save pack»: true when Telegram archived older packs to make room for it (the sheet says so, as it
     *  says why it failed: a notice would stay under it). */
    suspend fun installPack(id: String): Boolean {
        val result = api.installPack(id = id) as? JSONObject
        store.play(TGHaptic.SUCCESS)
        return result?.optBoolean("archived") == true
    }

    // ---- phase 3i: formatting while writing, the text's links and «Buscar en el chat»

    /**
     * [style] over the composer's [start, end) (app.js applyFormat): it goes on, or comes off that very span;
     * «clear» takes off what touches it (all of it with nothing selected). False when there is nothing to
     * format. With [caret] the composer's text is set again, its cursor at the end of it and the focus in it
     * (after the link's sheet); the format bar moves the cursor itself.
     */
    fun format(style: String, start: Int, end: Int, argument: String = "", caret: Boolean = true): Boolean {
        settle()
        val old = mutable.value
        if (old.peer == null || old.savingEdit) return false
        val text = old.composerText
        val from = minOf(start, end).coerceIn(0, text.length)
        val to = maxOf(start, end).coerceIn(0, text.length)
        val formats = when {
            style == "clear" -> TGDraftFormat.cleared(old.composerFormats, from, to)
            from >= to -> return false
            else -> TGDraftFormat.applied(old.composerFormats, text, from, to, style, argument)
        }
        mutable.update {
            if (!caret) it.copy(composerFormats = formats)
            else it.copy(composerFormats = formats, composerRevision = it.composerRevision + 1, composerFocus = it.composerFocus + 1,
                composerCaret = it.composerRevision + 1 to to)
        }
        saveDraftSoon()
        return true
    }

    /** A link to [address] over [start, end); false, with a notice, when it is not an https://, http:// or tg:// one. */
    fun formatLink(start: Int, end: Int, address: String): Boolean {
        val value = address.trim()
        if (!TGDraftFormat.ADDRESS.matches(value)) {
            store.showToast(store.t("Use an https://, http:// or tg:// link."))
            return false
        }
        return format("link", start, end, value)
    }

    /** A @username's chat (app.js openTelegramName); null, with a notice, when there is none. */
    suspend fun chatNamed(name: String): TGChat? = try {
        TGChat.from(api.resolve(value = "@$name"))
    } catch (error: Throwable) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
        null
    }

    /** 5.1.1: a tap on «Reenviado de X» is being answered (a second tap waits for it). */
    @Volatile private var forwardOpening = false

    /**
     * 5.1.1: «Reenviado de X», as in Telegram: the chat or channel [message] was forwarded from and the message to
     * show there (null: the chat alone). Null, with Telegram's notice («The account was hidden by the user.», «This
     * channel is private.»), when it cannot be opened.
     */
    suspend fun forwardOrigin(peer: Long, message: Long): Pair<TGChat, Long?>? = try {
        val answer = api.forwardOrigin(peer = peer, id = message, account = mutable.value.account) as? JSONObject
        val notice = answer?.optString("notice").orEmpty()
        if (notice.isNotEmpty()) {
            store.showToast(notice)
            null
        } else {
            TGChat.from(answer?.optJSONObject("chat"))?.let { chat ->
                store.peerPalette.apply(chat) to answer?.optLong("message")?.takeIf { it > 0 }
            }
        }
    } catch (error: Throwable) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        store.showToast((error as? TGClientError.Core)?.message ?: store.t("Error"))
        store.play(TGHaptic.ERROR)
        null
    }

    /**
     * 5.1.1: a tap on «Reenviado de X» (Clásico and Moderno): the original chat at the original message, as a tap on
     * a t.me/canal/123 link opens it; a public channel this account has not joined opens as a preview with «Join». In
     * this very chat it only brings the message into view; Telegram's notice when the origin cannot be opened.
     */
    fun openForwardOrigin(message: Long, openChat: (TGChat) -> Unit) {
        val old = mutable.value
        val peer = old.peer ?: return
        if (old.selection != null || forwardOpening) return
        forwardOpening = true
        store.launch {
            try {
                val (chat, id) = forwardOrigin(peer, message) ?: return@launch
                if (mutable.value.peer != peer) return@launch
                if (chat.id == peer) {
                    if (id != null && id != message) jump(id)
                    return@launch
                }
                openChat(chat)
                if (id != null) jumpWhenOpen(chat.id, id)
            } finally {
                forwardOpening = false
            }
        }
    }

    /**
     * «Buscar en el chat» (app.js searchInChat): this chat's (or topic's) messages with [query], on [day] (that
     * day here) when there is one; with only a day, its first message. Fails with the core's reason.
     */
    suspend fun search(query: String, day: java.util.Calendar? = null): List<TGMessage> {
        val old = mutable.value
        val peer = old.peer ?: return emptyList()
        var date: Any = JSONObject.NULL
        var bounds: Any = JSONObject.NULL
        if (day != null) {
            val start = (day.clone() as java.util.Calendar).apply {
                set(java.util.Calendar.HOUR_OF_DAY, 0)
                set(java.util.Calendar.MINUTE, 0)
                set(java.util.Calendar.SECOND, 0)
                set(java.util.Calendar.MILLISECOND, 0)
            }
            val end = (start.clone() as java.util.Calendar).apply { add(java.util.Calendar.DAY_OF_YEAR, 1) }
            date = "%04d-%02d-%02d".format(java.util.Locale.ROOT, start.get(java.util.Calendar.YEAR),
                start.get(java.util.Calendar.MONTH) + 1, start.get(java.util.Calendar.DAY_OF_MONTH))
            bounds = JSONArray(listOf(start.timeInMillis / 1000, end.timeInMillis / 1000))
        }
        val answer = api.searchMessages(peer = peer, query = query.trim(), threadRoot = thread(old), date = date, dayBounds = bounds)
        return TGMessage.list(answer)
    }

    // ---- selecting several messages

    /** «Select»: chooses a message or lets it go; leaving none ends the selection. */
    fun toggleSelected(id: Long) = toggleSelected(listOf(id))

    /** 4.3: an album is chosen (or left) whole. */
    fun toggleSelected(ids: List<Long>) {
        val usable = ids.filter { mutable.value.message(it)?.service == false }
        if (usable.isEmpty()) return
        mutable.update { old ->
            val chosen = old.selection.orEmpty()
            old.copy(selection = (if (chosen.containsAll(usable)) chosen - usable.toSet() else chosen + usable).takeIf { it.isNotEmpty() })
        }
    }

    fun selectAll() = mutable.update { old ->
        old.copy(selection = old.messages.filter { !it.service }.map { it.id }.toSet().takeIf { it.isNotEmpty() })
    }

    fun clearSelection() = mutable.update { it.copy(selection = null) }

    /** What «Copy text» copies of several messages: «who: text», a blank line between them (app.js). */
    fun transcript(chosen: List<TGMessage>, chat: TGChat): String =
        chosen.joinToString("\n\n") { it.sender.ifEmpty { chat.name } + ": " + it.body }

    /** Deletes the chosen messages and ends the selection. */
    suspend fun deleteSelected(everyone: Boolean): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        val ids = old.selection?.sorted()?.takeIf { it.isNotEmpty() } ?: return false
        val done = run(peer, old.account) {
            api.deleteMany(peer = peer, ids = JSONArray(ids), everyone = everyone, account = old.account)
        }
        if (done && current(peer, old.account)) mutable.update { it.copy(selection = null) }
        return done
    }

    /** «Save to Saved Messages», one message or several. */
    suspend fun saveToSaved(ids: List<Long>): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        if (ids.isEmpty()) return false
        val result = answer(peer, old.account) {
            if (ids.size == 1) api.saveToSaved(peer = peer, id = ids[0])
            else api.forwardMany(peer = peer, ids = JSONArray(ids.sorted()), destination = "me", account = old.account)
        }
        if (result === FAILED) return false
        store.showToast(store.t(if (queued(result)) "Accion guardada; se enviara al volver la conexion." else "Saved."))
        store.play(TGHaptic.SUCCESS)
        return true
    }

    // ---- pinned messages and going to a message

    /** The chat's pinned messages again; what was known stays while offline (app.js loadPinned). */
    suspend fun loadPinned() {
        val old = mutable.value
        val peer = old.peer ?: return
        val account = old.account ?: return
        val session = chatSession
        val serial = ++pinLookup
        val connection = store.client.connectionKey
        fun valid() = session == chatSession && serial == pinLookup && connection === store.client.connectionKey &&
            !store.state.value.locked && current(peer, account, place(old))
        if (!valid()) return
        val list = try {
            store.client.forAccount(account).api.pinned(peer = peer, threadRoot = thread(old)) as? JSONArray
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            null
        } ?: return
        if (!valid()) return
        val pinned = withContext(Dispatchers.Default) { TGMessage.list(list) }
        if (valid()) mutable.update { if (it.pinned == pinned) it else it.copy(pinned = pinned) }
    }

    /** «Fijar» / «Desfijar» a message. */
    suspend fun pin(id: Long, unpin: Boolean = false): Boolean {
        val old = mutable.value
        val peer = old.peer ?: return false
        val result = answer(peer, old.account) { api.pinMessage(peer = peer, id = id, unpin = unpin) }
        if (result === FAILED) return false
        if (queued(result)) {
            store.showToast(store.t("Accion guardada; se enviara al volver la conexion."))
        } else if (current(peer, old.account)) {
            // Shown at once; Telegram's list confirms it.
            mutable.update { now ->
                val rest = now.pinned.filter { it.id != id }
                now.copy(pinned = if (unpin) rest else listOfNotNull(now.message(id) ?: now.pinned.firstOrNull { it.id == id }) + rest)
            }
            loadPinned()
        }
        store.play(TGHaptic.SUCCESS)
        return true
    }

    /**
     * Phase 3n: «Ir al mensaje» from another screen (the download history): once [peer]'s screen has opened
     * it and its messages came, [id] is brought into view.
     */
    suspend fun jumpWhenOpen(peer: Long, id: Long) {
        val ready = kotlinx.coroutines.withTimeoutOrNull(20_000) {
            state.first { it.peer == peer && !it.loading && it.discussion == null && it.topic == null }
        } ?: return
        if (ready.peer == peer) jump(id)
    }

    /** Brings a message into view: the one loaded, or the messages around it (app.js jumpTo). */
    suspend fun jump(id: Long) {
        val old = mutable.value
        val peer = old.peer ?: return
        if (old.awaitingThread) return
        val serial = ++jumpSerial
        val session = chatSession
        fun valid() = session == chatSession && serial == jumpSerial &&
            current(peer, old.account, place(old)) && !store.state.value.locked
        if (old.message(id) == null) {
            val root = old.discussion?.root
            val page = answer(peer, old.account) {
                if (root != null) api.context(peer = peer, id = id, account = old.account, threadRoot = root)
                else api.context(peer = peer, id = id, account = old.account, topicId = topicOf(old))
            }
            if (page === FAILED || !valid()) return
            // A chat answers with the messages; a topic or a post's comments, with them and where the page before starts.
            // 5.1: parsed off the UI thread, then checked again.
            val raw = page as? JSONArray ?: (page as? JSONObject)?.optJSONArray("messages")
            var around = withContext(Dispatchers.Default) { TGMessage.list(raw) }
            if (!valid()) return
            // The post stays above its comments (app.js jumpTo).
            old.message(root)?.let { post -> around = merge(listOf(post), around) }
            if (around.none { it.id == id }) {
                store.showToast(store.t("This message is no longer available in this chat."))
                store.play(TGHaptic.ERROR)
                return
            }
            if (old.threadRoot != null) cursor = (page as? JSONObject)?.opt("next")?.takeIf { it != JSONObject.NULL }
            wantsLatest = false
            val sorted = ordered(around)
            mutable.update { it.copy(messages = sorted, reachedStart = false, detached = true,
                newerAfter = sorted.lastOrNull()?.id, newerFailed = 0) }
        }
        mutable.update { it.copy(focus = id, focusRevision = it.focusRevision + 1) }
    }

    /** Back to the newest messages after going to an old one. */
    suspend fun latest() {
        val old = mutable.value
        val peer = old.peer ?: return
        val serial = ++jumpSerial
        val visit = chatSession
        if (!old.detached) return
        fun stillHere() = serial == jumpSerial && visit == chatSession &&
            current(peer, old.account, place(old)) && !store.state.value.locked
        old.discussion?.let { discussion ->
            // A post's newest comments come with `comments`' answer again.
            val answer = runCatching { api.comments(peer = discussion.source, id = discussion.post) as? JSONObject }.getOrNull() ?: return
            if (!stillHere()) return
            // 5.1: parsed off the UI thread, then checked again.
            val page = answer.chatPage()
            if (!stillHere()) return
            cursor = answer.opt("next")?.takeIf { it != JSONObject.NULL }
            mutable.update {
                it.copy(messages = merge(listOfNotNull(TGMessage.from(answer.opt("root"))), page),
                    reachedStart = !answer.optBoolean("more"), detached = false, focus = null, focusRevision = it.focusRevision + 1)
            }
            return
        }
        old.topic?.let { topic ->
            // A topic's newest messages come with `forum_open`'s answer.
            val answer = runCatching {
                api.forumOpen(peer = peer, topicId = topic.id, account = old.account ?: Unset) as? JSONObject
            }.getOrNull() ?: return
            if (!stillHere()) return
            val page = answer.chatPage()
            if (!stillHere()) return
            cursor = answer.opt("next")?.takeIf { it != JSONObject.NULL }
            mutable.update {
                it.copy(messages = page, reachedStart = !answer.optBoolean("more"),
                    detached = false, focus = null, focusRevision = it.focusRevision + 1)
            }
            return
        }
        // The core answers with what it keeps (the messages around) and reads the newest again: its
        // `history` then replaces everything. It sends none when those messages already end at the newest.
        val owner = old.account ?: return
        val session = chatSession
        fun valid() = serial == jumpSerial && session == chatSession && current(peer, owner, null) && !store.state.value.locked
        // Returning from an older message must respect preview mode, even when the
        // user taps «Mark as read» during the transition.
        previewActions.withLock {
            if (!valid() || !mutable.value.detached) return
            wantsLatest = true
            try {
                store.client.forAccount(owner).api.open(peer = peer, read = !mutable.value.preview, account = owner)
            } catch (error: Exception) {
                if (valid()) wantsLatest = false
                if (error is kotlinx.coroutines.CancellationException) throw error
                return
            }
            if (!valid()) return
            mutable.update { it.copy(detached = false, focus = null, focusRevision = it.focusRevision + 1) }
            // No `history` came: those messages already ended at the newest. A later one is the usual kind again.
            scope.launch {
                delay(6000)
                if (valid()) wantsLatest = false
            }
        }
    }

    /** The forum said something changed: this topic's name and what it allows, again (app.js refreshOpenForum). */
    suspend fun refreshTopic(forum: Long, changed: Long?) {
        val old = mutable.value
        val topic = old.topic ?: return
        if (old.peer != forum || (changed != null && changed != topic.id)) return
        val info = try {
            api.forumTopicInfo(peer = forum, topicId = topic.id, account = old.account ?: Unset)
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            return
        }
        if (!current(forum, old.account, topic.id)) return
        val fresh = TGForumTopic.from(info)
        when {
            fresh != null -> mutable.update { it.copy(topic = fresh, topicGone = false) }
            // Telegram says it no longer exists.
            info == null || info == JSONObject.NULL -> mutable.update { it.copy(topicGone = true) }
        }
    }

    private fun replace(message: TGMessage) = mutable.update { old ->
        old.copy(messages = old.messages.map { if (it.id == message.id) message else it })
    }

    /** Preserve reading position, selection and the rest of the state while the palette becomes available. */
    fun applyPeerPalette(palette: TGPeerPalette) {
        fun update(message: TGMessage): TGMessage {
            val author = palette.apply(message.peerStyle)
            val reply = palette.apply(message.replyStyle)
            return if (author == message.peerStyle && reply == message.replyStyle) message
                else message.copy(peerStyle = author, replyStyle = reply)
        }
        mutable.update { it.copy(messages = it.messages.map(::update), pinned = it.pinned.map(::update)) }
    }

    // ---- the core's events

    /** The conversation's events. True when the event was one of them (even for another chat). */
    fun receive(event: TGEvent): Boolean {
        val state = mutable.value
        val data = event.data as? JSONObject
        // Comments asked for: the channel's own events are not theirs (app.js: open.thread).
        val mine = state.peer != null && !state.awaitingThread && (event.account == null || event.account == state.account) &&
            data != null && data.optLong("peer") == state.peer
        when (event.type) {
            "history_error" -> if (mine && state.threadRoot == null && state.messages.isEmpty()) {
                cancelRecovery()
                mutable.update { it.copy(loading = false, openFailed = true) }
            }
            "history" -> if (mine) {
                // A topic's messages, or a post's comments, never come this way: `history` is the chat's own.
                if (state.threadRoot != null) return true
                cancelRecovery()
                // 5.1: up to 400 messages were parsed and compared on the UI thread, a long frame on every catch-up.
                // They are now parsed and compared on Dispatchers.Default; the result is applied only if this is still
                // the same chat and the newest history, keeping what other events changed meanwhile.
                val latest = wantsLatest
                if (latest) wantsLatest = false
                else if (state.detached) return true // Reading the messages around an old one: they stay until the newest are asked for.
                val array = data!!.optJSONArray("messages")
                // 5.1: the history read for this opening repeats where reading stopped, with the newest page.
                val unread = data.optLong("first_unread", 0L).takeIf { it > 0L }
                val before = state.messages
                val peer = state.peer
                val account = state.account
                val session = chatSession
                val serial = ++historySerial
                scope.launch {
                    val (fresh, was) = withContext(Dispatchers.Default) {
                        val parsed = ordered(TGMessage.list(array))
                        // 5.0.1: a catch-up resends up to 400 messages; the unchanged ones keep their object, so Compose
                        // skips their bubbles instead of redrawing every one on screen.
                        val known = before.associateBy { m -> m.id }
                        parsed.map { m -> known[m.id]?.takeIf { old -> old == m } ?: m } to known
                    }
                    if (serial != historySerial || session != chatSession || !current(peer, account) ||
                        mutable.value.threadRoot != null) return@launch
                    if (!latest && mutable.value.detached) return@launch
                    val newest = fresh.lastOrNull()?.id ?: Long.MIN_VALUE
                    val ids = fresh.mapTo(HashSet()) { it.id }
                    mutable.update {
                        // What an `edit`, a reaction or a deletion changed while this was parsed is newer than it.
                        val kept = fresh.mapNotNull { m ->
                            val now = it.message(m.id)
                            val then = was[m.id]
                            when {
                                then != null && now == null -> null
                                now != null && now !== then -> now
                                else -> m
                            }
                        }
                        // An empty history previously appended the whole cached list twice
                        // (oldest=MAX and newest=MIN), producing duplicate LazyColumn keys.
                        val later = it.messages.filter { m -> m.id > newest && m.id !in ids &&
                            (fresh.isNotEmpty() || was[m.id] !== m) }
                        val firstUnread = if (unread != null && !it.unreadPlaced) unread else it.firstUnread
                        if (latest) {
                            // The newest messages, asked for after going to an old one: nothing of before stays.
                            adoptTranslation(retranslate(it, kept).copy(messages = kept + later, detached = false, reachedStart = false,
                                loading = false, openFailed = false, historyConfirmed = true, focus = null, focusRevision = it.focusRevision + 1), data)
                        } else {
                            // The latest messages again: the earlier pages already loaded stay before them (app.js).
                            val oldest = fresh.firstOrNull()?.id ?: Long.MIN_VALUE
                            adoptTranslation(retranslate(it, kept).copy(messages = it.messages.takeWhile { m -> m.id < oldest } + kept + later,
                                loading = false, openFailed = false, historyConfirmed = true, firstUnread = firstUnread), data)
                        }
                    }
                    translatePending()
                }
            }
            "message" -> if (mine) TGMessage.from(data!!.opt("message"))?.let { message ->
                // In a topic, only what is written to it (app.js: message.topic_id === open.topic.id); in a
                // post's comments, only what answers in them (message.thread_root === open.thread.root).
                val belongs = when {
                    state.topic != null -> message.topicId == state.topic.id
                    state.discussion != null -> message.threadRoot == state.discussion.root
                    else -> true
                }
                if (belongs) {
                    if (state.message(message.id) == null && (message.stickerEffect || message.kind == null)) synchronized(arrivals) {
                        arrivals.add(message.id)
                        if (arrivals.size > 32) arrivals.remove(arrivals.first())
                    }
                    // The sent copy takes the place of its outbox line in the same update.
                    // 5.1: only the outbox line this message is: any message of mine (one sent from another device)
                    // used to take the oldest lingering line, removing an unrelated one still on its way.
                    val key = if (message.out) synchronized(lingering) {
                        val rows = mutable.value.pending
                        lingering.firstOrNull { waiting ->
                            rows.firstOrNull { it.key == waiting }?.let { line ->
                                line.full.trim() == message.body.trim() && (!line.files || message.kind != null)
                            } == true
                        }?.also { lingering.remove(it) }
                    } else null
                    mutable.update { current ->
                        current.copy(messages = mergeOrdered(current.messages, listOf(message)),
                            pending = if (key == null) current.pending else current.pending.filter { it.key != key })
                    }
                    translatePending()
                }
            }
            "edit" -> if (mine) TGMessage.from(data!!.opt("message"))?.let { message ->
                // What it says changed: its translation goes, and a new one is asked for (app.js EVENTS.edit).
                mutable.update { retranslate(it, listOf(message)) }
                replace(message)
                translatePending()
            }
            "transcript" -> if (mine) {
                // 4.3: a transcription asked for, or finished by Telegram later, goes under its message.
                updateMessage(data!!.optLong("id")) {
                    it.copy(transcript = data.optString("text"), transcriptPending = data.optBoolean("pending"))
                }
            }
            "reply_styles" -> if (mine) {
                val replies = data!!.optJSONArray("replies") ?: return true
                val originals = buildMap {
                    for (i in 0 until replies.length()) {
                        val item = replies.optJSONObject(i) ?: continue
                        if (!item.has("id")) continue
                        val style = store.peerPalette.apply(TGPeerStyle.from(item.optJSONObject("reply_style")))
                        val name = if (item.isNull("reply_sender")) null else item.optString("reply_sender")
                        put(item.optLong("id"), style to name)
                    }
                }
                mutable.update { old ->
                    old.copy(messages = old.messages.map { message ->
                        val original = message.replyTo?.let { originals[it] } ?: return@map message
                        message.copy(replyStyle = original.first, replySender = original.second)
                    })
                }
            }
            // Phase 3l: the chat's automatic translation started, stopped or changed language (here or elsewhere).
            "chat_translation" -> if (mine) {
                val root = if (data!!.isNull("thread_root") || !data.has("thread_root")) null else data.optLong("thread_root")
                if (state.topic != null || root != state.discussion?.root) return true
                cancelTranslationBatch()
                mutable.update { adoptTranslation(it, data, fresh = true) }
                translatePending()
            }
            "delete" -> if (mine) {
                val ids = data!!.optJSONArray("ids") ?: JSONArray()
                val gone = (0 until ids.length()).map { ids.optLong(it) }.toSet()
                if (state.editsSent && state.editing in gone) finishEdit(discardFiles = !state.savingEdit)
                // An unloaded original may only be present via reply_styles. Forget its author too.
                fun retained(row: TGMessage): TGMessage? = when {
                    row.id in gone -> null
                    row.replyTo != null && row.replyTo in gone -> row.copy(replySender = null, replyStyle = TGPeerStyle())
                    else -> row
                }
                mutable.update { old ->
                    old.copy(messages = old.messages.mapNotNull(::retained),
                        replyTo = old.replyTo?.takeIf { it !in gone },
                        editing = if (old.scheduledEditing != null) old.editing else old.editing?.takeIf { it !in gone },
                        selection = old.selection?.minus(gone)?.takeIf { it.isNotEmpty() },
                        pinned = old.pinned.mapNotNull(::retained))
                }
            }
            "read" -> if (mine) {
                val top = data!!.optLong("max_id")
                mutable.update { old -> old.copy(messages = old.messages.map { if (it.out && !it.read && it.id <= top) it.copy(read = true) else it }) }
            }
            "outbox" -> if (mine) {
                receivedOutbox = true
                adoptOutbox(TGPending.list(data, state.threadRoot))
            }
            "draft" -> if (mine) {
                val record = data!!.draftFor(state.account, state.threadRoot) ?: return true
                settle()
                receivedDraft = true
                // Protection can change without any text change, including during local edits.
                val unsupported = record.optBoolean("unsupported")
                if (unsupported != state.draftUnsupported) mutable.update { it.copy(draftUnsupported = unsupported) }
                val (files, quality) = filesOf(record)
                val incoming = TGWindowDraft.from(record).copy(quality = quality.takeIf { files.isNotEmpty() })
                if (synchronized(echoes) { echoes.remove(incoming) }) return true
                val baselineFiles = draftFiles
                val baselineQuality = draftQuality
                mutable.update { old ->
                    val clean = old.editing == null && old.uploading == 0 && old.composerText == old.draft &&
                        old.replyTo == old.draftReply && old.composerEmoji == old.draftEmoji && old.composerFormats == old.draftFormats &&
                        old.attachments.map { it.key } == baselineFiles && (baselineFiles.isEmpty() || old.photoQuality == baselineQuality)
                    val saved = old.copy(draft = incoming.text, draftReply = incoming.reply, draftEmoji = incoming.emojis,
                        draftFormats = incoming.formats)
                    if (clean) saved.copy(attachments = files, photoQuality = quality, composerText = incoming.text,
                        composerEmoji = incoming.emojis, composerFormats = incoming.formats, replyTo = incoming.reply,
                        composerRevision = old.composerRevision + if (old.composerText != incoming.text ||
                            old.composerEmoji != incoming.emojis || old.composerFormats != incoming.formats) 1 else 0)
                    else saved
                }
                draftFiles = files.map { it.key }
                draftQuality = quality
            }
            // A post's comments say «Comments» and the channel's name instead.
            "header" -> if (mine && state.discussion == null) mutable.update {
                val header = data!!
                it.copy(status = header.optString("status"), headed = true,
                    canJoin = if (header.has("can_join")) header.optBoolean("can_join") else it.canJoin,
                    sendBlocked = if (it.topic == null) header.sendBlocked(it.sendBlocked) else it.sendBlocked)
            }
            else -> return false
        }
        return true
    }

    companion object {
        /** What [answer] gives when the core refused. */
        private val FAILED = Any()

        /** 5.1: `can_send` and `send_restriction` of the open answer or the header; [kept] when it says nothing. */
        private fun JSONObject.sendBlocked(kept: String?): String? = when {
            !has("can_send") -> kept
            optBoolean("can_send", true) -> null
            isNull("send_restriction") -> ""
            else -> optString("send_restriction")
        }

        /** Repair only a disordered page, last copy wins. Pinned messages and search keep their own order. */
        private fun ordered(page: List<TGMessage>): List<TGMessage> {
            for (i in 1 until page.size) {
                if (page[i - 1].id >= page[i].id) return page.associateBy { it.id }.values.sortedBy { it.id }
            }
            return page
        }

        /** Appending a message and prepending an older page need no sorting or map of the whole chat.
         * For overlapping pages keep the second copy of each shared ID in one pass. */
        fun merge(first: List<TGMessage>, second: List<TGMessage>): List<TGMessage> =
            mergeOrdered(ordered(first), ordered(second))

        /** History and a page from chatPage are already ordered. A new message needs one copy,
         * no validation scan through the whole conversation. */
        private fun mergeOrdered(a: List<TGMessage>, b: List<TGMessage>): List<TGMessage> {
            if (a.isEmpty()) return b
            if (b.isEmpty()) return a
            if (a.last().id < b.first().id) {
                if (b.size == 1) return a + b.first()
                return a + b
            }
            return buildList(a.size + b.size) {
                var i = 0
                var j = 0
                while (i < a.size && j < b.size) {
                    if (a[i].id < b[j].id) add(a[i++])
                    else {
                        if (a[i].id == b[j].id) i++
                        add(b[j++])
                    }
                }
                while (i < a.size) add(a[i++])
                while (j < b.size) add(b[j++])
            }
        }
    }
}

/** «Eliminar para todos» where Telegram allows it (app.js deleteChoices). */
internal fun TGChat.deletesForEveryone(message: TGMessage): Boolean =
    kind == "user" || kind == "bot" || kind == "secret" || (kind in setOf("group", "channel") && (message.out || deleteReceived))

/** «Delete for me» where there is a copy of one's own (not in channels). */
internal fun TGChat.deletesForMe(): Boolean = deleteLocal && kind != "channel"
