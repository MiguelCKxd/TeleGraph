import Foundation
import WatchConnectivity

/// Counts already included in the dialog or topic page. Opening a list never
/// fetches individual chats or marks reactions or poll votes as seen.
struct WatchBadges {
    var mentions: Int?
    var reactions: Int?
    var pollVotes: Int?

    var caption: String {
        var labels: [String] = []
        if let mentions, mentions > 0 { labels.append("@\(mentions)") }
        if let reactions, reactions > 0 { labels.append("♡\(reactions)") }
        if let pollVotes, pollVotes > 0 { labels.append("📊\(pollVotes)") }
        return labels.joined(separator: "  ")
    }

    var spoken: String {
        var labels: [String] = []
        if let mentions, mentions > 0 { labels.append("\(mentions) " + L("Menciones sin leer", "Unread mentions")) }
        if let reactions, reactions > 0 { labels.append("\(reactions) " + L("Reacciones sin leer", "Unread reactions")) }
        if let pollVotes, pollVotes > 0 { labels.append("\(pollVotes) " + L("Votos de encuestas pendientes", "Unread poll votes")) }
        return labels.joined(separator: ", ")
    }
}

struct ChatItem: Identifiable, Codable, Hashable {
    let id: Int64
    let name: String
    let unread: Int
    var pinned: Bool? = nil
    let preview: String
    let kind: String?
    var forum: Bool? = nil
    var forum_as_messages: Bool? = nil
    var protected: Bool? = nil
    var has_link: Bool? = nil
    var account: String? = nil
    var bot_active_users: Int? = nil
    var bot_has_main_app: Bool? = nil
    // Optional for caches and iPhones from previous releases.
    var unread_mark: Bool? = nil
    var mentions: Int? = nil
    var reactions: Int? = nil
    var poll_votes: Int? = nil
    var can_send_as: Bool? = nil
    var sender_name: String? = nil
    var is_self: Bool? = nil

    var badges: WatchBadges { WatchBadges(mentions: mentions, reactions: reactions, pollVotes: poll_votes) }
    var unreadLabel: String? { unread > 0 ? "\(unread)" : (unread_mark == true ? "•" : nil) }
    var spokenUnread: String {
        guard unreadLabel != nil else { return "" }
        return (unread > 0 ? "\(unread) " : "") + L("sin leer", "unread")
    }

    var audience: String? {
        guard kind == "bot", let count = bot_active_users, count > 0 else { return nil }
        return count.formatted(.number.locale(Locale(identifier: WatchLanguage.current))) + " " + L("usuarios al mes", "monthly users")
    }

    func request(_ operation: String, topic: WatchTopic? = nil, parameters: [String: Any] = [:]) -> [String: Any] {
        var request = parameters
        request["op"] = operation
        if request["peer"] == nil { request["peer"] = id }
        if let account { request["account"] = account }
        if let topic { request["topic_id"] = topic.id }
        return request
    }
}

struct WatchLinkedChat: Decodable { let chat: ChatItem? }

struct WatchTopic: Identifiable, Decodable {
    let id: Int64
    let title: String
    let unread_count: Int
    var mentions: Int?
    var unread_mentions: Int?
    var unread_reactions: Int?
    var reactions: Int?
    var unread_poll_votes: Int?
    var poll_votes: Int?
    var has_draft: Bool?
    var badges: WatchBadges {
        WatchBadges(mentions: unread_mentions ?? mentions, reactions: unread_reactions ?? reactions, pollVotes: unread_poll_votes ?? poll_votes)
    }
    let closed: Bool
    let can_send: Bool
}

struct WatchTopicDraft: Decodable {
    let text: String?
    let protected: Bool?
    let conflict: Bool?
}

struct WatchPollPage: Decodable {
    struct Poll: Decodable {
        struct Answer: Decodable {
            let text: String
            let votes: Int?
        }
        let question: String
        let date: Double?
        let answers: [Answer]
        let total: Int?
    }
    let id: Int64?
    let count: Int
    let last: Bool?
    let poll: Poll?
}

