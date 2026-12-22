// 4.0: the SwiftUI interface's client of the Python core's local server (see tools/api_schema.py).
// The typed calls are generated in Generated/TGAPI.swift; this file holds the transport.
import Foundation

/// Any JSON value, as the core sends and receives it.
public enum JSONValue: Codable, Hashable, Sendable {
    case null
    case bool(Bool)
    case number(Double)
    case string(String)
    case array([JSONValue])
    case object([String: JSONValue])

    public init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        if container.decodeNil() { self = .null }
        else if let value = try? container.decode(Bool.self) { self = .bool(value) }
        else if let value = try? container.decode(Double.self) { self = .number(value) }
        else if let value = try? container.decode(String.self) { self = .string(value) }
        else if let value = try? container.decode([JSONValue].self) { self = .array(value) }
        else { self = .object(try container.decode([String: JSONValue].self)) }
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .null: try container.encodeNil()
        case .bool(let value): try container.encode(value)
        case .number(let value):
            // Whole numbers travel as integers: Telegram ids do not fit a float's exponent form.
            if value.rounded() == value, abs(value) < 9.0e15 { try container.encode(Int64(value)) }
            else { try container.encode(value) }
        case .string(let value): try container.encode(value)
        case .array(let value): try container.encode(value)
        case .object(let value): try container.encode(value)
        }
    }

    public subscript(key: String) -> JSONValue? {
        if case .object(let value) = self { return value[key] }
        return nil
    }

    public subscript(index: Int) -> JSONValue? {
        if case .array(let value) = self, value.indices.contains(index) { return value[index] }
        return nil
    }

    public var string: String? { if case .string(let value) = self { return value }; return nil }
    public var bool: Bool? { if case .bool(let value) = self { return value }; return nil }
    public var double: Double? { if case .number(let value) = self { return value }; return nil }
    /// 5.1: a whole number outside Int64 (or NaN/infinity) is no number here instead of a crash.
    public var int: Int64? {
        guard let value = double, value.isFinite, value > -9.2e18, value < 9.2e18 else { return nil }
        return Int64(value)
    }
    public var array: [JSONValue]? { if case .array(let value) = self { return value }; return nil }
    public var object: [String: JSONValue]? { if case .object(let value) = self { return value }; return nil }
    public var isNull: Bool { self == .null }

    /// A typed model from this value (screens decode what they show).
    public func decode<T: Decodable>(_ type: T.Type) throws -> T {
        try JSONDecoder().decode(type, from: JSONEncoder().encode(self))
    }
}

extension JSONValue: ExpressibleByNilLiteral, ExpressibleByBooleanLiteral, ExpressibleByIntegerLiteral,
    ExpressibleByFloatLiteral, ExpressibleByStringLiteral, ExpressibleByArrayLiteral, ExpressibleByDictionaryLiteral {
    public init(nilLiteral: ()) { self = .null }
    public init(booleanLiteral value: Bool) { self = .bool(value) }
    public init(integerLiteral value: Int64) { self = .number(Double(value)) }
    public init(floatLiteral value: Double) { self = .number(value) }
    public init(stringLiteral value: String) { self = .string(value) }
    public init(arrayLiteral elements: JSONValue...) { self = .array(elements) }
    public init(dictionaryLiteral elements: (String, JSONValue)...) {
        self = .object(Dictionary(elements, uniquingKeysWith: { _, last in last }))
    }
}

public enum TGClientError: LocalizedError, Equatable {
    /// The core answered {"ok": false, "error": ...}: the text is already translated.
    case core(String)
    /// The local server refused the token (403) or does not know the method (404).
    case refused(Int)
    /// The local server is restarting (the app came back from the background).
    case reconnecting

    public var errorDescription: String? {
        switch self {
        case .core(let message): return message.isEmpty ? "Error" : message
        case .refused(let status): return "HTTP \(status)"
        case .reconnecting: return "The local server is reconnecting."
        }
    }
}

/// One event from GET /events.
public struct TGEvent: Decodable, Sendable {
    public let type: String
    public let data: JSONValue
    /// The active account when it was emitted; nil while locked.
    public let account: String?

    public var known: TGEventType? { TGEventType(rawValue: type) }
}

/// The connection to the core's local server: 127.0.0.1, a random port and a per-launch token.
public final class TGClient: @unchecked Sendable {
    /// 5.0: where the core listens. iOS closes the local server in the background and the app starts it again on
    /// another port; the same client (and the clients bound from it) then follow the new address.
    private final class Endpoint: @unchecked Sendable {
        private let lock = NSLock()
        private var url: URL
        private var secret: String

        init(port: Int, token: String) {
            url = URL(string: "http://127.0.0.1:\(port)")!
            secret = token
        }

        var base: URL { lock.lock(); defer { lock.unlock() }; return url }
        var token: String { lock.lock(); defer { lock.unlock() }; return secret }

