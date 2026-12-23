// 4.0: the native interface's state, fed by the core's `state` snapshot and its /events stream,
// as app.js does with `adopt()` and `EVENTS`. Screens read it; only the store calls the core.
import Foundation
import Combine
import SwiftUI

@available(iOS 17.0, *)
public struct TGAccount: Identifiable, Hashable, Sendable {
    public let key: String
    public let label: String
    public let alias: String
    public let userID: Int64?
    public let current: Bool
    public let premium: Bool
    public let failure: String
    public let emojiStatus: TGEmojiStatus?
    public var id: String { key }
    public var title: String { alias.isEmpty ? (label.isEmpty ? "…" : label) : alias }

    init(_ value: JSONValue) {
        key = value["key"]?.string ?? ""
        label = value["label"]?.string ?? ""
        alias = value["alias"]?.string ?? ""
        userID = value["user_id"]?.int
        current = value["current"]?.bool ?? false
        premium = value["premium"]?.bool == true
        failure = value["failure"]?.string ?? ""
        emojiStatus = TGEmojiStatus(value)
    }
}

@available(iOS 17.0, *)
public struct TGLockInfo: Hashable, Sendable {
    public var enabled = false, biometric = false, biometricAvailable = false
    /// Seconds in the background before it locks (Core.LOCK_DELAYS).
    public var delay = 0

    init(_ value: JSONValue?) {
        enabled = value?["enabled"]?.bool ?? false
        biometric = value?["biometric"]?.bool ?? false
        biometricAvailable = value?["biometric_available"]?.bool ?? false
        delay = value?["delay"]?.int.map { Int($0) } ?? 0
    }

    init() {}
}

/// The sign-in steps of the core (`Core.stage`).
public enum TGStage: String, Sendable {
    case loading, phone, code, password, qr, signup, chooseAccount = "choose_account", ready, error
}

/// 5.0.1: the store's short-lived values, observed apart (see `TGStore.status`).
@available(iOS 17.0, *)
@MainActor
public final class TGStoreStatus: ObservableObject {
    @Published public var busy = false
    @Published public var toast: String?
    /// 5.1: forms that show their own failure inside them are waiting for an answer: the notice window keeps quiet
    /// meanwhile (the form takes the notice), so it does not flash over the form.
    @Published public var held = 0
}

/// 5.0.1: reads `TGStoreStatus` in a view that otherwise only holds the store.
@available(iOS 17.0, *)
struct TGStatusReader<Content: View>: View {
    @ObservedObject var notices: TGStoreStatus
    @ViewBuilder let content: (TGStoreStatus) -> Content
    var body: some View { content(notices) }
}

@available(iOS 17.0, *)
private struct TGBusyGate: ViewModifier {
    @ObservedObject var notices: TGStoreStatus
    let also: Bool
    func body(content: Content) -> some View { content.disabled(notices.busy || also) }
}

@available(iOS 17.0, *)
extension View {
    /// Disabled while a step waits for the core (and when [also] holds).
    func tgDisabledWhileBusy(_ store: TGStore, also: Bool = false) -> some View {
        modifier(TGBusyGate(notices: store.status, also: also))
    }
}

/// 5.2: changing a local list or tab control should invalidate only the SwiftUI
/// views reading that option, not every message and sheet using the shared palette.
@available(iOS 17.0, *)
@MainActor @Observable
final class TGListOptions {
    private(set) var pinnedBackground = false
    private(set) var tabSearch = false
    private(set) var tabOverflow = "custom"
    private(set) var headerLeft = ""
    private(set) var headerRight = ""
    private(set) var tabLabels = true
    private(set) var tabColor: Color?

    func update(_ presentation: JSONValue?) {
        let pinned = presentation?["pinned_background"]?.bool == true
        let search = presentation?["tab_search"]?.bool == true
        let labels = presentation?["tab_labels"]?.bool ?? true
        let color = presentation?["tab_color"]?.string.flatMap { $0.count == 7 ? Color(hex: $0) : nil }
        if pinnedBackground != pinned { pinnedBackground = pinned }
        if tabSearch != search { tabSearch = search }
        let overflow = presentation?["tab_overflow"]?.string ?? "custom"
        let left = presentation?["header_left"]?.string ?? ""
        let right = presentation?["header_right"]?.string ?? ""
        if tabOverflow != overflow { tabOverflow = overflow }
        if headerLeft != left { headerLeft = left }
        if headerRight != right { headerRight = right }
        if tabLabels != labels { tabLabels = labels }
        if tabColor != color { tabColor = color }
    }
}

@available(iOS 17.0, *)
@MainActor
public final class TGStore: ObservableObject {
    public let client: TGClient
    /// Notify only open Saved Messages panels, without redrawing the entire store.
    let savedChanges = PassthroughSubject<Void, Never>()

    @Published public private(set) var stage: TGStage = .loading
    @Published public private(set) var locked = false
    @Published public private(set) var lock = TGLockInfo()
    @Published public private(set) var accounts: [TGAccount] = []
    @Published public private(set) var account: String?
    @Published public private(set) var connection = ""
    /// 5.0: the core is still connecting but already has this account's saved chats (`cached_chats`): the
    /// list is shown at once, read only, and a chat opened meanwhile waits for `ready`.
    @Published public private(set) var cachedStart = false
    /// The signed-in screens are on show: ready, or starting from the saved chats.
    public var home: Bool { !locked && account != nil && (stage == .ready || cachedStart) }
    @Published public private(set) var coreError = ""
    @Published public private(set) var settings: JSONValue = [:]
    var listPreviewOwner: String? {
        !locked && settings["photo_previews"]?.bool != false ? account : nil
    }
    // Resource and cache keys must distinguish identical Telegram IDs in different accounts.
    var mediaClient: TGClient { client.bound(to: account ?? "") }
    /// 4.0.2: the bottom tabs hidden with «Hide tab» (held on the tab, as Telegram), on this device.
    @Published public var hiddenTabs = Set(UserDefaults.standard.stringArray(forKey: "tg.hiddenTabs") ?? []) {
        didSet { UserDefaults.standard.set(hiddenTabs.sorted(), forKey: "tg.hiddenTabs") }
    }
    /// «Show media in the chat» and «Photo previews»: pictures in the conversation, or placeholders.
    public var inlineMedia: Bool { settings["inline_media"]?.bool != false && settings["photo_previews"]?.bool != false }
    /// Phase 3i: «Texto ASCII» draws messages without their formatting.
    public var asciiText: Bool { settings["ascii_text"]?.bool == true }
    /// Phase 3i: Settings › Advanced features › links: addresses, @usernames and #hashtags as links.
    public var textLinks: Bool { settings["advanced_features"]?["links"]?.bool != false }
    /// Phase 3q: Settings › Advanced features › stories: «Historias» in the chat list's menu.
    public var storiesOn: Bool { settings["advanced_features"]?["stories"]?.bool != false }
    @Published public private(set) var rtl = false
    /// The app's language (an app code such as es or zh-Hans), for dates the platform formats.
    @Published public private(set) var language = "" {
        // Phase 3w: the weekdays of the lists in the app's language, not the device's (app.js: state.language).
        didSet { TGChatTime.locale = language.isEmpty ? .current : Locale(identifier: language) }
    }
    @Published public private(set) var version = ""
    /// 5.0: starts with the look of the last session, so the first frames are already in the chosen design and
    /// colours instead of the default green on black until the core answers.
    @Published public private(set) var theme: TGTheme
    let listOptions = TGListOptions()
    @Published public private(set) var qr: [[Bool]]?
    @Published public private(set) var started = false
    /// 5.0.1: the two values almost every action changes (busy, then a short notice) live in `status`. Published
    /// here, each change redrew every one of the ~180 views that observe the store, all the visible bubbles
    /// among them; only the views that show them observe `status`.
    public let status = TGStoreStatus()
    /// A step that is waiting for the core (sign-in, unlock, account choice).
    public var busy: Bool {
        get { status.busy }
        set { status.busy = newValue }
    }
    /// The last failure of an action of this interface, shown under the form.
    @Published public var failure: String?
    public var toast: String? {
        get { status.toast }
        set { status.toast = newValue }
    }
    /// 4.2: a chat folder link (t.me/addlist/…) tapped in the app, shown as «Add folder».
    @Published public var folderLink: String?
    @Published var miniApp: TGMiniApp? {
        didSet { if oldValue !== miniApp { oldValue?.stop() } }
    }
    /// 4.2: the QR code screen, of a person (their id) or of this account (nil).
    @Published public var qrCode: TGQRRequest?
    /// Phase 3n: bumped when the texts change language, so the screens draw again.
    @Published public private(set) var texts = 0
    /// Bumped on every account, stage or lock change: answers that arrive later are dropped.
    public private(set) var revision = 0
    @Published private(set) var peerPalette = TGPeerPalette() { didSet { paletteRevision &+= 1 } }
    private var paletteRevision = 0
    /// 4.2: what the list rows (not observed, so a toast or a busy mark does not draw every row again) take
    /// from the store besides their chat: it changes with the language's texts and the name colours.
    var rowLooks: Int { texts &* 1_000_003 &+ paletteRevision }

    private var strings: [String: String] = [:]
    private var events: Task<Void, Never>?

