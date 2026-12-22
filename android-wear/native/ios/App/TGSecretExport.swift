// 4.0 phase 3k: secret chats (app.js startSecretChat and secretChatSheet: the key's emojis and picture,
// the self-destruct timer, a new key, the screenshot notice and closing the chat) and exporting a chat
// (chat_export.js: the options, the work as it goes, then share or discard it), with the sheets of
// both designs. As native/android/App/TGSecretExport.kt and TGSecretExportViews.kt; the home shows the
// sheets over any screen.
import SwiftUI

// MARK: secret chats

/// What `secret_info` says of a secret chat: what proves its key, and its self-destruct timer.
public struct TGSecretInfo: Hashable, Sendable {
    /// Five emojis from the key, as the other phone shows them.
    public var emojis = ""
    /// The key's picture: 12 rows of 12 cells, each one of four shades (□ ▤ ▦ ■).
    public var grid: [String] = []
    public var hex = ""
    public var state = ""
    public var layer = 0
    /// The timer, in seconds (0: off), and the ones the core offers.
    public var ttl = 0
    public var choices: [Int] = []
    /// The other person, for «… the phone of {name}».
    public var userName = ""

    init?(_ value: JSONValue?) {
        guard let value, value.object != nil else { return nil }
        emojis = value["emojis"]?.string ?? ""
        grid = value["grid"]?.array?.compactMap(\.string).filter { !$0.isEmpty } ?? []
        hex = value["hex"]?.string ?? ""
        state = value["state"]?.string ?? ""
        layer = Int(value["layer"]?.int ?? 0)
        ttl = Int(value["ttl"]?.int ?? 0)
        choices = value["ttl_choices"]?.array?.compactMap { $0.int.map { Int($0) } } ?? []
        userName = value["user_name"]?.string ?? ""
    }

    /// The emojis spaced out, or a lock while there are none (app.js).
    public var shownEmojis: String {
        let words = emojis.split(separator: " ").map(String.init)
        return words.isEmpty ? "🔒" : words.joined(separator: "  ")
    }

    /// The timer's choices with the current one among them, in order.
    public var timers: [Int] { Array(Set(choices + [ttl])).sorted() }

    /// The shade of a cell of the key's picture (app.js secretKeyGrid), as 0xRRGGBB.
    static let shades: [Character: Int] = ["□": 0xFFFFFF, "▤": 0xD5E6F3, "▦": 0x2D5775, "■": 0x2F99C9]

    /// The timer as app.js ttlLabel says it: how many of the biggest unit (week, day, hour, minute or
    /// second) that divides it; nil when it is off («Desactivado»).
    static func unit(_ seconds: Int) -> (count: Int, unit: NSCalendar.Unit)? {
        guard seconds > 0 else { return nil }
        let units: [(Int, NSCalendar.Unit)] = [(604800, .weekOfMonth), (86400, .day), (3600, .hour), (60, .minute), (1, .second)]
        let (size, unit) = units.first { seconds % $0.0 == 0 }!
        return (seconds / size, unit)
    }
}

/// The sheets of this file rise from a menu that is still going away (two presentations cannot rise at
/// once): never sooner than this after they were asked for.
@MainActor
private func tgSettle(since began: Date) async {
    let rest = 0.45 - Date().timeIntervalSince(began)
    if rest > 0 { try? await Task.sleep(nanoseconds: UInt64(rest * 1_000_000_000)) }
}

@available(iOS 17.0, *)
@MainActor
public final class TGSecrets: ObservableObject {
    unowned let store: TGStore

    /// The chat whose «Clave de cifrado y autodestrucción» is up, and what the core said of it.
    @Published public private(set) var chat: TGChat?
    @Published public private(set) var info: TGSecretInfo?
    /// A change of the timer, a new key or the notice on its way.
    @Published public private(set) var busy = false
    /// What failed while the sheet is up: the app's short notice would stay under it.
    @Published public private(set) var problem: String?
    /// The secret chat last closed from its sheet (`endings` counts them): its screens go.
    @Published public private(set) var endedPeer: Int64?
    @Published public private(set) var endings = 0

    private var account: String?
    /// 5.1: a start or a sheet on its way: a second tap (the bar's 🔒, a menu's item) asked twice, starting two secret
    /// chats or raising the sheet twice.
    private var starting = false
    private var opening = false

    init(store: TGStore) {
        self.store = store
    }

    private var api: TGClient { store.client }
    private static func number(_ value: Int64) -> JSONValue { .number(Double(value)) }

    private func current(_ owner: String?) -> Bool { store.account == owner && !store.locked && store.stage == .ready }
    private func showing(_ chat: TGChat) -> Bool { self.chat?.id == chat.id && current(account) }

    /// What failed, said once (unless the account changed meanwhile): inside the sheet while it is up.
    private func failed(_ error: Error, _ owner: String?) {
        guard current(owner) else { return }
        guard let text = store.failureText(error) else { return }
        if chat != nil { problem = text } else { store.toast = text }
        TGHaptics.error()
    }