        func move(port: Int, token: String) {
            lock.lock(); defer { lock.unlock() }
            url = URL(string: "http://127.0.0.1:\(port)")!
            secret = token
        }
    }

    private let endpoint: Endpoint
    public var base: URL { endpoint.base }
    private var token: String { endpoint.token }
    /// Set for a chat in its own window, bound to one account (X-TG-Window-Account).
    public let windowAccount: String?
    private let session: URLSession
    // Slow Telegram RPCs can occupy the entire general pool. Keep separate,
    // bounded routes for the permanent stream, cached snapshots and visible pages.
    private let eventSession: URLSession
    private let snapshotSession: URLSession
    private let newsSession: URLSession
    private let conversationSession: URLSession

    public init(port: Int, token: String, windowAccount: String? = nil) {
        endpoint = Endpoint(port: port, token: token)
        self.windowAccount = windowAccount
        let configuration = URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForRequest = 180  // the core bounds its own waits
        configuration.timeoutIntervalForResource = 24 * 3600
        configuration.httpMaximumConnectionsPerHost = 8
        configuration.urlCache = nil
        session = URLSession(configuration: configuration)
        configuration.httpMaximumConnectionsPerHost = 4
        snapshotSession = URLSession(configuration: configuration)
        configuration.httpMaximumConnectionsPerHost = 2
        // The per-request deadline covers silence. Also bound a trickling
        // response so it cannot retain a page connection indefinitely.
        configuration.timeoutIntervalForResource = 35
        conversationSession = URLSession(configuration: configuration)
        configuration.timeoutIntervalForRequest = 35
        newsSession = URLSession(configuration: configuration)
        // The server pings every 15 seconds. Reopen a silent socket without
        // waiting for an app background/foreground transition to replace it.
        configuration.timeoutIntervalForResource = 24 * 3600
        configuration.timeoutIntervalForRequest = 45
        eventSession = URLSession(configuration: configuration)
    }

    private init(sharing owner: TGClient, windowAccount: String) {
        endpoint = owner.endpoint
        session = owner.session
        eventSession = owner.eventSession
        snapshotSession = owner.snapshotSession
        newsSession = owner.newsSession
        conversationSession = owner.conversationSession
        self.windowAccount = windowAccount
    }

    /// The core's local server came back on `port` with `token`: every later request goes there.
    public func move(port: Int, token: String) { endpoint.move(port: port, token: token) }

    /// Keep a workflow on its starting account, including resource URLs, uploads and HTTP retries.
    public func bound(to account: String) -> TGClient {
        if windowAccount != nil { return self }
        return TGClient(sharing: self, windowAccount: account)
    }

    private func request(_ url: URL, method: String = "GET") -> URLRequest {
        var request = URLRequest(url: url)
        request.httpMethod = method
        request.setValue(token, forHTTPHeaderField: "X-TG-Token")
        if let windowAccount { request.setValue(windowAccount, forHTTPHeaderField: "X-TG-Window-Account") }
        return request
    }

    /// Losing a response does not imply the server skipped the operation.
    /// A second poll jump can miss the final poll and a repeated upload can
    /// create a second tone. Apply this regardless of the account transport.
    static func canReplay(_ method: String, accountBound: Bool) -> Bool {
        let oneShot = ["system_window", "window_send", "send", "send_files"]
        // A late second close can end a reopened chat. Open changes the
        // current peer and read state even if the HTTP response was lost.
        guard method != "open", method != "close", method != "forum_open" else { return false }
        guard method != "story_live", method != "publish_story", method != "folder_bulk", method != "reorder_folders", method != "call_link", method != "call_history_delete", method != "typing",
              method != "tone_change", method != "poll_votes", method != "telegram_panel", method != "mentions",
              method != "sticker_create", method != "mini_app_open", method != "mini_app_session",
              method != "ai_write", method != "ai_tone", method != "news_update", method != "news_action",
              !accountBound || !oneShot.contains(method) else { return false }
        return true
    }

    // Main-chat open/close only read or change local state. Topic and
    // restored-window lookups may contact Telegram.
    static func conversationTimeout(_ method: String, window: Bool) -> TimeInterval {
        method == "forum_open" || (method == "open" && window) ? 35 : 10
    }