    /// The chat list (phase 2a): follows the account and the lock of this store.
    public private(set) lazy var chats = TGChatList(store: self)
    private(set) lazy var windows = TGWindows(store: self)
    /// The open chat (phase 2b): follows the account and the lock as the list does.
    public private(set) lazy var conversation = TGConversation(store: self)
    /// The downloads (phase 3a): follow the account and the lock as the list does.
    public private(set) lazy var downloads = TGDownloads(store: self)
    /// The contacts and the forms that add people or create chats (phase 3b).
    public private(set) lazy var contacts = TGContacts(store: self)
    /// Choosing the chat that receives forwarded messages or contact cards (phase 3c).
    public private(set) lazy var sharing = TGSharing(store: self)
    /// Phase 3e: groups with topics and the list of their topics.
    public private(set) lazy var forums = TGForums(store: self)
    /// Phase 3k: a secret chat's key and timer, and exporting a chat.
    public private(set) lazy var secrets = TGSecrets(store: self)
    public private(set) lazy var exports = TGExports(store: self)
    /// Phase 3l: each chat's background and «Fondo del chat».
    public private(set) lazy var wallpapers = TGWallpapers(store: self)
    /// Phase 3n: Telegram's notification settings, of every chat and of one.
    public private(set) lazy var notifications = TGNotifications(store: self)
    /// Phase 3s: the call on now, a group's voice chat, and their sheets.
    public private(set) lazy var calls = TGCalls(store: self)
    /// Phase 3w: the notice of a new message while the app is open, with its reply.
    public private(set) lazy var notices = TGNotices(store: self)

    public init(client: TGClient) {
        self.client = client
        let look = Self.lastLook()
        theme = look.map(TGTheme.init) ?? TGTheme()
        listOptions.update(look?["presentation"])
        TGHaptics.enabled = theme.haptics
    }

    /// A text of the app's catalogues, by its key (the same keys as the web interface).
    public func t(_ key: String) -> String { strings[key] ?? key }

    /// Phase 3w: another app comes to the front (a link, the browser): the core does not lock the app
    /// meanwhile, as app.js keepUnlocked does for its pickers and viewers.
    public func expectExternal(_ seconds: Double = 120) {
        Task { _ = try? await client.expectExternal(seconds: .number(seconds)) }
    }

    public func start() {
        guard events == nil else { return }
        listen()
        resync(first: true)
    }

    /// 5.1: one catch-up at a time, cancelled when the store stops. They used to pile up (background, foreground,
    /// background…) and a store already stopped kept following chats and the open conversation.
    private var syncing: Task<Void, Never>?
    private var eventLook: Task<Void, Never>?
    private var lookPending = false
    private var loadingCheck: Task<Void, Never>?

    /// State and the first SSE subscription are independent connections.
    /// "ready" can be emitted after state was read but before the subscriber
    /// exists. In that case the saved list remains usable but chat and News
    /// never even request a page. Only verify the transient loading stage.
    private func verifyLoadingStage() {
        guard events != nil, stage == .loading, !locked else {
            loadingCheck?.cancel()
            loadingCheck = nil
            return
        }
        guard loadingCheck == nil else { return }
        loadingCheck = Task { [weak self] in
            var wait: UInt64 = 1_000_000_000
            while !Task.isCancelled {
                do { try await Task.sleep(nanoseconds: wait) } catch { return }
                wait = min(wait * 2, 8_000_000_000)
                guard let self, !Task.isCancelled, stage == .loading, !locked else { return }
                let expected = revision
                guard let fresh = try? await client.state(), !Task.isCancelled, revision == expected,
                      stage == .loading, !locked, let next = fresh["stage"]?.string else { continue }
                guard next != "loading" || fresh["locked"]?.bool == true || fresh["account"]?.string != account ||
                    (fresh["cached_chats"]?.bool == true) != cachedStart else { continue }
                await receive(TGEvent(type: "stage", data: fresh, account: fresh["account"]?.string))
            }
        }
    }

    private func resync(first: Bool = false) {
        syncing?.cancel()
        syncing = Task { [weak self] in
            guard let self else { return }
            await synchronize(first: first)
            if !first, !Task.isCancelled { TGNews.resume(self) }
        }
    }

    // The stream also carries history and lock events. Do not stop consuming it
    // to wait for an HTTP reply, or start a request for every settings update.
    private func requestEventLook() {
        lookPending = true
        guard eventLook == nil else { return }
        eventLook = Task { [weak self] in
            guard let self else { return }
            while lookPending, !Task.isCancelled {
                lookPending = false
                await loadLook()
            }
            if !Task.isCancelled { eventLook = nil }
        }
    }

    private func listen() {
        events = Task { [weak self] in
            guard let stream = self?.client.events() else { return }
            for await event in stream {
                guard let self, !Task.isCancelled else { return }
                await self.receive(event)
            }
        }
    }

    /// 5.0: the core's local server came back on another port (iOS closes it in the background). The screens
    /// stay as they are (tab, open chat, scroll, look) and catch up as after any reconnection.
    public func move(port: Int, token: String) {
        loadingCheck?.cancel()
        loadingCheck = nil
        client.move(port: port, token: token)
        // The visible gallery can still have outstanding local requests.
        wallpapers.objectWillChange.send()
        guard events != nil else { start(); return }
        // The stream was waiting on the old port: ask the new one now rather than at its next retry.
        events?.cancel()
        listen()
        resync()
    }

    public func stop() {
        miniApp = nil
        loadingCheck?.cancel()
        loadingCheck = nil
        syncing?.cancel()
        syncing = nil
        eventLook?.cancel()
        eventLook = nil
        lookPending = false
        events?.cancel()
        events = nil
        TGTabModels.forget(self)
        windows.reset()
        conversation.close()
        chats.clear()
        notices.clear()
    }

    /// The whole state again: at start, after a reconnection and when the lock opens.
    public func synchronize(first: Bool = false) async {
        for attempt in 0..<(first ? 50 : 3) {
            if Task.isCancelled { return }
            do {
                let expected = revision
                let snapshot = try await client.state(locale: .string(Locale.preferredLanguages.first ?? ""))
                if Task.isCancelled { return }
                guard revision == expected else { continue }
                adopt(snapshot)
                wallpapers.update(snapshot["appearance"])
                windows.follow(snapshot["appearance"], reconnect: !first)
                chats.follow()
                conversation.follow()
                if !first { conversation.recoverFirstPage() }
                // 5.0: the texts and the look are asked for together (two answers of the local server in one wait).
                async let look: Void = loadLook()
                if strings.isEmpty || first { await loadStrings() }
                await look
                if Task.isCancelled { return }
                started = true
                if !first { conversation.recoverDrafts() }
                secrets.follow()
                exports.follow()
                wallpapers.follow()
                notifications.follow()
                calls.follow()
                downloads.update(snapshot["downloads"])
                return
            } catch {
                if attempt > 0 { try? await Task.sleep(nanoseconds: 200_000_000) }
            }
        }
        if !Task.isCancelled { started = true }
    }

    private func loadStrings() async {
        if let values = try? await client.strings(keys: .array(TGStore.keys.map { .string($0) }), includeWeb: true).object {
            strings = values.compactMapValues(\.string)
        }
    }

    private var lookRequest = 0

    private func loadLook() async {
        lookRequest &+= 1
        let request = lookRequest
        let owner = account
        if let look = try? await client.nativeLook(), request == lookRequest, account == owner, !Task.isCancelled {
            listOptions.update(look["presentation"])
            let fresh = TGTheme(look)
            // Assigned only when it changes: every view of the app reads the theme.
            if fresh != theme { theme = fresh }
            TGHaptics.enabled = theme.haptics
            if let data = try? JSONEncoder().encode(look), data != UserDefaults.standard.data(forKey: Self.lookKey) {
                UserDefaults.standard.set(data, forKey: Self.lookKey)
            }
        }
    }

    private static let lookKey = "tg.lastLook"

    private static func lastLook() -> JSONValue? {
        guard let data = UserDefaults.standard.data(forKey: lookKey) else { return nil }
        return try? JSONDecoder().decode(JSONValue.self, from: data)
    }

    private func adopt(_ snapshot: JSONValue) {
        let newStage = TGStage(rawValue: snapshot["stage"]?.string ?? "") ?? .error
        let newLocked = snapshot["locked"]?.bool ?? false
        let newAccount = snapshot["account"]?.string
        if newStage != stage || newLocked != locked || newAccount != account {
            revision += 1
            miniApp = nil
        }
        if newLocked || newAccount != account {
            notices.clear(); peerPalette = TGPeerPalette()
            if newLocked { TGTabModels.forget() } else { TGTabModels.forget(self) }
            // 5.1: a folder link asked about by one account is not left over the lock or another account's screens.
            if folderLink != nil { folderLink = nil }
        }
        // 5.0: each assignment of a published value redraws every screen that observes the store, and this runs
        // at every reconnection (each return to the foreground): only what changed is assigned.
        func update<Value: Equatable>(_ path: ReferenceWritableKeyPath<TGStore, Value>, _ value: Value) {
            if self[keyPath: path] != value { self[keyPath: path] = value }
        }
        // 5.1: the chosen account is let go once its opening ends one way or another: ready, an error, the lock, back
        // to the chooser, or another account.
        if chosen != nil, newLocked || (newStage != .loading && newStage != .chooseAccount)
            || (newStage == .chooseAccount && stage == .loading) || (newAccount != nil && newAccount != chosen && newStage == .loading) {
            chosen = nil
        }
        update(\.stage, newStage)
        update(\.locked, newLocked)
        update(\.account, newAccount)
        update(\.cachedStart, newStage == .loading && !newLocked && newAccount != nil && snapshot["cached_chats"]?.bool == true)
        update(\.lock, TGLockInfo(snapshot["lock"]))
        update(\.connection, snapshot["connection"]?.string ?? "")
        update(\.coreError, snapshot["error"]?.string ?? "")
        update(\.accounts, snapshot["accounts"]?.array?.map(TGAccount.init) ?? [])
        update(\.settings, snapshot["settings"] ?? [:])
        update(\.rtl, snapshot["rtl"]?.bool ?? false)
        update(\.language, snapshot["language"]?.string ?? "")
        update(\.version, snapshot["version"]?.string ?? "")
        if stage != .qr, qr != nil { qr = nil }
        verifyLoadingStage()
    }