struct WatchTopicCursor: Decodable {
    let peer: Int64
    let query: String
    let owner: String
    let seen: Int
    let pinned: [Int64]
    let offset_date: Int
    let offset_id: Int
    let offset_topic: Int
    var request: [String: Any] {
        ["peer": peer, "query": query, "owner": owner, "seen": seen, "pinned": pinned,
         "offset_date": offset_date, "offset_id": offset_id, "offset_topic": offset_topic]
    }
}

struct WatchTopicPage: Decodable {
    let topics: [WatchTopic]
    let next_cursor: WatchTopicCursor?
}

struct SecretInfoItem: Decodable {
    let layer: Int?
    let ttl: Int?
    let fingerprint_hex: String?
    let fingerprint_emojis: [String]?
}

struct MessageItem: Identifiable, Codable, Hashable {
    let id: Int64
    let sender: String
    let text: String
    let time: String
    let out: Bool
    let translatable: Bool?
    var sender_id: Int64?
    var date: Double?
    var edited_at: Double?
    var read: Bool?
    var color: Int?
    var editable: Bool?
    var edit_caption: String?
    var preview_kind: String?
    var ordinary_text: Bool?
    var member_tag: String?
    var reply_quote: String?
    var effect_id: String?
    var effect_emoji: String?
    var gif: Bool?
    var protected: Bool?
    var expires_at: Double?

    var expired: Bool {
        guard let expires_at else { return false }
        return !expires_at.isFinite || expires_at <= Date().timeIntervalSince1970
    }

    func clock(seconds: Bool?) -> String {
        guard let date, let seconds else { return time }
        let components = Calendar.current.dateComponents([.hour, .minute, .second], from: Date(timeIntervalSince1970: date))
        guard let hour = components.hour, let minute = components.minute, let second = components.second else { return time }
        return String(format: "%02d:%02d", hour, minute) + (seconds ? String(format: ":%02d", second) : "")
    }

    var emojiSize: CGFloat? {
        guard ordinary_text != true, !text.isEmpty else { return nil }
        var rows = 1, column = 0, longest = 0
        for char in text {
            if char.isNewline { rows += 1; column = 0; continue }
            if char.isWhitespace { continue }
            guard char.unicodeScalars.contains(where: {
                ($0.properties.isEmoji && $0.value > 127) || $0.value == 0x20e3
            }) else { return nil }
            column += 1; longest = max(longest, column)
        }
        guard longest > 0 else { return nil }
        let scale: [CGFloat] = [1, 0.84, 0.69, 0.53, 0.46, 0.38, 0.32, 0.27, 0.24, 0.21]
        let size = floor(94 * scale[min(10, max(rows, longest)) - 1])
        return max(13, min(size, 56, 128 / CGFloat(longest)))
    }

    func joins(_ other: Self?) -> Bool {
        guard let other, let sender_id, sender_id == other.sender_id, out == other.out,
              let date, let before = other.date, abs(date - before) <= 900 else { return false }
        return Calendar.current.isDate(Date(timeIntervalSince1970: date), inSameDayAs: Date(timeIntervalSince1970: before))
    }
}

struct WatchReadDetails: Decodable {
    struct Reader: Decodable { let date: Double }
    let read: String?
    let timestamp: Double?
    let readers: [Reader]?
}

struct SenderPortrait: Decodable { let image: Data? }

enum PhoneError: LocalizedError {
    case unreachable, failed(String), locked(String), accountChanged
    /// The core's answer (iPhone and watch alike) when a request belongs to an account that is no longer active.
    static let accountChangedMessage = "The active account changed."

    var errorDescription: String? {
        switch self {
        case .unreachable: return L("Abre TeleGraph en el iPhone.", "Open TeleGraph on your iPhone.")
        case .accountChanged: return L("La cuenta activa ha cambiado.", "The active account changed.")
        case .failed(let text), .locked(let text): return text
        }
    }

    /// A request given up because its screen went away: nothing to show.
    static func isCancellation(_ error: Error) -> Bool {
        error is CancellationError || (error as? URLError)?.code == .cancelled
    }

    /// The phone app's messages are locked: nothing of them may stay on the watch.
    static func isLocked(_ error: Error) -> Bool {
        if case PhoneError.locked = error { return true }
        return false
    }
}

