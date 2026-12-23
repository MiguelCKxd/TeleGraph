// 4.0 phase 2b: the open chat's conversation on iOS, as native/android/App/TGConversation.kt: the
// core's `open` / `older` / `send` / `edit` / `delete` / `react` / `draft` / `close` and the events
// `history`, `message`, `edit`, `delete`, `read`, `outbox`, `draft` and `header`. Both designs draw it.
// Phase 3c: selecting several messages, the pinned ones and going to a message (`context`).
// Phase 3d: the files attached to the next message (`/upload`, `send_files`, kept in the draft).
// Phase 3e: the conversation of a forum's topic (`forum_open`, `forum_older`, `thread_root`, `topic_id`).
import Foundation
import Combine
import SwiftUI
import UIKit

public struct TGReaction: Hashable, Sendable {
    public var value: String
    public var count: Int
    public var chosen: Bool
}

/// A message of the open chat: the fields of `Core.message_json` the native screens show.
/// Phase 3f: one answer of a poll (core.poll_json): `option` is the bytes Telegram votes with, in base64.
public struct TGPollAnswer: Identifiable, Hashable, Sendable {
    public var option: String
    public var text: String
    public var voters = 0
    public var chosen = false
    public var correct = false
    public var id: String { option }
}

/// A poll in a message, as app.js pollNode reads it.
public struct TGPoll: Hashable, Sendable {
    public var question = ""
    public var answers: [TGPollAnswer] = []
    public var total = 0
    public var closed = false
    public var multiple = false
    public var quiz = false
    public var revoting = false
    public var openAnswers = false
    public var hiddenResults = false
    public var shuffle = false
    public var creator = false
    public var solution = ""
    /// What goes with the question and with the explanation: "photo", "video" or nil.
    public var attachedMedia: String?
    public var solutionMedia: String?
    public var voted = false

    init?(_ value: JSONValue?) {
        guard let value, value.object != nil else { return nil }
        question = value["question"]?.string ?? ""
        answers = value["answers"]?.array?.compactMap { item in
            guard let option = item["option"]?.string else { return nil }
            return TGPollAnswer(option: option, text: item["text"]?.string ?? "", voters: Int(item["voters"]?.int ?? 0),
                                chosen: item["chosen"]?.bool ?? false, correct: item["correct"]?.bool ?? false)
        } ?? []
        total = Int(value["total"]?.int ?? 0)
        closed = value["closed"]?.bool ?? false
        multiple = value["multiple"]?.bool ?? false
        quiz = value["quiz"]?.bool ?? false
        revoting = value["revoting"]?.bool ?? false
        openAnswers = value["open_answers"]?.bool ?? false
        hiddenResults = value["hidden_results"]?.bool ?? false
        shuffle = value["shuffle"]?.bool ?? false
        creator = value["creator"]?.bool ?? false
        solution = value["solution"]?.string ?? ""
        attachedMedia = value["attached_media"]?.string
        solutionMedia = value["solution_media"]?.string
        voted = value["voted"]?.bool ?? false
    }

    /// Once voted (and the results are not hidden until it closes) or closed, the shares show.
    public var showsResults: Bool { closed || (voted && !hiddenResults) }
    /// A vote can no longer be cast: voted already or closed.
    public var settled: Bool { voted || closed }

    /// An answer's share of the voters, in whole percents (app.js: Math.round).
    public func share(_ answer: TGPollAnswer) -> Int {
        total > 0 ? Int((Double(answer.voters) * 100 / Double(total)).rounded()) : 0
    }
}

/// Only display previews supplied by Telegram, and open them through the same URL filter as text links.
struct TGLinkPreview: Hashable, Sendable {
    let url: URL
    let site, title, summary: String
    let photo: Bool
    /// 5.1 (C3-M17): the picture's proportions (width / height) when the core knows its size (`w`, `h`).
    let ratio: CGFloat?

    init?(_ value: JSONValue?) {
        guard let value, let address = TGTextLink.browserURL(value["url"]?.string ?? ""),
              let url = URL(string: address) else { return nil }
        self.url = url
        let label = value["site"]?.string ?? ""
        site = label.isEmpty ? url.host ?? address : label
        title = value["title"]?.string ?? ""
        summary = value["description"]?.string ?? ""
        photo = value["photo"]?.bool ?? false
        let width = value["w"]?.double ?? 0, height = value["h"]?.double ?? 0
        ratio = width > 0 && height > 0 ? CGFloat(width / height) : nil
    }

    /// A square-ish picture beside words: Telegram draws it small beside the text instead of as a large box.
    var sideThumbnail: Bool {
        guard photo, let ratio else { return false }
        return (0.75...1.34).contains(ratio) && !(title.isEmpty && summary.isEmpty)
    }
}

public struct TGMessage: Identifiable, Hashable, Sendable {
    public var id: Int64
    public var sender = ""
    public var senderID: Int64?
    public var color: Int?
    public var peerStyle = TGPeerStyle()
    public var replyStyle = TGPeerStyle()
    public var replySender: String?
    var webpage: TGLinkPreview?
    public var text = ""
    public var caption: String?
    public var kind: String?
    public var visual = false
    /// The media's proportions (the preview takes its size before it arrives), its file name and sticker.
    public var width = 0
    public var height = 0
    public var filename: String?
    public var stickerID: String?
    /// A file's size in bytes; an audio's length in seconds, whether it is a voice message, its title and performer.
    public var size: Int64?
    public var duration: Int?
    public var voice = false
    /// 5.1 (B16): a voice message's levels, 0…31 (core-api-5.1 §10.2); empty draws a flat line.
    public var waveform: [UInt8] = []
    /// 5.1 (B16): a voice or round message not played yet (on one's own: by the recipient): Telegram's dot.
    public var mediaUnread = false
    /// 4.3: the transcription made of a voice or round video message, and whether Telegram is still writing it.
    public var transcript: String?
    public var transcriptPending = false
    /// Whether the transcription is open under the player (Telegram's «→A» toggles it).
    public var transcriptOpen = false
    /// 4.3: the album the photo or video belongs to (Telegram's `grouped_id`), and, on an album's first
    /// message as the chat draws it, every message of the album in order (TGChatRows).
    public var album: String?
    public var albumItems: [TGMessage] = []
    public var title: String?
    public var performer: String?
    public var time = ""
    public var date: Double?
    public var out = false
    public var read = true
    public var replyTo: Int64?
    /// The forum topic it belongs to, when its chat is a forum.
    public var topicID: Int64?
    public var service = false
    public var forwarded: String?
    public var edited = false
    /// Phase 3g: when it was edited (seconds since 1970), and whether it is a round video message.
    public var editedAt: Double?
    public var round = false
    public var protected = false
    public var reactions: [TGReaction] = []
    public var savedTags: [String] = []
    public var legacyReactions = false
    public var unseenReaction = false
    public var unseenVotes = false
    public var unseenMention = false
    /// Playback has its own receipt. A local change of the blue dot must
    /// never schedule a second acknowledgement for the same item.
    var canSeeMention: Bool { unseenMention && !voice && !round && kind != "round" && kind != "voice" }
    /// Phase 3f: its poll, and when a message for later goes (seconds since 1970).
    public var poll: TGPoll?
    public var scheduled: Double?
    /// 4.3: a message for later's words, its text or caption, that an edit starts from (nil: it has none).
    public var words: String?
    /// 4.3: it waits for the other person to come online («Send when online»), not for a time.
    public var whenOnline = false
    public var reminderPeriod = 0, reminderSilent = false
    /// Phase 3i: its formatting (UTF-16, as the core sends it).
    public var formats: [TGFormat] = []
    public var emoji: [TGDraftEmoji] = []
    /// Phase 3j: the discussion it answers in (a post's comments), a channel post's comments (0: none yet;
    /// nil: it has no discussion) and a bot's buttons under it, row by row.
    public var threadRoot: Int64?
    public var comments: Int?
    public var keyboard: [[TGBotKey]] = []
    /// 5.1: who it was forwarded from (a channel, a chat or a person), a channel post's views and signature, the
    /// inline bot it was sent with (without «@»), and, on a reply, the words it quoted and the original's words and
    /// kind when the original is not loaded.
    public var forwardFrom: String?
    public var views: Int?
    public var postAuthor: String?
    public var memberTag: String?
    public var effectID: String?
    public var effectEmoji: String?
    public var captionAbove = false
    public var previewSize: String?
    public var isGIF = false
    public var quotePeer: Int64?
    public var quoteOffset: Int?
    public var viaBot: String?
    public var replyQuote: String?
    public var replyText: String?
    public var replyKind: String?
    /// 5.1: a bot's keyboard in place of the system one (the newest message carrying one decides).
    public var replyKeyboard: TGReplyKeyboard?

    /// What a bubble says: the text, or the caption of a photo or video.
    public var body: String { visual ? caption ?? "" : text }

    /// The web's media placeholder with «Show media in the chat» off («Foto», «Vídeo»), or nil.
    public var mediaLabel: String? {
        guard let kind, kind != "webpage", visual else { return nil }
        // 5.1: a GIF is called a GIF, as in Telegram (it said «Photo»).
        if kind == "gif" { return "GIF" }
        return kind == "video" || kind == "round" ? "Vídeo" : "Foto"
    }

    /// Edit rights travel with the message. An empty string is an editable empty caption.
    var editText: String?
    var editMedia: String?
    var editUntil: Double?
    var editFormats: [TGFormat]?
    var editEmoji: [TGDraftEmoji]?
    var stickerEffect = false
    public var editable: Bool {
        editText != nil && !service && forwarded == nil && !round
            && (editUntil.map { $0 > Date().timeIntervalSince1970 } ?? true)
    }
    var captionEditable: Bool { kind != nil && kind != "webpage" && editable }

    /// What a reply quote says about it: its text on one line, or its media.
    public var quote: String {
        if let poll { return (poll.quiz ? "? " : "≡ ") + poll.question }
        let line = body.split(whereSeparator: \.isWhitespace).joined(separator: " ")
        return line.isEmpty ? kind.map { "[\($0)]" } ?? "" : line
    }

    /// 5.1: the quote as the reader's language says it: a photo, a voice message or a sticker without words is
    /// named («Foto», «Mensaje de voz»…) instead of the core's «[photo]», «[voice]», «[sticker]». Reply quotes, the
    /// pinned bar and list, and search results.
    @available(iOS 17.0, *)
    @MainActor func quote(_ store: TGStore) -> String {
        let plain = quote
        guard poll == nil, body.isEmpty, let kind else { return plain }
        return Self.kindLabel(kind, round: round, voice: voice, performer: performer, title: title, filename: filename,
                              store) ?? plain
    }

    /// 5.1: its formatting as the composer holds it, so an edit starts from the message as it looks (an edit sent
    /// without it lost every bold word and link).
    var draftFormats: [TGDraftFormat] {
        let units = Array((editText ?? body).utf16)
        let known = Set(TGDraftFormat.styles.map(\.style)).union(["pre"])
        return (editFormats ?? formats).compactMap { format in
            guard format.start >= 0, format.start < format.end, format.end <= units.count, known.contains(format.style)
            else { return nil }
            return TGDraftFormat(start: format.start, end: format.end, style: format.style, argument: format.argument,
                                 text: String(decoding: units[format.start..<format.end], as: UTF16.self))
        }
    }

    /// 5.1: what a reply says of an original that is not loaded: the words it quoted, the original's words, or
    /// what it is («Foto», «Vídeo»…).
    @available(iOS 17.0, *)
    @MainActor func replyLine(_ store: TGStore) -> String? {
        if let replyQuote, !replyQuote.isEmpty { return replyQuote }
        if let replyText, !replyText.isEmpty { return replyText }
        return replyKind.flatMap { Self.kindLabel($0, round: false, voice: false, performer: nil, title: nil, filename: nil, store) }
    }

    @available(iOS 17.0, *)
    @MainActor private static func kindLabel(_ kind: String, round: Bool, voice: Bool, performer: String?, title: String?,
                                             filename: String?, _ store: TGStore) -> String? {
        switch kind {
        case _ where round: store.t("Video message")
        case _ where voice: store.t("Voice message")
        case "photo", "image": store.t("Foto")
        case "video": store.t("Vídeo")
        case "gif": "GIF"
        case "sticker": store.t("Stickers")
        case "audio":
            [performer, title].compactMap { $0 }.contains { !$0.isEmpty }
                ? [performer, title].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " – ") : store.t("Audio")
        case "file", "document": filename.flatMap { $0.isEmpty ? nil : $0 } ?? store.t("Archivo")
        case "contact": store.t("Contact")
        case "round": store.t("Video message")
        case "voice": store.t("Voice message")
        case "poll": store.t("Poll")
        default: nil
        }
    }

    public init(id: Int64) { self.id = id }

    init?(_ value: JSONValue?) {
        guard let value, let id = value["id"]?.int else { return nil }
        self.id = id
        sender = value["sender"]?.string ?? ""
        senderID = value["sender_id"]?.int
        color = value["color"]?.int.map { Int($0) }
        peerStyle = TGPeerStyle(value["peer_style"])
        if peerStyle.isEmpty { peerStyle = TGPeerStyle(color: color) }
        replyStyle = TGPeerStyle(value["reply_style"])
        replySender = value["reply_sender"]?.string
        webpage = TGLinkPreview(value["webpage"])
        text = value["text"]?.string ?? ""
        caption = value["caption"]?.string
        kind = value["kind"]?.string.flatMap { $0.isEmpty ? nil : $0 }
        visual = value["visual"]?.bool ?? false
        album = value["album"]?.string
        width = Int(value["w"]?.int ?? 0)
        height = Int(value["h"]?.int ?? 0)
        filename = value["filename"]?.string.flatMap { $0.isEmpty ? nil : $0 }
        stickerID = value["sticker_id"]?.string
        size = value["size"]?.int
        duration = value["duration"]?.int.map { Int($0) }
        voice = value["voice"]?.bool ?? false
        waveform = value["waveform"]?.array?.compactMap { $0.int.map { UInt8(clamping: max(0, min(31, $0))) } } ?? []
        mediaUnread = value["media_unread"]?.bool ?? false
        transcript = value["transcript"]?.string
        transcriptPending = value["transcript_pending"]?.bool ?? false
        title = value["title"]?.string.flatMap { $0.isEmpty ? nil : $0 }
        performer = value["performer"]?.string.flatMap { $0.isEmpty ? nil : $0 }
        time = value["time"]?.string ?? ""
        date = value["date"]?.double
        out = value["out"]?.bool ?? false
        read = value["read"]?.bool ?? true
        replyTo = value["reply_to"]?.int
        topicID = value["topic_id"]?.int
        service = value["service"]?.bool ?? false
        forwarded = value["forwarded"]?.bool == true ? "true" : value["forwarded"]?.string.flatMap { $0.isEmpty ? nil : $0 }
        edited = value["edited"]?.bool ?? false
        editedAt = value["edited_at"]?.double
        round = value["round"]?.bool ?? false
        protected = value["protected"]?.bool ?? false
        unseenReaction = value["unseen_reaction"]?.bool == true
        unseenMention = value["unseen_mention"]?.bool == true
        unseenVotes = value["unread_poll_votes"]?.bool == true
        savedTags = value["saved_tags"]?.array?.compactMap(\.string) ?? []
        legacyReactions = value["legacy_reactions"]?.bool == true
        reactions = value["reactions"]?.array?.compactMap { entry in
            guard let value = entry[0]?.string else { return nil }
            return TGReaction(value: value, count: Int(entry[1]?.int ?? 0), chosen: entry[2]?.bool ?? false)
        } ?? []
        poll = TGPoll(value["poll"])
        scheduled = value["scheduled"]?.double
        if scheduled != nil, let name = value["sender_name"]?.string, !name.isEmpty { sender = name }
        reminderPeriod = Int(value["repeat_period"]?.int ?? 0)
        reminderSilent = value["silent"]?.bool == true
        words = value["words"]?.string
        editText = value["edit_text"]?.string
        editMedia = value["edit_media"]?.string
        editUntil = value["edit_until"]?.double
        stickerEffect = value["sticker_effect"]?.bool == true
        if let editText, let special = value["edit_formats"] {
            editFormats = TGFormat.list(special)
            editEmoji = TGDraftEmoji.list(value["edit_custom"], text: editText)
        }
        whenOnline = value["when_online"]?.bool ?? false
        formats = TGFormat.list(value["formats"])
        if let spans = value["custom_spans"]?.array, !spans.isEmpty {
            emoji = TGDraftEmoji.list(.array(spans), text: body)
        } else {
            emoji = TGDraftEmoji.placed(value["custom_emojis"], in: body)
        }
        threadRoot = value["thread_root"]?.int
        comments = value["comments"]?.int.map { Int($0) }
        keyboard = TGBotKey.rows(value["keyboard"])
        func filled(_ key: String) -> String? { value[key]?.string.flatMap { $0.isEmpty ? nil : $0 } }
        forwardFrom = filled("forward_from")
        views = value["views"]?.int.map { Int($0) }
        postAuthor = filled("post_author")
        memberTag = filled("member_tag")
        effectID = filled("effect_id")
        effectEmoji = filled("effect_emoji")
        previewSize = filled("preview_size")
        captionAbove = value["caption_above"]?.bool == true
        isGIF = value["gif"]?.bool == true || kind == "gif"
        quotePeer = value["quote_peer"]?.int
        quoteOffset = value["quote_offset"]?.int.flatMap(Int.init(exactly:))
        viaBot = filled("via_username") ?? filled("via_bot")
        replyQuote = filled("reply_quote")
        replyText = filled("reply_text")
        replyKind = filled("reply_kind")
        replyKeyboard = TGReplyKeyboard(value["reply_keyboard"])
    }

    static func list(_ value: JSONValue?) -> [TGMessage] { value?.array?.compactMap { TGMessage($0) } ?? [] }

    /// A private incoming message or a channel post may carry the style on the peer alone.
    func authorStyle(in chat: TGChat) -> TGPeerStyle {
        if !peerStyle.isEmpty { return peerStyle }
        if let color { return TGPeerStyle(color: color) }
        if senderID == chat.id || (!out && senderID == nil && chat.kind != "group") { return chat.peerStyle }
        return TGPeerStyle()
    }

    /// Who wrote it: «Tú» for mine, the sender, or the chat's name in a private chat.
    @available(iOS 17.0, *)
    @MainActor
    public func who(_ store: TGStore, _ chat: TGChat) -> String {
        out ? store.t("Tú") : sender.isEmpty ? chat.name : sender
    }
}

/// 5.1: a bot's reply keyboard (core reply_keyboard): its rows of buttons, or the order to hide it, or to answer.
public struct TGReplyKeyboard: Hashable, Sendable {
    public var rows: [[TGBotKey]] = []
    public var hide = false
    public var forceReply = false
    public var singleUse = false
    /// 5.1: shown with the system keyboard too, instead of in its place.
    public var persistent = false
    public var placeholder: String?

    init?(_ value: JSONValue?) {
        guard let value, value.object != nil else { return nil }
        rows = TGBotKey.rows(value["rows"])
        hide = value["hide"]?.bool ?? false
        forceReply = value["force_reply"]?.bool ?? false
        singleUse = value["single_use"]?.bool ?? false
        persistent = value["persistent"]?.bool ?? false
        placeholder = value["placeholder"]?.string.flatMap { $0.isEmpty ? nil : $0 }
    }
}

/// Phase 3j: one of a bot's buttons under a message (core keyboard_json); `supported` is false for the ones
/// this app cannot do (the web leaves them disabled).
public struct TGBotKey: Hashable, Sendable, Identifiable {
    public var text: String
    public var kind: String
    public var row: Int
    public var column: Int
    public var signature: String
    public var supported: Bool
    public var id: String { "\(row)-\(column)" }

    static func rows(_ value: JSONValue?) -> [[TGBotKey]] {
        (value?.array ?? []).enumerated().compactMap { r, row in
            let keys = (row.array ?? []).enumerated().compactMap { c, key -> TGBotKey? in
                guard key.object != nil else { return nil }
                return TGBotKey(text: key["text"]?.string ?? "", kind: key["kind"]?.string ?? "",
                                row: Int(key["row"]?.int ?? Int64(r)), column: Int(key["column"]?.int ?? Int64(c)),
                                signature: key["signature"]?.string ?? "", supported: key["supported"]?.bool ?? false)
            }
            return keys.isEmpty ? nil : keys
        }
    }
}

/// Phase 3j: what a bot's button answered (core api_bot_button): a notice (in a window when `alert`),
/// words to copy, an address to open, a profile to open.
public struct TGBotAnswer: Sendable {
    public var notice: String?
    public var alert: Bool
    public var copy: String?
    public var url: String?
    public var profile: Int64?
}

/// Phase 3j: a channel post's comments, read in its discussion group (app.js loadComments): the channel
/// (`source`, named `channel`) and its `post`; `root` is the post's copy in the group, nil until the core answers.
public struct TGDiscussion: Hashable, Sendable {
    public var source: Int64
    public var post: Int64
    public var channel: String
    public var root: Int64?
}

/// A message on its way (the core's outbox): shown under the conversation until it arrives.
public struct TGPending: Identifiable, Hashable, Sendable {
    public var key: String
    public var text: String
    public var state: String
    public var error: String
    public var replyTo: Int64?
    /// It carries files (photos, a voice message…).
    public var files = false
    /// The forum topic (or the discussion) it goes to; nil in the chat itself.
    public var threadRoot: Int64?
    /// Phase 3g: its whole text (`text` is cut), and when it was written (seconds since 1970).
    public var full = ""
    public var created: Double?
    /// 5.1 (C3-M4): its files, with the size they are shown at, and how much of them went (0…100; -1 before it
    /// starts, while waiting and after a failure). core-api-5.1 §10.1.
    public var media: [TGPendingMedia] = []
    public var progress = -1
    public var senderID: Int64?
    public var senderName = ""
    public var id: String { key }
    public var failed: Bool { state == "failed" }
    /// The pictures and videos drawn at their final size (a voice message or a file keeps its line).
    public var visualMedia: [TGPendingMedia] { media.filter { ["photo", "video", "round"].contains($0.kind) } }
    /// Waiting or failed: it can be sent again, changed or taken back (app.js drawOutbox).
    public var settled: Bool { state != "sending" }

    /// The outbox as the core sends it (`{items: […]}`, or the items alone), for one thread of the chat.
    static func list(_ value: JSONValue?, thread: Int64? = nil) -> [TGPending] {
        (value?["items"]?.array ?? value?.array ?? []).map { item in
            TGPending(key: item["key"]?.string ?? "", text: item["text"]?.string ?? "", state: item["state"]?.string ?? "",
                      error: item["error"]?.string ?? "", replyTo: item["reply_to"]?.int, files: item["files"]?.bool ?? false,
                      threadRoot: item["thread_root"]?.int, full: item["full"]?.string ?? item["text"]?.string ?? "",
                      created: item["created"]?.double,
                      media: item["media"]?.array?.compactMap(TGPendingMedia.init) ?? [],
                      progress: Int(item["progress"]?.int ?? -1), senderID: item["sender_id"]?.int,
                      senderName: item["sender_name"]?.string ?? "")
        }
        .filter { $0.threadRoot == thread }
    }
}