    /// «Iniciar chat secreto» with a person: the new chat, to open; nil once it has said what failed.
    public func start(_ person: TGChat) async -> TGChat? {
        guard let owner = store.account, !starting else { return nil }
        starting = true
        defer { starting = false }
        let began = Date()
        store.toast = store.t("Iniciando chat secreto...")
        do {
            let chat = try await TGChat(api.secretStart(peer: Self.number(person.id)))
            guard current(owner), let chat else { return nil }
            TGHaptics.success()
            await tgSettle(since: began)
            return current(owner) ? chat : nil
        } catch {
            failed(error, owner)
            return nil
        }
    }

    /// The key's sheet for `chat`: it rises once the core has said what it is (nothing more if it fails).
    public func show(_ chat: TGChat) async {
        guard let owner = store.account, !opening, self.chat == nil else { return }
        opening = true
        defer { opening = false }
        let began = Date()
        do {
            guard let info = try await TGSecretInfo(api.secretInfo(peer: Self.number(chat.id))), current(owner) else { return }
            await tgSettle(since: began)
            guard current(owner) else { return }
            account = owner
            busy = false
            problem = nil
            self.info = info
            self.chat = chat
        } catch {
            failed(error, owner)
        }
    }

    public func dismiss() {
        chat = nil
        info = nil
        busy = false
        problem = nil
    }

    /// Follows the store: another account, the lock or signing out closes the sheet.
    func follow() {
        if chat != nil && !current(account) { dismiss() }
    }

    /// The self-destruct timer: the seconds the core confirmed (the sheet says them), or nil when it failed.
    @discardableResult
    public func timer(_ seconds: Int) async -> Int? {
        guard let chat, !busy else { return nil }
        busy = true
        problem = nil
        do {
            let answer = try await api.secretTtl(peer: Self.number(chat.id), seconds: .number(Double(seconds)))
            guard showing(chat) else { return nil }
            let confirmed = Int(answer["ttl"]?.int ?? 0)
            busy = false
            info?.ttl = confirmed
            TGHaptics.success()
            return confirmed
        } catch {
            if showing(chat) { busy = false }
            failed(error, account)
            return nil
        }
    }

    /// «Rotar clave ahora (PFS)»: a new key is asked for (the sheet then goes, and says so).
    public func rekey() async -> Bool {
        await act("Rotación de clave solicitada (PFS).") { try await self.api.secretRekey(peer: Self.number($0.id)) }
    }

    /// «Enviar aviso de captura de pantalla»: the other phone is told (the sheet then goes, and says so).
    public func screenshot() async -> Bool {
        await act("Enviado.") { try await self.api.secretScreenshot(peer: Self.number($0.id)) }
    }

    private func act(_ notice: String, _ work: (TGChat) async throws -> JSONValue) async -> Bool {
        guard let chat, !busy else { return false }
        busy = true
        problem = nil
        do {
            _ = try await work(chat)
            guard showing(chat) else { return false }
            busy = false
            store.toast = store.t(notice)
            TGHaptics.success()
            return true
        } catch {
            if showing(chat) { busy = false }
            failed(error, account)
            return false
        }
    }

    /// A secret chat was closed from its sheet (TGChatList.leave did it): its screens go too.
    func ended(_ peer: Int64) {
        dismiss()
        endedPeer = peer
        endings += 1
    }
}

/// A tool of a chat's menus (app.js chatTools, phase 3k): its words, its icon in «Moderno», whether it is
/// about a secret chat, whether it is on (phase 3l), and its work.
@available(iOS 17.0, *)
struct TGChatTool: Identifiable {
    let menuID: String
    let label: String
    let symbol: String
    let secret: Bool
    var checked = false
    let work: () async -> Void
    var id: String { menuID }

    /// In «Clásico» the secret chat's items start with the lock and one that is on with a tick (as app.js);
    /// «Moderno» draws its icon (and the tick, as the system's menus do).
    func title(modern: Bool) -> String { secret && !modern ? "🔒 " + label : checked && !modern ? "✓ " + label : label }
}