/// 3.6: the last chat list and the latest messages of the most recent chats, kept on the watch
/// so the app opens at once and still shows something without the iPhone or the network.
/// Secret chats keep neither messages nor previews; the phone's message lock, unlinking the
/// watch's own account and an account change clear what belongs to them.
enum WatchCache {
    static let chatsKept = 12, messagesKept = 25
    private struct Chats: Codable { var account: String?; var chats: [ChatItem]; var version: Int? }

    private static let folder: URL = {
        let url = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("watch-cache", isDirectory: true)
        try? FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }()

    private static func source(_ own: Bool) -> String { own ? "own" : "phone" }

    private static func safe(_ text: String) -> String {
        String(text.map { $0.isLetter || $0.isNumber || $0 == "-" ? $0 : "_" })
    }

    private static func isSecret(_ chat: ChatItem) -> Bool { chat.kind == "secret" || chat.id < -2_000_000_000_000 }

    private static func messagesFile(_ chat: ChatItem, topic: WatchTopic?, own: Bool) -> URL {
        var name = "m-\(source(own))-\(safe(chat.account ?? ""))-\(chat.id)"
        if let topic { name += "-t\(topic.id)" }
        return folder.appendingPathComponent(name + ".json")
    }

    private static func read<T: Decodable>(_ url: URL, as type: T.Type) -> T? {
        guard let data = try? Data(contentsOf: url) else { return nil }
        return try? JSONDecoder().decode(type, from: data)
    }

    private static func write<T: Encodable>(_ value: T, to url: URL) {
        guard let data = try? JSONEncoder().encode(value) else { return }
        try? data.write(to: url, options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
    }

    static func chats(own: Bool) -> [ChatItem]? {
        guard let page = read(folder.appendingPathComponent("chats-\(source(own)).json"), as: Chats.self),
              let owner = page.account, !owner.isEmpty else { return nil }
        // Old local pages did not identify expiring or protected content.
        if own && page.version == nil { clear(own: true); return nil }
        return page.chats.filter { $0.account == owner }
    }

    static func save(chats: [ChatItem], own: Bool) {
        let url = folder.appendingPathComponent("chats-\(source(own)).json")
        let account = chats.first(where: { $0.account != nil })?.account
        if let previous = read(url, as: Chats.self), previous.account != account {
            removeMessages(own: own)  // another account: its messages go
        }
        let kept = chats.map { chat -> ChatItem in
            guard isSecret(chat) else { return chat }
            return ChatItem(id: chat.id, name: chat.name, unread: chat.unread, pinned: chat.pinned, preview: "",
                            kind: chat.kind, forum: chat.forum, has_link: chat.has_link, account: chat.account)
        }
        write(Chats(account: account, chats: kept, version: 2), to: url)
    }

    static func messages(_ chat: ChatItem, topic: WatchTopic? = nil, own: Bool) -> [MessageItem]? {
        guard !isSecret(chat) else { return nil }
        return read(messagesFile(chat, topic: topic, own: own), as: [MessageItem].self)?.filter { !$0.expired }
    }

    static func save(messages: [MessageItem], of chat: ChatItem, topic: WatchTopic? = nil, own: Bool) {
        guard !isSecret(chat) else { return }
        let target = messagesFile(chat, topic: topic, own: own)
        guard !messages.isEmpty else {
            try? FileManager.default.removeItem(at: target)
            return
        }
        write(Array(messages.suffix(messagesKept)), to: target)
        // Only the most recently read chats keep their messages.
        let manager = FileManager.default
        let files = ((try? manager.contentsOfDirectory(at: folder, includingPropertiesForKeys: [.contentModificationDateKey])) ?? [])
            .filter { $0.lastPathComponent.hasPrefix("m-") }
            .sorted {
                let a = (try? $0.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? .distantPast
                let b = (try? $1.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? .distantPast
                return a > b
            }
        for old in files.dropFirst(chatsKept) { try? manager.removeItem(at: old) }
    }

    private static func removeMessages(own: Bool) {
        let manager = FileManager.default
        for file in (try? manager.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)) ?? []
        where file.lastPathComponent.hasPrefix("m-\(source(own))-") {
            try? manager.removeItem(at: file)
        }
    }

    /// Everything of one connection (or of both).
    static func clear(own: Bool? = nil) {
        let manager = FileManager.default
        for file in (try? manager.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)) ?? [] {
            let name = file.lastPathComponent
            if let own, !(name == "chats-\(source(own)).json" || name.hasPrefix("m-\(source(own))-")) { continue }
            try? manager.removeItem(at: file)
        }
    }
}

/// Requests to the iPhone app: {"json": "<request>"} -> {"json": "<answer>"}.
final class Phone: NSObject, ObservableObject, WCSessionDelegate {
    static let shared = Phone()
    @Published var reachable = false
    @Published var newsRevision = ""

