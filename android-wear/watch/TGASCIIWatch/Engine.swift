import Foundation
import SwiftUI

/// Texts in the phone app's language (or the watch's when the phone has not said yet). Spanish
/// and English are written in place; every other language comes from WatchStrings.swift, which
/// the build generates from the app's catalogues (tools/generate_watch_strings.py).
func L(_ es: String, _ en: String) -> String {
    let code = WatchLanguage.current
    if code == "es" || code.hasPrefix("es-") { return es }
    return WatchStrings.table[code]?[en] ?? en
}

/// A text with a number: the keys keep "{count}" so they match the app's catalogues.
func L(_ es: String, _ en: String, count: Int) -> String {
    L(es, en).replacingOccurrences(of: "{count}", with: String(count))
}

enum WatchLanguage {
    /// The language chosen in the phone app (sent with its look), else the watch's own.
    static var current: String {
        if let chosen = UserDefaults.standard.string(forKey: "appLanguage"), !chosen.isEmpty { return chosen }
        return device
    }

    /// The watch's language as one of the app's codes.
    static var device: String {
        deviceLanguage(Locale.preferredLanguages.first ?? "en")
    }

    static func deviceLanguage(_ tag: String) -> String {
        let id = tag.replacingOccurrences(of: "_", with: "-").lowercased()
        let parts = id.split(separator: "-")
        let code = String(parts.first ?? "en")
        switch code {
        case "zh":
            let traditional = parts.contains("hant") ||
                (!parts.contains("hans") && parts.contains { ["hk", "mo", "tw"].contains($0) })
            return traditional ? "zh-Hant" : "zh-Hans"
        case "pa" where parts.contains("arab") || (parts.contains("pk") && !parts.contains("guru")):
            return "pa-Arab"
        case "ro" where parts.contains("md"): return "ro-MD"
        case "mo": return "ro-MD"
        case "ca" where parts.contains("valencia"): return "ca-valencia"
        case "es" where parts.count > 1 && !parts.dropFirst().contains("es"): return "es-419"
        case "no": return "nb"
        case "tl": return "fil"
        case "iw": return "he"
        case "in": return "id"
        case "oc": return "oc-aran"
        case "de": return "en"
        default: return code
        }
    }
}

/// The watch's own Telegram connection: Python + Telethon inside the watch app
/// (PythonBridge.c, tgwatch). Works with the iPhone off.
final class Local: @unchecked Sendable {
    static let shared = Local()
    /// The Python sources are only embedded in some builds (WATCH_PYTHON=1).
    static var available: Bool {
        FileManager.default.fileExists(atPath: (Bundle.main.resourcePath ?? "") + "/app.zip")
    }
    private let queue = DispatchQueue(label: "tgwatch", qos: .userInitiated)
    /// 5.1: requests run side by side once Python is up (its event loop interleaves them). On the one start
    /// queue, a slow one (signing in, a chat over a weak network) held the avatars and the chat list behind it.
    private let requests = DispatchQueue(label: "tgwatch.requests", qos: .userInitiated, attributes: .concurrent)
    private var started = false  // Accessed only on queue.

    private func start() -> Bool {
        if started { return true }
        setenv("TGW_TRANSPORT", "http", 1)  // HTTPS: watchOS allows WebSockets only while streaming audio
        let folder = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("tgwatch").path
        try? FileManager.default.createDirectory(atPath: folder, withIntermediateDirectories: true)
        started = tgw_start(Bundle.main.resourcePath ?? "", folder) == 1
        return started
    }

    func request<T: Decodable>(_ body: [String: Any], as type: T.Type) async throws -> T {
        try Task.checkCancellation()
        let payload = String(data: try JSONSerialization.data(withJSONObject: body), encoding: .utf8) ?? "{}"
        let text: String = try await withCheckedThrowingContinuation { continuation in
            queue.async {
                guard self.start() else {
                    continuation.resume(throwing: PhoneError.failed("Python"))
                    return
                }
                self.requests.async {
                    guard let answer = tgw_request(payload) else {
                        continuation.resume(throwing: PhoneError.failed("Python"))
                        return
                    }
                    let text = String(cString: answer)
                    tgw_free(answer)
                    continuation.resume(returning: text)
                }
            }
        }
        try Task.checkCancellation()
        let data = Data(text.utf8)
        if let failure = try? JSONDecoder().decode([String: String].self, from: data), let message = failure["error"] {
            throw PhoneError.failed(message)
        }
        return try JSONDecoder().decode(T.self, from: data)
    }
}

struct LocalStatus: Decodable { let authorized: Bool; let name: String }
struct LoginStart: Decodable { let url: String; let authorized: Bool?; let matrix: [[Bool]]? }
struct LoginState: Decodable { let state: String }
struct WatchConfig: Decodable { let own: Bool }

/// Where chats come from: the iPhone app (linked, default) or the watch's own
/// connection (complex feature, chosen on the iPhone or here).
@MainActor
final class Engine: ObservableObject {
    static let shared = Engine()
    @Published private(set) var own = UserDefaults.standard.bool(forKey: "ownConnection") {
        didSet { UserDefaults.standard.set(own, forKey: "ownConnection") }
    }
    @Published var linked = false        // own connection signed in
    @Published var account = ""
    /// 5.1: counts the answers saying that the account the screen belongs to is no longer the active one
    /// (switched on the iPhone, or the watch's own account linked again); the open chats close.
    @Published private(set) var accountChanges = 0