@available(iOS 17.0, *)
extension TGStore {
    /// Phase 3n's «Notifications», «Iniciar chat secreto» with a person (the new chat then opens with `open`), a secret chat's «Clave de
    /// cifrado y autodestrucción», «Exportar chat» for any chat that is not secret, phase 3l's «Fondo del chat»
    /// and, inside the chat (`inChat`), «Traducción automática (Premium)».
    func chatTools(_ chat: TGChat, inChat: Bool = false, open: @escaping (TGChat) -> Void) -> [TGChatTool] {
        var tools: [TGChatTool] = []
        // Phase 3s: «Call», «Video call» and «Conference call» with a person, a group's or channel's «Group call».
        if calls.dials(chat) {
            tools.append(TGChatTool(menuID: "call", label: t("Call"), symbol: "phone", secret: false) { await self.calls.start(chat.id, video: false) })
            tools.append(TGChatTool(menuID: "video", label: t("Video call"), symbol: "video", secret: false) { await self.calls.start(chat.id, video: true) })
            if calls.groupAvailable {
                tools.append(TGChatTool(menuID: "conference", label: t("Conference call"), symbol: "person.3", secret: false) {
                    await self.calls.groupAct("conference", peer: chat.id)
                })
            }
        }
        if calls.gathers(chat) {
            tools.append(TGChatTool(menuID: "group_call", label: t("Group call"), symbol: "person.wave.2", secret: false) { await self.calls.openGroup(chat) })
        }
        // Phase 3n: Telegram's notification settings of this chat (app.js chatNotifications).
        tools.append(TGChatTool(menuID: "notifications", label: t("Notifications"), symbol: "bell", secret: false) {
            await self.notifications.chat(chat.id, name: chat.name)
        })
        if chat.kind == "user" && !chat.isSelf {
            tools.append(TGChatTool(menuID: "start_secret", label: t("Iniciar chat secreto"), symbol: "lock", secret: true) {
                if let started = await self.secrets.start(chat) { open(started) }
            })
        }
        if chat.kind == "secret" {
            tools.append(TGChatTool(menuID: "secret_key", label: t("Clave de cifrado y autodestrucción"), symbol: "lock", secret: true) {
                await self.secrets.show(chat)
            })
        } else {
            tools.append(TGChatTool(menuID: "export", label: t("Exportar chat"), symbol: "square.and.arrow.up", secret: false) {
                await self.exports.open(chat)
            })
        }
        tools.append(TGChatTool(menuID: "new_window", label: t("Open chat in new window"), symbol: "macwindow.badge.plus", secret: false) {
            await self.windows.open(chat)
        })
        tools.append(TGChatTool(menuID: "wallpaper", label: t("Chat background"), symbol: "photo", secret: false) { self.wallpapers.open(chat) })
        let open = conversation
        if inChat, chat.kind != "secret", open.peer == chat.id, open.offersTranslation {
            tools.append(TGChatTool(menuID: "translate", label: t("Automatic translation (Premium)"), symbol: "translate", secret: false,
                                    checked: open.translatingTo != nil) {
                guard !self.locked, open.peer == chat.id, open.offersTranslation else { return }
                if open.translatingTo != nil { await open.translateChat(nil) }
                else if let language = open.preferredTranslation { await open.translateChat(language) }
                else { open.tool = .chatLanguages }
            })
        }
        return tools
    }

    /// The timer as the app's language says it: «Desactivado», «5 s», «1 h», «1 sem.» (app.js ttlLabel).
    func timerLabel(_ seconds: Int) -> String {
        guard let (count, unit) = TGSecretInfo.unit(seconds) else { return t("Desactivado") }
        var calendar = Calendar(identifier: .gregorian)
        calendar.locale = TGJoined.locale(language)
        let formatter = DateComponentsFormatter()
        formatter.calendar = calendar
        formatter.allowedUnits = unit
        formatter.unitsStyle = .short
        var parts = DateComponents()
        switch unit {
        case .weekOfMonth: parts.weekOfMonth = count
        case .day: parts.day = count
        case .hour: parts.hour = count
        case .minute: parts.minute = count
        default: parts.second = count
        }
        return formatter.string(from: parts) ?? "\(count)"
    }
}

// MARK: exporting a chat

/// An export as the core reports it (chat_export.py's view, and the `chat_export` event).
public struct TGExportJob: Hashable, Sendable {
    public var id: String
    public var peer: Int64
    public var account: String
    /// working, ready, cancelled or error.
    public var state: String
    public var revision = 0
    public var messages = 0, files = 0, skipped = 0
    public var bytes: Int64 = 0
    /// What failed: the core's code and the catalogue's key that says it.
    public var error: String?
    public var errorLabel: String?
    public var retryAfter = 0
    /// «own»: in a public chat only the account's own messages go.
    public var scope: String?

    init?(_ value: JSONValue?) {
        guard let value, let id = value["id"]?.string else { return nil }
        self.id = id
        peer = value["peer"]?.int ?? 0
        account = value["account"]?.string ?? ""
        state = value["state"]?.string ?? ""
        revision = Int(value["revision"]?.int ?? 0)
        messages = Int(value["messages"]?.int ?? 0)
        files = Int(value["files"]?.int ?? 0)
        skipped = Int(value["skipped"]?.int ?? 0)
        bytes = value["bytes"]?.int ?? 0
        error = value["error"]?.string
        errorLabel = value["error_label"]?.string
        retryAfter = Int(value["retry_after"]?.int ?? 0)
        scope = value["scope"]?.string
    }

    public var working: Bool { state == "working" }
    public var ready: Bool { state == "ready" }

    /// The sheet's line (chat_export.js update): what went so far, «Cancelado», or what failed.
    func status(_ t: (String) -> String) -> String {
        let line: String
        switch state {
        case "error": line = t(errorLabel ?? "No disponible") + " (" + (error ?? "") + ")" + (retryAfter > 0 ? " · \(retryAfter) s" : "")
        case "cancelled": line = t("Cancelado")
        default:
            line = [t("Mensajes") + " \(messages)", t("Archivos") + " \(files)",
                    ByteCountFormatter.string(fromByteCount: bytes, countStyle: .file), t("Omitidos") + " \(skipped)"].joined(separator: " · ")
        }
        return scope == "own" ? line + " · " + t("En los chats públicos solo se exportan tus mensajes.") : line
    }
}