/// 5.1 (C3-M4): one file of a message on its way: its staged key (shown with /staged), what it is and its size as shown.
public struct TGPendingMedia: Hashable, Sendable {
    public var key: String
    public var kind: String
    public var width: Int
    public var height: Int

    init?(_ value: JSONValue) {
        guard let key = value["key"]?.string, !key.isEmpty else { return nil }
        self.key = key
        kind = value["kind"]?.string ?? "file"
        width = Int(value["w"]?.int ?? 0)
        height = Int(value["h"]?.int ?? 0)
    }

    /// Width over height, as the sent picture will be drawn (1:4…4:1); square when unknown.
    var ratio: CGFloat {
        guard width > 0, height > 0 else { return 1 }
        return min(4, max(0.25, CGFloat(width) / CGFloat(height)))
    }
}

/// A file waiting to go with the next message: staged in the core by its key (app.js state.attachments).
public struct TGAttachment: Identifiable, Hashable, Sendable {
    public var key: String
    public var name: String
    public var size: Int64
    public var id: String { key }

    /// A picture Telegram can send as a photo, so «Photo quality» applies (app.js isPhotoAttachment).
    var captionMedia: Bool {
        isPhoto || ["mp4", "mov", "m4v", "gif"].contains((name as NSString).pathExtension.lowercased())
    }

    public var isPhoto: Bool {
        ["jpg", "jpeg", "png", "webp"].contains((name as NSString).pathExtension.lowercased())
    }

    init?(_ value: JSONValue?) {
        guard let key = value?["key"]?.string, !key.isEmpty else { return nil }
        self.key = key
        name = value?["name"]?.string ?? key
        size = value?["size"]?.int ?? 0
    }

    static func list(_ value: JSONValue?) -> [TGAttachment] { value?.array?.compactMap { TGAttachment($0) } ?? [] }

    /// The choices of «Photo quality» and their names (app.js PHOTO_QUALITY_CHOICES).
    public static let qualities = [("sd", "SD · Standard"), ("hd", "HD · High quality"), ("original", "Original as file")]
}

/// One line of the conversation, newest first (the list is drawn from the composer up).
/// Phase 3l: a message as the chat's automatic translation says it (Core.display_translation). An empty
/// `text` means there is none: the message shows as it is.
public struct TGTranslation: Hashable, Sendable {
    public var text: String
    public var formats: [TGFormat] = []

    /// Asked for and none came back: the message shows as it is (and is not asked for again).
    static let empty = TGTranslation(text: "")

    init(text: String, formats: [TGFormat] = []) {
        self.text = text
        self.formats = formats
    }

    init?(_ value: JSONValue?) {
        guard let value, value.object != nil else { return nil }
        text = value["text"]?.string ?? ""
        formats = TGFormat.list(value["formats"])
    }

    /// `translated`: each message's translation by its id.
    static func map(_ value: JSONValue?) -> [Int64: TGTranslation] {
        var result: [Int64: TGTranslation] = [:]
        for (key, item) in value?.object ?? [:] {
            if let id = Int64(key), let found = TGTranslation(item) { result[id] = found }
        }
        return result
    }
}

public enum TGChatLine: Identifiable, Hashable, Sendable {
    case message(TGMessage)
    case pending(TGPending)
    public var id: String {
        switch self {
        case .message(let message): "m\(message.id)"
        case .pending(let pending): "p\(pending.key)"
        }
    }
}

/// Oldest first, as drawn. Keep both value-semantic buffers; SwiftUI asks for all the IDs but
/// only the visible rows should have to copy a (large) TGMessage into a TGChatLine.
struct TGChatRows: RandomAccessCollection {
    /// 5.1: a row's identity without building a string: the list reads every row's id on each change (typing, a
    /// status, an upload), and «m123» strings were one allocation per row and per change.
    enum Key: Hashable, Sendable {
        case message(Int64)
        case pending(String)

        var isPending: Bool { if case .pending = self { true } else { false } }
    }

    struct Row: Identifiable {
        let id: Key
        /// The message's index (an album's first), or `messages.count` plus the pending one's.
        let index: Int
    }
    let messages: [TGMessage]
    let pending: [TGPending]
    /// 4.3: the messages that get a row. An album is one row, its first message's, as Telegram draws it.
    private let shown: [Int]
    var startIndex: Int { 0 }
    var endIndex: Int { shown.count + pending.count }

    init(messages: [TGMessage], pending: [TGPending]) {
        self.messages = messages
        self.pending = pending
        var shown: [Int] = []
        shown.reserveCapacity(messages.count)
        for index in messages.indices {
            if index > 0, let album = messages[index].album, messages[index - 1].album == album { continue }
            shown.append(index)
        }
        self.shown = shown
    }

    // Pages stay in strictly increasing ID order, even after jumping to a result.
    static func lowerBound(_ messages: [TGMessage], _ id: Int64) -> Int {
        var lower = 0, upper = messages.count
        while lower < upper {
            let mid = lower + (upper - lower) / 2
            if messages[mid].id < id { lower = mid + 1 } else { upper = mid }
        }
        return lower
    }

    subscript(position: Int) -> Row {
        if position < shown.count {
            let index = shown[position]
            return Row(id: .message(messages[index].id), index: index)
        }
        let index = position - shown.count
        return Row(id: .pending(pending[index].key), index: messages.count + index)
    }

    func line(_ row: Row) -> TGChatLine {
        guard row.index < messages.count else { return .pending(pending[row.index - messages.count]) }
        var message = messages[row.index]
        if let album = message.album {
            var end = row.index + 1
            while end < messages.count, messages[end].album == album { end += 1 }
            if end - row.index > 1 { message.albumItems = Array(messages[row.index..<end]) }
        }
        return .message(message)
    }

    /// 5.1: the moment a row's message was written (a pending one's, when it was sent from here).
    func seconds(_ index: Int) -> Double? {
        index < messages.count ? messages[index].date : pending[index - messages.count].created
    }

    /// 5.1: when a row is the first of its day, that day: the list draws «Hoy», «Ayer» or the date above it. The first
    /// loaded row only once the chat's beginning is loaded, so a page landing above it does not take its date away.
    func dayStart(_ row: Row, fromStart: Bool) -> Double? {
        guard let seconds = seconds(row.index) else { return nil }
        guard row.index > 0 else { return fromStart ? seconds : nil }
        guard let previous = self.seconds(row.index - 1) else { return nil }
        let same = Calendar.current.isDate(Date(timeIntervalSince1970: previous), inSameDayAs: Date(timeIntervalSince1970: seconds))
        return same ? nil : seconds
    }

    /// 5.1: whether a message's row begins and ends a run of messages by the same author, a few minutes apart and on
    /// the same day (an album counts as one). Moderno names the author once per run and joins its bubbles.
    func run(_ id: Int64, tails: Bool = false, saved: Bool = false, unread: Int64? = nil) -> (top: Bool, bottom: Bool) {
        var start = Self.lowerBound(messages, id)
        guard start < messages.count, messages[start].id == id else { return (true, true) }
        let album = messages[start].album
        while start > 0, let album, messages[start - 1].album == album { start -= 1 }
        var end = start
        while end + 1 < messages.count, let album, messages[end + 1].album == album { end += 1 }
        let divider = tails ? unread.map { rowID($0) } : nil
        let top = start == 0 || divider == .message(messages[start].id)
            || !Self.joined(messages[start - 1], messages[start], tails: tails, saved: saved)
        // One's own message on its way joins the last one sent.
        let bottom: Bool
        if end + 1 < messages.count {
            bottom = divider == .message(messages[end + 1].id)
                || !Self.joined(messages[end], messages[end + 1], tails: tails, saved: saved)
        } else if tails, let next = pending.first {
            bottom = !Self.joinsPending(messages[end], next, saved: saved)
        } else {
            bottom = !(messages[end].out && !messages[end].service && !pending.isEmpty)
        }
        return (top, bottom)
    }

    /// The existing grouping remains unchanged until tails are requested.
    /// Telegram joins stickers semantically, but round video and service rows
    /// break the run. Inline controls under the previous bubble also end it.
    static func joined(_ before: TGMessage, _ after: TGMessage, tails: Bool = false, saved: Bool = false) -> Bool {
        guard !before.service, !after.service, before.out == after.out, before.senderID == after.senderID else { return false }
        if tails {
            guard groupable(before), groupable(after), before.keyboard.isEmpty,
                  !saved || (before.forwardFrom == after.forwardFrom && before.forwarded == after.forwarded),
                  before.postAuthor == after.postAuthor,
                  before.senderID != nil || before.sender == after.sender else { return false }
            return adjacent(before.date, after.date)
        }
        guard let first = before.date, let second = after.date else { return true }
        return second - first < 300
            && Calendar.current.isDate(Date(timeIntervalSince1970: first), inSameDayAs: Date(timeIntervalSince1970: second))
    }

    private static func groupable(_ item: TGMessage) -> Bool {
        !item.service && !item.round && item.kind != "round" && item.kind != "expired"
    }

    private static func adjacent(_ a: Double?, _ b: Double?) -> Bool {
        guard let a, let b, a > 0, b > 0 else { return false }
        return abs(b - a) < 600
            && Calendar.current.isDate(Date(timeIntervalSince1970: a), inSameDayAs: Date(timeIntervalSince1970: b))
    }

    private static func joinsPending(_ sent: TGMessage, _ next: TGPending, saved: Bool) -> Bool {
        guard sent.out, groupable(sent), sent.keyboard.isEmpty, !saved || sent.forwarded == nil,
              next.senderID == nil || next.senderID == sent.senderID,
              !next.media.contains(where: { $0.kind == "round" }) else { return false }
        return adjacent(sent.date, next.created)
    }

    func pendingRun(_ item: TGPending, saved: Bool = false) -> (top: Bool, bottom: Bool) {
        guard let index = pending.firstIndex(where: { $0.key == item.key }) else { return (true, true) }
        func connected(_ other: TGPending) -> Bool {
            item.senderID == other.senderID && !item.media.contains(where: { $0.kind == "round" })
                && !other.media.contains(where: { $0.kind == "round" }) && Self.adjacent(item.created, other.created)
        }
        let top = index > 0 ? !connected(pending[index - 1]) : !(messages.last.map { Self.joinsPending($0, item, saved: saved) } ?? false)
        return (top, index + 1 == pending.count || !connected(pending[index + 1]))
    }

    /// The row a message is drawn in: a photo of an album is in its album's row.
    func rowID(_ id: Int64) -> Key {
        var index = Self.lowerBound(messages, id)
        guard index < messages.count, messages[index].id == id else { return .message(id) }
        while index > 0, let album = messages[index].album, messages[index - 1].album == album { index -= 1 }
        return .message(messages[index].id)
    }
}

extension TGChat {
    /// «Eliminar para todos» where Telegram allows it (app.js deleteChoices).
    func deletesForEveryone(_ message: TGMessage) -> Bool {
        ["user", "bot", "secret"].contains(kind) || (["group", "channel"].contains(kind) && (message.out || deleteReceived))
    }

    /// «Eliminar» (for me) where there is a copy of one's own (not in channels).
    var deletesForMe: Bool { deleteLocal && kind != "channel" }

    /// «Reenviar» and «Save to Saved Messages»: not from a secret chat, nor what its author protected.
    func forwards(_ messages: [TGMessage]) -> Bool {
        kind != "secret" && !protected && !messages.isEmpty && !messages.contains { $0.protected || $0.service }
    }
}

extension TGMessage {
    /// 4.3: an album's text, shown under its photos (Telegram: the first photo with a caption, else the first).
    var albumCarrier: TGMessage { albumItems.first { !$0.body.isEmpty } ?? albumItems.first ?? self }
    /// Where the album's reactions are: the photo that already has some, else the carrier.
    var albumReactor: TGMessage { albumItems.first { !$0.reactions.isEmpty } ?? albumCarrier }
    /// The messages an action on the whole album covers (one for an ordinary message).
    var albumIDs: [Int64] { albumItems.isEmpty ? [id] : albumItems.map(\.id) }
    /// An album of photos and videos, drawn as a grid; an album of files is drawn as their list.
    var visualAlbum: Bool { albumItems.count > 1 && albumItems.allSatisfy(\.visual) }

    /// One detector for every message: building it is far dearer than a match, and the menus ask per row.
    private static let linkDetector = try? NSDataDetector(types: NSTextCheckingResult.CheckingType.link.rawValue)

    /// The first link in what it says, for «Open link» and «Copy link».
    public var link: URL? {
        guard !body.isEmpty, let detector = Self.linkDetector else { return nil }
        let found = detector.firstMatch(in: body, range: NSRange(body.startIndex..., in: body))?.url
        return found.flatMap { ["http", "https", "tg"].contains($0.scheme?.lowercased() ?? "") ? $0 : nil }
    }
}

/// Owned by one navigation visit. It survives the live model switching to a
/// forwarded origin, but is never looked up by peer on a fresh normal visit.
@MainActor
final class TGPreviewVisit {
    let peer: Int64
    let owner: String
    let revision: Int
    var active = true

    init(peer: Int64, owner: String, revision: Int) {
        self.peer = peer
        self.owner = owner
        self.revision = revision
    }
}

@available(iOS 17.0, *)
@MainActor
public final class TGConversation: ObservableObject {
    unowned let store: TGStore

    /// The open chat; nil when none is.
    @Published public private(set) var peer: Int64?
    @Published public private(set) var account: String?
    /// 5.1.1: a tap on «Reenviado de X» is being answered (a second tap waits for it).
    private var forwardOpening = false
    /// The forum topic whose messages these are; nil in an ordinary chat.
    @Published public private(set) var topic: TGForumTopic?
    /// The topic is gone (deleted while it was open): nothing can be written to it.
    @Published public private(set) var topicGone = false
    /// Phase 3j: the channel post whose comments these are (`peer` is then its discussion group).
    @Published public private(set) var discussion: TGDiscussion?
    /// Oldest first, as the core keeps them.
    @Published public private(set) var messages: [TGMessage] = [] { didSet { cachedRows = nil } }
    /// Only a live page (including an explicitly empty page) confirms an empty chat.
    @Published private(set) var historyReady = false
    enum FirstPage { case ready, waiting, retry }
    @Published private(set) var firstPageFailed = false
    @Published private(set) var firstPage: FirstPage = .ready
    private var openingRevision = 0
    @Published public private(set) var loading = false
    /// 4.3: «Vista previa» from the chat list: the chat is open without marking anything as read
    /// (the core's `open` with `read: false`) until «Mark as read» or the next normal opening.
    @Published public private(set) var preview = false
    /// The chat the next `open` shows as a preview; the list sets it right before going to the chat.
    private var nextPreview: TGPreviewVisit?
    private var activePreview: TGPreviewVisit?
    public var previewNext: Int64? {
        get {
            guard let nextPreview, nextPreview.active, !store.locked,
                  nextPreview.owner == store.account, nextPreview.revision == store.revision else { return nil }
            return nextPreview.peer
        }
        set {
            guard let newValue, let account = store.account, !store.locked else { nextPreview = nil; return }
            nextPreview = TGPreviewVisit(peer: newValue, owner: account, revision: store.revision)
        }
    }
    /// 4.3: the chat whose «Scheduled messages» rise once it is open (its menu in the chat list).
    public var scheduledNext: Int64?
    /// How long after opening the chat its scheduled messages rise, once the screen has come in.
    private static let scheduledDelay: UInt64 = 450_000_000
    // Only the history edge and list need the in-flight flag. Publishing it on the whole
    // conversation also rebuilt both bars and the editor on each wheel-driven page.
    @Observable fileprivate final class Paging { var older = false }
    private let paging = Paging()
    public private(set) var loadingOlder: Bool {
        get { paging.older }
        set { paging.older = newValue }
    }
    /// 5.1: something was sent from this screen just now: its message takes the reader down to it. Only that: a
    /// message of the reader's sent from another device, or a scheduled one going out, pulled them down while they
    /// read the history. The list clears it once it went down.
    public var justSent = false
    /// 5.1: how many times in a row the earlier page could not be fetched (offline, a timeout); 0 after one came.
    /// The list retries while its top is in view and offers «Reintentar» after a few (it spun forever).
    @Published public private(set) var olderFailures = 0
    /// 5.1: the next page after the newest loaded message, asked for at the bottom of an old stretch (after going to
    /// a reply, a pin or a search result), so the reader reads on instead of jumping to the newest.
    @Published public private(set) var loadingNewer = false
    private var receivedWhilePaging = false
    /// 5.1: the reader is away from the newest message (the list says so); a newest page that does not meet the
    /// loaded ones then leaves them in place instead of a hole.
    public var readingHistory = false

    /// A width change can move this conversation to another navigation stack.
    /// Keep a point in the message, never a pixel offset or a reference to the old view.
    struct ReadingPoint: Equatable {
        let id: Int64? // nil means the reader was following the latest message.
        let fraction: CGFloat
        let screen: CGFloat
        let width: CGFloat
        let focus: Int

        static func capture(_ id: Int64, frame: CGRect, viewport: CGRect, width: CGFloat, focus: Int) -> Self? {
            guard viewport.height > 0, frame.height > 0, viewport.intersects(frame) else { return nil }
            let y = min(frame.maxY, max(frame.minY, viewport.midY))
            return Self(id: id, fraction: (y - frame.minY) / frame.height,
                        screen: (y - viewport.minY) / viewport.height, width: width, focus: focus)
        }

        func offset(frame: CGRect, viewport: CGRect, current: CGFloat, minimum: CGFloat, maximum: CGFloat) -> CGFloat {
            let delta = frame.minY + frame.height * fraction - viewport.minY - viewport.height * screen
            return max(minimum, min(maximum, current + delta))
        }
    }
    var readingPoint: ReadingPoint?
    var readingSession: UUID { composeSession }

    // SwiftUI can replace the composer while the first page is being drawn.
    // Share only the read for this opening, never the action that saves an author.
    private var authorRead: (id: UUID, revision: Int, topic: Int64?, started: TimeInterval, task: Task<JSONValue, Error>)?

    func invalidateAuthors() {
        authorRead?.task.cancel()
        authorRead = nil
    }

    func availableAuthors() async throws -> JSONValue {
        guard let peer, let account, current(peer, account), canReply, !preview, !store.locked,
              discussion == nil, editing == nil else { throw CancellationError() }
        let now = ProcessInfo.processInfo.systemUptime
        let topic = self.topic?.id
        if let prior = authorRead, prior.revision == store.revision, prior.topic == topic,
           now - prior.started < 2 { return try await prior.task.value }
        let client = api.bound(to: account), id = UUID()
        let read = Task {
            try Task.checkCancellation()
            return try await client.telegramPanel(account: .string(account), page: .string("identity"),
                peer: .number(Double(peer)), topicId: topic.map { .number(Double($0)) }, args: .object(["picker": true]))
        }
        authorRead = (id, store.revision, topic, now, read)
        do { return try await read.value }
        catch {
            if authorRead?.id == id { authorRead = nil }
            throw error
        }
    }

    @Published public private(set) var newerFailures = 0
    /// No earlier messages to ask for.
    @Published public private(set) var reachedStart = false
    @Published public private(set) var pending: [TGPending] = [] { didSet { cachedRows = nil } }
    /// 4.0.2: messages that left the outbox because Telegram took them, still drawn until Telegram's copy
    /// arrives, so the chat swaps one for the other instead of shrinking and growing again (a bounce on send).
    private var lingering: [String] = []
    private var receivedOutbox = false
    private var receivedDraft = false
    private var receivedProtection = false
    @Published private(set) var unsupportedDraft = false
    /// The header's line under the name («online», «last seen…», «3 members»).
    @Published public private(set) var status = "" { didSet { if !status.isEmpty { statusPending = false } } }
    /// 5.1 (C3-12): the header keeps a line for the status only while it may still come: until the first page and
    /// a moment after it. A chat whose status never comes (a failed header, a deleted account) lets its title settle
    /// instead of staying off centre for the whole visit.
    @Published public private(set) var statusPending = true
    private var statusWait: Task<Void, Never>?
    private var realHeader = false

    private func settleStatusSoon() {
        guard statusPending, status.isEmpty else { return }
        statusWait?.cancel()
        statusWait = Task { [weak self] in
            try? await Task.sleep(for: .seconds(1.5))
            guard !Task.isCancelled, let self, self.status.isEmpty else { return }
            self.statusPending = false
        }
    }
    /// 5.0.1: a group or channel the account is not in: «Join» takes the composer's place.
    @Published public private(set) var canJoin = false
    @Published public private(set) var joining = false
    /// 5.1: nil while one can write here; otherwise why not, as a translation key («» when Telegram gave none): a
    /// channel one only reads, a group that does not let anyone write, a member the admins restricted (the composer
    /// was there and the message failed).
    @Published public private(set) var sendBlocked: String?
    /// 5.1: the first message not read yet when the chat opened (the list draws «Unread messages» above it and opens
    /// there), and whether the list already placed it.
    @Published public private(set) var firstUnread: Int64?
    public var unreadPlaced = false

    /// 5.1: whether a reply can be written here: the menu, the swipe and the screen reader offer «Responder» only then
    /// (it left a reply nobody could see, sent with the next message once writing was possible).
    public var canReply: Bool { canWrite && !canJoin && sendBlocked == nil }

    /// 5.1: the message being answered as it was when the reply began, for when its page is no longer loaded (a
    /// jump, «Bajar», a draft from another device): the bar and its × stay, or the reply went with the next message
    /// unseen.
    private var replyShown: TGMessage?

    @available(iOS 17.0, *)
    @MainActor
    public func replyTarget(_ store: TGStore) -> TGMessage? {
        if let editing { return message(editing) ?? editingOriginal }
        guard let replyTo else { return nil }
        if let loaded = message(replyTo) { return loaded }
        if let replyShown, replyShown.id == replyTo { return replyShown }
        var placeholder = TGMessage(id: replyTo)
        placeholder.sender = store.t("Responder")
        return placeholder
    }

    /// 5.1: where the reader was when they went to the message a reply answers: «Bajar» brings them back there
    /// first, as Telegram does.
    @Published public var returnTo: [Int64] = []

    /// 5.1: one of one's own messages is on its way: the list goes down to it (sends from the composer, the sheets,
    /// voice and video messages).
    public func noteSent() {
        justSent = true
        startSlowMode()
    }

    // MARK: 5.1: a bot's reply keyboard (A17) and slow mode

    /// The newest loaded message with a reply keyboard decides it (core-api-5.1 §1.2): its buttons, unless it hides
    /// them, asks for an answer instead, or was used once and is single use.
    public var botKeyboard: (message: TGMessage, keyboard: TGReplyKeyboard)? {
        guard topic == nil, discussion == nil, let message = messages.last(where: { $0.replyKeyboard != nil }),
              let keyboard = message.replyKeyboard, !keyboard.hide, !keyboard.forceReply, !keyboard.rows.isEmpty,
              !spentKeyboards.contains(message.id) else { return nil }
        return (message, keyboard)
    }