    // Also changes on phone -> local -> phone and unlink -> relink.
    private var revision = 0
    private var phoneLocked = false
    private var statusRequest = 0
    private var configRequest = 0

    private func invalidate(own local: Bool) {
        WatchCache.clear(own: local)
        guard local == own else { return }
        revision += 1
        accountChanges += 1
    }

    func resetPhone() {
        invalidate(own: false)
    }

    func request<T: Decodable & Sendable>(_ body: [String: Any], as type: T.Type) async throws -> T {
        try Task.checkCancellation()
        let local = own, started = revision
        // Never substitute today's owner for an old, unscoped chat cache.
        if body["peer"] != nil && (body["account"] as? String ?? "").isEmpty {
            invalidate(own: local)
            throw PhoneError.accountChanged
        }
        let result: T
        do {
            if local {
                guard linked && Local.available else {
                    throw PhoneError.failed(L("Vincula la cuenta del reloj en Ajustes.", "Link the watch account in Settings."))
                }
                var request = body
                request["interface_language"] = WatchLanguage.current
                result = try await Local.shared.request(request, as: type)
            } else {
                result = try await Phone.shared.request(body, as: type)
            }
        } catch {
            guard started == revision, own == local else { throw CancellationError() }
            if case PhoneError.failed(let message) = error, message == PhoneError.accountChangedMessage {
                invalidate(own: local)
                throw PhoneError.accountChanged
            }
            if !local && PhoneError.isLocked(error) && !phoneLocked {
                phoneLocked = true
                invalidate(own: false)
            }
            throw error
        }
        try Task.checkCancellation()
        guard started == revision, own == local else { throw CancellationError() }
        if !local { phoneLocked = false }
        return result
    }

    func setOwnConnection(_ enabled: Bool) {
        UserDefaults.standard.set(true, forKey: "ownConnectionSetOnWatch")
        updateConnection(enabled)
        Task { await refreshLocal() }
    }

    private func updateConnection(_ enabled: Bool) {
        guard own != enabled else { return }
        revision += 1
        statusRequest += 1
        own = enabled
        if !enabled {
            WatchCache.clear(own: true)  // 3.6: nothing of the watch's own account stays
            linked = false
            account = ""
        }
    }

    /// An explicit selection on the watch takes precedence over the phone's setting.
    func refresh() async {
        configRequest += 1
        let current = configRequest
        if !Local.available {
            updateConnection(false)
            return
        }
        if !UserDefaults.standard.bool(forKey: "ownConnectionSetOnWatch"),
           let config = try? await Phone.shared.request(["op": "config"], as: WatchConfig.self),
           !UserDefaults.standard.bool(forKey: "ownConnectionSetOnWatch") {
            guard current == configRequest, !Task.isCancelled else { return }
            updateConnection(config.own)
        }
        await refreshLocal()
    }

    private func refreshLocal() async {
        guard own, Local.available else { linked = false; account = ""; return }
        statusRequest += 1
        let current = statusRequest
        if let status = try? await Local.shared.request(["op": "status"], as: LocalStatus.self),
           current == statusRequest, own, !Task.isCancelled {
            if !status.authorized {
                if linked || WatchCache.chats(own: true) != nil { invalidate(own: true) }
                else { WatchCache.clear(own: true) }
            }
            linked = status.authorized
            account = status.name
        }
    }

    /// Sign the watch in using a scan or approval from the linked iPhone.
    private var linking = false

    func link(showCode: (([[Bool]]) -> Void)? = nil) async throws -> String {
        // One link at a time (a second tap must not start another login).
        if linking { return "busy" }
        linking = true
        defer { linking = false }
        let start = try await Local.shared.request(["op": "login_start", "matrix": showCode != nil], as: LoginStart.self)
        if start.authorized == true { await refreshLocal(); return "ready" }
        if let showCode {
            guard let matrix = start.matrix, !matrix.isEmpty else { throw PhoneError.failed("QR") }
            showCode(matrix)
        } else {
            _ = try await Phone.shared.request(["op": "approve_login", "url": start.url], as: [String: AnyDecodable].self)
        }
        let state = try await Local.shared.request(["op": "login_wait", "timeout": showCode == nil ? 70 : 45], as: LoginState.self)
        if state.state == "ready" { await refreshLocal() }
        return state.state
    }

    func password(_ value: String) async throws {
        _ = try await Local.shared.request(["op": "password", "password": value], as: LoginState.self)
        await refreshLocal()
    }

    func unlink() async throws {
        let result = try await Local.shared.request(["op": "logout"], as: [String: Bool].self)
        guard result["ok"] == true else {
            throw PhoneError.failed(L("No se pudo cerrar la sesión.", "Could not sign out."))
        }
        statusRequest += 1
        invalidate(own: true)
        linked = false
        account = ""
    }
}

/// Decodes any JSON value (answers whose content is not needed).
struct AnyDecodable: Decodable {
    init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        if container.decodeNil() { return }
        if (try? container.decode(Bool.self)) != nil { return }
        if (try? container.decode(Double.self)) != nil { return }
        if (try? container.decode(String.self)) != nil { return }
        if (try? container.decode([String: AnyDecodable].self)) != nil { return }
        _ = try container.decode([AnyDecodable].self)
    }
}