/// The formats the core writes (chat_export.js): HTML, JSON or both.
let tgExportFormats = [("html", "HTML"), ("json", "JSON"), ("both", "HTML + JSON")]

@available(iOS 17.0, *)
@MainActor
public final class TGExports: ObservableObject {
    private var openSerial = 0
    unowned let store: TGStore

    /// The chat being exported (the sheet shows while there is one) and its name, as the core says it.
    @Published public private(set) var peer: Int64?
    @Published public private(set) var name = ""
    /// The companion that asked for it (Apple Watch, Apple TV), when one did (app.js: chatExporter.companion).
    @Published public private(set) var source: String?
    /// Its export, once started (or one that was already going).
    @Published public private(set) var job: TGExportJob?
    /// Starting, cancelling, discarding or opening.
    @Published public private(set) var busy = false
    /// What failed while the sheet is up: the app's short notice would stay under it.
    @Published public private(set) var problem: String?

    private var account: String?
    /// 5.1: a start or a sheet on its way: a second tap (the bar's 🔒, a menu's item) asked twice, starting two secret
    /// chats or raising the sheet twice.
    private var starting = false
    private var opening = false

    init(store: TGStore) {
        self.store = store
    }

    private var api: TGClient { store.client }
    private static func number(_ value: Int64) -> JSONValue { .number(Double(value)) }
    private var owner: JSONValue { account.map(JSONValue.string) ?? .null }

    private func current(_ owner: String?) -> Bool { store.account == owner && !store.locked && store.stage == .ready }
    private func showing(_ peer: Int64) -> Bool { self.peer == peer && current(account) }

    private func unavailable(_ owner: String?) {
        guard current(owner) else { return }
        if peer != nil { problem = store.t("No disponible") } else { store.toast = store.t("No disponible") }
        TGHaptics.error()
    }

    /// A companion requests the confirmation sheet on the unlocked main client.
    func companion(_ event: TGEvent, revision: Int) async {
        let data = event.data
        guard store.client.windowAccount == nil, let owner = data["account"]?.string, current(owner),
              store.revision == revision, event.account == nil || event.account == owner,
              let id = data["request_id"]?.string, !id.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
              case let .number(number)? = data["peer"], abs(number) <= 9_007_199_254_740_991,
              let peer = Int64(exactly: number), peer != 0 else { return }
        let source: String
        switch data["source"]?.string {
        case "apple_tv": source = "Apple TV"
        case "apple_watch": source = "Apple Watch"
        default: return
        }
        await open(store.chats.chat(peer) ?? TGChat(id: peer, name: String(peer)), source: source)
    }

    /// A newer request takes precedence if two export_info replies arrive out of order.
    public func open(_ chat: TGChat, source: String? = nil) async {
        guard let owner = store.account, current(owner), chat.kind != "secret" else { return }
        openSerial += 1
        let began = Date(), revision = store.revision, request = openSerial
        do {
            let info = try await api.exportInfo(peer: Self.number(chat.id), account: .string(owner))
            guard current(owner), info["account"]?.string == owner, info["peer"]?.int == chat.id else { return }
            await tgSettle(since: began)
            guard current(owner), store.revision == revision, openSerial == request else { return }
            account = owner
            busy = false
            problem = nil
            job = TGExportJob(info["job"])
            let named = info["name"]?.string ?? ""
            name = named.isEmpty ? chat.name : named
            self.source = source
            peer = chat.id
        } catch {
            if openSerial == request, store.revision == revision { unavailable(owner) }
        }
    }

    /// The sheet goes; an export still working keeps going in the core (it shows again from «Exportar chat»).
    public func close() {
        openSerial += 1
        peer = nil
        name = ""
        source = nil
        job = nil
        busy = false
        problem = nil
    }

    /// Follows the store: another account, the lock or signing out closes the sheet.
    func follow() {
        if peer != nil && !current(account) { close() }
    }

    /// Starts it: `format` (html, json or both), with the media of up to `maxMiB` MiB each when `media`.
    /// False when the size is not a whole number from 1 to 4096 (nothing is asked then) or it failed.
    @discardableResult
    public func start(format: String, media: Bool, maxMiB: Int?) async -> Bool {
        guard let peer, !busy, job == nil else { return false }
        let limit = media ? maxMiB ?? 0 : 20
        guard (1...4096).contains(limit), tgExportFormats.contains(where: { $0.0 == format }) else { return false }
        busy = true
        problem = nil
        do {
            let started = try await TGExportJob(api.exportStart(peer: Self.number(peer), account: owner, format: .string(format),
                                                                includeMedia: .bool(media), maxFileBytes: .number(Double(limit * 1_048_576))))
            guard showing(peer), let started else { return false }
            busy = false
            adopt(started)
            // What it did while the answer travelled.
            if let now = try await TGExportJob(api.exportStatus(peer: Self.number(peer), account: owner, id: .string(started.id))),
               showing(peer) { adopt(now) }
            return true
        } catch {
            if showing(peer) { busy = false }
            unavailable(account)
            return false
        }
    }