    /// The bot's message that asks for an answer (`force_reply`): the composer answers it.
    public var forceReplyTo: Int64? {
        guard let message = messages.last(where: { $0.replyKeyboard != nil }), message.replyKeyboard?.forceReply == true
        else { return nil }
        return message.id
    }

    /// The bot's keys in place of the system keyboard, or put away by the reader.
    @Published public var botKeysShown = true
    /// 5.1 (C3-17): the texts whose spoilers the reader showed, for this visit (not published: only the text that
    /// showed them changes).
    public var revealedSpoilers = Set<Int>()
    @Published public private(set) var spentKeyboards = Set<Int64>()

    /// A key of the reply keyboard: the core sends its words as an answer to the bot (or does what the key does).
    public func pressReplyKey(_ message: TGMessage, _ key: TGBotKey) async -> TGBotAnswer? {
        if message.replyKeyboard?.singleUse == true { spentKeyboards.insert(message.id) }
        if key.kind == "text" { noteSent() }
        return await pressButton(message, key)
    }

    /// 5.1 (B16): someone else's voice or round message started playing: its dot goes at once, and the core tells
    /// Telegram (which also stops it counting as an unread mention); the core's `edit` confirms it.
    public func played(_ track: (peer: Int64, message: Int64)) {
        guard let peer, peer == track.peer, let index = messages.firstIndex(where: { $0.id == track.message }),
              messages[index].mediaUnread, !messages[index].out else { return }
        messages[index].mediaUnread = false
        let account = self.account, session = composeSession
        Task {
            guard let result = try? await api.played(peer: Self.number(peer), id: Self.number(track.message),
                                                     account: account.map(JSONValue.string)),
                  let count = result["mention_count"]?.int, count >= 0, current(peer, account), session == composeSession else { return }
            if let topicID = topic?.id {
                topic?.mentions = Int(count)
                store.forums.mentionCount(Int(count), for: peer, topic: topicID)
            } else { store.chats.mentionCount(Int(count), for: peer) }
            if var item = message(track.message), item.unseenMention {
                item.unseenMention = false
                replace(item)
            }
        }
    }

    /// Seconds between messages here (0 when off, or for its admins), and until when the next one is refused.
    @Published public private(set) var slowMode = 0
    @Published public private(set) var slowUntil: Double = 0

    /// What is left of slow mode's wait, in whole seconds; 0 when a message can go now.
    public func slowLeft(at now: Date = Date()) -> Int {
        max(0, Int((slowUntil - now.timeIntervalSince1970).rounded(.up)))
    }

    private func startSlowMode() {
        guard slowMode > 0 else { return }
        slowUntil = Date().timeIntervalSince1970 + Double(slowMode)
    }

    /// 5.1: `can_send` and `send_restriction` of the open answer and the header.
    private func adoptSending(_ data: JSONValue) {
        if topic == nil, let seconds = data["slow_mode"]?.int {
            let wait = Int(max(0, seconds))
            if wait != slowMode { slowMode = wait }
            if wait == 0 { if slowUntil != 0 { slowUntil = 0 } }
            else if let until = data["slow_mode_until"]?.double, until != slowUntil { slowUntil = until }
        }
        guard topic == nil, discussion == nil, let can = data["can_send"]?.bool else { return }
        let next: String? = can ? nil : data["send_restriction"]?.string ?? ""
        if next != sendBlocked { withAnimation(store.theme.spring) { sendBlocked = next } }
    }

    /// 5.1: where reading stopped, from the open answer or the first history after it (once).
    private func adoptUnread(_ data: JSONValue) {
        guard topic == nil, discussion == nil, !unreadPlaced else { return }
        if data["unread_above"]?.bool == true, firstUnread == nil {
            openAtUnread()
            return
        }
        guard let id = data["first_unread"]?.int, firstUnread != id else { return }
        firstUnread = id
    }

    /// 5.1 (A2): the unread messages begin before the first page (a long unread stretch): the page where reading
    /// stopped takes its place, its newer messages come with `newer` as the reader goes down (core-api-5.1 §2, §4).
    private var unreadAsked = false

    private func openAtUnread() {
        guard !unreadAsked, let peer else { return }
        unreadAsked = true
        let account = self.account, session = composeSession, request = navigationRequest
        Task { [weak self] in
            guard let self, session == self.composeSession, request == self.navigationRequest,
                  let page = try? await self.api.unread(peer: Self.number(peer), account: account.map(JSONValue.string)),
                  !Task.isCancelled, session == self.composeSession, request == self.navigationRequest,
                  self.current(peer, account), self.topic == nil, self.discussion == nil, !self.unreadPlaced, self.focus == nil
            else { return }
            let rows = Self.ordered(TGMessage.list(page["messages"]))
            guard let first = page["first_unread"]?.int, rows.contains(where: { $0.id == first }) else { return }
            self.messages = rows
            self.snapshotOnly = []
            self.snapshotShown = []
            self.reachedStart = false
            self.olderFailures = 0
            self.newerFailures = 0
            self.detached = page["more"]?.bool == true
            self.adoptTranslation(page)
            self.translatePending()
            self.firstUnread = first
        }
    }
    /// The draft as the core keeps it: the composer starts from it. No view draws it, so saving it after
    /// a pause in typing does not redraw the chat.
    public private(set) var draft = ""
    public private(set) var draftReply: Int64?
    /// The message the next one answers, and the one being edited.
    @Published public private(set) var replyTo: Int64?
    @Published public private(set) var editing: Int64?
    /// 4.3: the message for later being edited in the input bar (``editing`` is its number), as in Telegram:
    /// words, formatting, emoji and a new photo, video or file, never a voice message.
    @Published public private(set) var scheduledEditing: TGMessage?
    /// What was attached for the draft when the edit began, back in the bar when it ends.
    private var attachmentsBeforeEdit: [TGAttachment] = []
    private var qualityBeforeEdit = "sd"
    private var editingOriginal: TGMessage?
    private var editSession = UUID()
    var editMedia: String? { editsSent ? editingOriginal?.editMedia : "all" }
    public var composesAttachments: Bool { editMedia != nil }
    public var editsSent: Bool { editing != nil && scheduledEditing == nil }
    /// The composer's text; `composerRevision` changes when it is replaced from here.
    /// 4.0.1: a key typed changed it and redrew the whole chat (every message) once per key. Now it only
    /// tells the screen when what the screen draws from it changes: whether there is something to send
    /// (send or audio button, format bar) and the formatted preview, which follows the words.
    public private(set) var composerText: String {
        get { typedText }
        set {
            guard newValue != typedText else { return }
            if Self.blank(newValue) != Self.blank(typedText) || !composerFormats.isEmpty { objectWillChange.send() }
            typedText = newValue
        }
    }
    private var typedText = ""
    private static func blank(_ text: String) -> Bool { text.allSatisfy(\.isWhitespace) }
    @Published public private(set) var composerRevision = 0
    /// Phase 3h: the custom emoji in the composer's text, and those of the draft the core keeps.
    @Published public private(set) var composerEmoji: [TGDraftEmoji] = []
    private var draftEmoji: [TGDraftEmoji] = []
    /// Phase 3i: the composer's formatting, and that of the draft the core keeps.
    @Published public private(set) var composerFormats: [TGDraftFormat] = []
    private var draftFormats: [TGDraftFormat] = []
    /// Changes when something put in the composer from a sheet wants the keyboard back, and (5.1) when a reply or an
    /// edit is started: one restored with the draft as a chat opens leaves the keyboard down, as Telegram does.
    @Published public private(set) var composerFocus = 0
    /// The reactions offered in the message menu.
    @Published public private(set) var reactionChoices = ["👍", "❤️", "😂", "😮", "😢", "🙏", "🔥"]
    private(set) var doubleTapReaction = "👍"
    /// The messages chosen with «Select»; nil while not selecting (app.js state.selection).
    @Published public private(set) var selection: Set<Int64>?
    /// 5.1: «Eliminar» chosen in a message's menu, waiting for its question (for me, for everyone or neither), as
    /// deleting chosen messages already asked. It deleted at once, with no way back.
    @Published var deleteAsk: TGDeleteAsk?
    /// The chat's pinned messages, the latest first (app.js loadPinned).
    @Published public private(set) var pinned: [TGMessage] = []
    /// The message to bring into view; `focusRevision` changes each time one is asked for.
    @Published public private(set) var focus: Int64?
    @Published public private(set) var focusRevision = 0
    /// Showing the messages around one that was gone to, not the newest ones (app.js jumpTo).
    // Live events can append a much newer id while reading an older page.
    // Only advance the cursor through pages actually read from the service.
    private(set) var newerAfter: Int64?
    private var navigationRequest = 0
    @Published public private(set) var detached = false {
        didSet { newerAfter = detached ? messages.last?.id : nil }
    }
    /// The files that go with the next message (ten at most), how many are still on their way to the
    /// core, and how its photos are sent: sd, hd or original.
    @Published public private(set) var attachments: [TGAttachment] = []
    @Published public private(set) var uploading = 0
    @Published public private(set) var photoQuality = "sd"
    @Published var captionAbove = false
    var offersCaptionPosition: Bool {
        editing == nil && photoQuality != "original" && !attachments.isEmpty && attachments.allSatisfy(\.captionMedia)
    }
    /// Phase 3f: the article being read whole, over the chat.
    @Published public var reading: TGMessage?
    /// Phase 3g: the sheet a message's menu or the outbox raised over the chat.
    @Published public var tool: TGMessageTool?
    /// Phase 3l: the language the chat is translated into automatically (nil: it is not), each message's
    /// translation so far by id, and the ones shown in their own words again («Mostrar original»).
    @Published public private(set) var translatingTo: String?
    @Published public private(set) var translated: [Int64: TGTranslation] = [:]
    @Published public private(set) var originals: Set<Int64> = []
    /// The batch of messages being translated (one at a time), started a moment after what asked for it.
    private var translating: Task<Void, Never>?
    private var translationScope = TGTranslationTarget.Scope.all
    private var scopeChanges: AnyCancellable?

    private var loadTask: Task<Void, Never>?
    private var cacheRecovery: Task<Void, Never>?
    /// The newest messages of the chats closed lately (by account and peer, the most recent last): a chat opened
    /// again shows them at once instead of «Cargando…» during the whole push, until its first page replaces them.
    /// Only in memory, only plain chats (never a topic or a post's comments).
    private var snapshots: [String: [TGMessage]] = [:]
    /// 5.1: the pinned messages kept with each snapshot: the bar is there from the first frame instead of pushing
    /// the list down once the first page came.
    private var snapshotPins: [String: [TGMessage]] = [:]
    /// 5.1: and the header's status line («en línea», «12 miembros»), so it is there during the push instead of
    /// coming a moment later and moving the title up.
    private var snapshotStatus: [String: String] = [:]
    /// 5.1: the reactions the message menu offers at its top, per chat (by account and peer), as last answered.
    /// The menu shows them at once and changes only if the chat's answer differs (it reshuffled on every opening).
    private var quickByChat: [String: [String]] = [:]
    /// The account the offered reactions (`reactionChoices`) belong to: they stay from one chat to the next.
    private var choicesAccount: String?
    private var snapshotOrder: [String] = []
    private static let snapshotMessages = 60
    private static let snapshotChats = 8
    /// The messages on screen that only the snapshot brought: the first page takes their place. A live event
    /// for one of them makes it a message of this opening.
    private var snapshotOnly: Set<Int64> = []
    /// Every message the snapshot brought, edited meanwhile or not.
    private var snapshotShown: Set<Int64> = []
    /// The pinned messages that came before the first page: they come with it, so the bar does not push the
    /// list down a moment after it.
    private var earlyPinned: [TGMessage]?
    // The core clears its active peer on close. A rapid reopen must follow
    // that peer's final draft and close, without delaying unrelated opens.
    private var closing: [Int64: (session: UUID, task: Task<Void, Never>)] = [:]
    // Final draft writes can outlive the chat when the local server is down.
    // Retain just the payload, in memory, for this unlocked account and thread.
    private struct DraftKey: Hashable {
        let account: String
        let peer: Int64
        let root: Int64?
    }

    private struct ClosingDraft {
        let id = UUID()
        let key: DraftKey
        let revision: Int
        let text: String
        let reply: Int64?
        let files: [String]
        let quality: String
        let custom: JSONValue
        let formats: JSONValue

        /// The draft endpoint is idempotent. A rejected request must never be replayed.
        func needsRetry(using api: TGClient) async -> Bool {
            do {
                _ = try await api.draft(peer: .number(Double(key.peer)), account: .string(key.account), text: .string(text),
                    formats: formats, custom: custom, reply: reply.map { .number(Double($0)) } ?? .null,
                    files: .array(files.map(JSONValue.string)), threadRoot: key.root.map { .number(Double($0)) },
                    photoQuality: files.isEmpty ? nil : .string(quality))
            } catch TGClientError.reconnecting {
                return true
            } catch {}
            return false
        }
    }

    private var interruptedDrafts: [DraftKey: ClosingDraft] = [:]

    private func discardStaleDrafts() {
        guard !interruptedDrafts.isEmpty else { return }
        interruptedDrafts = interruptedDrafts.filter { key, item in
            !store.locked && store.stage == .ready && key.account == store.account && item.revision == store.revision
        }
    }

    private func supersedeDraft() {
        guard !interruptedDrafts.isEmpty, let peer, let account else { return }
        interruptedDrafts[DraftKey(account: account, peer: peer, root: threadRoot)] = nil
    }

    /// The store has verified the owner. Keep writes ordered with open, close and submit.
    func recoverDrafts() {
        discardStaleDrafts()
        for (key, item) in interruptedDrafts {
            let previous = writing, api = api
            let task = Task { [weak self] in
                await previous?.value
                guard let self else { return }
                defer {
                    if closing[key.peer]?.session == item.id { closing[key.peer] = nil }
                }
                discardStaleDrafts()
                guard interruptedDrafts[key]?.id == item.id else { return }
                let retry = await item.needsRetry(using: api)
                if !retry, interruptedDrafts[key]?.id == item.id { interruptedDrafts[key] = nil }
            }
            writing = task
            closing[key.peer] = (item.id, task)
        }
        if peer != nil, editing == nil, uploading == 0, !store.locked, store.account == account,
           composerText != draft || replyTo != draftReply || composerEmoji != draftEmoji || composerFormats != draftFormats ||
           attachments.map(\.key) != draftFiles || (!attachments.isEmpty && photoQuality != draftQuality) {
            saveDraftSoon()
        }
    }

    private var draftTask: Task<Void, Never>?
    /// Drafts and sends reach the core one at a time, in order: a draft still on its way is never
    /// saved after the message went (it would come back into the composer and stay as the draft).
    private var writing: Task<Void, Never>?
    /// Drafts this chat saved whose own `draft` event has not come back yet: those events change nothing.
    private struct DraftEcho {
        let id = UUID()
        let created = Date()
        let root: Int64?
        let words: TGComposerWords
        let files: [String]
        let quality: String

        func matches(_ other: DraftEcho) -> Bool {
            root == other.root && words == other.words && files == other.files &&
            (files.isEmpty || quality == other.quality) && other.created.timeIntervalSince(created) <= 30
        }
    }
    private var echoes: [DraftEcho] = []
    private var typingSent = Date.distantPast
    /// The newest messages were asked for again after going to an old one: the next `history` replaces all.
    private var wantsLatest = false
    /// 5.1: the timer that gives up waiting for the newest page; a second jump replaces it instead of the first
    /// clearing the second's wait early (it could land on a page that was not the newest).
    private var latestTimer: Task<Void, Never>?
    /// The attachments and their quality as the core keeps them in the draft.
    private var draftFiles: [String] = []
    private var draftQuality = "sd"
    /// Where the page before starts in a topic (`forum_older`'s `before`).
    private var cursor: JSONValue?

    /// 5.1.1: Telegram's search in the chat (TGChatSearch.swift): its words, what it found and which one is shown.
    let finder: TGChatFinder
    /// 5.1.1: the search is open: the header and the composer give way to its field and its bar.
    @Published public private(set) var finding = false

    init(store: TGStore) {
        self.store = store
        finder = TGChatFinder()
        finder.conversation = self
        scopeChanges = store.$theme.map(\.presentation.translation.scope).removeDuplicates().sink { [weak self] scope in
            self?.changeTranslationScope(scope)
        }
    }

    /// 5.1.1: opens the search in the chat with `query` (a #hashtag's words), or with none and the keyboard.
    func startFinding(_ query: String) {
        finder.begin(query, peer: peer)
        finding = true
    }

    /// 5.1.1: «Cancelar»: the header and the composer come back; the chat stays where the search left it.
    func endFinding() {
        guard finding else { return }
        finding = false
        finder.end()
    }

    private var api: TGClient { store.client }

    private func current(_ peer: Int64, _ account: String?) -> Bool {
        self.peer == peer && self.account == account && store.account == account
    }

    /// Where in the chat the messages are: a forum's topic, or a channel post's comments.
    private enum Place: Hashable { case topic(Int64), comments(Int64, Int64) }

    private var place: Place? { topic.map { .topic($0.id) } ?? discussion.map { .comments($0.source, $0.post) } }

    /// The same, and still in the same place (a topic, a post's comments, or the chat itself).
    private func current(_ peer: Int64, _ account: String?, place: Place?) -> Bool {
        current(peer, account) && self.place == place
    }

    /// The thread the messages belong to (`thread_root`): the topic's, or the post's copy in its group.
    public var threadRoot: Int64? { topic?.id ?? discussion?.root }

    /// The topic or the discussion as the API's `thread_root`; nil (left out) in an ordinary chat.
    private var thread: JSONValue? { threadRoot.map(Self.number) }

    /// The topic as the API's `topic_id`: nil outside a forum's topic (a post's comments have none).
    private var topicValue: JSONValue? { topic.map { Self.number($0.id) } }

    /// Comments asked for and not answered yet: `peer` is still the channel's, none of its events count.
    var awaitingThread: Bool { discussion != nil && discussion?.root == nil }

    /// Whether this is what a screen shows: the chat `peer` itself, its `topic`, or the comments of its post `comments`.
    public func shows(_ peer: Int64, topic: TGForumTopic?, comments: Int64?) -> Bool {
        if let comments { return discussion?.source == peer && discussion?.post == comments }
        return self.peer == peer && self.topic?.id == topic?.id && discussion == nil
    }

    /// The group a post's comments are in, named as the channel (`channel`) until the core says which.
    public func discussionChat(_ channel: TGChat) -> TGChat {
        var group = TGChat(id: discussion?.root != nil ? peer ?? channel.id : channel.id, name: channel.name)
        group.kind = "group"
        return group
    }

    /// Whether the composer shows: always in a chat; in a topic, when it can be written to.
    public var canWrite: Bool { topic == nil || (topic?.canSend == true && !topicGone) }

    private static func number(_ value: Int64) -> JSONValue { .number(Double(value)) }

    public func message(_ id: Int64?) -> TGMessage? {
        guard let id else { return nil }
        // A message for later is not in the history; while it is edited it stands for its own number.
        if let scheduledEditing, scheduledEditing.id == id, editing == id { return scheduledEditing }
        let lower = TGChatRows.lowerBound(messages, id)
        guard lower < messages.count, messages[lower].id == id else { return nil }
        return messages[lower]
    }

    /// 5.1: built once per change of the messages or the pending ones. It walked the whole history on every
    /// redraw of the chat (a status, an upload, a selection…), which grew with the length of the chat.
    private var cachedRows: TGChatRows?
    var rows: TGChatRows {
        if let cachedRows { return cachedRows }
        let built = TGChatRows(messages: messages, pending: pending)
        cachedRows = built
        return built
    }
    /// The same as `rows.isEmpty`, without walking the whole history to build the rows.
    var rowsEmpty: Bool { messages.isEmpty && pending.isEmpty }

    /// Follows the store: another account, the lock or signing out closes the chat.
    func follow() {
        discardStaleDrafts()
        // Locked or signed out: nothing of the chats stays in memory to be shown again.
        if store.locked || store.stage != .ready { forgetSnapshots() }
        guard peer != nil else { return }
        if store.locked || store.stage != .ready || store.account != account { close() }
    }

    let savedBook = TGSavedTagBook()
    private var composeSession = UUID()
    /// A cancelled, still queued appearance has no backend session to close.
    private var openingSession: UUID?

    private func reset() {
        cacheRecovery?.cancel()
        cacheRecovery = nil
        composeSession = UUID()
        openingSession = nil
        endFinding()
        invalidateAuthors()
        readingPoint = nil
        captionAbove = false
        savedBook.reset()
        historyReady = false
        firstPage = .ready
        preview = false
        activePreview = nil
        botKeysShown = true
        revealedSpoilers = []
        spentKeyboards = []
        slowMode = 0
        slowUntil = 0
        // 5.1: the offered reactions are the account's, not the chat's: they stay from one chat to the next (they
        // went back to the defaults on every opening, and the menu's row changed under the finger a moment later).
        if choicesAccount != store.account {
            reactionChoices = ["👍", "❤️", "😂", "😮", "😢", "🙏", "🔥"]
            doubleTapReaction = "👍"
            choicesAccount = store.account
        }
        peer = nil
        account = nil
        topic = nil
        topicGone = false
        discussion = nil
        cursor = nil
        messages = []
        snapshotOnly = []
        snapshotShown = []
        earlyPinned = nil
        loading = false
        loadingOlder = false
        loadingNewer = false
        receivedWhilePaging = false
        readingHistory = false
        justSent = false
        navigationRequest &+= 1
        latestTimer?.cancel()
        latestTimer = nil
        olderFailures = 0
        newerFailures = 0
        deleteAsk = nil
        reachedStart = false
        pending = []
        lingering = []
        receivedOutbox = false
        receivedDraft = false
        receivedProtection = false
        if unsupportedDraft { unsupportedDraft = false }
        status = ""
        statusWait?.cancel()
        statusPending = true
        realHeader = false
        canJoin = false
        joining = false
        sendBlocked = nil
        returnTo = []
        replyShown = nil
        firstUnread = nil
        unreadAsked = false
        unreadPlaced = false
        draft = ""
        draftReply = nil
        replyTo = nil
        editing = nil
        scheduledEditing = nil
        editingOriginal = nil
        beforeEdit = nil
        attachmentsBeforeEdit = []
        editSession = UUID()
        composerText = ""
        composerRevision += 1
        composerEmoji = []
        draftEmoji = []
        composerFormats = []
        draftFormats = []
        echoes = []
        selection = nil
        pinned = []
        focus = nil
        detached = false
        wantsLatest = false
        attachments = []
        photoCaptions = [:]
        uploading = 0
        photoQuality = "sd"
        draftFiles = []
        draftQuality = "sd"
        translating?.cancel()
        translating = nil
        translatingTo = nil
        translated = [:]
        originals = []
    }

    /// Runs `work` once the writes before it (a draft, a message) are done. Cancelling the caller does
    /// not stop it: once asked, the core saves it anyway, so what comes next must wait for it.
    private func write<T: Sendable>(_ work: @escaping @MainActor () async -> T) async -> T {
        let previous = writing
        let task = Task { @MainActor in
            await previous?.value
            return await work()
        }
        writing = Task { _ = await task.value }
        return await task.value
    }