    /// POST /api/<method>. Retries while the local server comes back, like the web interface did.
    public func call(_ method: String, _ params: [String: JSONValue]) async throws -> JSONValue {
        let transport: URLSession
        switch method {
        case "open", "close", "forum_open": transport = conversationSession
        case "news_page": transport = newsSession
        case "state", "native_look", "strings", "chats", "archived_unread", "news_kept", "history_cached":
            transport = snapshotSession
        case "folders" where params["refresh"]?.bool == false,
             "news_settings" where params["details"]?.bool != true:
            transport = snapshotSession
        default: transport = session
        }
        let body = try JSONEncoder().encode(JSONValue.object(params))
        var attempt = 0
        while true {
            try Task.checkCancellation()
            // Built for each attempt: a retry after the server moved goes to its new port.
            var request = request(base.appendingPathComponent("api/" + method), method: "POST")
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = body
            if transport === snapshotSession { request.timeoutInterval = 10 }
            if transport === conversationSession {
                request.timeoutInterval = Self.conversationTimeout(method, window: params["window"]?.bool == true)
            }
            do {
                let (data, response) = try await transport.data(for: request)
                let status = (response as? HTTPURLResponse)?.statusCode ?? 0
                guard status == 200 else { throw TGClientError.refused(status) }
                let answer = try JSONDecoder().decode(JSONValue.self, from: data)
                guard answer["ok"]?.bool == true else {
                    throw TGClientError.core(answer["error"]?.string ?? "Error")
                }
                return answer["result"] ?? .null
            } catch let error as URLError {
                if error.code == .cancelled || Task.isCancelled { throw CancellationError() }
                if method == "history_cached" ||
                    ((transport === snapshotSession || transport === newsSession) && error.code == .timedOut) {
                    throw TGClientError.reconnecting
                }
                guard Self.canReplay(method, accountBound: windowAccount != nil), attempt < 6 else {
                    throw TGClientError.reconnecting
                }
                attempt += 1
                try await Task.sleep(nanoseconds: UInt64(400_000_000 * attempt))
            }
        }
    }

    /// The URL of a GET resource (/media, /avatar...), with the token in the query as the web
    /// interface sends it, for image and video views that cannot set headers.
    public func resource(_ path: String, _ query: [String: String]) -> URL {
        var components = URLComponents(url: base.appendingPathComponent(path), resolvingAgainstBaseURL: false)!
        var items = query.sorted { $0.key < $1.key }.map { URLQueryItem(name: $0.key, value: $0.value) }
        items.append(URLQueryItem(name: "t", value: token))
        if let windowAccount { items.append(URLQueryItem(name: "window_account", value: windowAccount)) }
        components.queryItems = items
        return components.url!
    }

    /// POST /upload: a file chosen in the interface, staged for sending. Returns the core's answer.
    public func upload(_ file: URL, name: String) async throws -> JSONValue {
        var components = URLComponents(url: base.appendingPathComponent("upload"), resolvingAgainstBaseURL: false)!
        components.queryItems = [URLQueryItem(name: "name", value: name)]
        let (data, response): (Data, URLResponse)
        do {
            try Task.checkCancellation()
            (data, response) = try await session.upload(for: request(components.url!, method: "POST"), fromFile: file)
        } catch let error as URLError where error.code == .cancelled || Task.isCancelled {
            throw CancellationError()
        }
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard status == 200 else { throw TGClientError.refused(status) }
        return try JSONDecoder().decode(JSONValue.self, from: data)
    }

    /// GET /events as an endless stream. It reconnects by itself; after each reconnection the
    /// stream yields a synthetic "reconnected" event so screens resynchronize (as app.js does).
    public func events() -> AsyncStream<TGEvent> {
        AsyncStream { continuation in
            let task = Task { () async -> Void in
                var first = true
                // 5.0: a stream that was up (the app came back from the background, where iOS cut it) is asked for
                // again at once; failures in a row then wait 0.25, 0.5 and at most 1 s (the server's "retry: 1000").
                // A fixed second left the screens a second behind every time the app was opened again.
                var delay: UInt64 = 0
                let decoder = JSONDecoder()
                while !Task.isCancelled {
                    do {
                        let (bytes, response) = try await eventSession.bytes(for: request(base.appendingPathComponent("events")))
                        defer { bytes.task.cancel() }
                        guard (response as? HTTPURLResponse)?.statusCode == 200 else { throw TGClientError.reconnecting }
                        if !first { continuation.yield(TGEvent(type: "reconnected", data: .null, account: nil)) }
                        first = false
                        let opened = Date()
                        defer { if Date().timeIntervalSince(opened) > 3 { delay = 0 } }
                        // The core writes one UTF-8 JSON object per data line. Only CR/LF delimit SSE.
                        // Foundation's lines also splits on NEL, LS and PS inside a message, losing
                        // the whole history event, including all the other messages on the page.
                        let prefix = Array("data: ".utf8)
                        var line: [UInt8] = []
                        for try await byte in bytes {
                            if byte != 10 && byte != 13 { line.append(byte); continue }
                            if line.starts(with: prefix),
                               let event = try? decoder.decode(TGEvent.self, from: Data(line.dropFirst(prefix.count))) {
                                continuation.yield(event)
                            }
                            line.removeAll(keepingCapacity: true)
                        }
                    } catch {}
                    if delay > 0 { try? await Task.sleep(nanoseconds: delay) }
                    delay = min(max(delay * 2, 250_000_000), 1_000_000_000)
                }
                continuation.finish()
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }
}