    /// The core's word on an export: kept if it is this sheet's, and not older than what it shows.
    private func adopt(_ value: TGExportJob) {
        guard peer == value.peer, value.account == account else { return }
        if let shown = job, shown.id != value.id || shown.revision > value.revision { return }
        job = value
    }

    /// The `chat_export` event: how the export goes.
    func update(_ value: JSONValue) {
        guard let reported = TGExportJob(value), peer != nil, current(account) else { return }
        adopt(reported)
    }

    @discardableResult
    public func cancel() async -> Bool {
        await run("cancel") { peer, job in
            if let value = try await TGExportJob(self.api.exportCancel(peer: Self.number(peer), account: self.owner, id: .string(job.id))) {
                self.adopt(value)
            }
        }
    }

    /// «Descartar»: the file goes (the sheet then closes).
    public func discard() async -> Bool {
        await run("discard") { peer, job in
            _ = try await self.api.exportDiscard(peer: Self.number(peer), account: self.owner, id: .string(job.id))
        }
    }

    /// «Compartir»: the system's share sheet. When nothing opened, the reason is said: «Cancelado», or that
    /// it could not be opened.
    @discardableResult
    public func share() async -> Bool {
        await run("open") { peer, job in
            let result = try await self.api.exportOpen(peer: Self.number(peer), account: self.owner, id: .string(job.id), action: .string("share"))
            if self.showing(peer) && result["opened"]?.bool != true {
                self.problem = self.store.t(result["cancelled"]?.bool == true ? "Cancelado" : "No se pudo abrir el archivo. Puedes guardarlo o compartirlo.")
            }
        }
    }

    private func run(_ name: String, _ work: (Int64, TGExportJob) async throws -> Void) async -> Bool {
        guard let peer, let job, !busy, name != "open" || job.ready else { return false }
        busy = true
        problem = nil
        do {
            try await work(peer, job)
            if self.peer == peer { busy = false }
            return true
        } catch {
            if self.peer == peer { busy = false }
            unavailable(account)
            return false
        }
    }
}

// MARK: the sheets, over any screen

@available(iOS 17.0, *)
extension View {
    /// The key's sheet of the secret chat being looked at, the question before closing it, and the sheet
    /// of the chat being exported. `ended` is told which chat was closed, so its screens go.
    func tgSecretExportSheets(_ store: TGStore, modern: Bool, ended: @escaping (Int64) -> Void) -> some View {
        modifier(TGSecretExportSheets(store: store, secrets: store.secrets, exports: store.exports, modern: modern, ended: ended))
    }
}

extension TGRoute {
    /// The chat a screen of the stack is about (its profile, its topic or a post's comments too).
    var peer: Int64? {
        switch self {
        case .chat(let chat), .profile(let chat, _), .topic(let chat, _), .comments(let chat, _): chat.id
        case .archive, .contacts, .settings, .devices, .stories, .news, .calls: nil
        }
    }
}

@available(iOS 17.0, *)
private struct TGSecretExportSheets: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var secrets: TGSecrets
    @ObservedObject var exports: TGExports
    let modern: Bool
    let ended: (Int64) -> Void
    /// «Cerrar chat secreto» was chosen in the key's sheet: the question rises once that sheet has gone.
    @State private var closing: TGChat?
    @State private var ending: TGEnding?

    func body(content: Content) -> some View {
        content
            .sheet(isPresented: Binding(get: { secrets.chat != nil && secrets.info != nil }, set: { if !$0 { secrets.dismiss() } }),
                   onDismiss: {
                       if let chat = closing { ending = TGEnding(chat: chat, clear: false) }
                       closing = nil
                   }) {
                if let chat = secrets.chat, let info = secrets.info {
                    TGSecretSheet(store: store, secrets: secrets, chat: chat, info: info, modern: modern) {
                        closing = chat
                        secrets.dismiss()
                    }
                }
            }
            .tgEndingQuestion(store, $ending, modern: modern) { done in secrets.ended(done.chat.id) }
            .onChange(of: secrets.endings) { if let peer = secrets.endedPeer { ended(peer) } }
            .sheet(isPresented: Binding(get: { exports.peer != nil }, set: { if !$0 { exports.close() } })) {
                TGExportSheet(store: store, exports: exports, modern: modern).id(exports.peer)
            }
    }
}

/// «🔒 Name»: a secret chat's name already starts with the lock.
private func tgLockedName(_ chat: TGChat) -> String { chat.name.hasPrefix("🔒") ? chat.name : "🔒 " + chat.name }