    private func updateDraftProtection(_ record: JSONValue?) {
        let localOnly = record?["unsupported"]?.bool == true
        if unsupportedDraft != localOnly { unsupportedDraft = localOnly }
    }

    /// The composer can be used while open is in flight. A live outbox,
    /// another window's draft or text already typed wins over the snapshot.
    private func adoptOpening(_ answer: JSONValue, thread: Int64?, revision: Int) {
        if !receivedOutbox { pending = TGPending.list(answer["outbox"], thread: thread) }
        // The user can type before the snapshot arrives. This warning belongs
        // to the topic, independently of whether that text may still be adopted.
        if !receivedProtection { updateDraftProtection(answer["draft"]) }
        guard !receivedDraft, composerRevision == revision, composerText.isEmpty, editing == nil, replyTo == nil,
              attachments.isEmpty, uploading == 0, draftTask == nil else { return }
        let record = answer["draft"]
        draft = record?["text"]?.string ?? ""
        draftReply = record?["reply"]?.int
        replyTo = draftReply
        composerText = draft
        draftEmoji = TGDraftEmoji.list(record?["custom"], text: draft)
        composerEmoji = draftEmoji
        draftFormats = TGDraftFormat.list(record?["formats"], text: draft)
        composerFormats = draftFormats
        composerRevision += 1
        adoptFiles(record)
    }

    /// The same screen can reappear after its model has served another chat.
    /// A cancelled back swipe never reaches this method (TGConversationHold).
    func openVisit(_ peer: Int64, topic: TGForumTopic?, returning visit: TGPreviewVisit?) -> TGPreviewVisit? {
        if let visit {
            guard !store.locked, visit.owner == store.account, visit.revision == store.revision,
                  visit.peer == peer, topic == nil else { return visit }
            if visit.active, self.peer != peer || self.topic != nil || discussion != nil {
                nextPreview = visit
            }
        }
        open(peer, topic: topic)
        return activePreview
    }

    /// Opens `peer`: the cached messages at once, the fresh ones by the `history` event.
    public func open(_ peer: Int64, topic: TGForumTopic? = nil) {
        guard self.peer != peer || self.topic?.id != topic?.id || discussion != nil else { return }
        close()
        let account = store.account
        self.peer = peer
        self.account = account
        self.topic = topic
        let previewing = topic == nil && previewNext == peer
        activePreview = previewing ? nextPreview : nil
        previewNext = nil
        preview = previewing
        if topic == nil, scheduledNext == peer {
            Task { [weak self] in
                try? await Task.sleep(nanoseconds: Self.scheduledDelay)
                guard let self, self.peer == peer, self.account == account, self.topic == nil else { return }
                self.tool = .scheduled
            }
        }
        scheduledNext = nil
        loading = true
        // The chat as it was left, while its first page comes (`loading` stays true until then).
        if topic == nil, let account, let kept = snapshots[Self.snapshotKey(account, peer)] {
            messages = kept
            snapshotOnly = Set(kept.map(\.id))
            snapshotShown = snapshotOnly
            // 5.1: with its pinned messages, so the bar does not push the list down when the page comes.
            pinned = snapshotPins[Self.snapshotKey(account, peer)] ?? []
        }
        if topic == nil, discussion == nil, let account, let said = snapshotStatus[Self.snapshotKey(account, peer)] {
            status = said
        }
        openingRevision = composerRevision
        loadOpening(peer, account: account, topic: topic, previewing: previewing)
    }

    /// The cache is returned by open, but the live page travels over the event
    /// stream. Reuse this session and its draft revision on a manual retry.
    func retryFirstPage() {
        guard firstPage == .retry, !loading, messages.isEmpty, let peer, let account,
              current(peer, account), discussion == nil, !store.locked, store.stage == .ready else { return }
        cacheRecovery?.cancel()
        cacheRecovery = nil
        loadTask?.cancel()
        loading = true
        firstPage = .ready
        loadOpening(peer, account: account, topic: topic, previewing: preview)
    }

    func allowFirstPageRetry(session: UUID) {
        guard session == composeSession, firstPage == .waiting, !historyReady, messages.isEmpty else { return }
        firstPage = .retry
    }

    // A disconnected stream can miss the first page after open returned an
    // empty cache. Consult the current chat in memory only. Never reopen it or
    // touch its read state, drafts, topics, discussions or a more recent page.
    func recoverFirstPage(after delay: UInt64 = 0) {
        guard cacheRecovery == nil, let peer, let account, canRecover(peer, account) else { return }
        let session = composeSession
        cacheRecovery = Task { [weak self] in
            defer { if !Task.isCancelled, self?.composeSession == session { self?.cacheRecovery = nil } }
            if delay > 0 { try? await Task.sleep(nanoseconds: delay) }
            guard let self, !Task.isCancelled, session == composeSession, canRecover(peer, account),
                  let data = try? await api.historyCached(account: .string(account), peer: Self.number(peer)),
                  !Task.isCancelled, session == composeSession, canRecover(peer, account),
                  data["peer"]?.int == peer, data["messages"]?.array != nil else { return }
            receive(TGEvent(type: "history", data: data, account: account))
        }
    }

    private func canRecover(_ peer: Int64, _ account: String) -> Bool {
        current(peer, account, place: nil) && !store.locked && store.stage == .ready &&
            !awaitingThread && !detached && !loading && !historyReady && messages.isEmpty &&
            (firstPage == .waiting || firstPage == .retry)
    }

    private func loadOpening(_ peer: Int64, account: String?, topic: TGForumTopic?, previewing: Bool) {
        firstPageFailed = false
        let openedAt = openingRevision
        let previous = closing[peer]?.task
        let spot = topic.map { Place.topic($0.id) }, root = thread, session = composeSession
        loadTask = Task { [weak self] in
            await previous?.value
            guard let self, !Task.isCancelled else { return }
            guard current(peer, account, place: spot), !store.locked else { return }
            openingSession = session
            // The pinned messages are asked for with the page, not after it: the bar comes with the messages.
            let pins = Task { [weak self] in
                guard let list = try? await self?.api.pinned(peer: Self.number(peer), threadRoot: root), list.array != nil,
                      let self, !Task.isCancelled, session == composeSession, current(peer, account, place: spot) else { return }
                let next = TGMessage.list(list)
                if loading { earlyPinned = next } else if next != pinned { pinned = next }
            }
            let answer: JSONValue?
            if let topic {
                // A topic's messages come with its answer; no `history` follows.
                do {
                    answer = try await api.forumOpen(peer: Self.number(peer), topicId: Self.number(topic.id), account: account.map(JSONValue.string))
                } catch {
                    pins.cancel()
                    guard current(peer, account, place: .topic(topic.id)), !Task.isCancelled else { return }
                    store.toast = store.failureText(error) ?? store.toast
                    failedLoading()
                    return
                }
            } else {
                answer = try? await api.open(peer: Self.number(peer), read: previewing ? .bool(false) : nil, account: account.map(JSONValue.string))
            }
            guard current(peer, account, place: spot), !Task.isCancelled else { pins.cancel(); return }
            guard let answer, answer.object != nil else {
                pins.cancel()
                failedLoading()
                return
            }
            if topic == nil, answer["forum"]?.bool == true {
                // A group with topics that its row did not announce: the screen shows its topics instead.
                pins.cancel()
                store.forums.remember(peer)
                reset()
                return
            }
            // 5.0.1: the first page (up to a few hundred messages) is read off the main thread: read here, it
            // held the screen still during the chat's opening slide.
            let page = await Self.readPage(answer["messages"])
            guard current(peer, account, place: spot), !Task.isCancelled else { pins.cancel(); return }
            if topic != nil {
                if let fresh = TGForumTopic(answer["topic"]) { self.topic = fresh }
                cursor = answer["next"]
                reachedStart = answer["more"]?.bool != true
            }
            // A live edit or a history event may have beaten the cached page. What only the snapshot brought
            // gives way to it; around a message gone to meanwhile, those messages stay (as after `history`).
            if loading {
                if !detached { messages = Self.merge(page, withoutSnapshot(messages, before: page.first?.id)) }
                finishLoading()
            }
            // An empty cached answer is not a server response. Keep the
            // loading affordance until history arrives, even after open ends.
            if topic == nil && !historyReady {
                if !messages.isEmpty { firstPage = .ready }
                else if firstPage != .retry {
                    firstPage = .waiting
                    recoverFirstPage(after: 3_000_000_000)
                }
                adoptTranslation(answer, fresh: true)
            }
            translatePending()
            adoptSending(answer)
            adoptUnread(answer)
            adoptOpening(answer, thread: topic?.id, revision: openedAt)
            if let choices = try? await api.defaultReactionChoices(), current(peer, account) {
                let values = (choices["quick"] ?? choices["standard"])?.array?.compactMap(\.string) ?? []
                let quick = Array(values.prefix(7))
                if !quick.isEmpty && reactionChoices != quick { reactionChoices = quick }
                doubleTapReaction = choices["current"]?.string ?? "👍"
            }
            // 5.1: the chat's own reactions for the message menu, asked for once it is open, not as the menu rises.
            if !Task.isCancelled, let last = messages.last(where: { !$0.service }) { _ = await quickReactions(last) }
        }
    }

    /// The first page is here: the snapshot's messages are gone from the screen, the pinned messages that
    /// came first join it in the same update.
    private func finishLoading() {
        snapshotOnly = []
        snapshotShown = []
        if let early = earlyPinned {
            earlyPinned = nil
            if early != pinned { pinned = early }
        }
        loading = false
        settleStatusSoon()
    }

    /// No page came: the chat shows what it would have without the snapshot (only what live events brought).
    private func failedLoading() {
        earlyPinned = nil
        if !historyReady { firstPageFailed = true; firstPage = .retry }
        if !snapshotOnly.isEmpty { messages = withoutSnapshot(messages) }
        snapshotOnly = []
        snapshotShown = []
        loading = false
        settleStatusSoon()
    }

    /// `rows` without the messages that only the snapshot brought, nor those it brought (edited meanwhile)
    /// older than `oldest`, the first page's first: kept before it, they would stand apart, with a gap between.
    private func withoutSnapshot(_ rows: [TGMessage], before oldest: Int64? = nil) -> [TGMessage] {
        if snapshotShown.isEmpty { return rows }
        return rows.filter { !snapshotOnly.contains($0.id) && !(snapshotShown.contains($0.id) && $0.id < (oldest ?? .min)) }
    }

    private static func snapshotKey(_ account: String, _ peer: Int64) -> String { "\(account)/\(peer)" }

    /// Keeps the newest messages of the chat being closed (an album is never cut in two).
    private func keepSnapshot() {
        guard let peer, let account else { return }
        guard !store.locked, store.stage == .ready, store.account == account else {
            forgetSnapshots()
            return
        }
        // Only a chat's own newest messages, as its first page would bring them.
        guard topic == nil, discussion == nil, !detached, !loading, !messages.isEmpty else { return }
        var start = max(0, messages.count - Self.snapshotMessages)
        while start > 0, start < messages.count, let album = messages[start].album, messages[start - 1].album == album {
            start += 1
        }
        guard start < messages.count else { return }
        let key = Self.snapshotKey(account, peer)
        snapshots[key] = Array(messages[start...])
        snapshotPins[key] = pinned
        if !status.isEmpty { snapshotStatus[key] = status }
        snapshotOrder.removeAll { $0 == key }
        snapshotOrder.append(key)
        while snapshotOrder.count > Self.snapshotChats {
            let old = snapshotOrder.removeFirst()
            snapshots[old] = nil
            snapshotPins[old] = nil
            snapshotStatus[old] = nil
        }
    }

    private func forgetSnapshots() {
        snapshots = [:]
        snapshotPins = [:]
        snapshotStatus = [:]
        snapshotOrder = []
        quickByChat = [:]
    }

    /// Phase 3j: the comments of the channel `source`'s `post` (app.js loadComments): the core opens its
    /// discussion group, and the post's copy there comes first, then its comments, the draft and the outbox
    /// of that thread. Their events come as the group's; `history` never does.
    public func openComments(_ source: Int64, post: Int64, channel: String) {
        if let discussion, discussion.source == source, discussion.post == post { return }
        close()
        let account = store.account
        peer = source
        self.account = account
        discussion = TGDiscussion(source: source, post: post, channel: channel)
        loadComments(source, post: post)
    }

    func retryOpening() {
        guard awaitingThread, let discussion else { retryFirstPage(); return }
        guard !loading, firstPage == .retry, let account, current(discussion.source, account),
              !store.locked, store.stage == .ready else { return }
        loadComments(discussion.source, post: discussion.post)
    }

    private func loadComments(_ source: Int64, post: Int64) {
        let spot = Place.comments(source, post), account = self.account
        firstPageFailed = false
        firstPage = .ready
        loading = true
        let openedAt = composerRevision
        let previous = closing[source]?.task
        loadTask = Task { [weak self] in
            await previous?.value
            guard let self, !Task.isCancelled else { return }
            guard current(source, account, place: spot), !store.locked else { return }
            openingSession = composeSession
            let answer: JSONValue
            do {
                answer = try await api.comments(peer: Self.number(source), id: Self.number(post))
            } catch {
                guard current(source, account, place: spot), !Task.isCancelled else { return }
                store.toast = store.failureText(error) ?? store.toast
                failedLoading()
                return
            }
            guard current(source, account, place: spot), !Task.isCancelled else { return }
            guard let group = answer["peer"]?.int, group != 0, let root = answer["root_id"]?.int,
                  root > 0, answer["messages"]?.array != nil else {
                failedLoading()
                return
            }
            peer = group
            discussion?.root = root
            cursor = answer["next"]
            reachedStart = answer["more"]?.bool != true
            messages = Self.merge(TGMessage(answer["root"]).map { [$0] } ?? [], TGMessage.list(answer["messages"]))
            adoptTranslation(answer, fresh: true)
            loading = false
            translatePending()
            adoptOpening(answer, thread: root, revision: openedAt)
            await loadPinned()
        }
    }

    /// Phase 3j: one of a bot's buttons under `message` (app.js pressButton). What it answers comes back for
    /// the screen to show; a message it brings joins the chat. Nil when it failed (said as a notice).
    public func pressButton(_ message: TGMessage, _ key: TGBotKey) async -> TGBotAnswer? {
        guard let peer else { return nil }
        let account = self.account, place = place
        guard let data = await answer(peer, account, {
            try await self.api.botButton(peer: Self.number(peer), id: Self.number(message.id), row: .number(Double(key.row)),
                                         column: .number(Double(key.column)), signature: .string(key.signature))
        }), current(peer, account, place: place) else { return nil }
        if let fresh = TGMessage(data["message"]) {
            upsert(fresh)
        }
        func text(_ name: String) -> String? {
            guard let value = data[name], !value.isNull else { return nil }
            let words = value.string ?? value.int.map(String.init) ?? ""
            return words.isEmpty ? nil : words
        }
        return TGBotAnswer(notice: text("notice"), alert: data["alert"]?.bool ?? false, copy: text("copy"), url: text("url"),
                           profile: text("profile").flatMap { Int64($0) })
    }

    /// Phase 3j: «Clear history» went through: nothing of this chat stays on the screen (app.js leaveItems).
    func cleared(_ chat: Int64) {
        if let account = store.account {
            let key = Self.snapshotKey(account, chat)
            snapshots[key] = nil
            snapshotPins[key] = nil
            snapshotOrder.removeAll { $0 == key }
        }
        guard peer == chat, threadRoot == nil else { return }
        navigationRequest &+= 1
        wantsLatest = false
        messages = []
        snapshotOnly = []
        snapshotShown = []
        pinned = []
        selection = nil
        replyTo = nil
        if editing != nil { cancelEditing() }
        detached = false
        reachedStart = true
    }

    /// Leaves the chat: the composer's text stays as its draft.
    /// Ends the preview: the core marks the chat as read now (and from here on, as a normal opening).
    public func endPreview() async {
        guard preview, let peer, let account, current(peer, account), !store.locked else { return }
        let session = composeSession
        do {
            let result = try await api.bound(to: account).read(peer: Self.number(peer))
            if current(peer, account), session == composeSession, result.bool == true || result.object != nil {
                activePreview?.active = false
                activePreview = nil
                preview = false
            }
        } catch {
            if current(peer, account) { store.toast = store.failureText(error) ?? store.toast }
        }
    }

    public func close() {
        discardStaleDrafts()
        guard let peer else { return }
        if editing != nil { cancelEditing() }
        keepSnapshot()
        loadTask?.cancel()
        draftTask?.cancel()
        draftTask = nil
        // What the composer holds and the core has not saved yet (typed or attached a moment ago)
        // still becomes the draft, after the writes that were on their way.
        let text = composerText, reply = replyTo, files = attachments.map(\.key), quality = photoQuality
        let custom = TGDraftEmoji.spans(composerEmoji, in: text)
        let formats = TGDraftFormat.spans(composerFormats, in: text)
        let unsaved = !awaitingThread && editing == nil && uploading == 0 && (text != draft || reply != draftReply || files != draftFiles
                                                           || composerEmoji != draftEmoji || composerFormats != draftFormats
                                                           || (!files.isEmpty && quality != draftQuality))
        let previous = writing, api = api
        let finalDraft: ClosingDraft?
        if unsaved, let account {
            let key = DraftKey(account: account, peer: peer, root: threadRoot)
            let item = ClosingDraft(key: key, revision: store.revision, text: text, reply: reply, files: files,
                                    quality: quality, custom: custom, formats: formats)
            if !store.locked, store.account == account, store.stage == .ready { interruptedDrafts[key] = item }
            finalDraft = item
        } else {
            finalDraft = nil
        }
        let peers = Set([peer, discussion?.source ?? peer]), session = composeSession
        let owner = account.map(JSONValue.string)
        let registered = openingSession == session
        reset()
        // Stop the core's reading session immediately, even when a pending draft is slow.
        // Reopening this peer still waits for both operations, and only its owner can close it.
        let stop = Task {
            if registered { _ = try? await api.close(peer: Self.number(peer), account: owner) }
        }
        let task = Task { [weak self] in
            await previous?.value
            if let item = finalDraft {
                let retry = await item.needsRetry(using: api)
                if !retry, self?.interruptedDrafts[item.key]?.id == item.id { self?.interruptedDrafts[item.key] = nil }
            }
            await stop.value
            for key in peers where self?.closing[key]?.session == session {
                self?.closing[key] = nil
            }
        }
        writing = task
        for key in peers { closing[key] = (session, task) }
    }

    // Decode the new records on the cooperative executor. The live chat remains
    // main-actor isolated and can still accept events while the page is parsed.
    private nonisolated static func readPage(_ value: JSONValue?) async -> [TGMessage] {
        // 5.0.1: detached, so it leaves the main thread whatever the compiler's default for nonisolated calls.
        await Task.detached(priority: .userInitiated) { TGMessage.list(value) }.value
    }

    /// The page before the oldest message shown; nothing when one is on its way or none is left.
    public func older() async { await older(beforeInsert: {}, willPrepend: { _, _ in }) }

    func older(beforeInsert: @MainActor () async -> Void, willPrepend: @MainActor (Int64, Int64) -> Void) async {
        guard let peer, !loadingOlder, !reachedStart, !loading, let first = messages.first?.id else { return }
        let account = self.account, location = place, asked = cursor
        let session = composeSession, revision = focusRevision
        loadingOlder = true
        defer { if session == composeSession { loadingOlder = false } }
        let answer: JSONValue
        do {
            if let discussion {
                guard let root = discussion.root else { return }
                answer = try await api.commentsOlder(peer: Self.number(peer), rootId: Self.number(root), offset: asked ?? 0)
            } else if let topic {
                answer = try await api.forumOlder(peer: Self.number(peer), topicId: Self.number(topic.id), before: asked ?? 0,
                                                  account: account.map(JSONValue.string))
            } else {
                answer = try await api.older(peer: Self.number(peer), before: Self.number(first), account: account.map(JSONValue.string))
            }
        } catch {
            // 5.1: a request given up (the chat closed) is not a failure to retry.
            if !(error is CancellationError), !Task.isCancelled, session == composeSession,
               current(peer, account, place: location), revision == focusRevision {
                olderFailures += 1
            }
            return
        }
        let page = await Self.readPage(answer["messages"])
        let earliest = page.lazy.map(\.id).min()
        if let earliest, earliest < first { await beforeInsert() }
        // A page may arrive after changing chats, accounts, or jumping. Capture the
        // visible row only after the final suspension and only for the matching page.
        guard current(peer, account, place: location), session == composeSession, revision == focusRevision else { return }
        if let earliest, earliest < first, messages.first?.id == first { willPrepend(first, earliest) }
        if olderFailures != 0 { olderFailures = 0 }
        if discussion != nil || topic != nil {
            cursor = answer["next"]
            reachedStart = answer["more"]?.bool != true || cursor == asked
        } else {
            reachedStart = earliest.map { $0 >= first } ?? true
        }
        if !page.isEmpty { messages = Self.merge(page, messages) }
        if topic == nil { adoptTranslation(answer) }
        if topic == nil { translatePending() }
    }

    /// 5.1: the page after the last loaded message while reading an old stretch (core `newer`). Once it reaches the
    /// newest message the chat follows live messages again.
    public func newer() async {
        guard let peer, detached, topic == nil, discussion == nil, !loadingNewer, !loading, let last = newerAfter
        else { return }
        let account = self.account, location = place, session = composeSession, revision = focusRevision
        loadingNewer = true
        receivedWhilePaging = false
        defer { if session == composeSession { loadingNewer = false } }
        let answer: JSONValue
        do {
            answer = try await api.newer(peer: Self.number(peer), after: Self.number(last), account: account.map(JSONValue.string))
        } catch {
            if !(error is CancellationError), !Task.isCancelled, session == composeSession,
               current(peer, account, place: location), detached, revision == focusRevision, last == newerAfter {
                newerFailures += 1
            }
            return
        }
        let page = await Self.readPage(answer["messages"])
        guard !Task.isCancelled, current(peer, account, place: location), session == composeSession,
              revision == focusRevision, detached, last == newerAfter else { return }
        let end = page.lazy.map(\.id).max()
        guard answer["messages"]?.array != nil, answer["more"]?.bool != nil,
              answer["more"]?.bool != true || (end ?? last) > last else {
            newerFailures += 1
            return
        }
        if let end { newerAfter = end }
        if newerFailures != 0 { newerFailures = 0 }
        if !page.isEmpty { messages = Self.merge(messages, page) }
        adoptTranslation(answer)
        translatePending()
        // An event may have arrived after the server prepared its last page.
        // Leave the bottom trigger armed for one more request in that case.
        if answer["more"]?.bool != true && !receivedWhilePaging { detached = false }
    }

    // MARK: the composer

    struct ComposeInput {
        let owner: String
        let revision: Int
        let session: UUID
        let editing: Int64?
        let text: String
        let emoji: [TGDraftEmoji]
        let formats: [TGDraftFormat]
    }

    struct ComposeResult {
        let text: String
        let emoji: [TGDraftEmoji]
        let formats: [TGFormat]
        // Only ai_write returns the draft's spans as well as the preview, including an explicit empty list.
        var draftFormats: [TGDraftFormat]?
        var diff: JSONValue?
    }