    override init() {
        super.init()
        if WCSession.isSupported() {
            WCSession.default.delegate = self
            WCSession.default.activate()
        }
    }

    /// 5.1: an answer the iPhone never sends (its app suspended mid-request, the link lost after sending) no
    /// longer leaves a spinner for ever: the request fails after `timeout`, and a screen that goes away stops waiting.
    func request<T: Decodable>(_ body: [String: Any], as type: T.Type, timeout: TimeInterval = 40) async throws -> T {
        let session = WCSession.default
        // 3.6: right after launch the session is still activating or finding the iPhone; wait a
        // moment (the cached screens are already showing) instead of failing at once.
        var waited = 0
        while !(session.activationState == .activated && session.isReachable) && waited < 12 && !Task.isCancelled {
            try? await Task.sleep(nanoseconds: 200_000_000)
            waited += 1
        }
        try Task.checkCancellation()
        guard session.activationState == .activated, session.isReachable else { throw PhoneError.unreachable }
        let payload = String(data: try JSONSerialization.data(withJSONObject: body), encoding: .utf8) ?? "{}"
        let waiter = OnceContinuation<[String: Any]>()
        let reply: [String: Any] = try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { continuation in
                guard waiter.start(continuation) else { return }
                session.sendMessage(["json": payload], replyHandler: { waiter.resume(.success($0)) },
                                    errorHandler: { waiter.resume(.failure($0)) })
                DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + timeout) {
                    waiter.resume(.failure(PhoneError.unreachable))
                }
            }
        } onCancel: {
            waiter.resume(.failure(CancellationError()))
        }
        try Task.checkCancellation()
        guard let text = reply["json"] as? String, let data = text.data(using: .utf8) else { throw PhoneError.failed("?") }
        if let failure = try? JSONDecoder().decode([String: String].self, from: data), let message = failure["error"] {
            if failure["code"] == "locked" {
                throw PhoneError.locked(message)
            }
            throw PhoneError.failed(message)
        }
        return try JSONDecoder().decode(T.self, from: data)
    }

    private var transfers: [String: OnceContinuation<Bool>] = [:]
    private let transferLock = NSLock()

    /// 3.6: a file for the iPhone app (a voice message), answered when the iPhone has it.
    /// The file is removed once delivered or failed. 5.1: true when delivered; false when the
    /// iPhone has not taken it within `patience` (WatchConnectivity keeps it queued and delivers
    /// it later), so the screen does not wait for ever. Matched by an identifier of its own, not
    /// by its path, which the system may give back in another form.
    func transfer(_ url: URL, request: [String: Any], patience: TimeInterval = 20) async throws -> Bool {
        let session = WCSession.default
        guard session.activationState == .activated, session.isReachable else { throw PhoneError.unreachable }
        let payload = String(data: try JSONSerialization.data(withJSONObject: request), encoding: .utf8) ?? "{}"
        let key = UUID().uuidString
        let waiter = OnceContinuation<Bool>()
        transferLock.withLock { transfers[key] = waiter }
        defer { _ = transferLock.withLock { transfers.removeValue(forKey: key) } }
        return try await withCheckedThrowingContinuation { continuation in
            waiter.start(continuation)
            session.transferFile(url, metadata: ["json": payload, "transfer": key])
            DispatchQueue.global(qos: .utility).asyncAfter(deadline: .now() + patience) {
                waiter.resume(.success(false))
            }
        }
    }

    func session(_ session: WCSession, didFinish fileTransfer: WCSessionFileTransfer, error: Error?) {
        try? FileManager.default.removeItem(at: fileTransfer.file.fileURL)
        guard let key = fileTransfer.file.metadata?["transfer"] as? String else { return }
        let waiter = transferLock.withLock { transfers[key] }
        if let error { waiter?.resume(.failure(error)) } else { waiter?.resume(.success(true)) }
    }

    @MainActor private func context(_ value: [String: Any]) {
        if let reset = value["watchReset"] as? String,
           UserDefaults.standard.string(forKey: "lastWatchReset") != reset {
            Engine.shared.resetPhone()
            UserDefaults.standard.set(reset, forKey: "lastWatchReset")
        }
        if let revision = value["newsRevision"] as? String { newsRevision = revision }
    }

    func session(_ session: WCSession, activationDidCompleteWith state: WCSessionActivationState, error: Error?) {
        DispatchQueue.main.async {
            self.reachable = session.isReachable
            self.context(session.receivedApplicationContext)
        }
    }

    func session(_ session: WCSession, didReceiveApplicationContext context: [String: Any]) {
        DispatchQueue.main.async { self.context(context) }
    }

    func sessionReachabilityDidChange(_ session: WCSession) {
        DispatchQueue.main.async { self.reachable = session.isReachable }
    }
}