/// «Clave de cifrado y autodestrucción»: what proves the key, the timer, a new key, the notice and closing it.
@available(iOS 17.0, *)
private struct TGSecretSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var secrets: TGSecrets
    let chat: TGChat
    let info: TGSecretInfo
    let modern: Bool
    let close: () -> Void
    @Environment(\.tgTheme) private var theme
    /// 5.1: the timer just chosen, shown until the core answers (the picker went back to the old one meanwhile).
    @State private var chosen: Int?

    private var ttl: Int { chosen ?? info.ttl }

    /// An action that closes the sheet once it went through (its notice then shows), or says inside what failed.
    private func act(_ work: @escaping () async -> Bool) {
        guard !secrets.busy else { return }
        Task { if await work() { secrets.dismiss() } }
    }

    private func setTimer(_ seconds: Int) {
        guard seconds != ttl, !secrets.busy else { return }
        chosen = seconds
        // Then what the core confirmed, or the old one again if it failed (the sheet says why).
        Task {
            await secrets.timer(seconds)
            chosen = nil
        }
    }

    var body: some View {
        if modern { modernBody } else { classicBody }
    }

    @ViewBuilder
    private var details: some View {
        Text(store.t("Cifrado de extremo a extremo") + (info.layer > 0 ? " · MTProto \(info.layer)" : ""))
            .font(modern ? theme.font(.footnote) : theme.ems(0.85)).foregroundStyle(modern ? theme.secondary : theme.muted)
            .multilineTextAlignment(.center).frame(maxWidth: .infinity)
        Text(info.shownEmojis).font(.system(size: 30)).frame(maxWidth: .infinity).padding(.vertical, 8)
            .accessibilityLabel(info.emojis)
        if !info.grid.isEmpty { TGSecretGrid(rows: info.grid).frame(width: 144, height: 144).frame(maxWidth: .infinity) }
        let hex = info.hex.isEmpty ? (info.state == "active" ? store.t("Unavailable") : "") : info.hex
        if !hex.isEmpty {
            Text("HEX · " + hex).font(modern ? theme.font(.caption) : theme.ems(0.8)).foregroundStyle(modern ? theme.secondary : theme.muted)
                .multilineTextAlignment(.center).frame(maxWidth: .infinity).padding(.top, 6)
                .fixedSize(horizontal: false, vertical: true)
        }
        if !info.grid.isEmpty {
            Text(store.t("Si estos 5 emojis y la cuadrícula coinciden con los del teléfono de {name}, el cifrado de extremo a extremo está garantizado.")
                .replacingOccurrences(of: "{name}", with: info.userName.isEmpty ? store.t("tu contacto") : info.userName))
                .font(modern ? theme.font(.footnote) : theme.ems(0.85)).foregroundStyle(modern ? theme.secondary : theme.muted)
                .fixedSize(horizontal: false, vertical: true).padding(.top, 8)
        }
        if let problem = secrets.problem {
            Text(problem).font(modern ? theme.font(.footnote) : theme.ems(0.9)).foregroundStyle(theme.danger)
                .fixedSize(horizontal: false, vertical: true).padding(.top, 8)
        }
    }

    // MARK: Clásico

    private var classicBody: some View {
        TGSheet(title: tgLockedName(chat)) {
            ScrollView {
                VStack(alignment: .leading, spacing: 0) {
                    details
                    Text(store.t("Temporizador de autodestrucción (TTL)")).font(theme.ems(0.9)).foregroundStyle(theme.muted)
                        .padding(.top, theme.emLength(0.8)).padding(.bottom, theme.emLength(0.3))
                    TGFlow(spacing: theme.emLength(0.3)) {
                        ForEach(info.timers, id: \.self) { seconds in
                            TGButton(store.timerLabel(seconds), primary: seconds == ttl) { setTimer(seconds) }
                                .disabled(secrets.busy)
                                .accessibilityAddTraits(seconds == ttl ? .isSelected : [])
                        }
                    }
                }
                .padding(.horizontal, theme.emLength(0.4))
                .padding(.bottom, theme.emLength(0.6))
            }
            // 5.1: the window's height, not the screen's (an iPad's Split View or Stage Manager window).
            .frame(maxHeight: tgWindowHeight() * 0.6)
            TGSheetItem(store.t("Rotar clave ahora (PFS)")) { act { await secrets.rekey() } }
            TGSheetItem(store.t("Enviar aviso de captura de pantalla")) { act { await secrets.screenshot() } }
            TGSheetItem(store.t("Cerrar chat secreto"), danger: true, action: close)
            TGSheetItem(store.t("Cancelar")) { secrets.dismiss() }
        }
    }

    // MARK: Moderno

    private var modernBody: some View {
        NavigationStack {
            List {
                Section { VStack(spacing: 0) { details } }
                    .listRowBackground(Color.clear)
                Section {
                    Picker(selection: Binding(get: { ttl }, set: { setTimer($0) })) {
                        ForEach(info.timers, id: \.self) { seconds in Text(store.timerLabel(seconds)).tag(seconds) }
                    } label: {
                        Label(store.t("Temporizador de autodestrucción (TTL)"), systemImage: "timer").foregroundStyle(theme.textStyle)
                    }
                    .pickerStyle(.menu)
                    .disabled(secrets.busy)
                    Button { act { await secrets.rekey() } } label: {
                        Label(store.t("Rotar clave ahora (PFS)"), systemImage: "arrow.triangle.2.circlepath").foregroundStyle(theme.textStyle)
                    }
                    Button { act { await secrets.screenshot() } } label: {
                        Label(store.t("Enviar aviso de captura de pantalla"), systemImage: "camera").foregroundStyle(theme.textStyle)
                    }
                    Button(role: .destructive, action: close) {
                        Label(store.t("Cerrar chat secreto"), systemImage: "trash").foregroundStyle(theme.danger)
                    }
                }
                .listRowBackground(theme.text.opacity(0.06))
                .disabled(secrets.busy)
            }
            .font(theme.font(.body))
            .scrollContentBackground(.hidden)
            .background(theme.backgroundStyle)
            .navigationTitle(tgLockedName(chat))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    if secrets.busy {
                        ProgressView().tint(theme.strong)
                    } else {
                        Button(store.t("Cerrar")) { secrets.dismiss() }.font(theme.font(.body, bold: true))
                    }
                }
            }
        }
        .presentationDetents([.large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.background)
        .presentationCornerRadius(theme.modernSheetRadius)
        .tint(theme.strong)
        .environment(\.tgTheme, theme)
        .preferredColorScheme(theme.dark ? .dark : .light)
    }
}