    func composeInput(_ chat: TGChat) -> ComposeInput? {
        guard chat.kind != "secret", chat.id == peer, let owner = account, owner == store.account,
              !store.locked, store.stage == .ready else { return nil }
        return ComposeInput(owner: owner, revision: store.revision, session: composeSession, editing: editing,
                            text: composerText, emoji: composerEmoji, formats: composerFormats)
    }

    func composeCurrent(_ input: ComposeInput) -> Bool {
        store.revision == input.revision && !store.locked && store.account == input.owner &&
            input.session == composeSession && input.editing == editing
    }

    /// Reconcile only the very draft captured when this specific panel opened.
    /// Never clear unrelated text, edits, unsupported drafts or a new chat's reply.
    func completePanel(_ snapshot: ComposeInput, reply: Int64?, response: JSONValue) {
        guard response["sent"]?.bool == true, composeCurrent(snapshot),
              !unsupportedDraft, editing == nil, attachments.isEmpty, uploading == 0,
              composerText == snapshot.text, composerEmoji == snapshot.emoji,
              composerFormats == snapshot.formats, replyTo == reply else { return }
        guard !composerText.isEmpty || reply != nil else { return }
        draftTask?.cancel()
        supersedeDraft()
        composerText = ""
        composerRevision += 1
        composerEmoji = []
        composerFormats = []
        replyTo = nil
        replyShown = nil
        saveDraftSoon()
    }

    func insertBot(_ handle: String) {
        guard canReply, editing == nil, let username = TGCloudInput.username(handle) else { return }
        // Preserve any draft as the query. No communication with the bot until confirmed.
        let suffix = composerText
        if !suffix.hasPrefix("@" + username + " ") {
            edited("@" + username + " " + suffix)
            composerRevision += 1
        }
        composerFocus += 1
    }

    func composeAI(_ input: ComposeInput, mode: String, language: String?) async throws -> ComposeResult? {
        guard composeCurrent(input), !input.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
        if !input.formats.isEmpty || !input.emoji.isEmpty {
            let options = TGAIWriterOptions(proofread: mode == "proofread", emojify: mode == "emojify",
                                            language: mode == "translate" ? language ?? interfaceLanguage : "")
            return try await rewriteDraft(input, options: options, client: api)
        }
        let spans = TGDraftEmoji.spans(input.emoji, in: input.text).array ?? []
        let pairs = spans.compactMap { span -> JSONValue? in
            guard let id = span[2], let alt = span[3] else { return nil }
            return .array([id, alt])
        }
        let value = try await api.bound(to: input.owner).composeAi(text: .string(input.text), mode: .string(mode),
                                                                  language: .string(language ?? interfaceLanguage), emojis: .array(pairs))
        guard composeCurrent(input), let text = value["text"]?.string else { return nil }
        let body = text as NSString
        var start = 0
        var emoji: [TGDraftEmoji] = []
        for pair in value["emojis"]?.array ?? [] {
            guard let parts = pair.array, parts.count == 2, let id = parts[0].string, Int64(id) != nil,
                  let alt = parts[1].string, !alt.isEmpty else { continue }
            let range = body.range(of: alt, options: .literal, range: NSRange(location: start, length: body.length - start))
            guard range.location != NSNotFound else { continue }
            emoji.append(TGDraftEmoji(id: id, alt: alt, at: range.location))
            start = NSMaxRange(range)
        }
        return ComposeResult(text: text, emoji: emoji, formats: TGFormat.list(value["formats"]))
    }

    func applyComposeAI(_ input: ComposeInput, result: ComposeResult) {
        guard composeCurrent(input) else { return }
        guard composerText == input.text, composerEmoji == input.emoji, composerFormats == input.formats else {
            store.toast = store.t("Draft changed. The result was not applied.")
            return
        }
        changed(result.text, emoji: result.emoji)
        if let formats = result.draftFormats { composerFormats = formats }
        composerRevision += 1
        composerFocus += 1
    }

    func setPhotoCaption(_ text: String) {
        guard text != composerText else { return }
        edited(text)
        composerRevision += 1
    }

    /// 4.3: the text of one photo of an album that is not the first, set in the photo editor.
    /// The first photo's text is the composer's; the others' stay on their photo (seen in the viewer).
    @Published public private(set) var photoCaptions: [String: String] = [:]

    /// Whether the photo editor writes this attachment's own text rather than the composer's.
    func ownsCaption(_ key: String?) -> Bool {
        guard let key, attachments.count > 1, editing == nil else { return false }
        return attachments.firstIndex { $0.key == key }.map { $0 > 0 } ?? false
    }

    func setOwnCaption(_ text: String, for key: String) {
        guard ownsCaption(key) else { return }
        let trimmed = String(text.prefix(4096))
        photoCaptions[key] = trimmed.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? nil : trimmed
    }

    /// The text changed: «typing…» for the other side (at most every 5 s) and the draft after a pause.
    public func edited(_ text: String) {
        guard peer != nil, !awaitingThread, text != composerText else { return }
        changed(text, emoji: TGDraftEmoji.follow(composerEmoji, from: composerText, to: text))
    }

    /// The composer now holds `text`, with `emoji` in it.
    private func changed(_ text: String, emoji: [TGDraftEmoji]) {
        guard let peer else { return }
        // 4.0.1: assigned only when they change: each assignment redraws the chat.
        if composerEmoji != emoji { composerEmoji = emoji }
        // Phase 3i: the formatting follows its words (app.js refreshFormats).
        if !composerFormats.isEmpty {
            let formats = TGDraftFormat.follow(composerFormats, text: text)
            if formats != composerFormats { composerFormats = formats }
        }
        composerText = text
        guard editing == nil else { return }
        supersedeDraft()
        if !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty, Date().timeIntervalSince(typingSent) > 5 {
            typingSent = Date()
            let session = composeSession
            Task { [weak self] in
                guard let self, session == composeSession, self.peer == peer, !store.locked, store.account == account else { return }
                _ = try? await api.typing(peer: Self.number(peer))
            }
        }
        draftTask?.cancel()
        draftTask = Task { [weak self] in
            try? await Task.sleep(nanoseconds: 800_000_000)
            guard !Task.isCancelled else { return }
            await self?.saveDraft()
        }
    }

    /// 5.1: what the composer held when an edit began: saved as the draft, and put back once the edit is saved or
    /// cancelled (the edit wiped it, or brought back an older draft).
    private typealias TGComposerWords = (text: String, reply: Int64?, emoji: [TGDraftEmoji], formats: [TGDraftFormat])
    private var beforeEdit: TGComposerWords?

    private func saveDraft(_ held: TGComposerWords? = nil) async {
        let session = composeSession
        await write { [weak self] in
            guard let self, !self.awaitingThread, let peer = self.peer, self.composeSession == session, let account = self.account,
                  held != nil || self.editing == nil else { return }
            let text = held?.text ?? self.composerText, reply = held.map(\.reply) ?? self.replyTo
            let emoji = held?.emoji ?? self.composerEmoji, formats = held?.formats ?? self.composerFormats
            let suspended = held != nil && self.editing != nil
            let files = (suspended ? self.attachmentsBeforeEdit : self.attachments).map(\.key)
            let quality = suspended ? self.qualityBeforeEdit : self.photoQuality
            guard text != self.draft || reply != self.draftReply || files != self.draftFiles || emoji != self.draftEmoji || formats != self.draftFormats
                    || (!files.isEmpty && quality != self.draftQuality) else { return }
            self.supersedeDraft()
            let echo = DraftEcho(root: self.threadRoot, words: (text, reply, emoji, formats), files: files, quality: quality)
            self.echoes.append(echo)
            if self.echoes.count > 8 { self.echoes.removeFirst() }  // the core says nothing when the draft did not change
            let saved = (try? await self.api.draft(peer: Self.number(peer), account: .string(account), text: .string(text),
                                                   formats: TGDraftFormat.spans(formats, in: text),
                                                   custom: TGDraftEmoji.spans(emoji, in: text),
                                                   reply: reply.map(Self.number) ?? .null, files: .array(files.map(JSONValue.string)),
                                                   threadRoot: self.thread, photoQuality: files.isEmpty ? nil : .string(quality))) != nil
            guard self.composeSession == session else { return }
            if !saved, let index = self.echoes.firstIndex(where: { $0.id == echo.id }) {
                self.echoes.remove(at: index)
            }
            if saved, self.current(peer, account) {
                self.draft = text
                self.draftReply = reply
                self.draftEmoji = emoji
                self.draftFormats = formats
                self.draftFiles = files
                self.draftQuality = quality
            }
        }
    }

    // MARK: attachments

    /// The draft's files and their quality, as the core answers them.
    private func adoptFiles(_ record: JSONValue?) {
        attachments = TGAttachment.list(record?["files"])
        let quality = record?["photo_quality"]?.string
            ?? (attachments.contains(where: \.isPhoto) ? store.theme.presentation.defaultPhotoQuality : "sd")
        photoQuality = TGAttachment.qualities.contains { $0.0 == quality } ? quality : "sd"
        draftFiles = attachments.map(\.key)
        draftQuality = photoQuality
    }

    /// 5.1: the draft written now, as the app goes to the background, with time to finish there.
    public func flushDraft() {
        guard editing == nil, peer != nil else { return }
        draftTask?.cancel()
        let finish = UIApplication.shared.beginBackgroundTask(withName: "draft")
        draftTask = Task { [weak self] in
            await self?.saveDraft()
            if finish != .invalid { UIApplication.shared.endBackgroundTask(finish) }
        }
    }

    private func saveDraftSoon() {
        guard editing == nil else { return }
        draftTask?.cancel()
        draftTask = Task { [weak self] in await self?.saveDraft() }
    }

    /// How many more files fit (ten go with a message).
    /// 4.3: up to 100 files; the core sends them as albums of 10 (core.MAX_ATTACHMENTS).
    public static let maxAttachments = 100
    public var attachmentRoom: Int {
        // 4.3: the edit of a message for later replaces one photo, video or file.
        composesAttachments ? max(0, (editing == nil ? Self.maxAttachments : 1) - attachments.count - uploading) : 0
    }

    /// A file chosen in the system: it goes to the core and then waits over the composer. `asFile`
    /// (the files' picker) sends photos untouched, as app.js does for «Archivo».
    @discardableResult
    public func attach(_ file: URL, name: String, asFile: Bool = false) async -> Bool {
        guard let peer, attachmentRoom > 0 else { return false }
        let session = editSession, composer = composeSession
        if editsSent && !acceptsReplacement(name: name) { store.toast = store.t("No disponible"); return false }
        let account = self.account
        uploading += 1
        let answer = try? await api.upload(file, name: name)
        guard composer == composeSession, current(peer, account) else {
            if let key = answer?["result"]?["key"]?.string { _ = try? await api.discardFiles(keys: [.string(key)]) }
            return false
        }
        uploading = max(0, uploading - 1)
        guard session == editSession else {
            if let key = answer?["result"]?["key"]?.string { _ = try? await api.discardFiles(keys: [.string(key)]) }
            return false
        }
        guard let added = TGAttachment(answer?["result"]), attachmentRoom > 0 else {
            if let key = answer?["result"]?["key"]?.string { _ = try? await api.discardFiles(keys: [.string(key)]) }
            store.toast = store.t("Error")
            TGHaptics.error()
            return false
        }
        if asFile {
            photoQuality = "original"
        } else if attachments.isEmpty || (added.isPhoto && photoQuality != "original" && !attachments.contains(where: \.isPhoto)) {
            photoQuality = added.isPhoto ? store.theme.presentation.defaultPhotoQuality : "sd"
        }
        if attachments.isEmpty, editing == nil { captionAbove = false }
        attachments.append(added)
        saveDraftSoon()
        return true
    }

    /// 4.0.2: one's own photo message gets the edited picture in place of its own; its caption stays (Telegram's
    /// edit of one's own photo).
    public func replaceMedia(_ message: TGMessage, file: URL) async -> Bool {
        guard let peer, !store.locked, message.editable, message.editMedia != nil else { return false }
        let account = self.account, session = composeSession
        let client = account.map { api.bound(to: $0) } ?? api
        guard let answer = try? await client.upload(file, name: "photo.png"), let key = answer["result"]?["key"]?.string else {
            store.toast = store.t("Error")
            TGHaptics.error()
            return false
        }
        guard session == composeSession, current(peer, account), !store.locked else {
            _ = try? await api.discardFiles(keys: [.string(key)])
            return false
        }
        let done = await run(peer, account) {
            try await client.edit(peer: Self.number(peer), id: Self.number(message.id), media: .string(key))
        }
        if !done { _ = try? await api.discardFiles(keys: [.string(key)]) }
        return done
    }

    /// Replace only the staged photo that was edited. Keep its place even in a full album.
    func replacePhoto(_ original: TGAttachment, file: URL) async -> Bool {
        guard let peer, !store.locked, attachments.contains(original), composesAttachments else { return false }
        let session = composeSession, account = account
        let name = (original.name as NSString).deletingPathExtension + ".png"
        uploading += 1
        let result = try? await api.upload(file, name: name)
        if session == composeSession { uploading = max(0, uploading - 1) }
        guard let photo = TGAttachment(result?["result"]) else { return false }
        guard current(peer, account), session == composeSession, !store.locked, !Task.isCancelled,
              let index = attachments.firstIndex(of: original) else {
            _ = try? await api.discardFiles(keys: [.string(photo.key)])
            return false
        }
        attachments[index] = photo
        photoCaptions[photo.key] = photoCaptions.removeValue(forKey: original.key)
        saveDraftSoon()
        Task { _ = try? await api.discardFiles(keys: [.string(original.key)]) }
        return true
    }

    /// «x» on an attachment: it leaves the message and the core forgets the file.
    public func removeAttachment(_ key: String) {
        guard attachments.contains(where: { $0.key == key }) else { return }
        attachments.removeAll { $0.key == key }
        photoCaptions[key] = nil
        saveDraftSoon()
        Task { _ = try? await api.discardFiles(keys: [.string(key)]) }
    }

    public func setPhotoQuality(_ value: String) {
        guard TGAttachment.qualities.contains(where: { $0.0 == value }), value != photoQuality else { return }
        photoQuality = value
        saveDraftSoon()
    }

    /// The composer has something to send: text or files, and none of them still on its way.
    public var canSubmit: Bool {
        !awaitingThread && uploading == 0 && (!composerText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                           || (composesAttachments && !attachments.isEmpty) || editingOriginal?.captionEditable == true)
    }

    /// 5.1: the bar over the composer (what it answers or edits) comes and goes in one spring with the list's inset:
    /// only its own fade was animated, so the composer and the messages above it jumped by its height.
    private var barAnimation: Animation? {
        store.theme.reduceMotion || UIAccessibility.isReduceMotionEnabled ? nil : store.theme.spring
    }

    /// `focusAfter`: 5.1 (C3-K24): the keyboard rises only once something covering the chat (the photo viewer) has
    /// gone; it slid up over the closing photo.
    public func reply(_ id: Int64?, focusAfter: Duration? = nil) {
        if editing != nil { cancelEditing() }
        replyShown = id.flatMap { message($0) }
        withAnimation(barAnimation) {
            replyTo = id
            editing = nil
        }
        if id != nil {
            if let focusAfter {
                Task { @MainActor [weak self] in
                    try? await Task.sleep(for: focusAfter)
                    guard let self, self.replyTo == id else { return }
                    self.composerFocus += 1
                }
            } else {
                composerFocus += 1
            }
        }
        draftTask?.cancel()
        draftTask = Task { [weak self] in await self?.saveDraft() }
    }

    func visibleEmoji(in text: String) -> [TGDraftEmoji] {
        TGDraftEmoji.follow(composerEmoji, from: composerText, to: text)
    }

    /// Keep a separate copy of the draft, including any files, across a sent-message edit.
    public func startEditing(_ id: Int64) {
        guard let message = message(id), message.editable, let text = message.editText, uploading == 0 else { return }
        if editing != nil { cancelEditing() }
        holdDraft()
        withAnimation(barAnimation) {
            editingOriginal = message
            editing = id
            attachments = []
            replyTo = nil
            composerText = text
            composerFormats = message.draftFormats
            composerEmoji = message.editEmoji ?? message.emoji
            composerRevision += 1
        }
        composerFocus += 1
    }

    /// 5.1: before an edit takes the composer, what was typed in it is kept (and saved as the draft at once).
    private func holdDraft() {
        guard editing == nil else { return }
        let held: TGComposerWords = (composerText, replyTo, composerEmoji, composerFormats)
        beforeEdit = held
        editSession = UUID()
        qualityBeforeEdit = photoQuality
        attachmentsBeforeEdit = attachments
        draftTask?.cancel()
        draftTask = Task { [weak self] in await self?.saveDraft(held) }
    }

    /// 4.3: edit a message for later in the input bar (its words; the attachments of the draft wait aside).
    public func startEditingScheduled(_ message: TGMessage) {
        if editing != nil { cancelEditing() }
        holdDraft()
        withAnimation(barAnimation) {
            attachments = []
            scheduledEditing = message
            editing = message.id
            replyTo = nil
            composerText = message.words ?? ""
            // Its custom emoji stay where they are when they were placed in these very words.
            composerEmoji = message.body == (message.words ?? "") ? message.emoji : []
            composerFormats = []
            composerRevision += 1
        }
        composerFocus += 1
    }

    public func cancelEditing() {
        guard editing != nil else { return }
        let abandoned = attachments.map { JSONValue.string($0.key) }
        if !abandoned.isEmpty {
            let client = api
            Task { _ = try? await client.discardFiles(keys: .array(abandoned)) }
        }
        withAnimation(barAnimation) {
            scheduledEditing = nil
            editing = nil
            restoreDraft()
        }
    }

    /// 5.1: the composer as it was before the edit began (the saved draft when nothing was kept).
    private func restoreDraft() {
        let held = beforeEdit ?? (draft, draftReply, draftEmoji, draftFormats)
        beforeEdit = nil
        editSession = UUID()
        editingOriginal = nil
        attachments = attachmentsBeforeEdit
        attachmentsBeforeEdit = []
        photoQuality = qualityBeforeEdit
        replyTo = held.reply
        composerText = held.text
        composerEmoji = held.emoji
        composerFormats = held.formats
        composerRevision += 1
    }

    /// Sends the composer's text (or saves the edit). False when nothing was done. Phase 3f: `silent`
    /// sends it without sound; `schedule` («YYYY-MM-DDTHH:MM», local time) sends it then.
    @discardableResult
    public func submit(silent: Bool = false, schedule: String? = nil, reminder: Date? = nil, repeatPeriod: Int = 0) async -> Bool {
        guard !awaitingThread, let peer, uploading == 0 else { return false }
        let account = self.account
        var text = composerText
        while text.last?.isWhitespace == true { text.removeLast() }
        let editing = self.editing, reply = replyTo, emoji = composerEmoji, formatting = composerFormats
        let custom = TGDraftEmoji.spans(visibleEmoji(in: text), in: text)
        let spans = TGDraftFormat.spans(formatting, in: text)
        if let scheduled = scheduledEditing {
            return await submitScheduled(scheduled, text: text, spans: spans, custom: custom)
        }
        // Files go with a new message only; its text is their caption (and may be empty).
        let files = attachments
        let original = editingOriginal
        if editing != nil && original?.editable != true { store.toast = store.t("No disponible"); return false }
        let quality = photoQuality
        let above = offersCaptionPosition && captionAbove
        // 4.3: each photo's own text (from the editor) goes with it; nil when none has one.
        let savedCaptions = photoCaptions
        let own = files.map { savedCaptions[$0.key] ?? "" }
        let captions: JSONValue? = own.contains(where: { !$0.isEmpty }) ? .array(own.map(JSONValue.string)) : nil
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || !files.isEmpty || original?.captionEditable == true else {
            justSent = false
            return false
        }
        if editing == nil { draftTask?.cancel() }
        // An edit that changes nothing only leaves the editing (app.js: nothing is sent). 5.1: a change of formatting
        // alone is a change.
        if let old = original, files.isEmpty, old.editText == text, emoji == (old.editEmoji ?? old.emoji),
           TGDraftFormat.spans(formatting, in: text) == TGDraftFormat.spans(old.draftFormats, in: text) {
            justSent = false
            cancelEditing()
            return true
        }
        // 5.1: only a new message pulls the list down (an edit, a no-op or a failure left the flag set, and a
        // message of one's own from another device later yanked a reader out of the history).
        if schedule == nil, reminder == nil, editing == nil {
            // 5.1: slow mode: the core would refuse it; the composer shows the wait instead.
            guard slowLeft() == 0 else { return false }
            justSent = true
            startSlowMode()
        }
        let held = beforeEdit
        if editing != nil {
            // 5.1: the draft comes back into the composer once the edit is on its way (the edit wiped it).
            self.editing = nil
            restoreDraft()
        } else {
            composerText = ""
            composerRevision += 1
            replyTo = nil
        }
        // What the composer holds now: a failure puts the message back only if nothing was typed since.
        let left = (composerText, replyTo, attachments, composerEmoji, composerFormats)
        if editing == nil {
            supersedeDraft()
            composerEmoji = []
            composerFormats = []
            draft = ""
            draftReply = nil
            draftEmoji = []
            draftFormats = []
            attachments = []
            photoCaptions = [:]
            draftFiles = []
        }
        let thread = thread, topicValue = topicValue, session = composeSession
        let done = await write { [self] in
            let sent = await run(peer, account) {
                if let editing {
                    try await (account.map { self.api.bound(to: $0) } ?? self.api).edit(peer: Self.number(peer), id: Self.number(editing), text: .string(text), custom: custom,
                                            media: files.first.map { .string($0.key) }, formats: spans)
                } else if let reminder, let account, files.isEmpty {
                    try await self.api.noteReminder(account: .string(account), peer: Self.number(peer), text: .string(text),
                        when: .string(String(Int(reminder.timeIntervalSince1970))), repeatPeriod: .number(Double(repeatPeriod)),
                        silent: .bool(silent), spans: spans, custom: custom, replyTo: reply.map(Self.number), clearDraft: .bool(true))
                } else if !files.isEmpty {
                    try await self.api.sendFiles(peer: Self.number(peer), keys: .array(files.map { .string($0.key) }), caption: .string(text),
                                                 replyTo: reply.map(Self.number) ?? .null, silent: silent ? .bool(true) : nil,
                                                 schedule: schedule.map(JSONValue.string), account: account.map(JSONValue.string),
                                                 threadRoot: thread, spans: spans, custom: custom, topicId: topicValue,
                                                 photoQuality: .string(quality), captions: captions, captionAbove: above ? true : nil)
                } else {
                    try await self.api.send(peer: Self.number(peer), text: .string(text), replyTo: reply.map(Self.number) ?? .null,
                                            silent: silent ? .bool(true) : nil, schedule: schedule.map(JSONValue.string),
                                            spans: spans, custom: custom, account: account.map(JSONValue.string), threadRoot: thread,
                                            topicId: topicValue)
                }
            }
            // The core clears the draft with the message (a save that was on its way went first).
            if sent, editing == nil, session == composeSession, current(peer, account) {
                draft = ""
                draftReply = nil
                draftFiles = []
            }
            return sent
        }
        // A failed send from one topic must never populate another topic's composer.
        guard session == composeSession, current(peer, account) else { return done }
        if !done { justSent = false }
        // 5.1: only into a composer left as the message left it: what was typed or chosen meanwhile stays.
        let untouched = composerText == left.0 && replyTo == left.1 && self.editing == nil
            && (editing != nil ? (attachments == left.2 && composerEmoji == left.3 && composerFormats == left.4) : attachments.isEmpty)
        if !done, current(peer, account), untouched {
            // Back into the composer, so nothing typed or attached is lost.
            if editing != nil {
                beforeEdit = held ?? (composerText, replyTo, composerEmoji, composerFormats)
                attachmentsBeforeEdit = attachments
                qualityBeforeEdit = photoQuality
                editingOriginal = original
                attachments = files
                photoQuality = quality
                editSession = UUID()
            }
            composerText = text
            composerRevision += 1
            replyTo = reply
            self.editing = editing
            if editing == nil {
                attachments = files
                photoCaptions = savedCaptions
                photoQuality = quality
            }
            composerEmoji = emoji
            composerFormats = formatting
        } else if !done, current(peer, account) {
            store.toast = store.t("No enviado")
        }
        if done {
            TGHaptics.success()
            if reminder != nil, current(peer, account) {
                store.toast = store.t("You created a reminder in Saved Messages.")
            } else if let schedule, current(peer, account) {
                store.toast = store.t(schedule == "online" ? "Send when online" : "Schedule message") + " ✓"
            }
        }
        return done
    }