    private func receive(_ event: TGEvent) async {
        windows.receive(event)
        switch event.type {
        case "saved_changed":
            guard !locked, let account, event.account == account else { return }
            savedChanges.send(())
        case "stage":
            let before = account
            adopt(event.data)
            windows.follow(event.data["appearance"])
            wallpapers.update(event.data["appearance"])
            // 5.1: each account keeps its own look (bubbles, accent, text size): switching kept the previous one's
            // until something else reloaded it.
            if account != before, account != nil { requestEventLook() }
            // 5.1: every unchanged assignment of a @Published redraws the ~180 views that watch the store.
            if failure != nil { failure = nil }
            chats.follow()
            conversation.follow()
            downloads.follow()
            contacts.follow()
            sharing.follow()
            forums.follow()
            secrets.follow()
            exports.follow()
            wallpapers.follow()
            notifications.follow()
            calls.follow()
        case "lock":
            let value = event.data.bool ?? true
            guard value != locked else { return }
            revision += 1
            miniApp = nil
            if value { chosen = nil; folderLink = nil }
            locked = value
            verifyLoadingStage()
            windows.follow()
            if value {
                TGTabModels.forget()
                qr = nil; toast = nil; notices.clear(); conversation.close(); chats.clear(); downloads.follow(); contacts.follow(); sharing.follow(); forums.follow()
                secrets.follow(); exports.follow(); wallpapers.follow(); notifications.follow(); calls.follow()
            } else {
                chats.follow()
                resync()
            }
        case "accounts":
            let list = event.data.array?.map(TGAccount.init) ?? []
            if list != accounts { accounts = list }
        case "settings":
            guard event.account == nil || event.account == account else { return }
            if settings != event.data { settings = event.data }
            chats.follow()
            conversation.follow()
            requestEventLook()
        case "appearance":
            // Phase 3l: the account's chat backgrounds come with it.
            guard event.account == nil || event.account == account else { return }
            if event.data.object != nil {
                wallpapers.update(event.data)
                windows.adopt(event.data)
            }
            requestEventLook()
        case "news_settings":
            guard !locked, let account, event.account == account else { return }
            TGNews.feed(self).receiveSettings(event.data)
        case "connection":
            let was = connection
            let now = event.data.string ?? ""
            if now != connection { connection = now }
            // 5.0.1: back online, a News section whose first page failed asks again by itself.
            if was != connection, connection == "online" { TGNews.resume(self) }
        case "qr":
            qr = event.data["matrix"]?.array?.map { row in row.array?.map { $0.bool ?? false } ?? [] }
        case "toast":
            toast = event.data["text"]?.string
        case "status":
            if let text = event.data["text"]?.string, !text.isEmpty { toast = text }
        case "mini_app_closed":
            if event.account == account, let session = event.data["session"]?.string, miniApp?.session == session {
                miniApp = nil
            }
        case "message_notice":
            notices.receive(event.data)
        case "notice_revoked":
            notices.revoked(event.data.array?.compactMap(\.string) ?? [])
        case "reconnected":
            resync()
        case "downloads":
            downloads.update(event.data)
        case "companion_export_request":
            let received = revision
            Task { await exports.companion(event, revision: received) }
        case "chat_export":
            // How an export goes (phase 3k): only the active account's.
            if event.account == nil || event.account == account { exports.update(event.data) }
        case "peer_palettes":
            guard !locked, let account, event.account == account else { return }
            peerPalette = TGPeerPalette(event.data)
            chats.applyPeerPalette(peerPalette)
            conversation.applyPeerPalette(peerPalette)
        case "draft":
            forums.draftChanged(event)
            _ = conversation.receive(event)
        case "forum_topics":
            // A forum's topics changed (created, renamed, closed…): its list and the open topic again.
            guard let peer = event.data["peer"]?.int else { return }
            let topic = event.data["topic_id"]?.int
            forums.changed(peer, topic: topic)
            // Not in the events' own turn: the core is asked about the topic.
            Task { await conversation.refreshTopic(in: peer, topic) }
        default:
            if calls.receive(event) { return }
            if !conversation.receive(event) { await chats.receive(event) }
        }
    }

    /// What a failed call says to the person, as on Android: the core's message, «Conectando...» while the local
    /// server reconnects, otherwise [fallback] in the app's language. Nil when it was cancelled (its screen went away
    /// or a newer request replaced it): that is not a failure to report.
    public func failureText(_ error: Error, or fallback: String = "Error") -> String? {
        if error is CancellationError || Task.isCancelled { return nil }
        switch error as? TGClientError {
        case .core(let message)?: return message.isEmpty ? t(fallback) : message
        case .reconnecting?: return t("Conectando...")
        default: return t(fallback)
        }
    }

    // MARK: actions

    private var running = 0

    /// Runs one step against the core: busy while it lasts, its error under the form, a tap of
    /// the haptic engine when it fails. The answer is dropped if the account changed meanwhile.
    @discardableResult
    public func perform(_ work: @escaping () async throws -> JSONValue) async -> JSONValue? {
        let started = revision
        // 5.1: counted, so the first of two overlapping steps to finish does not clear the mark (and re-enable the
        // buttons it guards) while the other one is still running.
        running += 1
        if !busy { busy = true }
        if failure != nil { failure = nil }
        defer {
            running -= 1
            if running == 0 && busy { busy = false }
        }
        do {
            let result = try await work()
            guard revision == started || stage != .ready else { return .none }
            return result
        } catch {
            guard let text = failureText(error) else { return nil }
            if revision == started || stage != .ready {
                failure = text
                TGHaptics.error()
            }
            return nil
        }
    }

    public func submitPhone(_ phone: String) async { await perform { try await self.client.loginPhone(phone: .string(phone)) } }
    public func submitCode(_ code: String) async { await perform { try await self.client.loginCode(code: .string(code)) } }
    public func submitPassword(_ password: String) async {
        await perform { try await self.client.loginPassword(password: .string(password)) }
    }
    public func startQR() async {
        qr = nil
        if await perform({ try await self.client.loginQr() }) != nil { stage = .qr }
    }
    public func cancelQR() async {
        // 5.1: back to the phone only if the QR step is still the one on show: a scan that already moved the core on
        // (password, ready) is not undone on screen.
        _ = try? await client.loginQrCancel()
        if stage == .qr { stage = .phone }
    }
    public func signupHelp() async { await perform { try await self.client.loginSignupHelp() } }
    public func signupBack() async { await perform { try await self.client.loginBack() } }
    public func retry() async { await perform { try await self.client.retry() } }
    public func select(_ account: TGAccount) async { await perform { try await self.client.accountSelect(key: .string(account.key)) } }
    /// 5.1: the account chosen on the account chooser, while the core opens it: the chooser stays on screen with that
    /// row spinning until the list can show (saved chats or ready), instead of crossing through «Conectando...» and
    /// two blank frames between the screens.
    @Published public private(set) var chosen: String?

    public func choose(_ account: TGAccount, ask: Bool) async {
        guard chosen == nil else { return }
        chosen = account.key
        if await perform({ try await self.client.chooseAccount(key: .string(account.key), ask: .bool(ask)) }) != nil {
            // 5.1: only if no stage event came first (a «ready» or an error that arrived before this answer stays).
            if stage == .chooseAccount { stage = .loading }
        } else if stage == .chooseAccount {
            chosen = nil
        }
    }
    public func unlock(pin: String) async {
        if await perform({ try await self.client.unlock(pin: .string(pin)) }) != nil {
            TGHaptics.success()
            locked = false
            // 5.1: the list asks for its rows now, not after the whole state is read again: every unlock showed
            // «Cargando…» meanwhile.
            chats.follow()
            await synchronize()
        }
    }
    public func unlockWithDevice() async {
        if await perform({ try await self.client.unlockBiometric() }) != nil {
            TGHaptics.success()
            locked = false
            // 5.1: the list asks for its rows now, not after the whole state is read again: every unlock showed
            // «Cargando…» meanwhile.
            chats.follow()
            await synchronize()
        }
    }

    /// Phase 3n: the native look again, after Settings saved the appearance (api_appearance sends no event).
    func refreshLook() async { await loadLook() }

    /// 5.1.1 (2): the «Archivados» row over the chat list hidden (from its menu) or shown again (from the list's), as
    /// in Telegram; kept with the rest of «Lista de chats» (presentation «archive_row»).
    func showArchiveRow(_ shown: Bool) {
        saveListFlag("archive_row", shown)
    }

    func swapPanels() {
        saveListFlag("swap_panels", !theme.presentation.swapPanels)
    }

    private func saveListFlag(_ key: String, _ shown: Bool) {
        guard let owner = account, !locked else { return }
        let api = client.bound(to: owner)
        Task { [weak self] in
            do {
                _ = try await api.appearance(values: ["presentation_changes": .object([key: .bool(shown)])],
                                             account: .string(owner))
            } catch {
                guard let self, self.account == owner else { return }
                self.toast = self.failureText(error)
            }
            guard let self, self.account == owner else { return }
            await self.refreshLook()
        }
    }

    /// Phase 3p: the other native design, chosen in Settings, opens `reopen`'s screen again (if it comes soon).
    var reopen: TGReopen?