/// A continuation resumed once, by whichever comes first: the answer, a timeout or a cancellation.
final class OnceContinuation<Value>: @unchecked Sendable {
    private let lock = NSLock()
    private var continuation: CheckedContinuation<Value, Error>?
    private var early: Result<Value, Error>?
    private var finished = false

    @discardableResult
    func start(_ continuation: CheckedContinuation<Value, Error>) -> Bool {
        lock.lock()
        if let early {
            lock.unlock()
            self.early = nil
            continuation.resume(with: early)
            return false
        }
        self.continuation = continuation
        lock.unlock()
        return true
    }

    func resume(_ result: Result<Value, Error>) {
        lock.lock()
        guard !finished else { lock.unlock(); return }
        finished = true
        guard let continuation else {
            early = result  // cancelled before the request went out
            lock.unlock()
            return
        }
        self.continuation = nil
        lock.unlock()
        continuation.resume(with: result)
    }
}

struct WatchMentionPage: Decodable, Sendable {
    let count: Int
    let id: Int64?
    let text: String?
    let date: Double?
    let needs_playback: Bool?
}

/// Compact pages only expose simple arguments and a narrow list of operations.
/// An unexpected page (including paid search or editing identities) is inert.
struct WatchTelegramAction: Decodable, Sendable, Identifiable {
    enum Argument: Decodable, Sendable {
        case number(Int64), string(String), flag(Bool)
        init(from decoder: Decoder) throws {
            let item = try decoder.singleValueContainer()
            if let value = try? item.decode(Bool.self) { self = .flag(value) }
            else if let value = try? item.decode(Int64.self) { self = .number(value) }
            else { self = .string(try item.decode(String.self)) }
        }
        var raw: Any {
            switch self {
            case .number(let value): value
            case .string(let value): value
            case .flag(let value): value
            }
        }
    }

    var id: String { page + title }
    let page: String
    let title: String
    var confirm: String?
    var replace: Bool?
    var args: [String: Argument]?

    func allowed(in section: String) -> Bool {
        switch section {
        case "calendar": ["calendar", "day", "open_media"].contains(page)
        case "forum_view", "forum_timeline": ["forum_view", "forum_timeline", "forum_open"].contains(page)
        case "effects": page == "effects"
        case "gif": page == "gif" || (page == "gif_apply" && !(confirm ?? "").trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
        case "identity": page == "identity" && (args ?? [:]).isEmpty
        case "shortcuts": ["shortcuts", "shortcut"].contains(page)
            || (page == "quick_send" && !(confirm ?? "").trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
        default: false
        }
    }
}

struct WatchTelegramPage: Decodable, Sendable {
    struct Row: Decodable, Sendable {
        let title: String
        let detail: String?
        let action: WatchTelegramAction?
        let selected: Bool?
    }
    struct Destination: Decodable, Sendable {
        struct Message: Decodable, Sendable { let text: String?; let date: Double? }
        let peer: Int64
        let topic_id: Int64?
        let id: Int64?
        let message: Message?
    }
    let title: String?
    let info: String?
    let month: String?
    var rows: [Row]?
    var more: WatchTelegramAction?
    let buttons: [WatchTelegramAction]?
    let done: Bool?
    let notice: String?
    let open: Destination?
}