    @discardableResult
    /// 4.3: a whole album at once.
    public func delete(_ ids: [Int64], everyone: Bool) async -> Bool {
        guard let peer, let first = ids.first else { return false }
        if ids.count == 1 { return await delete(first, everyone: everyone) }
        let account = self.account
        return await run(peer, account) {
            try await self.api.deleteMany(peer: Self.number(peer), ids: .array(ids.sorted().map(Self.number)),
                                          everyone: .bool(everyone), account: account.map(JSONValue.string))
        }
    }

    public func delete(_ id: Int64, everyone: Bool) async -> Bool {
        guard let peer else { return false }
        let account = self.account
        return await run(peer, account) {
            try await self.api.delete(peer: Self.number(peer), id: Self.number(id), everyone: .bool(everyone),
                                      account: account.map(JSONValue.string))
        }
    }

    /// Toggles `value` on a message: shown at once, the core's `edit` confirms it.
    @discardableResult
    public func react(_ id: Int64, _ value: String) async -> Bool {
        guard let peer, var message = message(id) else { return false }
        let before = message.reactions
        let mine = message.reactions.first { $0.chosen && $0.value == value }
        var list = message.reactions.map { reaction -> TGReaction in
            var copy = reaction
            if copy.chosen && (mine == nil || copy.value == value) { copy.count -= 1; copy.chosen = false }
            return copy
        }
        if mine?.value != value {
            if let index = list.firstIndex(where: { $0.value == value }) {
                list[index].count += 1
                list[index].chosen = true
            } else {
                list.append(TGReaction(value: value, count: 1, chosen: true))
            }
        }
        message.reactions = list.filter { $0.count > 0 }
        replace(message)
        TGHaptics.tap()
        let account = self.account
        let shown = message.reactions
        let done = await run(peer, account) {
            try await self.api.react(peer: Self.number(peer), id: Self.number(id), value: .string(value))
        }
        // 5.1: a reaction the server refused goes away again, unless something newer changed it meanwhile.
        if !done, self.peer == peer, var now = self.message(id), now.reactions == shown {
            now.reactions = before
            replace(now)
        }
        return done
    }

    private func run(_ peer: Int64, _ account: String?, _ work: @escaping () async throws -> JSONValue) async -> Bool {
        await answer(peer, account, work) != nil
    }

    /// 5.0.1: joins the open group or channel from its own screen. A channel that asks an admin to approve
    /// keeps the bar and says so; an action queued while offline joins when the connection returns.
    public func join() async {
        guard let peer, canJoin, !joining else { return }
        let account = self.account
        joining = true
        defer { if current(peer, account) { joining = false } }
        guard let result = await answer(peer, account, { try await self.api.join(peer: Self.number(peer)) }),
              current(peer, account) else { return }
        if result["queued"]?.bool == true {
            store.toast = store.t("Accion guardada; se enviara al volver la conexion.")
        } else if result["requested"]?.bool == true {
            store.toast = store.t("Solicitud enviada. Un administrador debe aprobarla.")
        } else {
            TGHaptics.success()
            withAnimation(store.theme.spring) { canJoin = false }
        }
    }

    /// The core's answer, or nil (and the error as a notice) when it failed.
    private func answer(_ peer: Int64, _ account: String?, _ work: @escaping () async throws -> JSONValue) async -> JSONValue? {
        do {
            return try await work()
        } catch {
            if current(peer, account) {
                store.toast = store.failureText(error) ?? store.toast
                TGHaptics.error()
            }
            return nil
        }
    }

    // MARK: phase 3f: polls, checklists, articles, contact cards and messages for later

    /// Sends what a sheet made (app.js sendDestination): to this chat or topic, answering what the
    /// composer answers, which is then used up (consumeReply). The poll or card that comes back shows at once.
    private func compose(_ work: @escaping (_ peer: JSONValue, _ reply: JSONValue, _ account: JSONValue?,
                                            _ thread: JSONValue?, _ topic: JSONValue?) async throws -> JSONValue) async -> Bool {
        guard let peer, slowLeft() == 0 else { return false }
        justSent = true
        startSlowMode()
        let account = self.account, reply = replyTo, thread = thread, topicValue = topicValue, place = place
        guard let result = await answer(peer, account, {
            try await work(Self.number(peer), reply.map(Self.number) ?? .null, account.map(JSONValue.string), thread, topicValue)
        }) else {
            justSent = false
            return false
        }
        if current(peer, account, place: place) {
            adopt(result, adding: true)
            if let reply, replyTo == reply { self.reply(nil) }
        }
        TGHaptics.success()
        return true
    }

    /// A message the core answered with (app.js queuedNote): it replaces its old copy, or joins.
    private func adopt(_ result: JSONValue, adding: Bool = false) {
        if result["queued"]?.bool == true { store.toast = store.t("Accion guardada; se enviara al volver la conexion.") }
        guard let message = TGMessage(result["message"]) else { return }
        if adding, topic == nil || message.topicID == topic?.id {
            upsert(message)
        } else {
            replace(message)
        }
    }

    public struct PollDraft: Sendable {
        public var question = ""
        public var answers: [String] = ["", ""]
        public var correct: Set<Int> = []
        public var quiz = false
        public var solution = ""
        public var anonymous = true
        public var multiple = false
        public var openAnswers = false
        public var revoting = true
        public var shuffle = false
        public var hiddenResults = false
        public var subscribersOnly = false
        public var countries = ""
        public var closePeriod = ""
        public init() {}
    }

    /// «Poll» (app.js pollSheet → send_poll).
    @discardableResult
    public func sendPoll(_ draft: PollDraft) async -> Bool {
        let countries = draft.countries.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
        let period = Int(draft.closePeriod.trimmingCharacters(in: .whitespaces))
        return await compose { peer, reply, account, thread, topic in
            try await self.api.sendPoll(peer: peer, question: .string(draft.question),
                                        answers: .array(draft.answers.map { .string($0.trimmingCharacters(in: .whitespaces)) }),
                                        multiple: .bool(draft.multiple), quiz: .bool(draft.quiz),
                                        correct: .array(draft.correct.sorted().map { .number(Double($0)) }),
                                        anonymous: .bool(draft.anonymous), replyTo: reply, threadRoot: thread, account: account,
                                        solution: .string(draft.solution), openAnswers: .bool(!draft.quiz && draft.openAnswers),
                                        revoting: .bool(!draft.quiz && draft.revoting), shuffle: .bool(draft.shuffle),
                                        hiddenResults: .bool(draft.hiddenResults), subscribersOnly: .bool(draft.subscribersOnly),
                                        countries: .array(countries.map(JSONValue.string)),
                                        closePeriod: period.map { .number(Double($0)) } ?? .null, topicId: topic)
        }
    }

    /// «Checklist»: a title and one task per line (app.js checklistSheet).
    @discardableResult
    public func sendChecklist(title: String, tasks: String) async -> Bool {
        let items = tasks.split(whereSeparator: \.isNewline).map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
        guard !title.trimmingCharacters(in: .whitespaces).isEmpty, !items.isEmpty else { return false }
        return await compose { peer, reply, account, thread, topic in
            try await self.api.sendChecklist(peer: peer, title: .string(title), items: .array(items.map(JSONValue.string)),
                                             replyTo: reply, account: account, threadRoot: thread, topicId: topic)
        }
    }