    /// The screen to open again in `design`, once.
    func reopened(_ design: String) -> TGRoute? {
        guard let found = reopen else { return nil }
        reopen = nil
        return found.design == design && found.until > Date() ? found.route : nil
    }

    /// Phase 3o: the lock as Settings changed it (lock_set, lock_options and lock_remove send no event).
    func adopt(lock value: JSONValue) {
        guard value.object != nil else { return }
        lock = TGLockInfo(value)
    }

    /// Phase 3o: the accounts as an alias or a new order left them (they send no event).
    func adopt(accounts value: JSONValue) {
        guard let list = value.array else { return }
        accounts = list.map(TGAccount.init)
    }

    /// Phase 3n: the texts in the language Settings just chose; the screens draw again with them.
    func relocalize() async {
        await loadStrings()
        if let snapshot = try? await client.state(locale: .string(Locale.preferredLanguages.first ?? "")) {
            language = snapshot["language"]?.string ?? language
            rtl = snapshot["rtl"]?.bool ?? rtl
        }
        texts += 1
    }

    /// «Diseños»: web, classic or modern. Web makes app.py's hook swap the window back to the web
    /// interface; classic and modern arrive as a new look through the appearance event.
    public func setDesign(_ id: String) async {
        await perform { try await self.client.design(design: .string(id)) }
    }

