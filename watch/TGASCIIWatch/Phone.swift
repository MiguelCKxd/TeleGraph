import Foundation
import WatchConnectivity

struct ChatItem: Identifiable, Codable, Hashable {
    let id: Int64
    let name: String
    let unread: Int
    var pinned: Bool? = nil
    let preview: String
    let kind: String?
    var forum: Bool? = nil
    var has_link: Bool? = nil
    var account: String? = nil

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
    let closed: Bool
    let can_send: Bool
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
    case unreachable, failed(String), locked(String)
    var errorDescription: String? {
        switch self {
        case .unreachable: return L("Abre TeleGraph en el iPhone.", "Open TeleGraph on your iPhone.")
        case .failed(let text), .locked(let text): return text
        }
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
    private struct Chats: Codable { var account: String?; var chats: [ChatItem] }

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
        read(folder.appendingPathComponent("chats-\(source(own)).json"), as: Chats.self)?.chats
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
        write(Chats(account: account, chats: kept), to: url)
    }

    static func messages(_ chat: ChatItem, topic: WatchTopic? = nil, own: Bool) -> [MessageItem]? {
        guard !isSecret(chat) else { return nil }
        return read(messagesFile(chat, topic: topic, own: own), as: [MessageItem].self)
    }

    static func save(messages: [MessageItem], of chat: ChatItem, topic: WatchTopic? = nil, own: Bool) {
        guard !isSecret(chat), !messages.isEmpty else { return }
        write(Array(messages.suffix(messagesKept)), to: messagesFile(chat, topic: topic, own: own))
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

    func request<T: Decodable>(_ body: [String: Any], as type: T.Type) async throws -> T {
        let session = WCSession.default
        // 3.6: right after launch the session is still activating or finding the iPhone; wait a
        // moment (the cached screens are already showing) instead of failing at once.
        var waited = 0
        while !(session.activationState == .activated && session.isReachable) && waited < 12 && !Task.isCancelled {
            try? await Task.sleep(nanoseconds: 200_000_000)
            waited += 1
        }
        guard session.activationState == .activated, session.isReachable else { throw PhoneError.unreachable }
        let payload = String(data: try JSONSerialization.data(withJSONObject: body), encoding: .utf8) ?? "{}"
        let reply: [String: Any] = try await withCheckedThrowingContinuation { continuation in
            session.sendMessage(["json": payload], replyHandler: { continuation.resume(returning: $0) },
                                errorHandler: { continuation.resume(throwing: $0) })
        }
        guard let text = reply["json"] as? String, let data = text.data(using: .utf8) else { throw PhoneError.failed("?") }
        if let failure = try? JSONDecoder().decode([String: String].self, from: data), let message = failure["error"] {
            if failure["code"] == "locked" {
                WatchCache.clear(own: false)
                throw PhoneError.locked(message)
            }
            throw PhoneError.failed(message)
        }
        return try JSONDecoder().decode(T.self, from: data)
    }

    private var transfers: [URL: CheckedContinuation<Void, Error>] = [:]
    private let transferLock = NSLock()

    /// 3.6: a file for the iPhone app (a voice message), answered when the iPhone has it.
    /// The file is removed once delivered or failed.
    func transfer(_ url: URL, request: [String: Any]) async throws {
        let session = WCSession.default
        guard session.activationState == .activated, session.isReachable else { throw PhoneError.unreachable }
        let payload = String(data: try JSONSerialization.data(withJSONObject: request), encoding: .utf8) ?? "{}"
        let key = url.standardizedFileURL
        try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
            transferLock.lock()
            transfers[key] = continuation
            transferLock.unlock()
            session.transferFile(url, metadata: ["json": payload])
        }
    }

    func session(_ session: WCSession, didFinish fileTransfer: WCSessionFileTransfer, error: Error?) {
        let url = fileTransfer.file.fileURL
        try? FileManager.default.removeItem(at: url)
        transferLock.lock()
        let continuation = transfers.removeValue(forKey: url.standardizedFileURL)
        transferLock.unlock()
        if let error { continuation?.resume(throwing: error) } else { continuation?.resume() }
    }

    func session(_ session: WCSession, activationDidCompleteWith state: WCSessionActivationState, error: Error?) {
        DispatchQueue.main.async {
            self.reachable = session.isReachable
            self.newsRevision = session.receivedApplicationContext["newsRevision"] as? String ?? ""
        }
    }

    func session(_ session: WCSession, didReceiveApplicationContext context: [String: Any]) {
        guard let revision = context["newsRevision"] as? String else { return }
        DispatchQueue.main.async { self.newsRevision = revision }
    }

    func sessionReachabilityDidChange(_ session: WCSession) {
        DispatchQueue.main.async { self.reachable = session.isReachable }
    }
}