    /// «Article»: Markdown or HTML (app.js articleSheet).
    @discardableResult
    public func sendArticle(source: String, html: Bool, rtl: Bool, noLinks: Bool) async -> Bool {
        guard !source.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return false }
        return await compose { peer, reply, account, thread, topic in
            try await self.api.sendArticle(peer: peer, source: .string(source), format: .string(html ? "html" : "markdown"),
                                           rtl: .bool(rtl), noautolink: .bool(noLinks), replyTo: reply, account: account,
                                           threadRoot: thread, topicId: topic)
        }
    }

    /// «Share contact»: a card with a name and a phone number (app.js shareContactSheet).
    @discardableResult
    public func sendContact(first: String, last: String, phone: String) async -> Bool {
        await compose { peer, reply, account, thread, topic in
            try await self.api.sendContact(peer: peer, first: .string(first), last: .string(last), phone: .string(phone),
                                           replyTo: reply, threadRoot: thread, account: account, topicId: topic)
        }
    }

    /// A vote (one answer, several, or none to take it back), an answer added or the poll closed: the
    /// poll the core answers with shows at once (app.js pollNode's apply).
    @discardableResult
    public func vote(_ id: Int64, _ options: [String]) async -> Bool {
        await pollCall(id) { peer, message, account in
            try await self.api.vote(peer: peer, id: message, options: .array(options.map(JSONValue.string)), account: account)
        }
    }

    @discardableResult
    public func addPollAnswer(_ id: Int64, _ text: String) async -> Bool {
        guard !text.trimmingCharacters(in: .whitespaces).isEmpty else { return false }
        return await pollCall(id) { peer, message, account in
            try await self.api.pollAnswer(peer: peer, id: message, answer: .string(text), account: account)
        }
    }

    @discardableResult
    public func closePoll(_ id: Int64) async -> Bool {
        await pollCall(id) { peer, message, account in try await self.api.pollClose(peer: peer, id: message, account: account) }
    }

    private func pollCall(_ id: Int64, _ work: @escaping (JSONValue, JSONValue, JSONValue?) async throws -> JSONValue) async -> Bool {
        guard let peer else { return false }
        let account = self.account
        TGHaptics.tap()
        guard let result = await answer(peer, account, {
            try await work(Self.number(peer), Self.number(id), account.map(JSONValue.string))
        }) else { return false }
        if current(peer, account) { adopt(result) }
        return true
    }

    /// The chat's (or topic's) messages for later, soonest first (app.js scheduledList); nil when it failed.
    public func scheduledMessages() async -> [TGMessage]? {
        guard let peer else { return nil }
        let account = self.account, thread = thread
        guard let list = await answer(peer, account, { try await self.api.scheduled(peer: Self.number(peer), threadRoot: thread) }),
              current(peer, account) else { return nil }
        return TGMessage.list(list)
    }

    /// «Send now» or «Delete» for a message for later: the list that is left, or nil when it failed.
    public func scheduledAction(_ id: Int64, sendNow: Bool) async -> [TGMessage]? {
        guard let peer else { return nil }
        let account = self.account
        guard let list = await answer(peer, account, {
            try await self.api.scheduledAction(peer: Self.number(peer), id: Self.number(id), sendNow: .bool(sendNow))
        }), current(peer, account) else { return nil }
        TGHaptics.success()
        store.toast = store.t(sendNow ? "Enviado." : "Saved.")
        return TGMessage.list(list).filter { topic == nil || $0.topicID == topic?.id }
    }

    /// 4.3: new words (nil keeps them), a new time or both for a message for later: the list that is left,
    /// or nil when it failed (the reason is the toast).
    /// The time a message for later keeps when only its words or its file change.
    static func keptTime(_ message: TGMessage) -> String {
        message.whenOnline ? "online" : TGScheduleSheet.stamp(Date(timeIntervalSince1970: message.scheduled ?? Date().timeIntervalSince1970))
    }

    /// 4.3: saves the edit of a message for later made in the input bar, then shows the list again. Only what
    /// changed goes: the same words keep their formatting and custom emoji; a new attachment takes the place of
    /// its photo, video or file.
    private func submitScheduled(_ scheduled: TGMessage, text: String, spans: JSONValue?, custom: JSONValue?) async -> Bool {
        guard let peer else { return false }
        let account = self.account, file = attachments.first
        let session = editSession, words = (composerText, composerEmoji, composerFormats)
        // New words, formatting or custom emoji (the ones it came with are the same words' own).
        let changed = text != (scheduled.words ?? "") || !composerFormats.isEmpty
            || composerEmoji != (scheduled.body == (scheduled.words ?? "") ? scheduled.emoji : [])
        guard changed || file != nil else {
            cancelEditing()
            tool = .scheduled
            return true
        }
        // A text alone cannot become empty; a photo's or a file's caption can.
        let media = scheduled.kind != nil && scheduled.kind != "webpage"
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || file != nil || media else { return false }
        draftTask?.cancel()
        let done = await write { [self] in
            await run(peer, account) {
                try await (account.map { self.api.bound(to: $0) } ?? self.api).scheduledEdit(peer: Self.number(peer), id: Self.number(scheduled.id),
                                                 schedule: .string(Self.keptTime(scheduled)),
                                                 text: changed ? .string(text) : nil, spans: changed ? spans : nil,
                                                 custom: changed ? custom : nil, media: file.map { .string($0.key) })
            }
        }
        guard done, current(peer, account), session == editSession else { return false }
        if let file { attachments.removeAll { $0.key == file.key } }
        // The confirmation belongs to the submitted words and file, not later edits.
        guard (composerText, composerEmoji, composerFormats) == words,
              attachments.isEmpty, uploading == 0 else { return true }
        cancelEditing()
        TGHaptics.success()
        store.toast = store.t("Saved.")
        tool = .scheduled
        return true
    }

    public func scheduledEdit(_ id: Int64, text: String?, when: String) async -> [TGMessage]? {
        guard let peer else { return nil }
        let account = self.account
        guard let list = await answer(peer, account, {
            try await (account.map { self.api.bound(to: $0) } ?? self.api).scheduledEdit(peer: Self.number(peer), id: Self.number(id), schedule: .string(when),
                                             text: text.map(JSONValue.string))
        }), current(peer, account) else { return nil }
        TGHaptics.success()
        store.toast = store.t("Saved.")
        return TGMessage.list(list).filter { topic == nil || $0.topicID == topic?.id }
    }

    /// An article whole (app.js articleView): its text and how many photos its carousel has.
    public func article(_ id: Int64) async -> (text: String, photos: Int)? {
        guard let peer else { return nil }
        let account = self.account
        guard let data = await answer(peer, account, { try await self.api.article(peer: Self.number(peer), id: Self.number(id)) }),
              current(peer, account) else { return nil }
        return (data["text"]?.string ?? "", Int(data["photos"]?.int ?? 0))
    }

    // MARK: phase 3g: the message's tools and the outbox

    /// «Reintentar» a message the outbox could not send; the `outbox` event shows it going.
    @discardableResult
    public func retryPending(_ key: String) async -> Bool {
        guard let peer else { return false }
        return await run(peer, account) { try await self.api.outboxRetry(peer: Self.number(peer), key: .string(key)) }
    }

    /// «Eliminar» a message still in the outbox: it is not sent.
    @discardableResult
    public func removePending(_ key: String) async -> Bool {
        guard let peer else { return false }
        return await run(peer, account) { try await self.api.outboxRemove(peer: Self.number(peer), key: .string(key)) }
    }

    /// «Editar» a message waiting to be sent (app.js editPending); false, and why as a notice, when it could not change.
    public func editPending(_ key: String, text: String) async -> Bool {
        let text = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let peer, !text.isEmpty else { return false }
        return await run(peer, account) {
            try await self.api.outboxEdit(peer: Self.number(peer), key: .string(key), text: .string(text))
        }
    }

    /// The languages «Translation» offers (app.js TRANSLATE_LANGS), the app's own first.
    public var translationLanguages: [(code: String, name: String)] {
        let mine = interfaceLanguage
        return TGMessageTool.languages.filter { $0.code == mine } + TGMessageTool.languages.filter { $0.code != mine }
    }

    /// The app's language as Telegram takes it (app.js interfaceLanguage): its base, Occitan as Catalan,
    /// Aragonese as Spanish.
    var interfaceLanguage: String {
        TGTranslationTarget.code(store.language) ?? "en"
    }

    var preferredTranslation: String? {
        store.theme.presentation.translation.resolve(appLanguage: store.language)
    }

    /// «Translation» of one message (app.js translateMessage): shown in a sheet, or «Sin resultados.».
    public func translate(_ message: TGMessage, to language: String) async {
        guard let peer else { return }
        let account = self.account, place = place
        guard let result = await answer(peer, account, {
            try await self.api.translate(peer: Self.number(peer), ids: .array([Self.number(message.id)]), language: .string(language))
        }), !store.locked, current(peer, account, place: place) else { return }
        if let value = result[String(message.id)] {
            tool = .result(title: store.t("Translation"), text: value["text"]?.string ?? "")
        } else {
            store.toast = store.t("Sin resultados.")
        }
    }

    // MARK: phase 3l: the chat translated automatically (app.js translateChat, translatePending, toggleOriginal)

    /// «Traducción automática (Premium)» is offered here: in a chat or a post's comments, never a secret chat's
    /// (a topic's is not: its menu is the topic's).
    public var offersTranslation: Bool {
        peer != nil && topic == nil && !awaitingThread && store.settings["advanced_features"]?["chat_translation"]?.bool != false
    }

    /// The translation `message` shows while the chat is translated; nil when it has none (yet).
    public func translation(_ message: TGMessage) -> TGTranslation? {
        guard translatingTo != nil, !message.service, translationScope.includes(outgoing: message.out),
              let found = translated[message.id],
              !found.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return nil }
        return found
    }

    private func changeTranslationScope(_ scope: TGTranslationTarget.Scope) {
        guard translationScope != scope else { return }
        translationScope = scope
        translating?.cancel()
        translating = nil
        let visible = translationIDs()
        translated = translated.filter { visible.contains($0.key) }
        originals.formIntersection(visible)
        translatePending()
    }

    /// History pages and the shared chat_translation event can also carry cached translations.
    private func translationIDs() -> Set<Int64> {
        Set(messages.lazy.filter { !$0.service && self.translationScope.includes(outgoing: $0.out) }.map(\.id))
    }

    /// What an answer or an event says of the translation (`translate`, `translated`): another language (or the
    /// first answer, `fresh`) starts over; the same one adds what it brings (app.js applyChatTranslation).
    private func adoptTranslation(_ data: JSONValue?, fresh: Bool = false) {
        guard let data, data.object?.keys.contains("translate") == true else { return }
        let language = data["translate"]?.string.flatMap { $0.isEmpty ? nil : $0 }
        var found = language == nil ? [:] : TGTranslation.map(data["translated"])
        if !found.isEmpty {
            let visible = translationIDs()
            found = found.filter { visible.contains($0.key) }
        }
        if fresh || language != translatingTo {
            translating?.cancel()
            translating = nil
            translatingTo = language
            translated = found
            originals = []
        } else {
            translated.merge(found) { $1 }
        }
    }

    /// The translations of `fresh` messages that no longer say the same go (they are asked for again).
    private func retranslate(_ fresh: [TGMessage]) {
        guard translatingTo != nil else { return }
        for new in fresh where message(new.id).map({ $0.body != new.body || $0.out != new.out }) == true {
            translated[new.id] = nil
            originals.remove(new.id)
        }
    }

    /// Asks for the translations still missing: the newest 60 messages with words and none yet, a moment after
    /// (app.js translatePending), then the next ones. A failure is said once; nothing more is asked until the
    /// chat changes.
    public func translatePending() {
        guard let language = translatingTo, let peer, topic == nil, !awaitingThread, translating == nil else { return }
        let account = self.account, place = place, root = discussion?.root
        let scope = translationScope
        translating = Task { [weak self] in
            try? await Task.sleep(nanoseconds: 300_000_000)
            guard let self, !Task.isCancelled else { return }
            guard current(peer, account, place: place), translatingTo == language, translationScope == scope else {
                translating = nil
                return
            }
            let wanted = Array(messages.filter {
                !$0.service && scope.includes(outgoing: $0.out) &&
                    !$0.body.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty && self.translated[$0.id] == nil
            }.suffix(60))
            guard !wanted.isEmpty else {
                translating = nil
                return
            }
            let result: JSONValue
            do {
                result = try await api.translate(peer: Self.number(peer), ids: .array(wanted.map { Self.number($0.id) }),
                                                 language: .string(language), chat: .bool(true), threadRoot: root.map(Self.number))
            } catch {
                guard !Task.isCancelled else { return }
                if current(peer, account, place: place), translatingTo == language {
                    store.toast = store.failureText(error) ?? store.toast
                }
                return
            }
            guard !Task.isCancelled, current(peer, account, place: place), translatingTo == language,
                  translationScope == scope else { return }
            // Only what still says the same as when it was asked for (the rest is asked for again).
            for asked in wanted {
                guard let row = message(asked.id), row.body == asked.body, !row.service,
                      scope.includes(outgoing: row.out) else { continue }
                translated[asked.id] = TGTranslation(result[String(asked.id)]) ?? TGTranslation.empty
            }
            translating = nil
            translatePending()
        }
    }

    /// «Traducción automática (Premium)»: the chat (or the post's comments) into `language`, or back to the
    /// messages' own words when nil (app.js translateChat). Without Telegram Premium the core says so.
    public func translateChat(_ language: String?) async {
        guard let peer, offersTranslation else { return }
        let account = self.account, place = place, root = discussion?.root
        guard let result = await answer(peer, account, {
            try await self.api.setChatTranslation(peer: Self.number(peer), language: language.map(JSONValue.string),
                                                  threadRoot: root.map(Self.number))
        }), current(peer, account, place: place) else { return }
        adoptTranslation(result, fresh: true)
        translatePending()
    }

    /// «Mostrar original» under a translated message, and «Traducción» to see the translation again.
    public func toggleOriginal(_ id: Int64) {
        guard let message = message(id), translation(message) != nil else { return }
        if originals.contains(id) { originals.remove(id) } else { originals.insert(id) }
    }

    /// «Summarize with Telegram AI» (app.js summarizeMessage), in the app's language.
    public func summarize(_ message: TGMessage) async {
        guard let peer else { return }
        let account = self.account, loading = store.t("Cargando...")
        store.toast = loading
        guard let result = await answer(peer, account, {
            try await self.api.summarize(peer: Self.number(peer), id: Self.number(message.id), language: .string(self.interfaceLanguage))
        }), current(peer, account) else { return }
        if store.toast == loading { store.toast = nil }
        tool = .result(title: store.t("Summarize with Telegram AI"), text: result["text"]?.string ?? "")
    }

    /// «Transcribe audio» of a voice or round video message: as Telegram, the text opens under the player
    /// (pending while Telegram writes it; the `transcript` event brings the rest). A second tap closes it.
    public func transcribe(_ message: TGMessage) async {
        guard let peer, let index = messages.firstIndex(where: { $0.id == message.id }) else { return }
        if messages[index].transcriptOpen {
            messages[index].transcriptOpen = false
            return
        }
        messages[index].transcriptOpen = true
        if let text = messages[index].transcript, !text.isEmpty, !messages[index].transcriptPending { return }
        let account = self.account
        messages[index].transcriptPending = true
        guard let result = await answer(peer, account, {
            try await self.api.transcribe(peer: Self.number(peer), id: Self.number(message.id))
        }), current(peer, account) else {
            if let index = messages.firstIndex(where: { $0.id == message.id }) {
                messages[index].transcriptOpen = false
                messages[index].transcriptPending = false
            }
            return
        }
        if let index = messages.firstIndex(where: { $0.id == message.id }) {
            messages[index].transcript = result["text"]?.string ?? ""
            messages[index].transcriptPending = result["pending"]?.bool ?? false
        }
    }

    /// «Denunciar mensaje» (app.js reportMessage): Telegram answers with reasons to choose, a comment to
    /// write or that it was reported. True once reported.
    @discardableResult
    public func report(_ id: Int64, option: String = "", comment: String = "") async -> Bool {
        guard let peer, let account else { return false }
        guard let result = await answer(peer, account, {
            try await self.api.reportMessage(account: .string(account), peer: Self.number(peer), id: Self.number(id),
                                             option: .string(option), comment: .string(comment))
        }), current(peer, account) else { return false }
        if result["reported"]?.bool == true {
            tool = nil
            store.toast = store.t("Denuncia enviada a Telegram.")
            TGHaptics.success()
            return true
        }
        if let options = result["options"]?.array {
            tool = .reportReasons(id: id, title: result["title"]?.string ?? "", reasons: options.map {
                TGReportReason(text: $0["text"]?.string ?? "", option: $0["option"]?.string ?? "")
            })
        } else if result["comment"]?.bool == true {
            tool = .reportComment(id: id, option: result["option"]?.string ?? option, optional: result["optional"]?.bool ?? false)
        }
        return false
    }

    func quickReactions(_ message: TGMessage) async -> [String]? {
        guard let peer, let account, let data = try? await api.reactions(peer: Self.number(peer), id: Self.number(message.id)),
              current(peer, account) else { return nil }
        let quick = data["quick"]?.array?.compactMap(\.string)
        if let quick { quickByChat[Self.snapshotKey(account, peer)] = quick }
        return quick
    }

    /// 5.1: the message menu's reactions for the open chat as last answered, shown at once while asked again.
    func knownQuickReactions() -> [String]? {
        guard let peer, let account else { return nil }
        return quickByChat[Self.snapshotKey(account, peer)]
    }

    /// «Reactions»: every reaction this chat allows, and the custom emoji ones used lately (app.js reactionPicker).
    public func showReactions(_ message: TGMessage) async {
        guard let peer else { return }
        let account = self.account
        guard let data = await answer(peer, account, {
            try await self.api.reactions(peer: Self.number(peer), id: Self.number(message.id))
        }), current(peer, account) else { return }
        tool = .reactions(id: message.id, values: data["standard"]?.array?.compactMap(\.string) ?? [],
                          custom: data["custom"]?.array?.compactMap(\.string) ?? [])
    }

    /// 4.3 (point 10): a long press on a reaction lists who reacted, starting on that reaction.
    public func showReactors(_ message: TGMessage, value: String) {
        guard peer != nil, !message.reactions.isEmpty else { return }
        tool = .reactors(id: message.id, value: value, reactions: message.reactions)
    }

    /// A page of who reacted to message [id] (with [value], or with anything when nil) and where the next starts.
    func reactors(id: Int64, value: String?, offset: String?) async throws -> (people: [TGReactor], next: String?) {
        guard let peer, let account else { throw CancellationError() }
        let answer = try await api.reactionList(account: .string(account), peer: Self.number(peer), id: Self.number(id),
                                                value: value.map { .string($0) }, offset: offset.map { .string($0) })
        guard current(peer, account) else { throw CancellationError() }
        let people = (answer["people"]?.array ?? []).compactMap(TGReactor.init)
        return (people, answer["next"]?.string)
    }

    /// A date as a message's menu writes it: «10 dic 2026, 12:30».
    func longDate(_ seconds: Double) -> String {
        let formatter = DateFormatter()
        formatter.locale = TGJoined.locale(store.language)
        formatter.dateStyle = .medium
        formatter.timeStyle = store.settings["show_seconds"]?.bool == true ? .medium : .short
        return formatter.string(from: Date(timeIntervalSince1970: seconds))
    }

    /// 5.0: in numbers, as the core writes when a message was read («10/12/2026 12:32», or the time alone today), so
    /// «Read» and «Edited» read alike and each fits on one line of the menu.
    private func menuDate(_ seconds: Double) -> String {
        let date = Date(timeIntervalSince1970: seconds)
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        let time = store.settings["show_seconds"]?.bool == true ? "HH:mm:ss" : "HH:mm"
        formatter.dateFormat = Calendar.current.isDateInToday(date) ? time : "dd/MM/yyyy " + time
        return formatter.string(from: date)
    }

    public func editedLine(_ message: TGMessage) -> String? {
        message.editedAt.map { seconds in
            let today = Calendar.current.isDateInToday(Date(timeIntervalSince1970: seconds))
            return store.t(today ? "Edited today at" : "Edited at") + " " + menuDate(seconds)
        }
    }

    /// Whether Telegram can tell when a message was read (mobile_controls.js showMessageDates): a recent
    /// message of mine in a private chat (once read) or in a group.
    public func knowsReadTime(_ message: TGMessage, chat: TGChat) -> Bool {
        guard message.out, !message.service, !chat.isSelf, let date = message.date, ["user", "group"].contains(chat.kind)
        else { return false }
        return Date().timeIntervalSince1970 - date <= 7 * 86400 && (chat.kind != "user" || message.read)
    }

    /// «✓✓ Read time · 12:32», or for a group when its first reader read it and how many did; nil (and why as
    /// a notice unless `quiet`) when Telegram does not say.
    public func readLine(_ message: TGMessage, chat: TGChat, quiet: Bool = true) async -> String? {
        guard let peer, let account, knowsReadTime(message, chat: chat) else { return nil }
        let work = {
            try await self.api.messageReadDetails(account: .string(account), peer: Self.number(peer),
                                                  id: Self.number(message.id), group: .bool(chat.kind == "group"))
        }
        let details: JSONValue?
        if quiet { details = try? await work() } else { details = await answer(peer, account, work) }
        guard let details, current(peer, account) else { return nil }
        let prefix = "✓✓ " + store.t("Read at") + " "
        let today = "✓✓ " + store.t("Read today at") + " "
        if let clock = details["today"]?.string, !clock.isEmpty { return today + clock }
        if let read = details["read"]?.string, !read.isEmpty { return prefix + read }
        if let readers = details["readers"]?.array, let first = readers.first?["date"]?.double {
            let sameDay = Calendar.current.isDateInToday(Date(timeIntervalSince1970: first))
            return (sameDay ? today : prefix) + menuDate(first) + " (\(readers.count))"
        }
        return nil
    }

    // MARK: phase 3h: stickers and custom emoji

    /// Puts `alt` in the composer, after its text (iOS 17's text field does not tell where the cursor
    /// is); with `id` it is a custom emoji, which goes with the message and the draft (app.js
    /// insertDraftEmoji). `at` (UTF-16) puts it elsewhere.
    public func insertEmoji(_ alt: String, id: String? = nil, at: Int? = nil, focus: Bool = true) {
        guard peer != nil, !alt.isEmpty else { return }
        let units = Array(composerText.utf16)
        let place = min(max(at ?? units.count, 0), units.count)
        let text = String(decoding: units[..<place], as: UTF16.self) + alt + String(decoding: units[place...], as: UTF16.self)
        var emoji = composerEmoji
        do {
            // Those after it move; one it fell inside is gone.
            let length = alt.utf16.count
            emoji = emoji.compactMap { item in
                if item.at + item.alt.utf16.count <= place { return item }
                guard item.at >= place else { return nil }
                var moved = item
                moved.at += length
                return moved
            }
            if let id { emoji.append(TGDraftEmoji(id: id, alt: alt, at: place)) }
        }
        changed(text, emoji: emoji)
        composerRevision += 1
        if focus { composerFocus += 1 }
    }

    func useSuggestedEmoji(_ alt: String, id: String, at start: Int) {
        let end = start + alt.utf16.count
        guard peer != nil, start >= 0, end <= composerText.utf16.count,
              (composerText as NSString).substring(with: NSRange(location: start, length: end - start)) == alt else { return }
        var entries = composerEmoji.filter { $0.at + $0.alt.utf16.count <= start || $0.at >= end }
        entries.append(TGDraftEmoji(id: id, alt: alt, at: start))
        changed(composerText, emoji: entries.sorted { $0.at < $1.at })
        composerRevision += 1
        composerFocus += 1
    }

    func deleteLastCharacter() {
        guard peer != nil, !composerText.isEmpty else { return }
        let text = String(composerText.dropLast())
        changed(text, emoji: TGDraftEmoji.follow(composerEmoji, from: composerText, to: text))
        composerRevision += 1
    }

    /// Sends a sticker (app.js send_sticker): to this chat or topic, answering what the composer answers.
    @discardableResult
    public func sendSticker(_ id: String) async -> Bool {
        guard editing == nil else { return false }
        return await compose { peer, reply, account, thread, topic in
            try await self.api.sendSticker(peer: peer, id: .string(id), replyTo: reply, threadRoot: thread, account: account,
                                           topicId: topic)
        }
    }

    /// «View pack»: the pack of a sticker or custom emoji (it fails with the core's reason).
    public func packOf(_ id: String) async throws -> TGPackInfo {
        let answer = try await api.stickerPackOf(id: .string(id))
        guard let pack = TGStickerPack(answer["pack"]) else { throw TGClientError.core(store.t("Pack unavailable.")) }
        return TGPackInfo(pack: pack, installed: answer["installed"]?.bool == true,
                          documents: TGStickerDoc.list(answer["documents"]))
    }

    /// «Save pack»: true when Telegram archived older packs to make room for it (the sheet says so,
    /// as it says why it failed: a notice would stay under it).
    public func installPack(_ id: String) async throws -> Bool {
        let result = try await api.installPack(id: .string(id))
        TGHaptics.success()
        return result["archived"]?.bool == true
    }

    // MARK: selecting several messages

    /// The chosen messages, oldest first.
    public var selected: [TGMessage] {
        guard let selection else { return [] }
        return messages.filter { selection.contains($0.id) }
    }

    /// «Select»: chooses a message or lets it go; leaving none ends the selection.
    public func toggleSelected(_ id: Int64) { toggleSelected([id]) }

    /// 4.3: an album is chosen (or left) whole.
    public func toggleSelected(_ ids: [Int64]) {
        let usable = ids.filter { message($0)?.service == false }
        guard !usable.isEmpty else { return }
        var chosen = selection ?? []
        if usable.allSatisfy(chosen.contains) { chosen.subtract(usable) } else { chosen.formUnion(usable) }
        selection = chosen.isEmpty ? nil : chosen
        TGHaptics.tap()
    }

    public func selectAll() {
        let all = Set(messages.filter { !$0.service }.map(\.id))
        selection = all.isEmpty ? nil : all
    }

    public func clearSelection() { selection = nil }

    /// What «Copy text» copies of several messages: «who: text», a blank line between them (app.js).
    public func transcript(_ chosen: [TGMessage], chat: TGChat) -> String {
        chosen.map { ($0.sender.isEmpty ? chat.name : $0.sender) + ": " + $0.body }.joined(separator: "\n\n")
    }

    /// Deletes the chosen messages and ends the selection.
    @discardableResult
    public func deleteSelected(everyone: Bool) async -> Bool {
        guard let peer, let selection, !selection.isEmpty else { return false }
        let account = self.account
        let ids = JSONValue.array(selection.sorted().map(Self.number))
        let done = await run(peer, account) {
            try await self.api.deleteMany(peer: Self.number(peer), ids: ids, everyone: .bool(everyone), account: account.map(JSONValue.string))
        }
        if done, current(peer, account) { self.selection = nil }
        return done
    }

    /// «Save to Saved Messages», one message or several.
    @discardableResult
    public func saveToSaved(_ ids: [Int64]) async -> Bool {
        guard let peer, let first = ids.first else { return false }
        let account = self.account
        let result = await answer(peer, account) {
            ids.count == 1
                ? try await self.api.saveToSaved(peer: Self.number(peer), id: Self.number(first))
                : try await self.api.forwardMany(peer: Self.number(peer), ids: .array(ids.sorted().map(Self.number)), destination: "me",
                                                 account: account.map(JSONValue.string))
        }
        guard let result else { return false }
        store.toast = store.t(result["queued"]?.bool == true ? "Accion guardada; se enviara al volver la conexion." : "Saved.")
        TGHaptics.success()
        return true
    }

    // MARK: pinned messages and going to a message

    public func isPinned(_ id: Int64) -> Bool { pinned.contains { $0.id == id } }

    /// The chat's pinned messages again; what was known stays while offline (app.js loadPinned).
    /// 5.1: the core says nothing when someone else unpins a message: the pinned bar is asked again when the header
    /// comes back (on reconnecting and on status changes) and when the app returns, at most once a minute, so an
    /// unpinned message does not stay over the chat for the whole visit.
    private var pinnedChecked = Date.distantPast

    public func refreshPinnedSoon() {
        guard peer != nil, Date().timeIntervalSince(pinnedChecked) > 60 else { return }
        Task { await loadPinned() }
    }

    public func loadPinned() async {
        guard let peer else { return }
        pinnedChecked = Date()
        let account = self.account, place = place
        guard let list = try? await api.pinned(peer: Self.number(peer), threadRoot: thread), list.array != nil,
              current(peer, account, place: place) else { return }
        let next = TGMessage.list(list)
        if next != pinned { pinned = next }
    }

    /// «Fijar» / «Desfijar» a message.
    @discardableResult
    public func pin(_ id: Int64, unpin: Bool = false) async -> Bool {
        guard let peer else { return false }
        let account = self.account
        let result = await answer(peer, account) {
            try await self.api.pinMessage(peer: Self.number(peer), id: Self.number(id), unpin: .bool(unpin))
        }
        guard let result else { return false }
        if result["queued"]?.bool == true {
            store.toast = store.t("Accion guardada; se enviara al volver la conexion.")
        } else if current(peer, account) {
            // Shown at once; Telegram's list confirms it.
            if unpin { pinned.removeAll { $0.id == id } } else if !isPinned(id), let message = message(id) { pinned.insert(message, at: 0) }
            await loadPinned()
        }
        TGHaptics.success()
        return true
    }

    // MARK: phase 3i: formatting while writing, the text's links and «Buscar en el chat»

    /// `style` over the composer's [start, end) (UTF-16, app.js applyFormat): it goes on, or comes off that
    /// very span; «clear» takes off what touches it (all of it with nothing chosen). False when there is
    /// nothing to format. With `caret` the composer takes its text again and the keyboard comes back (after
    /// the link's sheet, or on iOS 17); the format bar moves the cursor itself.
    @discardableResult
    public func format(_ style: String, start: Int, end: Int, argument: String = "", caret: Bool = true) -> Bool {
        guard peer != nil else { return false }
        let length = composerText.utf16.count
        let from = min(max(min(start, end), 0), length), to = min(max(max(start, end), 0), length)
        if style == "clear" {
            composerFormats = TGDraftFormat.cleared(composerFormats, start: from, end: to)
        } else {
            guard from < to else { return false }
            composerFormats = TGDraftFormat.applied(composerFormats, text: composerText, start: from, end: to, style: style,
                                                    argument: argument)
        }
        if caret {
            composerRevision += 1
            composerFocus += 1
        }
        saveDraftSoon()
        return true
    }

    /// A link to `address` over [start, end); false, with a notice, when it is not an https://, http:// or tg:// one.
    @discardableResult
    public func formatLink(start: Int, end: Int, address: String) -> Bool {
        let value = address.trimmingCharacters(in: .whitespacesAndNewlines)
        guard TGDraftFormat.validAddress(value) else {
            store.toast = store.t("Use an https://, http:// or tg:// link.")
            TGHaptics.error()
            return false
        }
        return format("link", start: start, end: end, argument: value)
    }

    /// A @username's chat (app.js openTelegramName); nil, with a notice, when there is none.
    public func chatNamed(_ name: String) async -> TGChat? {
        do {
            return TGChat(try await api.resolve(value: .string("@" + name)))
        } catch {
            store.toast = store.failureText(error) ?? store.toast
            TGHaptics.error()
            return nil
        }
    }

    /// 5.1.1: «Reenviado de X», as in Telegram: the chat or channel `message` (in `peer`) was forwarded from and the
    /// message to show there (nil: the chat alone). Nil, with Telegram's notice («The account was hidden by the user.»,
    /// «This channel is private.»), when it cannot be opened.
    public func forwardOrigin(peer: Int64, message: Int64) async -> (chat: TGChat, message: Int64?)? {
        do {
            let answer = try await api.forwardOrigin(peer: Self.number(peer), id: Self.number(message),
                                                     account: account.map(JSONValue.string))
            if let notice = answer["notice"]?.string, !notice.isEmpty {
                store.toast = notice
                return nil
            }
            guard let chat = TGChat(answer["chat"]) else { return nil }
            return (store.peerPalette.apply(chat), answer["message"]?.int)
        } catch {
            store.toast = store.failureText(error) ?? store.toast
            TGHaptics.error()
            return nil
        }
    }

    /// 5.1.1: a tap on «Reenviado de X» (Clásico and Moderno): the original chat at the original message, as a tap on a
    /// t.me/canal/123 link opens it; a public channel this account has not joined opens as a preview with «Join». In
    /// this very chat it only brings the message into view; Telegram's notice when the origin cannot be opened.
    func openForwardOrigin(_ message: Int64, navigate: @escaping (TGRoute) -> Void) {
        guard let peer, selection == nil, !forwardOpening else { return }
        forwardOpening = true
        Task {
            defer { forwardOpening = false }
            guard let found = await forwardOrigin(peer: peer, message: message), self.peer == peer else { return }
            if found.chat.id == peer {
                if let id = found.message, id != message {
                    returnTo.append(message)
                    await jump(id)
                }
                return
            }
            TGHaptics.tap()
            navigate(.chat(found.chat))
            if let id = found.message { await jumpWhenOpen(found.chat.id, id) }
        }
    }

    /// «Buscar en el chat» (app.js searchInChat): this chat's (or topic's) messages with `query`, on `day`
    /// (that day here) when there is one; with only a day, its first message. Fails with the core's reason.
    public func search(_ query: String, day: Date? = nil) async throws -> [TGMessage] {
        guard let peer else { return [] }
        var date: JSONValue = .null, bounds: JSONValue = .null
        if let day {
            let calendar = Calendar.current
            let start = calendar.startOfDay(for: day)
            let end = calendar.date(byAdding: .day, value: 1, to: start) ?? start.addingTimeInterval(86_400)
            let parts = calendar.dateComponents([.year, .month, .day], from: start)
            date = .string(String(format: "%04d-%02d-%02d", parts.year ?? 0, parts.month ?? 0, parts.day ?? 0))
            bounds = .array([.number(start.timeIntervalSince1970.rounded()), .number(end.timeIntervalSince1970.rounded())])
        }
        let answer = try await api.searchMessages(peer: Self.number(peer), query: .string(query.trimmingCharacters(in: .whitespacesAndNewlines)),
                                                  threadRoot: thread, date: date, dayBounds: bounds)
        return TGMessage.list(answer)
    }

    /// Phase 3n: «Ir al mensaje» from another screen (the download history): once `peer`'s screen has opened
    /// it and its messages came, `id` is brought into view.
    public func jumpWhenOpen(_ peer: Int64, _ id: Int64, topicID: Int64? = nil) async {
        let revision = store.revision
        for _ in 0..<200 {
            guard store.revision == revision, !store.locked else { return }
            if self.peer == peer, !loading, discussion == nil, topic?.id == topicID {
                await jump(id)
                return
            }
            try? await Task.sleep(nanoseconds: 100_000_000)
            if Task.isCancelled { return }
        }
    }

    /// Reading reactions never advances message history. In a topic the badge
    /// belongs to the topic, not to the total of every thread in the forum.
    var unreadReactionCount: Int {
        guard let peer, let account, current(peer, account), !store.locked, !preview,
              discussion == nil, !topicGone else { return 0 }
        return max(0, topic?.reactions ?? store.chats.chat(peer)?.reactions ?? 0)
    }

    enum ReactionRead: String { case next, seen, all }

    var unreadPollCount: Int {
        guard let peer, let account, current(peer, account), !store.locked, !preview,
              discussion == nil, !topicGone else { return 0 }
        return max(0, topic?.pollVotes ?? store.chats.chat(peer)?.pollVotes ?? 0)
    }

    var unreadMentionCount: Int {
        guard let peer, let account, current(peer, account), !store.locked, !preview,
              discussion == nil, !topicGone else { return 0 }
        return max(0, topic?.mentions ?? store.chats.chat(peer)?.mentions ?? 0)
    }

    /// The independent counters share the viewport policy. Each request
    /// concerns only one kind of unread content in one account and topic.
    func readReactions(_ action: ReactionRead, ids: Set<Int64> = [], votes: Bool = false, mentions: Bool = false,
                       reachedLastPoll: (@MainActor () -> Void)? = nil) async {
        guard !(votes && action == .seen) else { return }
        let marker: WritableKeyPath<TGMessage, Bool> = mentions ? \.unseenMention : votes ? \.unseenVotes : \.unseenReaction
        guard let peer, let account, !loading, !finding, (mentions ? unreadMentionCount : votes ? unreadPollCount : unreadReactionCount) > 0,
              !Task.isCancelled else { return }
        let session = composeSession
        let scope = place
        var body: [String: JSONValue] = ["peer": Self.number(peer), "account": .string(account),
                                        "action": .string(action.rawValue)]
        if let topicValue { body["topic_id"] = topicValue }
        let seen = ids.filter {
            !snapshotOnly.contains($0) && message($0)?[keyPath: marker] == true
                && (!mentions || message($0)?.canSeeMention == true)
        }
        if action == .seen {
            guard !seen.isEmpty else { return }
            body["ids"] = .array(seen.sorted().map(Self.number))
        }
        let result: JSONValue
        do {
            let client = api.bound(to: account)
            if mentions {
                result = try await client.mentions(account: .string(account), peer: Self.number(peer),
                                                  action: .string(action.rawValue), ids: body["ids"], topicId: topicValue)
            } else if votes {
                result = try await client.pollVotes(peer: Self.number(peer), action: .string(action.rawValue),
                                                    topicId: topicValue, account: .string(account))
            } else {
                result = try await client.call("unread_reactions", body)
            }
        } catch {
            if action != .seen, !Task.isCancelled, session == composeSession, current(peer, account, place: scope) {
                store.toast = store.failureText(error) ?? store.toast
            }
            return
        }
        guard !Task.isCancelled, session == composeSession, current(peer, account, place: scope),
              !store.locked, !preview, let remaining = result["count"]?.int, remaining >= 0 else { return }
        let count = Int(remaining)
        if mentions {
            if let topicID = topic?.id {
                if topic?.mentions != count { topic?.mentions = count }
                store.forums.mentionCount(count, for: peer, topic: topicID)
            } else {
                store.chats.mentionCount(count, for: peer)
            }
        } else if votes {
            if let topicID = topic?.id {
                if topic?.pollVotes != count { topic?.pollVotes = count }
                store.forums.pollVoteCount(count, for: peer, topic: topicID)
            } else {
                store.chats.pollVoteCount(count, for: peer)
            }
        } else if let topicID = topic?.id {
            if topic?.reactions != count { topic?.reactions = count }
            store.forums.reactionCount(count, for: peer, topic: topicID)
        } else {
            store.chats.reactionCount(count, for: peer)
        }
        if action == .next, count > 0, let id = result["id"]?.int, id > 0 {
            let previousFocus = focusRevision
            await jump(id)
            guard !Task.isCancelled, session == composeSession, current(peer, account, place: scope),
                  focusRevision != previousFocus, focus == id, var target = message(id) else { return }
            // An older cached page can predate the vote or reaction. The explicit
            // server target, once present, must still be measured on screen.
            if !target[keyPath: marker] {
                target[keyPath: marker] = true
                replace(target)
            }
            if votes, result["last"]?.bool == true, unreadPollCount > 0 { reachedLastPoll?() }
        } else if count == 0 || action == .all {
            var changed = false
            var page = messages
            for index in page.indices where page[index][keyPath: marker] {
                page[index][keyPath: marker] = false
                changed = true
            }
            if changed { messages = page }
        } else {
            for id in seen {
                guard var item = message(id), item[keyPath: marker] else { continue }
                item[keyPath: marker] = false
                replace(item)
            }
        }
    }

    /// Brings a message into view: the one loaded, or the messages around it (app.js jumpTo).
    public func jump(_ id: Int64) async {
        guard !Task.isCancelled, !awaitingThread, let peer else { return }
        navigationRequest &+= 1
        let request = navigationRequest, session = composeSession
        wantsLatest = false
        let account = self.account, place = place, topicValue = topicValue, root = discussion?.root, threaded = threadRoot != nil
        // A message only the snapshot shows may be gone from the first page: the messages around it are asked for.
        if message(id) == nil || snapshotOnly.contains(id) {
            let page = await answer(peer, account) {
                if let root {
                    try await self.api.context(peer: Self.number(peer), id: Self.number(id), account: account.map(JSONValue.string),
                                               threadRoot: Self.number(root))
                } else {
                    try await self.api.context(peer: Self.number(peer), id: Self.number(id), account: account.map(JSONValue.string),
                                               topicId: topicValue)
                }
            }
            guard let page, !Task.isCancelled, session == composeSession, request == navigationRequest,
                  current(peer, account, place: place) else { return }
            // A chat answers with the messages; a topic or a post's comments, with them and where the page before starts.
            var around = TGMessage.list(page.array != nil ? page : page["messages"])
            // The post stays above its comments (app.js jumpTo).
            if let post = message(root) { around = Self.merge([post], around) }
            guard around.contains(where: { $0.id == id }) else {
                store.toast = store.t("This message is no longer available in this chat.")
                TGHaptics.error()
                return
            }
            if threaded { cursor = page["next"] }
            messages = Self.ordered(around)
            snapshotOnly = []
            snapshotShown = []
            reachedStart = false
            olderFailures = 0
            newerFailures = 0
            detached = true
            wantsLatest = false
        }
        focus = id
        focusRevision += 1
    }

    /// Back to the newest messages after going to an old one.
    public func latest() async {
        guard !Task.isCancelled, let peer, detached else { return }
        navigationRequest &+= 1
        let request = navigationRequest, session = composeSession
        let account = self.account
        latestTimer?.cancel()
        if let discussion {
            // A post's newest comments come with `comments`' answer again.
            let place = place
            guard let answer = try? await api.comments(peer: Self.number(discussion.source), id: Self.number(discussion.post)),
                  !Task.isCancelled, session == composeSession, request == navigationRequest,
                  current(peer, account, place: place) else { return }
            messages = Self.merge(TGMessage(answer["root"]).map { [$0] } ?? [], TGMessage.list(answer["messages"]))
            cursor = answer["next"]
            reachedStart = answer["more"]?.bool != true
            detached = false
            focus = nil
            focusRevision += 1
            return
        }
        if let topic {
            // A topic's newest messages come with `forum_open`'s answer.
            guard let answer = try? await api.forumOpen(peer: Self.number(peer), topicId: Self.number(topic.id), account: account.map(JSONValue.string)),
                  !Task.isCancelled, session == composeSession, request == navigationRequest,
                  current(peer, account, place: .topic(topic.id)) else { return }
            messages = Self.ordered(TGMessage.list(answer["messages"]))
            cursor = answer["next"]
            reachedStart = answer["more"]?.bool != true
            detached = false
            focus = nil
            focusRevision += 1
            return
        }
        // The core answers with what it keeps (the messages around) and reads the newest again: its
        // `history` then replaces everything. It sends none when those messages already end at the newest.
        wantsLatest = true
        guard (try? await api.open(peer: Self.number(peer), read: preview ? .bool(false) : nil, account: account.map(JSONValue.string))) != nil else {
            if session == composeSession, request == navigationRequest { wantsLatest = false }
            return
        }
        guard session == composeSession, request == navigationRequest, current(peer, account), wantsLatest else { return }
        if Task.isCancelled { wantsLatest = false; return }
        detached = false
        focus = nil
        focusRevision += 1
        // No `history` came: those messages already ended at the newest. A later one is the usual kind again.
        latestTimer?.cancel()
        latestTimer = Task { [weak self] in
            try? await Task.sleep(nanoseconds: 6_000_000_000)
            guard !Task.isCancelled else { return }
            if self?.composeSession == session, self?.navigationRequest == request { self?.wantsLatest = false }
        }
    }

    /// The forum said something changed: this topic's name and what it allows, again (app.js refreshOpenForum).
    func refreshTopic(in forum: Int64, _ changed: Int64?) async {
        guard let peer, peer == forum, let topic, changed == nil || changed == topic.id else { return }
        let account = self.account
        guard let info = try? await api.forumTopicInfo(peer: Self.number(peer), topicId: Self.number(topic.id), account: account.map(JSONValue.string)),
              current(peer, account, place: .topic(topic.id)) else { return }
        if let fresh = TGForumTopic(info) {
            self.topic = fresh
            topicGone = false
        } else if info.isNull {
            // Telegram says it no longer exists.
            topicGone = true
        }
    }

    func applySavedTags(_ values: [String], id: Int64, me: Int64?) {
        guard let me, peer == me, account == store.account, !store.locked,
              var row = message(id), !row.legacyReactions else { return }
        row.savedTags = values
        row.reactions = values.map { TGReaction(value: $0, count: 1, chosen: true) }
        replace(row)
    }

    private func replace(_ message: TGMessage) {
        let index = TGChatRows.lowerBound(messages, message.id)
        if index < messages.count, messages[index].id == message.id, messages[index] != message {
            messages[index] = message
        }
    }

    private func upsert(_ message: TGMessage) {
        // A live tail is not contiguous with a search result or a long unread
        // stretch. Only newer() may advance that cursor, or it skips the gap.
        if detached, threadRoot == nil, let last = messages.last, message.id > last.id {
            if loadingNewer { receivedWhilePaging = true }
            return
        }
        if let last = messages.last, last.id >= message.id {
            let index = TGChatRows.lowerBound(messages, message.id)
            if messages[index].id != message.id { messages.insert(message, at: index) }
            else if messages[index] != message { messages[index] = message }
        } else {
            messages.append(message)
        }
    }

    // Refresh only the style fields. Replacing the whole history would disturb the reading position.
    func applyPeerPalette(_ palette: TGPeerPalette) {
        func updated(_ rows: [TGMessage]) -> [TGMessage]? {
            var result = rows, changed = false
            for (index, row) in rows.enumerated() {
                let author = palette.apply(row.peerStyle), reply = palette.apply(row.replyStyle)
                if author != row.peerStyle || reply != row.replyStyle {
                    result[index].peerStyle = author
                    result[index].replyStyle = reply
                    changed = true
                }
            }
            return changed ? result : nil
        }
        if let newRows = updated(messages) { messages = newRows }
        if let newPins = updated(pinned) { pinned = newPins }
    }

    // MARK: the core's events

    /// The conversation's events. True when the event was one of them (even for another chat).
    @discardableResult
    func receive(_ event: TGEvent) -> Bool {
        guard ["history", "history_error", "message", "edit", "delete", "read", "outbox", "draft", "header", "chat_translation", "reply_styles", "transcript"].contains(event.type)
        else { return false }
        // Comments asked for: the channel's own events are not theirs (app.js: open.thread).
        guard let peer, !awaitingThread, event.account == nil || event.account == account, event.data["peer"]?.int == peer else { return true }
        let data = event.data
        switch event.type {
        case "history_error":
            if threadRoot == nil, !historyReady { firstPageFailed = true; firstPage = .retry }
        case "history":
            // A topic's messages, or a post's comments, never come this way: `history` is the chat's own.
            guard threadRoot == nil else { return true }
            guard data["messages"]?.array != nil else {
                if !historyReady { firstPageFailed = true; firstPage = .retry }
                return true
            }
            cacheRecovery?.cancel()
            cacheRecovery = nil
            historyReady = true
            firstPage = .ready
            let fresh = Self.ordered(TGMessage.list(data["messages"]))
            adoptUnread(data)
            retranslate(fresh)
            defer {
                adoptTranslation(data)
                translatePending()
            }
            if wantsLatest {
                // The newest messages, asked for after going to an old one: nothing of before stays.
                messages = fresh
                detached = false
                wantsLatest = false
                reachedStart = false
                olderFailures = 0
                newerFailures = 0
                finishLoading()
                focus = nil
                focusRevision += 1
                return true
            }
            // Reading the messages around an old one: they stay until the newest are asked for.
            if detached { return true }
            // The snapshot shown while opening is no earlier page: kept before these, it could leave a gap.
            if loading, !snapshotShown.isEmpty { messages = withoutSnapshot(messages, before: fresh.first?.id) }
            // 5.1: the newest page no longer meets what is loaded (the app slept, the connection dropped): the
            // messages in between were missing without a sign. A reader at the end gets the newest; one reading
            // back keeps their place and reads on into the missing ones (`newer`).
            if !loading, let last = messages.last?.id, let first = fresh.first?.id, first > last,
               !fresh.contains(where: { $0.id == last }) {
                if readingHistory {
                    detached = true
                } else {
                    messages = fresh
                    reachedStart = false
                    olderFailures = 0
                }
                return true
            }
            // The latest messages again: the earlier pages already loaded stay before them (app.js).
            let oldest = fresh.first?.id ?? .max
            let start = TGChatRows.lowerBound(messages, oldest)
            if !messages[start...].elementsEqual(fresh) { messages.replaceSubrange(start..., with: fresh) }
            if loading { finishLoading() }
        case "message":
            // In a topic, only what is written to it (app.js: message.topic_id === open.topic.id); in a post's
            // comments, only what answers in them (message.thread_root === open.thread.root).
            if let message = TGMessage(data["message"]) {
                let belongs = topic.map { message.topicID == $0.id } ?? discussion.map { message.threadRoot == $0.root } ?? true
                if belongs {
                    // The sent copy takes the place of its outbox line in the same update.
                    // 5.1 (C3-16): the line whose words match, not just the oldest: a message of one's own from another
                    // device, or a scheduled one going out, took away a line whose copy had not come yet.
                    if message.out, !lingering.isEmpty, let key = lingeringMatch(message) {
                        lingering.removeAll { $0 == key }
                        pending.removeAll { $0.key == key }
                    }
                    snapshotOnly.remove(message.id)
                    upsert(message)
                    translatePending()
                    // 5.1: «… pinned …» (a service message answering the pinned one): the bar shows the new pin.
                    if message.service, message.replyTo != nil { Task { await loadPinned() } }
                }
            }
        case "transcript":
            // 4.3: a transcription asked for, or finished by Telegram later, goes under its message.
            guard let id = data["id"]?.int else { break }
            if let index = messages.firstIndex(where: { $0.id == id }) {
                snapshotOnly.remove(id)
                messages[index].transcript = data["text"]?.string ?? ""
                messages[index].transcriptPending = data["pending"]?.bool ?? false
            }
        case "edit":
            if let message = TGMessage(data["message"]) {
                retranslate([message])
                snapshotOnly.remove(message.id)
                replace(message)
                translatePending()
                // 5.1: the pinned bar says the edited words too (it kept the old ones until the chat opened again).
                if let index = pinned.firstIndex(where: { $0.id == message.id }), pinned[index] != message {
                    pinned[index] = message
                }
            }
        case "reply_styles":
            // A batched lookup of originals outside this page. IDs refer to the quoted messages.
            var originals: [Int64: (TGPeerStyle, String?, String?, String?)] = [:]
            for item in data["replies"]?.array ?? [] {
                guard let id = item["id"]?.int else { continue }
                originals[id] = (store.peerPalette.apply(TGPeerStyle(item["reply_style"])), item["reply_sender"]?.string,
                                 item["reply_text"]?.string.flatMap { $0.isEmpty ? nil : $0 },
                                 item["reply_kind"]?.string.flatMap { $0.isEmpty ? nil : $0 })
            }
            var updated = messages, changed = false
            for (index, message) in messages.enumerated() {
                // 5.1: the original's words and kind come with its author (they say what the reply answers).
                guard let reply = message.replyTo, let (style, name, text, kind) = originals[reply],
                      style != message.replyStyle || name != message.replySender
                        || (text != nil && text != message.replyText) || (kind != nil && kind != message.replyKind)
                else { continue }
                updated[index].replyStyle = style
                updated[index].replySender = name
                if let text { updated[index].replyText = text }
                if let kind { updated[index].replyKind = kind }
                changed = true
            }
            if changed { messages = updated }
        case "chat_translation":
            // Phase 3l: the chat's (or the post's comments') translation, from here or another of its windows.
            let root = data["thread_root"].flatMap { $0.isNull ? nil : $0.int }
            guard topic == nil, root == discussion?.root else { return true }
            adoptTranslation(data, fresh: true)
            translatePending()
        case "delete":
            let gone = Set(data["ids"]?.array?.compactMap(\.int) ?? [])
            // An unloaded original may only be present via reply_styles. Forget its author too.
            func retained(_ row: TGMessage) -> TGMessage? {
                if gone.contains(row.id) { return nil }
                guard let original = row.replyTo, gone.contains(original) else { return row }
                var updated = row
                updated.replySender = nil
                updated.replyStyle = TGPeerStyle()
                return updated
            }
            // 5.1: assigned only when something here went: every delete in any chat redrew the whole list.
            let kept = messages.compactMap(retained)
            if kept.count != messages.count {
                // 5.1: a message that goes fades out and the ones below close the gap (they snapped into place).
                withAnimation(UIAccessibility.isReduceMotionEnabled ? nil : .easeOut(duration: 0.2)) { messages = kept }
            } else if kept != messages {
                messages = kept
            }
            // 5.1: the bars close as they open, and a message deleted while being edited leaves the edit (its words
            // stayed in the composer as a new message).
            if let replyTo, gone.contains(replyTo) {
                withAnimation(barAnimation) { self.replyTo = nil }
                if draftReply == replyTo { draftReply = nil }
            }
            if let editing, gone.contains(editing) { cancelEditing() }
            if let selection {
                let left = selection.subtracting(gone)
                self.selection = left.isEmpty ? nil : left
            }
            let stay = pinned.compactMap(retained)
            if stay != pinned { pinned = stay }
        case "read":
            let top = data["max_id"]?.int ?? 0
            // One publication for a batch of ticks. Writing each subscript through @Published
            // separately can copy the entire history once for each message marked as read.
            var updated = messages, changed = false
            for index in updated.indices where updated[index].out && !updated[index].read && updated[index].id <= top {
                updated[index].read = true
                changed = true
            }
            if changed { messages = updated }
        case "outbox":
            receivedOutbox = true
            adoptOutbox(TGPending.list(data, thread: threadRoot))
        case "draft":
            // Each topic keeps its own draft (app.js: peer + '/' + thread_root).
            guard data["thread_root"]?.int == threadRoot, data["account"]?.string == nil || data["account"]?.string == account,
                  let record = data["record"], record.object != nil else { return true }
            // Even a local echo can report a newly protected cloud draft.
            // Status-only updates must not erase the open composer.
            receivedProtection = true
            updateDraftProtection(record)
            guard record["text"]?.string != nil else { return true }
            receivedDraft = true
            let text = record["text"]?.string ?? ""
            let reply = record["reply"]?.int
            // The same words can be reformatted on another device. Only suppress a
            // complete local echo in this topic, never a formatting-only cloud update.
            let emoji = TGDraftEmoji.list(record["custom"], text: text)
            let formats = TGDraftFormat.list(record["formats"], text: text)
            let words: TGComposerWords = (text, reply, emoji, formats)
            let echo = DraftEcho(root: threadRoot, words: words, files: TGAttachment.list(record["files"]).map(\.key),
                                 quality: record["photo_quality"]?.string ?? "sd")
            if let index = echoes.firstIndex(where: { $0.matches(echo) }) {
                echoes.remove(at: index)
                return true
            }
            let previous: TGComposerWords = (draft, draftReply, draftEmoji, draftFormats)
            if editing != nil {
                // A cloud update belongs to the suspended draft, never to the message being edited.
                if let held = beforeEdit, held == previous { beforeEdit = words }
            } else {
                if (composerText, replyTo, composerEmoji, composerFormats) == previous, previous != words {
                    composerText = text
                    composerEmoji = emoji
                    composerFormats = formats
                    replyTo = reply
                    composerRevision += 1
                }
                if uploading == 0, attachments.map(\.key) == draftFiles { adoptFiles(record) }
            }
            draft = text
            draftReply = reply
            draftEmoji = emoji
            draftFormats = formats
        default:
            // A post's comments say «Comments» and the channel's name instead.
            let next = data["status"]?.string ?? ""
            // 5.1: a fallback header (Telegram's could not be read) says what the list knows: it fills an empty
            // status but never replaces what a real header said in this visit.
            let fallback = event.type == "header" && data["fallback"]?.bool == true
            if event.type == "header", !fallback { realHeader = true }
            if discussion == nil, status != next, !(fallback && (realHeader || next.isEmpty)) { status = next }
            if event.type == "header", discussion == nil, let value = data["can_join"]?.bool, canJoin != value { canJoin = value }
            if event.type == "header" {
                adoptSending(data)
                refreshPinnedSoon()
            }
        }
        return true
    }

    /// 5.1 (C3-16): the lingering outbox line a message of one's own replaces: the one with its words, or for a message
    /// without words the oldest one carrying files; a message matching none replaces none (its line goes in 1.5 s).
    private func lingeringMatch(_ message: TGMessage) -> String? {
        let lines = lingering.compactMap { key in pending.first { $0.key == key } }
        let words = message.body.trimmingCharacters(in: .whitespacesAndNewlines)
        if let same = lines.first(where: { line in
            let said = (line.full.isEmpty ? line.text : line.full).trimmingCharacters(in: .whitespacesAndNewlines)
            return !said.isEmpty && (said == words || words.hasPrefix(said) || said.hasPrefix(words) && !words.isEmpty)
        }) { return same.key }
        // A photo, a voice message, a sticker: the oldest line that carries files (or the only one).
        guard words.isEmpty else { return nil }
        return lines.first(where: \.files)?.key ?? (lines.count == 1 ? lines.first?.key : nil)
    }

    /// 4.0.2: the outbox as the core sends it, except what was being sent and is now gone: Telegram took it and
    /// its copy is on the way, so its line stays (a second and a half at most) until that copy replaces it.
    private func adoptOutbox(_ next: [TGPending]) {
        guard pending != next else { return }
        let byKey = Dictionary(next.map { ($0.key, $0) }, uniquingKeysWith: { first, _ in first })
        let waiting = Set(lingering)
        let delivered = pending.filter { $0.state == "sending" && byKey[$0.key] == nil && !waiting.contains($0.key) }.map(\.key)
        if !waiting.isDisjoint(with: byKey.keys) { lingering.removeAll { byKey[$0] != nil } }
        if delivered.isEmpty, lingering.isEmpty { pending = next; return }
        lingering.append(contentsOf: delivered)
        let keep = Set(lingering)
        let known = Set(pending.map(\.key))
        let updated = pending.compactMap { old in byKey[old.key] ?? (keep.contains(old.key) ? old : nil) }
            + next.filter { !known.contains($0.key) }
        if pending != updated { pending = updated }
        guard !delivered.isEmpty else { return }
        let session = composeSession
        Task { @MainActor [weak self] in
            try? await Task.sleep(nanoseconds: 1_500_000_000)
            guard let self, self.composeSession == session else { return }
            let late = Set(delivered).intersection(self.lingering)
            guard !late.isEmpty else { return }
            self.lingering.removeAll { late.contains($0) }
            self.pending.removeAll { late.contains($0.key) }
        }
    }

    /// The core normally supplies strictly increasing IDs. Repair only a disordered page, keeping
    /// the last copy of any duplicate. Pinned messages and search results keep their own order.
    private static func ordered(_ page: [TGMessage]) -> [TGMessage] {
        for index in page.indices.dropFirst() where page[index - 1].id >= page[index].id {
            var byID: [Int64: TGMessage] = [:]
            for message in page { byID[message.id] = message }
            return byID.values.sorted { $0.id < $1.id }
        }
        return page
    }

    /// Most calls append one sent/received message or prepend a page. Merge overlapping pages in
    /// one pass, the second copy wins, without hashing and sorting the entire chat on each send.
    static func merge(_ first: [TGMessage], _ second: [TGMessage]) -> [TGMessage] {
        let a = ordered(first), b = ordered(second)
        guard let last = a.last, let start = b.first else { return a.isEmpty ? b : a }
        if last.id < start.id { return a + b }
        var result: [TGMessage] = []
        result.reserveCapacity(a.count + b.count)
        var i = 0, j = 0
        while i < a.count && j < b.count {
            if a[i].id < b[j].id {
                result.append(a[i])
                i += 1
            } else {
                if a[i].id == b[j].id { i += 1 }
                result.append(b[j])
                j += 1
            }
        }
        result.append(contentsOf: a[i...])
        result.append(contentsOf: b[j...])
        return result
    }
}