    /// The catalogue keys the native screens use. Kept beside `t()` so a test can check them.
    static let keys = [
        "Unsupported draft. Changes stay on this device.",
        "Address (up to 96 characters)",
        "Next poll",
        "Unread poll votes",
        "Mark all poll votes as read",
        "Search filters",
        "Chat type",
        "Video messages",
        "Archived only",
        "From date",
        "To date",
        "Type at least two characters or choose a media type.",
        "Birthdays",
        "Tomorrow",
        "Telegram sounds",
        "Your system may use its own sound for some notifications.",
        "Add sound",
        "Save for notifications",
        "Play sound",
        "Stop playback",
        "Remove this sound from your account?",
        "Sound limit reached.",
        "Choose a shorter or smaller audio file.",
        "Maximum duration",
        "Maximum size",
        "Business hours",
        "Business location",
        "Time zone",
        "Open 24 hours",
        "Add interval",
        "Next day",
        "Opening time",
        "Closing time",
        "Address",
        "Include coordinates",
        "Latitude",
        "Longitude",
        "Remove business hours",
        "Remove business location",
        "Telegram Business is unavailable for this account.",
        "Enter valid coordinates.",
        "Check the opening and closing times.",
        "Next poll vote",
        "GIF",
        "Archived chats",
        "Archived chats only",
        "Clear",
        "Check the date range.",
        "Enter two characters or select a media type.",
        "Today",
        "Yesterday",
        "Contacts",
        "Remove location",
        "Use both coordinates or leave both blank.",
        "Check the address and coordinates.",
        "You need Telegram Business to edit this information.",
        "Remove interval",
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
        "Notification sounds",
        "Upload sound",
        "Remove sound",
        "Remove this notification sound from your Telegram account?",
        "Sound saved.",
        "This audio file is too large.",
        "Could not play this sound.",
        "Manage sounds",
        "Use this sound",
        "No notification sounds yet.",
        "System notification settings",
        "Sound settings",
        "Select a sound",
        "Choose a time zone",
        "Notification sound limits",
        "Saved",
        "My Notes",
        "Hidden Author",
        "No saved messages yet.",
        "No messages saved from this chat.",
        "Pin chat",
        "Unpin chat",
        "Tags",
        "Filter by tags",
        "Edit tag name",
        "Tag name",
        "Choose emoji",
        "Tag names can have up to 12 characters.",
        "Clear filters",
        "View as Chats",
        "View as Messages",
        "Saved Tags",
        "Edit tag",
        "Add tag",
        "Choose one or more tags to filter.",
        "Saved message tags require Telegram Premium.",
        "Remove the old reactions from this message before adding tags.",
        "Search Saved Messages",
        "All Messages",
        "Search by tags",
        "Edit tags",
        "Remove the old reactions before adding tags.",
        "Tags require Telegram Premium.",
        "Could not save changes.",
        "All saved chats",
        "Emoji or custom emoji ID",
        "Default video quality",
        "Default photo quality",
        "Media quality",
        "Next reaction",
        "Mark all reactions as read",
        "Accent gradient end",
        "Incoming bubble gradient end",
        "Adapt incoming bubbles to wallpaper", "Light themes keep incoming bubbles opaque.",
        "Incoming bubble color source", "Original Telegram",
        "Outgoing bubble gradient end",
        "Chat separator intensity (%)",
        "Add music",
        "Search music in your chats",
        "Sticker pack added",
        "Copied.",
        "Chat list header buttons",
        "The main menu stays available. Extra buttons are grouped when space is limited.",
        "When tabs do not fit",
        "The system bar fits five buttons, including Search. Choose how to show the rest.",
        "Use the custom bar only on overflow",
        "Use the system More tab",
        "Choose visible tabs",
        "Emojis",
        "Stickers and emojis",
        "Featured stickers",
        "Archived emojis",
        "Archived stickers",
        "Quick reaction",
        "Suggest stickers by emoji",
        "Large emojis",
        "Dynamic pack order",
        "Installed packs",
        "My sticker packs",
        "Suggest animated emojis",
        "When you type an emoji, you can replace it with an animated one.",
        "Recently used sticker packs appear above older ones.",
        "Create your own packs with @stickers",
        "Tap a pack to preview it.",
        "Older packs were archived.",
        "Search stickers",
        "Expand picker",
        "Collapse picker",
        "Add stickers",
        "Clear recent stickers",
        "Clear recent emoji",
        "Reminders",
        "No reminders yet.",
        "Invalid reminder.",
        "Check your reminders in Saved Messages.",
        "Sticker packs changed. Refresh and try again.",
        "Sticker pack update failed.",
        "None",
        "Archive",
        "Iniciar sesion", "Numero de telefono", "Continuar", "Entrar con codigo QR", "New account",
        "Include + and your country calling code. Example: +1 202 555 0123", "Codigo de Telegram",
        "Te hemos enviado el codigo a Telegram o por SMS.", "Contraseña de verificacion en dos pasos",
        "Create your account in the official Telegram app for iPhone or Android, then return here to sign in.",
        "Open", "Sign in again", "Escanea este codigo desde Telegram en otro dispositivo: Ajustes > Dispositivos > Vincular dispositivo.",
        "Volver", "Reintentar", "Error", "Cuentas", "Unlock your messages", "PIN o contraseña", "Unlock",
        "Use device authentication", "Choose account", "Choose account at startup when several are saved", "Conectando...",
        // phase 2a: the chat list
        "Buscar", "Todos los chats", "Archivados", "No hay chats.", "Cargando...", "Search in Telegram", "Sin resultados.",
        "Draft", "Tu", "Tú", "En linea", "Menú del chat", "Marcar como leído o no leído", "Archivar o desarchivar",
        "Fijar o desfijar", "Add to folder", "Profile", "Diseños", "Web", "Clásico", "Moderno", "Ajustes", "Marcar como leido", "Marcar como no leido", "Fijar", "Desfijar", "Silenciar", "Activar sonido",
        "Archivar", "Desarchivar", "For 1 hour", "For 8 hours", "For 1 day", "For 7 days", "Forever", "Nuevo chat",
        "Introduce un @usuario o telefono internacional.", "Saved Messages", "More options", "Reconnect", "Online", "Chats",
        "Cancelar", "Cerrar", "Move pin up", "Move pin down", "Typing…", "Accion guardada; se enviara al volver la conexion.",
        "Abrir chat", "Mensajes", "Listo", "Editar", "Preview",
        // Phase 2b: the open chat.
        "Responder", "Copy text", "Copiado.", "Eliminar", "Eliminar para todos", "Editando mensaje", "Respondiendo a", "editado", "reenviado", "Escribe un mensaje", "Enviar", "Mensaje", "No hay mensajes en este chat.", "Foto", "Vídeo",
        // Phase 2: the profile and shared media.
        "Copy", "Actualizar", "Unirse", "Unirse al grupo o canal", "Solicitud enviada. Un administrador debe aprobarla.", "Leave", "Block", "Unblock", "Confirm", "Deleted account", "Contact", "User",
        "Bot", "Group", "Channel", "Type", "Nombre de usuario", "Telefono internacional", "Birthday", "Joined Telegram", "Saved in your contacts", "First retained message", "Te tiene en sus contactos", "No te tiene en sus contactos", "Members",
        "Administrators", "Groups in common", "Biografia", "Description", "Status", "Link", "Note (only you can see it)",
        "Verified", "Scam", "Fake", "Shared media", "Media type", "Photos and videos", "Files", "Audio", "Voice messages",
        "Links", "All", "Photos", "Videos",
        // Phase 3a: the viewer, downloads and files.
        "Descargas", "En cola", "Descargando…", "Pausando…", "Pausada", "Descarga completada", "Descarga fallida",
        "Cancelando…", "Descarga cancelada", "Abriendo…", "Guardando…", "Preparando para compartir…",
        "Este archivo está protegido o la cuenta ya no está disponible.",
        "La descarga se interrumpió por falta de respuesta. Puedes reintentarla.",
        "La descarga se interrumpió. Comprueba la conexión y vuelve a intentarlo.",
        "No hay espacio suficiente para guardar el archivo.", "El archivo ya no está disponible.",
        "No se pudo completar la descarga. Puedes reintentarla.",
        "No se pudo abrir el archivo. Puedes guardarlo o compartirlo.",
        "Telegram ha limitado temporalmente las descargas. Espera antes de volver a intentarlo.", "Pausar",
        "Reanudar", "Reintentar desde el principio", "Save", "Share", "Quitar", "Eliminar archivo",
        "No hay descargas.", "No se pudo consultar la descarga. Vuelve a intentarlo.",
        "No se pudo iniciar la descarga. Comprueba la conexión y vuelve a intentarlo.",
        "No se pudo completar esta acción. Vuelve a intentarlo.", "Guardado en la galería.", "Archivo guardado.",
        "¿Eliminar el archivo descargado? No se puede deshacer.", "Guardar en archivos", "Guardar en galería",
        "Puedes cerrar este panel. Las descargas continuarán mientras la app esté activa.", "Close", "File",
        "Progreso de descarga", "Más", "Voice message", "Media unavailable.", "Open in system player",
        "Play", "Connect to go to the message.",
        "Previous page", "Next page",
        // Phase 3b: contacts and new groups and channels.
        "Contactos", "Search contacts", "Add contact", "Add by username", "Nuevo grupo", "Open chat", "Contact card",
        "Select", "Edit contact", "Delete contact", "Selected", "Select all", "Desmarcar todos",
        "Nuevo grupo con seleccionados", "Actions", "First name", "Last name", "Phone number", "Saved.",
        "Choose a person, not a channel or group.", "Selecciona participantes en la lista.", "Nombre del grupo:",
        "Grupo creado; algunos usuarios no pudieron ser invitados.", "New channel", "Title", "Organizar el grupo por temas",
        "Create",
        // Phase 3c: forwarding, selecting and pinning messages, and sharing contacts.
        "Reenviar", "Reenviar a...", "Forward message", "Save to Saved Messages", "Pinned messages", "Go to message",
        "This message is no longer available in this chat.", "Open link", "Copy link", "Share contact", "Contact shared.",
        "Enviado.", "Elegir tema", "Buscar temas", "Cargar más", "Delete for me", "Delete for everyone",
        "Delete this message for everyone?", "Delete this message for you?", "Bajar",
        // Phase 3d: attachments and voice messages.
        "Adjuntar", "Gallery", "Camera", "Archivo de audio", "Archivo", "Enviando...", "Photo quality", "SD · Standard",
        "HD · High quality", "Original as file", "Preparing the microphone…", "Recording…", "Saving…", "Stop",
        "Record again", "Delete",
        // Phase 3e: groups with topics.
        "Buscar temas", "Crear tema", "Nombre del tema", "Tema cerrado", "Oculto", "Abrir tema", "Cambiar nombre",
        "Cerrar tema", "Reabrir tema", "Mostrar tema", "Ocultar tema", "Eliminar tema", "Eliminar tema y todos sus mensajes",
        "No puedes enviar mensajes a este tema", "This topic is no longer available.",
        // Phase 3f: polls, checklists, articles, contact cards and messages for later.
        "Poll", "Checklist", "Article", "Question", "Quiz", "Answer", "Correct answer", "Add answer", "Remove last answer",
        "Quiz explanation", "Anonymous votes", "Multiple answers", "Participants can add answers", "Allow changing the vote",
        "Shuffle answer order", "Hide results until the poll closes", "Only eligible subscribers can vote",
        "Allowed country codes, comma-separated (optional)", "Close after this many seconds (optional)", "Tasks",
        "One task per line", "Format", "Right to left", "Do not turn addresses into links", "Text", "Bold", "Italic",
        "Send without sound", "Schedule message", "Scheduled messages", "No scheduled messages.", "Send now", "Send when online", "Vote",
        "Retract vote", "Close poll", "Attachment", "Read article",
        // Phase 3g: the message's menu and the outbox.
        "Automatic translation", "Translate entire chat", "Translate sent messages only", "Translate received messages only",
        "Select text", "Translation", "Translation language", "Ask every time", "Automatic (app language)", "Always translate to…",
        "Accessibility", "Gesture sensitivity", "Double tap interval", "Long press duration",
        "Drag detection distance", "Swipe action distance", "Edge gesture area",
        "App default", "System default", "Reset gestures",
        "Applies to gestures handled by TeleGraph. System controls keep their own settings.",
        // User-defined action menus.
        "Action menus", "Tap to show or hide an action. Drag to reorder.", "Selected chats", "Selected messages",
        "Chat header", "Chat list header", "Selected contacts",
        "Featured actions", "Highlight action", "Remove highlight",
        "Bubble tails",
        "Double view by section", "All sections", "Choose sections", "Chats always uses double view when it is on.",
        "Recent calls", "All calls", "Missed calls", "Call details", "Clear call history",
        "Delete these call entries and their service messages?", "Delete the entire call history and its service messages?",
        "Create call link", "Call link", "Anyone with this link can join the call.", "Open call", "Join with camera on",
        "Revoke the link and end the call for everyone?", "Revoke call link", "Get QR code", "Missed call color", "Incoming", "Outgoing",
        "Calls are unavailable on this device.",
        "Expanded story alignment", "Left", "Centered", "Right",
        "Text and element alignment", "Chat names", "Chat previews", "Message text", "Message field",
        "Conversation title", "News text", "Menu items", "Panel titles",
        "Swipe on the chat list", "Chat actions", "Switch folders", "Mixed",
        "Read all", "Mute all", "Unmute all", "Show unread", "Reorder tabs",
        "Mute all chats in this folder?", "Unmute all chats in this folder?", "Mark all chats in this folder as read?",
        "Some chats could not be updated.", "Folder changed. Refresh and try again.",
        "Chats tab counter", "Counter background", "Counter number",
        "Counter shape", "Number only", "Pill",
        "Rounded square", "Custom bar only",
        "Animate gradient",
        "Animate custom gradients",
        "Reset the stream key? This disconnects external encoders.", "Start streaming now?", "Delete this comment?",
        "Microphone is unavailable.", "Stream unavailable.", "No camera on this device.",
        "Show stream key", "Hide stream key", "Discard collage?",
        "Photo", "Video", "Live",
        "Collage", "Dual camera", "Camera is unavailable.",
        "Allow camera access in Settings.", "Microphone", "Allow microphone access in Settings.",
        "Retake", "Post as", "Post to my profile",
        "Allow screenshots", "Exclude people", "Allow comments",
        "Stars per comment", "Start live stream", "Stream with another app",
        "Live settings", "Stream key", "Reset stream key",
        "End live stream", "End this live stream?", "Start live story as",
        "Story duration", "Available stories", "Weekly limit",
        "Monthly limit", "Story limits", "Photo library",
        "Personal account", "Video cover", "Mute video",
        "Add link", "Add reaction", "Add location",
        "Story unavailable.", "Story limit reached.", "Check your story settings.",
        "Delete comment", "Save draft", "Discard draft",
        "My story", "Grid", "Use this video",
        "Choose a photo or a video up to 60 seconds long.", "Allow access", "Start recording",
        "Stop recording", "Add weather", "Temperature",
        "Stream URL", "Reset the stream key?", "Anyone with the stream key can broadcast. Keep it private.",
        "Save on this device", "Resume draft", "The previous draft will be replaced.",
        "Active stories", "Allow replies", "Change layout",
        "Move elements by dragging them on the preview.", "Video duration", "Split into {count} stories and publish?",
        "Parts already published", "Part", "A live story is already active.",
        "Story posting requires Telegram Premium.", "Try again later.", "Live stream unavailable.",
        "A story can last up to 60 seconds.", "Your weekly story limit has been reached.", "Your monthly story limit has been reached.",
        "Live stream", "Selected people", "Stream ended.",
        "Active story limit", "Trim video", "Start time",
        "End time", "Split into %d stories", "Published parts",
        "There are not enough available stories for this video.", "Review the published parts before trying again.", "Temperature (°C)",
        "Move on the preview", "Preview story", "Story elements",
        "Story link", "Discard this story?", "Only photos and videos can be used in a story.",
        "Who can see your story?", "Caption formatting", "Video processing failed.",
        "Preparing video",
        "Summarize with Telegram AI", "Transcribe audio", "Open", "Save", "Share",
        "Denunciar mensaje", "Denuncia enviada a Telegram.", "Comentario", "Reactions", "Editado el", "Read time",
        "No enviado", "Pendiente de envio", "Guardar", "Copy", "Sin resultados.", "Cargando...",
        "Transcription pending. Open this action again later.",
        // Phase 3h: stickers and custom emoji.
        "Custom emoji", "Stickers", "Search packs, keywords or an emoji", "More", "Search results", "Recent", "Favorites",
        "Search failed.", "Some emoji require Telegram Premium.", "View pack", "Save pack", "Pack saved",
        "Telegram archived older packs to make room for this pack.", "Pack unavailable.",
        // Phase 3i: formatting, links and searching the chat.
        "Mono", "Code", "Remove overlapping formatting first.",
        "Add date", "Remove date", "Time",
        "Copy date", "Date copied to clipboard.", "Add to calendar",
        "Create a reminder", "Reminder", "Remind {date}",
        "You created a reminder in Saved Messages.", "Select up to 127 characters for a date.", "Choose a later time.",
        "Repeating reminders require Telegram Premium.", "Every day", "Every week",
        "Every two weeks", "Every month", "Every three months",
        "Every six months", "Every year",
        "Format bar position", "Selection menu only", "Above the message field", "Below the message field",
        "Show format bar", "Always", "When the message field has focus", "From the first character", "Only when selecting text",
        "Formatting", "Underline", "Strikethrough", "Spoiler", "Monospace", "Link", "Quote", "Collapsed quote",
        "Clear formatting", "Select the text to format first.", "Use an https://, http:// or tg:// link.",
        "Buscar en el chat", "Buscar", "Date", "Hoy", "Ayer", "Error",
        // Phase 3j: a bot's buttons, a post's comments, and clearing, leaving or deleting a chat.
        "Comments", "Leave a comment", "Debate vinculado", "Clear history", "Delete chat",
        // Phase 3k: secret chats and exporting a chat.
        "Iniciar chat secreto", "Iniciando chat secreto...", "Clave de cifrado y autodestrucción", "Cifrado de extremo a extremo",
        "Si estos 5 emojis y la cuadrícula coinciden con los del teléfono de {name}, el cifrado de extremo a extremo está garantizado.",
        "tu contacto", "Unavailable", "Temporizador de autodestrucción (TTL)", "Desactivado", "Rotar clave ahora (PFS)",
        "Rotación de clave solicitada (PFS).", "Enviar aviso de captura de pantalla", "Enviado.", "Cerrar chat secreto",
        "Exportar chat", "En los chats públicos solo se exportan tus mensajes.", "Formato", "Incluir archivos multimedia",
        "Tamaño máximo por archivo (MiB)", "Mensajes", "Archivos", "Omitidos", "Cancelado", "No disponible", "Compartir",
        "Guardar como…", "Descartar", "Cerrar", "No se pudo abrir el archivo. Puedes guardarlo o compartirlo.",
        "Este archivo está protegido o la cuenta ya no está disponible.", "Reintentar desde el principio", "Reintentar",
        "Chat background", "Automatic translation (Premium)", "Show original", "Preview and edit", "Image",
        "Color / gradient", "Telegram backgrounds", "Use the interface background", "Restore default", "Only on this device",
        "Also in Telegram", "On all my devices (Telegram)", "Save to my Telegram backgrounds", "Also for {name}", "No backgrounds available", "Color", "Rotation",
        "Intensity", "Motion", "Blur", "Apply to", "Apply",
        "Restricted", "Removed", "Administrator permissions", "Apply member permissions", "Remove restrictions",
        "Remove member", "Ban member", "Unban member", "Administrator", "Administrator title", "Duration", "Edit title",
        "Change photo", "Remove photo", "Change username", "Auto-delete messages", "Off", "1 day", "1 week", "1 month",
        "Permissions", "Slow mode", "Add members", "Invite link", "Manage linked chats", "Link discussion group",
        "Open linked group", "Unlink discussion group",
        "Linking makes the discussion history visible to new members. A basic group must be upgraded first.",
        "Link this discussion group and make its history visible?", "Activar temas", "Desactivar temas",
        "Volver a mostrar todos los mensajes juntos",
        "Organizar este grupo por temas. Un grupo básico se convertirá en supergrupo.", "Owner", "Member",
        // Phase 3n: «Ajustes» and Telegram's notification settings.
        "This section opens in the Web design.",
        "Apariencia", "Customization", "Notifications", "Cuenta", "Telegram Premium", "App logos", "Custom app icon", "Funciones complejas",
        "App data", "Original media in the viewer",
        "Show photos at the highest quality available from Telegram, without recompression. Previews stay small. Uses more data and memory.",
        "Native Liquid Glass",
        "Use native Apple glass controls on iOS 26 or later. Respects Reduce Transparency and Reduce Motion. Off by default.",
        "Encuestas y cuestionarios", "Crear, votar y consultar resultados.", "Listas de tareas",
        "Crear y editar listas compartidas; requiere Premium para crearlas.", "Compartir contactos",
        "Elegir los datos de contacto que se enviarán.", "Artículos", "Crear y abrir publicaciones largas.",
        "Estrellas y regalos", "Catálogo, regalos, reacciones de pago y enlaces oficiales de compra.",
        "Enlaces, menciones y etiquetas", "Abrir enlaces de Telegram, perfiles y búsquedas de hashtags.",
        "Historias y publicaciones del perfil", "Consultar y publicar historias sólo al abrir su sección.",
        "Traducción de chats", "Traducir el historial del chat seleccionado con Telegram Premium.", "Registro de llamadas",
        "Consultar el historial de llamadas al abrir su pestaña.", "Calls and video",
        "Enable calls in Complex features. Microphone and camera start only when you call or answer.",
        "Activity in the chat list",
        "Shows ● when a contact is online and ··· while someone is typing, between the chat name and its unread counter.",
        "Contact list details", "Shows profile photo, activity status and Premium emoji status in the contact list.",
        "Keep more loaded",
        "TeleGraph works like an installed messaging app: profile photos, recent messages, previews and contact details stay ready on this device and screens open from them at once. Only what is really new is asked again. Uses more storage and memory.",
        "Prepare content at startup",
        "Once the chat list loads, profile photos, the latest messages of your first chats, their previews and emoji are prepared in the background. Uses more data and battery at startup.",
        "Corners", "Backgrounds", "Disable all animations", "Usar más diálogos del sistema", "My profile", "Username",
        "Bio", "Añadir cuenta", "Cerrar sesion", "Emoji status", "Name color", "Profile color", "Privacy",
        "Hide read time", "Only contacts and Premium users can message me", "Archive and mute new chats from non-contacts",
        "Custom reactions", "Show folder tags (Premium)",
        "La interfaz de todas las versiones de TeleGraph, dibujada como una página web.", "Default", "Sistema", "Idioma",
        "Nombre visible de la app", "Restablecer nombre", "Tema", "Oscuro", "Claro", "Tamaño de letra", "Text color",
        "Background color", "Accent color", "Color de burbujas recibidas", "Color de burbujas enviadas", "Typeface",
        "Burbujas", "View", "Automatic", "Single view", "Double view", "Reset panel sizes", "Swap panels",
        "Restablecer ajustes de apariencia", "Composición de la interfaz", "Texto y legibilidad",
        "Cero hereda el tamaño general. Los tamaños independientes no cambian la fuente elegida.",
        "Tamaño de mensajes (px)", "Tamaño de cabecera (px)", "Tamaño de nombres (px)", "Tamaño de previsualización (px)",
        "Tamaño de metadatos (px)", "Interlineado de mensajes (%)", "Grosor de títulos", "Navegación y controles",
        "Estilo de controles", "Entre corchetes", "Sin corchetes", "Iconos", "Navegación", "Menú", "Pestañas inferiores",
        "Título de la lista de chats", "Acción de cabecera", "Alineación de cabecera", "Izquierda", "Centrada",
        "Altura mínima de botones (px)", "Mostrar estado en línea de la conexión", "Decoración de títulos y menús",
        "Lista de chats", "Altura mínima de chats (px)", "Tamaño de fotos en la lista (px)", "Líneas de previsualización",
        "Separadores de chats", "Discontinuos", "Continuos", "Ninguno", "Margen de separadores (px)",
        "Fotos en la lista de chats", "Horas en la lista de chats", "Contadores en la lista de chats",
        "Mensajes y burbujas", "Alineación de burbujas", "Según remitente", "Todas al inicio", "Todas al final",
        "Centradas", "Ancho máximo de burbujas (%)", "Separación entre mensajes (px)",
        "Relleno horizontal de mensajes (px)", "Relleno vertical de mensajes (px)",
        "Nombres de remitentes en chats privados", "Bordes de burbujas", "Colores de interfaz y mensajes",
        "Color de títulos", "Color secundario", "Color de paneles", "Color de separadores", "Color de contadores",
        "Color de controles", "Texto de mensajes recibidos", "Texto de mensajes enviados",
        "Metadatos de mensajes recibidos", "Metadatos de mensajes enviados",
        "Los fondos de las burbujas se cambian con los colores de Apariencia.",
        "Cero mantiene el tamaño habitual. Estas opciones solo cambian el aspecto en este dispositivo.",
        "Restablecer composición", "Sin acción", "Default reaction", "Mostrar el texto solo en ASCII",
        "Unlimited local pins (device only)", "Mostrar segundos en la hora", "Animated emoji",
        "Show media previews inside chats", "Previsualizar las fotos", "Al deslizar un chat hacia la derecha",
        "Al deslizar un chat hacia la izquierda", "Guardar una copia para usar sin conexion", "Notificaciones",
        "Play a sound", "Notify for the open chat", "Comprobar notificaciones", "Historial de notificaciones",
        "Keep histories", "7 days", "30 days", "90 days", "1 year", "Unlimited", "Telegram settings (synchronized)",
        "Keep connected in the background",
        "Android keeps TG-ASCII connected with a permanent notification, so new messages arrive with the app closed. Uses more battery.",
        "Watch with its own connection",
        "The watch connects to Telegram by itself, with its own session approved by this app, and keeps working with the phone off. Off: the watch shows what this app receives.",
        "Caché", "Borrar caché", "Historial de descargas", "Restart the app", "Quit Tg-As",
        "Restablecer todos los ajustes", "Borrar todos los datos", "Acerca de", "Política de privacidad",
        "Liberado: {size}", "¿Borrar todos los datos? Se cerraran todas las sesiones de este dispositivo.",
        "Se restablecerán todos los ajustes de esta app en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.",
        "Se restablecerán los ajustes de esta sección en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.",
        "This device", "No se pudo consultar el estado. Vuelve a intentarlo.",
        "Las notificaciones están desactivadas en esta app.", "Telegram ha aceptado el registro de {count} cuenta(s).",
        "La activación de las notificaciones no se ha completado. La app volverá a intentarlo automáticamente.",
        "Conecta una cuenta para comprobar el registro de notificaciones.",
        "No se pudo completar la activación de las notificaciones.",
        "Esperando a que se complete el registro de notificaciones.",
        "Cuentas registradas en Telegram: {registered}. Cuentas conectadas: {connected}.",
        "Pendiente de confirmar la privacidad de los avisos. La app volverá a intentarlo; esto no anula los registros que Telegram ya ha aceptado.",
        "Permiso denegado. Activa las notificaciones en Ajustes del sistema.",
        "Todavía no se ha concedido permiso para las notificaciones.",
        "Permiso de notificaciones concedido por el sistema.", "Permiso del sistema: sin comprobar.",
        "Entorno de Apple: desarrollo.", "Entorno de Apple: distribución.",
        "Si no aparecen avisos, revisa el permiso de notificaciones y los modos de concentración en Ajustes del sistema.",
        "La conexión falló durante la solicitud.", "La app no pudo preparar o procesar la solicitud.",
        "Telegram devolvió un error al procesar la solicitud.",
        "Telegram rechazó el identificador de notificaciones del dispositivo.",
        "Falta la configuración del proveedor de notificaciones de esta app en Telegram.",
        "Telegram no pudo validar la sesión de esta cuenta.", "Telegram ha limitado temporalmente estas solicitudes.",
        "El sistema no ha autorizado los avisos.", "Falta solicitar el permiso de notificaciones.",
        "No se pudo consultar el permiso de notificaciones del sistema.",
        "Telegram no confirmó los ajustes de privacidad de los avisos.",
        "Telegram no confirmó el registro de este dispositivo.", "La activación falló por un error no identificado.",
        "No se recibió a tiempo una respuesta a la solicitud.", "Paso: permiso de notificaciones del sistema.",
        "Paso: registro del dispositivo con Apple.", "Paso: registro del dispositivo con el sistema.",
        "Paso: privacidad de los avisos en Telegram.", "Paso: registro con Telegram.",
        "Paso: activación de las notificaciones.", "Apple no pudo registrar el dispositivo para recibir avisos.",
        "No hay un código de error disponible para esta comprobación.", "Código: {code}.", "Received",
        "Duplicate suppressed", "Not shown", "Shown in app", "Submitted to system", "Delivery failed",
        "Delete the entries of this period? Saved files are kept.", "Delete the whole history?",
        "La copia guardada ya no está disponible.", "Abrir Fotos", "Abrir en la galería", "Abrir la app Archivos",
        "Abrir la copia guardada", "Gestionar en Descargas", "Ir al mensaje", "Descargar de nuevo",
        "Reset every notification setting, exceptions included, to Telegram’s defaults?", "Settings", "Custom",
        "Invalid date", "Buscar en ajustes", "Restablecer",
        "Esta comprobación consulta el registro. No envía una notificación de prueba.", "Cancel", "Delete selected",
        "Delete by period…", "No hay notificaciones recientes.", "Ir a la descarga", "Last hour", "Last 24 hours",
        "Last 7 days", "Last 4 weeks", "All time", "Between two dates", "Delete by period", "From", "To", "Private chats",
        "Groups", "Channels", "Exceptions", "Reset all notifications", "Mute until", "Silent", "Mute stories",
        "Hide sender", "Sound", "Stories", "Contacts only", "Everyone", "Messages", "Polls", "Contact joined Telegram",
        // Phase 3o: «Dispositivos», the login QR code and Siri's chats
        "Devices", "Other sessions", "No other sessions.", "Accept calls", "Accept secret chats", "End session",
        "End all other sessions", "End inactive sessions after", "Scan QR code", "From a photo",
        "Scan the login QR code shown on another device to sign it in with this account.",
        "Sign in the device showing this code with {account}? Only scan codes from your own devices.",
        "This is not a Telegram login code.", "Device signed in.", "Nombres de chats para Siri",
        "Siri podrá usar los nombres de los chats que selecciones en esta cuenta.",
        // Phase 3q: «Historias».
        "Close friends", "edited", "New", "Seen", "Hidden stories", "Your stories", "1 story", "{count} stories", "1 new",
        "{count} new", "just now", "{count} min ago", "{count} h ago", "Stories hidden.", "Stories shown again.",
        "Hide stories from {name}? You can see them again under Hidden stories.", "Reaction removed.",
        "Reaction sent.", "Reply sent.", "{views} views · {reactions} reactions · {forwards} shares",
        "{count} views", "Kept on your profile.", "Removed from your profile.", "Delete this story for everyone?",
        "Story deleted.", "Report sent. Thank you.", "Story published.", "Publish story", "No hidden stories.",
        "No active stories.", "Show stories", "Hide stories", "Report", "Send", "Add a comment for Telegram",
        "Caption", "Visible for 24 hours. Telegram applies your account’s posting limits.", "Audience",
        "Nobody has seen this story yet.", "Viewers", "Remove from profile", "Keep on profile", "Delete story",
        "Next", "Previous", "Pause", "React", "Reply privately…", "Story shared.",
        // Phase 3r: «Noticias».
        "Noticias", "Añadidos", "Para ti", "Noticias requiere Telegram Premium.",
        "Noticias no está disponible en esta cuenta.", "Esta versión no admite Noticias de Telegram.",
        "Abrir publicación", "No hay publicaciones.", "Patrocinado", "Recomendado", "Información del patrocinador",
        "Mostrar en Apple TV", "¿Mostrar esta publicación en Apple TV?", "Publicación compartida con Apple TV.",
        "No se pudieron cargar las noticias.", "Abrir enlace externo",
        // Phase 3u: profile and chat-list tools.
        "Subir", "Unirse / salir", "Diseño del perfil",
        "Permitir avisos y respuestas para este chat mientras ambos dispositivos estén abiertos",
        "Compartir con Apple TV", "Búsquedas recientes", "Borrar búsquedas recientes", "Chats frecuentes",
        "Secciones", "Botones", "Densidad", "Compacta", "Normal", "Amplia", "Alineación", "Al inicio",
        "Ancho de la tarjeta (px)", "Tamaño del avatar (px)", "Grosor del borde (px)", "Avatar circular",
        "Fondo de cabecera", "Texto de cabecera", "Acento del avatar", "Borde de cabecera",
        "Restaurar ficha predeterminada", "Call", "Video call", "No folders yet. Create one in Folders.",
        "Downloading…", "Could not open the file.", "Saved to Downloads/TG-ASCII.", "Profile photo",
        "No photo.", "Editar mi perfil", "Informacion", "Personal channel", "Suggest a birthday",
        "Suggest a photo", "Set a photo for this contact", "Remove the photo you set", "Photo removed.",
        "Joined", "Gift", "Story", "No results.",
        "Suggest this photo to {name}? They decide whether to use it.",
        "Set this photo for {name}? Only you will see it.", "Suggest", "Photo suggested.", "Photo saved.",
        "Birthday suggested.", "Desconectar Apple TV",
        // Phase 3s: «Llamadas».
        "Calls", "All", "Missed", "Conference call", "Group call", "Outgoing call", "Incoming call",
        "Calling…", "Ringing…", "Connecting…", "Connected", "Answer", "Answer with video", "Decline", "Hang up",
        "Picture in Picture", "Picture in Picture is unavailable.", "Mute microphone", "Unmute microphone", "Start camera",
        "Stop camera", "Share screen", "Stop sharing screen", "Raise hand", "Lower hand", "Add members",
        "End call for everyone", "Participants", "Record call", "You", "Invited", "No active call", "Start now",
        "Remind me", "Disable reminder", "Join call", "Show", "View screen", "Volume (%)", "Send invitation again",
        "Search contacts", "Perdida", "This invitation is no longer available.", "More", "Save", "Profile",
        // Phase 3w: the notice of a new message and the rest of phase 3's parity (before the windows' block, which ends
        // the three catalogues).
        "Reply", "Sin conexion", "Accept", "End call for everyone?",
        // Phase 3t: chat windows.
        "Open chat in new window", "Windows", "Dock to the side", "Float", "Minimize", "Close chat",
        "Resize", "Close a window before opening another.", "Todos los temas", "Copiar", "The active account changed.",
        // Phase 3v: Telegram AI.
        "Telegram AI", "Proofread", "Add emojis", "Use in draft", "Draft changed. The result was not applied.",
        "News settings", "Reload feed", "Mark all as read", "Compact",
        "Expanded", "More like this", "Less like this", "Post hidden. Anything else?",
        "Don't show posts from {channel}", "Don't show posts like this", "What interests you?", "Interests",
        "Translate posts", "Do not translate posts in", "Include archived channels", "Channels from folders",
        "Hidden channels", "Show channel", "Show more", "Show translation",
        "All folders", "No hidden channels",
        "Writing tones", "New tone", "Edit tone", "Delete tone", "Remove tone", "Save tone", "Tone link",
        "Try once", "Instructions", "Show my name", "Example", "Another example", "Result", "Tone name",
        "Delete this tone?", "Enter a tone link", "Choose an emoji", "No tone", "Writing style",
        "Translate", "Style", "Prompt", "Emojify", "Always use in this chat",
        "Every message you send in this chat will be rewritten with these settings.", "Generate", "Regenerate",
        "New style", "Add a link to my account", "Style name", "Enter a prompt",
        "Neutral", "AI editor",
        // 4.1: Premium styles for the profile and replies.
        "Name", "Add icons to profile", "Add icons to replies", "Reset profile color",
        "Reset name color", "Use a gift", "My gifts", "Apply style", "Reply to your message",
        "Your name and replies to your messages will be shown in the selected color.",
        "Link preview", "Previews of links you send will also use this color.",
        "You can change your name color and customize replies to your messages.", "Change",
        "This color will be used for your name, links you send and replies to your messages.",
        "No gifts with a style yet.", "No icons available.", "Remove icon", "No colors available.",
        // 4.0.1: native chat and photo editor.
        "Continue recording", "Read at", "Edited at", "Read today at", "Edited today at", "Close picker after choosing an emoji or sticker",
        "Free crop", "Rotate", "Pencil", "Undo", "Red", "Blue", "Green",
        "Choose Text, then click the image to place it. Undo removes the last edit.",
        "Replace it in the message", "Send it as a new photo", "New call", "Hide tab", "Show hidden tabs", "Light", "Dark",
        // 4.1: «Edit profile», «Change photo» and «Use an emoji».
        "Edit profile", "Enter your name and add an optional profile photo.", "Number", "Chat automation",
        "Add a bot to reply to messages on your behalf.", "Add another account", "Choose photo",
        "Take photo", "Use an emoji", "You have no public channels", "Remove", "Add",
        "Everyone can see your bio.", "Only your contacts can see your bio.", "Nobody can see your bio.",
        "Everyone can see your birthday.", "Only your contacts can see your birthday.", "Nobody can see your birthday.",
        "(with exceptions)", "Change", "Nobody", "Show the year",
        "Remove birthday", "Remove bot", "Bot username", "More emoji", "Set",
        "You can choose a username on Telegram. People will be able to find you by it and contact you without knowing your phone number. You can use a–z, 0–9 and underscores; minimum length is 5 characters.",
        "Background",
        // 4.2: chat folders, QR codes and the scanner (strings.NATIVE_CHAT_KEYS).
        "%d chats", "1 chat", "Add chats", "Add chats to exclude", "Add chats to folder", "Add emoji", "Add folder",
        "Add this folder and join the checked chats?", "Add with QR code",
        "Anyone with this link can add the folder and join the chats you choose.", "Back", "Chat types",
        "Choose chats or types of chats that will appear in this folder.",
        "Choose chats or types of chats that will never appear in this folder.", "Colors", "Copied",
        "Create a folder", "Create an invite link",
        "Create folders for different groups of chats and quickly switch between them.", "Delete link",
        "Disable animations", "Display folder names for each chat in the chat list.", "Done", "Edit", "Edit folder",
        "Eliminar carpeta", "Eliminar esta carpeta de Telegram? Los chats se conservan.", "Emoji",
        "Enable animations", "Excluded chats", "Explore gifts", "Folder color", "Folder icon", "Folder name",
        "Folders", "Gifts", "Image saved to Photos.", "Included chats", "Join chats", "Join folder link",
        "Join the checked chats and add them to the folder?", "Leave folder", "Leave folder and its chats",
        "Leave folder, keep the chats", "Link copied.", "Link name", "New chats in this folder", "No color",
        "No gifts yet", "No new accessible chats in this folder.", "Not now", "Nueva carpeta",
        "Only groups and channels you can invite others to can be shared.", "QR code", "Remove emoji", "Remove gift",
        "Reorder", "Search", "Share access to some of this folder's groups and channels with others.",
        "Share folder", "Share…", "Show %d more chats", "Suggested folders",
        "Tap “Edit” to reorder or delete folders.", "The folder name must have 1 to 12 characters.",
        "This QR code does not belong to a Telegram account.",
        "This color will be used for the folder's tag in the chat list.",
        "Use any collectible gift you own to design your QR code.",
        // 4.2: chat themes and the emoji and sticker picker.
        "Telegram chat themes", "Visible to everyone in this chat.", "Keep the emoji and sticker picker open",
        "New theme", "Edit theme", "Theme name", "Pattern", "Accent", "Animated", "Colors", "Brightness", "Play gradient",
        // 4.2: photo editor and video notes.
        "Crop", "Original", "Square", "Mirror", "Straighten", "Horizontal perspective", "Vertical perspective",
        "Draw", "Marker", "Highlighter", "Neon", "Arrow", "Eraser", "Thickness", "Clear all", "Emoji",
        "Outline", "Font", "Alignment", "Adjust", "Enhance", "Contrast", "Exposure", "Saturation", "Warmth",
        "Fade", "Highlights", "Shadows", "Vignette", "Grain", "Sharpen", "Tint", "Radial", "Linear", "Curves",
        "Add a caption", "Reset", "Done", "Size", "Video message", "Switch camera", "Flash", "Lock recording",
        "Slide to cancel", "Mute", "Unmute", "Hold to record", "Allow camera and microphone access",
        "Trim start", "Trim end", "Playback speed", "Could not start recording.", "Nothing was recorded.",
        // 4.3: sticker editor.
        "Create sticker", "Cut out object", "Erase", "Restore", "Add outline", "Choose emoji for your sticker",
        "Send sticker", "Add to Favorites", "Add to pack", "New pack", "Pack name",
        "Duplicate", "Opacity", "Edit folders", "Select {count} items",
        // Telegram Mini Apps and cloud themes.
        "Business introduction", "Full screen", "Exit full screen", "Mini app",
        "Add to profile", "No messages yet", "Send a message or tap the sticker", "Music",
        "monthly users", "Open in Telegram", "Showing saved news", "Shuffle",
        "Repeat", "Packs", "View {count} packs",
        "Chat header gradient", "App name", "Account name", "Custom text", "Show my emoji status in the chat list header", "Stories in the chat list header",
        "Open profile instead of chat when tapping a story author",
        "Top gradient", "Gray background for pinned chats", "Telegram blur", "Show peer colors",
        "Bottom bar style", "Search bubble", "Show tab labels", "Tab color",
        "Tab order", "Third-party verification", "Colored silhouettes",
        "Move up", "Move down", "Música del perfil",
        "Open app", "Open mini app?", "Expand", "Close mini app?", "Mini app unavailable.",
        "My themes", "Edit a copy", "Save to Telegram", "Update Android System WebView to open mini apps.", "Open link?",
        // 4.3: albums and the writing bar.
        "Preview: not marked as read", "Mark as read", "Reply to photo", "Hide keyboard", "This reaction is from the pack", "Chats you haven't joined", "Save to Photos", "Maximum video size", "Never", "Delete all exceptions", "Delete all exceptions?",
        "Add exception", "Last seen and online", "Forwarded messages", "Peer-to-peer calls", "Groups and channels", "Find me by phone", "Always allow", "Never allow", "Automatic media download", "Other private chats", "Maximum file size",
        // Phase 4b: accessibility.
        "Quote selection", "Quote", "Link preview", "Message effects", "Search with bot", "Caption above", "Caption below",
        "Saved GIFs", "Member tags", "Forum view", "Invite links", "Moderation", "Restrict saving content",
        "Edit story", "Close friends", "Auto-delete messages", "Pattern colors", "Dimming",
        "Telegram tools", "Mentions", "Mark all mentions as read", "Media calendar", "Send as", "Send anonymously", "Use channel colors in News", "Story albums",
        "Public posts", "Telegram Business", "Quick replies", "Requests and recent actions", "Statistics", "Next mention",
        "Move to next corner",
        // 4.0.1: strings.NATIVE_LIST_KEYS.
        "typing…", "recording a voice message…", "recording a video message…", "sending a video…", "sending a photo…",
        "sending a file…", "choosing a sticker…", "playing a game…", "sending a location…", "choosing a contact…",
        "sending media…", "Folder tags in the chat list", "Bottom tabs", "Transparent mode (Modern)",
        // 5.0.1: the top of a chat.
        "Loading earlier messages…", "Beginning of the conversation", "Compact chat list", "Reload", "Retry",
        // 5.1: the chat list's spoken labels.
        "Secret chat", "1 unread message", "%d unread messages", "Unread mentions", "Unread reactions",
        // 5.1: why a chat has no composer (send_rules.py).
        "Only admins can post in this channel.", "Sending messages is not allowed in this group.",
        "The admins of this group restricted you from writing here.", "You cannot send messages to this chat.",
        // 5.1: where a chat opens when it has unread messages.
        "Unread messages",
        // 5.1: a bot's reply keyboard under the composer.
        "Bot keyboard",
        // 5.1.1: «Tamaño de los chats» and the margin bands.
        "Chat size (%)", "Margin bands", "No bands", "Top", "Bottom", "Top and bottom",
        // 5.1.1: Telegram's search in the chat and the option that keeps the old one.
        "Classic in-chat search", "{current} of {total}", "No results", "Previous result", "Next result",
        "Show results as a list", "Show results in the chat", "Jump to date",
        // 5.1.1: what VoiceOver says a forwarded message's «Reenviado de» header does.
        "Open the original message",
        // 5.1.1 (2): «Tamaño de las fotos» and the «Archivados» row that can be hidden.
        "Photo size (%)", "Archived chats in the chat list", "Hide archived chats", "Show archived chats",
    ]
}

/// Taps of the haptic engine, quiet when the person turned animations off.
@MainActor
enum TGHaptics {
    /// Personalization › «Vibración» (native designs).
    nonisolated(unsafe) static var enabled = true
    /// Not for a cancelled task: what it was doing no longer matters to anyone.
    static func error() { if enabled, !Task.isCancelled { UINotificationFeedbackGenerator().notificationOccurred(.error) } }
    static func success() { if enabled { UINotificationFeedbackGenerator().notificationOccurred(.success) } }
    static func tap() { if enabled { UIImpactFeedbackGenerator(style: .light).impactOccurred() } }
    /// 4.0.2: the tick of a picker passing over a choice, as the tab bar's drop does.
    static func select() { if enabled { UISelectionFeedbackGenerator().selectionChanged() } }
}