/// The key's picture (app.js secretKeyGrid): its cells in four shades, drawn square. Only to look at.
@available(iOS 17.0, *)
private struct TGSecretGrid: View {
    let rows: [String]

    var body: some View {
        Canvas { context, size in
            let columns = max(1, rows.map(\.count).max() ?? 1)
            let cell = size.width / CGFloat(columns)
            for (y, row) in rows.enumerated() {
                for (x, shade) in row.enumerated() {
                    guard let rgb = TGSecretInfo.shades[shade] else { continue }
                    let color = Color(red: Double((rgb >> 16) & 0xFF) / 255, green: Double((rgb >> 8) & 0xFF) / 255,
                                      blue: Double(rgb & 0xFF) / 255)
                    context.fill(Path(CGRect(x: CGFloat(x) * cell, y: CGFloat(y) * cell, width: cell + 0.5, height: cell + 0.5)),
                                 with: .color(color))
                }
            }
        }
        .accessibilityHidden(true)
    }
}

/// «Exportar chat» (chat_export.js): first its options (format, media and their size), then how it goes,
/// with «Cancelar» while it works and «Compartir», «Descartar» and «Cerrar» after.
@available(iOS 17.0, *)
private struct TGExportSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var exports: TGExports
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var format = "html"
    @State private var media = false
    @State private var size = "20"

    private var limit: Int? { Int(size.trimmingCharacters(in: .whitespaces)) }
    private var ready: Bool { !exports.busy && (!media || (limit.map { (1...4096).contains($0) } ?? false)) }

    private func start() {
        guard ready else { return }
        Task { await exports.start(format: format, media: media, maxMiB: limit) }
    }

    /// «Descartar»: once the file has gone, the sheet goes too.
    private func discard() {
        Task { if await exports.discard() { exports.close() } }
    }

    private func sizeChanged(_ value: String) {
        let digits = String(value.filter(\.isNumber).prefix(4))
        if digits != value { size = digits }
    }

    var body: some View {
        if modern { modernBody } else { classicBody }
    }

    @ViewBuilder
    private var problemNote: some View {
        if let problem = exports.problem {
            Text(problem).font(modern ? theme.font(.footnote) : theme.ems(0.9)).foregroundStyle(theme.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    // MARK: Clásico

    private var classicBody: some View {
        TGSheet(title: store.t("Exportar chat")) {
            VStack(alignment: .leading, spacing: theme.emLength(0.6)) {
                Text([exports.source, exports.name].compactMap { $0 }.joined(separator: " · "))
                    .font(theme.ems(1, bold: true)).foregroundStyle(theme.textStyle)
                if let job = exports.job {
                    HStack(spacing: theme.emLength(0.5)) {
                        if job.working { TGSpinner(color: theme.strong) }
                        Text(job.status(store.t)).font(theme.ems(0.9)).foregroundStyle(job.state == "error" ? theme.danger : theme.text)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    .accessibilityElement(children: .combine)
                } else {
                    Text(store.t("En los chats públicos solo se exportan tus mensajes.")).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                        .fixedSize(horizontal: false, vertical: true)
                    TGLabeledField(label: store.t("Formato")) {
                        TGFlow(spacing: theme.emLength(0.3)) {
                            ForEach(tgExportFormats, id: \.0) { item in
                                TGButton(item.1, primary: format == item.0) { format = item.0 }
                                    .disabled(exports.busy)
                                    .accessibilityAddTraits(format == item.0 ? .isSelected : [])
                            }
                        }
                    }
                    TGComposeToggle(label: store.t("Incluir archivos multimedia"), isOn: $media, modern: false)
                    if media {
                        TGComposeField(label: store.t("Tamaño máximo por archivo (MiB)"), text: $size, modern: false, keyboard: .numberPad)
                            .onChange(of: size) { _, value in sizeChanged(value) }
                    }
                }
                problemNote
            }
            .padding(.horizontal, theme.emLength(0.4))
            .padding(.bottom, theme.emLength(0.4))
            .frame(maxWidth: .infinity, alignment: .leading)
            TGFlow(spacing: theme.emLength(0.4)) {
                if let job = exports.job {
                    if job.working {
                        TGButton(store.t("Cancelar")) { Task { await exports.cancel() } }.disabled(exports.busy)
                    } else {
                        if job.ready {
                            TGButton(store.t("Compartir"), primary: true) { Task { await exports.share() } }.disabled(exports.busy)
                        }
                        TGButton(store.t("Descartar"), danger: true, action: discard).disabled(exports.busy)
                    }
                    TGButton(store.t("Cerrar")) { exports.close() }
                } else {
                    if exports.busy { TGSpinner(color: theme.strong) }
                    TGButton(store.t("Exportar chat"), primary: true, action: start).disabled(!ready)
                    TGButton(store.t("Cancelar")) { exports.close() }.disabled(exports.busy)
                }
            }
            .frame(maxWidth: .infinity)
            .padding(.top, theme.emLength(0.4))
        }
    }

    // MARK: Moderno

    private var modernBody: some View {
        let job = exports.job
        return NavigationStack {
            Form {
                if let job {
                    Section {
                        Text(exports.name).font(theme.font(.headline, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                        if job.working { ProgressView().progressViewStyle(.linear).tint(theme.strong) }
                        Text(job.status(store.t)).font(theme.font(.body)).foregroundStyle(job.state == "error" ? theme.danger : theme.text)
                        problemNote
                    }
                    .listRowBackground(theme.text.opacity(0.06))
                    Section {
                        if job.working {
                            Button(role: .destructive) { Task { await exports.cancel() } } label: {
                                Label(store.t("Cancelar"), systemImage: "xmark.circle").foregroundStyle(theme.danger)
                            }
                        } else {
                            if job.ready {
                                Button { Task { await exports.share() } } label: {
                                    Label(store.t("Compartir"), systemImage: "square.and.arrow.up").foregroundStyle(theme.textStyle)
                                }
                            }
                            Button(role: .destructive, action: discard) {
                                Label(store.t("Descartar"), systemImage: "trash").foregroundStyle(theme.danger)
                            }
                        }
                    }
                    .listRowBackground(theme.text.opacity(0.06))
                    .disabled(exports.busy)
                } else {
                    // The chat's name heads it; the companion that asked for it goes under (the web joins both).
                    if let source = exports.source {
                        Text(source).font(theme.font(.subheadline, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                            .listRowBackground(Color.clear)
                    }
                    Section {
                        Picker(store.t("Formato"), selection: $format) {
                            ForEach(tgExportFormats, id: \.0) { item in Text(item.1).tag(item.0) }
                        }
                        .pickerStyle(.segmented)
                        .listRowInsets(EdgeInsets(top: 8, leading: 12, bottom: 8, trailing: 12))
                    } header: {
                        Text(store.t("Formato")).foregroundStyle(theme.secondaryStyle)
                    } footer: {
                        Text(store.t("En los chats públicos solo se exportan tus mensajes.")).foregroundStyle(theme.secondaryStyle)
                    }
                    .listRowBackground(theme.text.opacity(0.06))
                    Section {
                        TGComposeToggle(label: store.t("Incluir archivos multimedia"), isOn: $media, modern: true)
                        if media {
                            TGComposeField(label: store.t("Tamaño máximo por archivo (MiB)"), text: $size, modern: true, prompt: "20",
                                           keyboard: .numberPad)
                                .onChange(of: size) { _, value in sizeChanged(value) }
                        }
                    } footer: {
                        problemNote
                    }
                    .listRowBackground(theme.text.opacity(0.06))
                    .disabled(exports.busy)
                }
            }
            .font(theme.font(.body))
            .scrollContentBackground(.hidden)
            .background(theme.backgroundStyle)
            // Before it starts, the chat's name heads it (the button says «Exportar chat»); then, what it is doing.
            .navigationTitle(job == nil ? exports.name : store.t("Exportar chat"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t(job == nil ? "Cancelar" : "Cerrar")) { exports.close() }.foregroundStyle(theme.controlStrongStyle)
                }
                if job == nil {
                    ToolbarItem(placement: .confirmationAction) {
                        if exports.busy {
                            ProgressView().tint(theme.strong)
                        } else {
                            Button(store.t("Exportar chat"), action: start).bold()
                                .foregroundStyle(ready ? theme.controlStrong : theme.muted).disabled(!ready)
                        }
                    }
                }
            }
        }
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.background)
        .presentationCornerRadius(theme.modernSheetRadius)
        .tint(theme.strong)
        .environment(\.tgTheme, theme)
        .preferredColorScheme(theme.dark ? .dark : .light)
    }
}
