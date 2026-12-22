// Telegram mini apps. Only the native client contacts the core. WebKit loads
// the signed HTTPS destination directly, in a fresh store for this launch.
import SwiftUI
import WebKit

enum TGMiniLinks {
    private static let hosts = ["t.me", "telegram.me", "www.t.me", "www.telegram.me"]
    private static let reserved: Set<String> = [
        "addlist", "addtheme", "share", "c", "s", "iv", "bg", "login", "proxy", "socks", "addstickers",
        "addemoji", "joinchat", "giftcode", "boost", "contact", "invoice", "setlanguage", "confirmphone",
        "m", "nft", "a", "k", "msg", "msg_url", "gift", "premium_offer", "settings"
    ]

    private static func valid(_ name: String) -> Bool {
        guard let first = name.first, first.isLetter, name.utf8.count <= 32 else { return false }
        return name.allSatisfy { $0.isASCII && ($0.isLetter || $0.isNumber || $0 == "_") }
    }

    /// The server checks the bot and the app. A post number, a folder invite
    /// and a regular profile link must continue to use their normal routes.
    static func bot(_ url: URL) -> String? {
        guard url.absoluteString.utf8.count <= 4096,
              let parts = URLComponents(url: url, resolvingAgainstBaseURL: false),
              parts.user == nil, parts.password == nil, parts.port == nil,
              let host = parts.host?.lowercased() else { return nil }
        let query = parts.queryItems ?? []
        let fields = query.filter { ["startapp", "domain", "appname", "mode"].contains($0.name) }
        guard query.count <= 40, Set(fields.map(\.name)).count == fields.count else { return nil }
        let start = fields.first { $0.name == "startapp" }
        let token = start?.value ?? ""
        let mode = fields.first { $0.name == "mode" }?.value ?? ""
        guard ["", "compact", "fullscreen"].contains(mode), token.utf8.count <= 512,
              token.allSatisfy({ $0.isASCII && ($0.isLetter || $0.isNumber || $0 == "_" || $0 == "-") }) else { return nil }
        let bot: String
        let app: String?
        switch parts.scheme?.lowercased() {
        case "tg" where host == "resolve":
            guard parts.path.isEmpty || parts.path == "/" else { return nil }
            let domains = query.filter { $0.name == "domain" }
            let names = query.filter { $0.name == "appname" }
            guard domains.count == 1, names.count <= 1, let domain = domains.first?.value else { return nil }
            bot = domain
            app = names.first.map { $0.value ?? "" }
        case "https", "http":
            guard hosts.contains(host), parts.percentEncodedPath.hasPrefix("/") else { return nil }
            var path = parts.percentEncodedPath.dropFirst()
            if path.hasSuffix("/") { path = path.dropLast() }
            let names = path.split(separator: "/", omittingEmptySubsequences: false)
            guard names.count == 1 || names.count == 2 else { return nil }
            bot = String(names[0])
            app = names.count == 2 ? String(names[1]) : nil
        default: return nil
        }
        guard valid(bot), !reserved.contains(bot.lowercased()), app.map(valid) ?? (start != nil) else { return nil }
        return bot
    }

    static func secure(_ url: URL) -> Bool {
        guard url.scheme?.lowercased() == "https", url.user == nil, url.password == nil,
              let host = url.host?.lowercased(), host.utf8.count <= 253,
              (1...65535).contains(url.port ?? 443) else { return false }
        let labels = host.split(separator: ".", omittingEmptySubsequences: false)
        guard labels.count >= 2, let suffix = labels.last, suffix.count > 1, suffix.first?.isLetter == true,
              !["localhost", "local", "internal", "lan", "localdomain", "home"].contains(String(suffix)),
              host != "home.arpa", !host.hasSuffix(".home.arpa") else { return false }
        return labels.allSatisfy { label in
            (1...63).contains(label.utf8.count) && label.first != "-" && label.last != "-"
                && label.allSatisfy { $0.isASCII && ($0.isLetter || $0.isNumber || $0 == "-") }
        }
    }

    static func matches(_ url: URL, scheme: String, host: String, port: Int) -> Bool {
        secure(url) && scheme.lowercased() == "https" && url.host?.lowercased() == host.lowercased()
            && (url.port ?? 443) == (port == 0 ? 443 : port)
    }
}

/// Parse untrusted messages as values. No source code or API method names
/// received from the page are executed by the host.
struct TGMiniEvent {
    let type: String
    let data: JSONValue

    init?(_ body: Any) {
        guard let text = body as? String, text.utf8.count <= 65_536,
              let value = try? JSONDecoder().decode(JSONValue.self, from: Data(text.utf8)),
              let name = value["eventType"]?.string, name.hasPrefix("web_app_"), name.utf8.count <= 96 else { return nil }
        let payload = value["eventData"] ?? .null
        guard payload.isNull || payload.object != nil else { return nil }
        type = name
        data = payload.isNull ? [:] : payload
    }

    static func color(_ value: JSONValue?) -> String? {
        guard let hex = value?.string, hex.first == "#", hex.utf8.count == 7,
              hex.dropFirst().allSatisfy({ $0.isASCII && $0.isHexDigit }) else { return nil }
        return hex
    }
}

/// Only a positive request with a readable label creates a control. JSONValue
/// is ExpressibleByNilLiteral: a ternary with "nil" can produce .some(.null).
struct TGMiniButtons: Equatable {
    private(set) var main: JSONValue?
    private(set) var secondary: JSONValue?

    mutating func receive(_ event: TGMiniEvent) {
        let data = event.data
        var button: JSONValue? = .none
        if data["is_visible"]?.bool == true, let label = data["text"]?.string {
            let text = String(label.trimmingCharacters(in: .whitespacesAndNewlines).prefix(128))
            if text.unicodeScalars.contains(where: {
                !$0.properties.isWhitespace && !$0.properties.isDefaultIgnorableCodePoint
                    && !CharacterSet.controlCharacters.contains($0)
            }), var object = data.object {
                object["text"] = .string(text)
                button = .some(.object(object))
            }
        }
        switch event.type {
        case "web_app_setup_main_button": main = button
        case "web_app_setup_secondary_button": secondary = button
        default: break
        }
    }
}

@available(iOS 17.0, *)
@MainActor extension TGStore {
    @discardableResult
    func openMiniApp(_ url: URL, peer: Int64? = nil) -> Bool {
        guard let bot = TGMiniLinks.bot(url) else { return false }
        presentMiniApp(name: "@" + bot, peer: peer, link: url)
        return true
    }

    func presentMiniApp(name: String, peer: Int64?, link: URL? = nil, message: Int64? = nil, key: TGBotKey? = nil, main: Bool = false) {
        guard stage == .ready, !locked, let account else { return }
        // 5.0.1: an app asked for while another sheet was open never appeared, but held `miniApp`, and every
        // app opened after it was ignored until TeleGraph restarted.
        if let old = miniApp {
            guard !old.presented else { return }
            old.stop()
        }
        miniApp = TGMiniApp(store: self, account: account, name: name, peer: peer, link: link, message: message, key: key, main: main)
    }
}

@available(iOS 17.0, *)
struct TGOpenBotApp: View {
    let store: TGStore
    let peer: Int64
    let name: String
    @Environment(\.tgTheme) private var theme

    var body: some View {
        Button {
            store.presentMiniApp(name: name, peer: peer, main: true)
        } label: {
            Text(store.t("Open")).font(theme.font(.subheadline, bold: true))
                .lineLimit(1).minimumScaleFactor(0.7)
                .foregroundStyle(TGTheme.gradientInk([theme.miniColors["button_color"] ?? "#2481CC"]))
                .padding(.horizontal, 12).padding(.vertical, 7)
                .background(theme.controlStrong, in: Capsule())
                .frame(maxWidth: 76, minHeight: 44).contentShape(Rectangle())
        }.buttonStyle(.plain).accessibilityHint(name)
    }
}

extension TGBotKey {
    var miniAppButton: Bool { kind == "webview" || kind == "simplewebview" || kind == "web_app" }
}

/// Outside the typing row so accessibility sizes never squeeze out the field.
@available(iOS 17.0, *)
struct TGMiniAppMenu: View {
    @ObservedObject var store: TGStore
    let chat: TGChat
    @Environment(\.tgTheme) private var theme
    @State private var menu: JSONValue?
    @State private var loaded: Int64?
    /// 5.1: the last answer per account and chat. Before, the button vanished and came back on every visit.
    private static var known: [String: JSONValue] = [:]

    var body: some View {
        ZStack {
            if let menu, loaded == chat.id, let title = menu["text"]?.string {
                let text = title.isEmpty ? store.t("Open app") : title
                Button {
                    store.presentMiniApp(name: menu["bot"]?.string ?? chat.name, peer: chat.id)
                } label: {
                    Label(text, systemImage: "square.grid.2x2.fill")
                        .font(theme.modern ? theme.font(.subheadline, bold: true) : theme.ems(0.9, bold: true))
                        .lineLimit(1).foregroundStyle(theme.controlStrongStyle)
                        .padding(.horizontal, 16).frame(minHeight: 44)
                        .background(theme.controlStrong.opacity(0.12),
                                    in: RoundedRectangle(cornerRadius: theme.modern ? 22 : theme.buttonRadius))
                }.buttonStyle(.plain)
            }
        }
        .task(id: "\(chat.id)-\(store.revision)") {
            guard chat.kind == "bot", let account = store.account, !store.locked else { menu = nil; return }
            let key = "\(account)/\(chat.id)"
            if let cached = Self.known[key] { menu = cached; loaded = chat.id } else if loaded != chat.id { menu = nil }
            let client = store.client.bound(to: account)
            guard let value = try? await client.miniAppMenu(peer: .number(Double(chat.id)), account: .string(account)),
                  !Task.isCancelled, store.account == account, !store.locked else { return }
            Self.known[key] = value
            loaded = chat.id
            if menu != value { menu = value }
        }
    }
}

@available(iOS 17.0, *)
struct TGMiniAppPresenter: ViewModifier {
    @ObservedObject var store: TGStore
    var overQR = false
    @State private var pending: URL?

    private var presented: Binding<TGMiniApp?> {
        Binding(get: { (store.qrCode != nil) == overQR ? store.miniApp : nil },
                set: { if (store.qrCode != nil) == overQR { store.miniApp = $0 } })
    }

    private var ready: Bool { store.started && store.stage == .ready && !store.locked && store.account != nil }

    private func receive(_ url: URL) {
        guard TGMiniLinks.bot(url) != nil else { return }
        if ready { store.openMiniApp(url) } else { pending = url }
    }

    func body(content: Content) -> some View {
        content
            .onOpenURL(perform: receive)
            .onContinueUserActivity(NSUserActivityTypeBrowsingWeb) { activity in
                if let url = activity.webpageURL { receive(url) }
            }
            .onChange(of: ready) { _, value in
                if value, let url = pending {
                    pending = nil
                    store.openMiniApp(url)
                }
            }
            .fullScreenCover(item: presented) { app in
                TGMiniAppSheet(store: store, app: app).environment(\.tgTheme, store.theme)
                    .preferredColorScheme(store.theme.dark ? .dark : .light)
            }
    }
}

@available(iOS 17.0, *)
private extension TGTheme {
    var miniColors: [String: String] {
        let traits = UITraitCollection(userInterfaceStyle: dark ? .dark : .light)
        func hex(_ color: Color) -> String {
            var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0
            UIColor(color).resolvedColor(with: traits).getRed(&r, green: &g, blue: &b, alpha: nil)
            func byte(_ value: CGFloat) -> Int { Int((min(1, max(0, value)) * 255).rounded()) }
            return String(format: "#%02X%02X%02X", byte(r), byte(g), byte(b))
        }
        let button = hex(controlStrong)
        return ["bg_color": hex(background), "text_color": hex(text), "hint_color": hex(muted),
                "link_color": button, "button_color": button, "button_text_color": hex(Self.gradientInk([button])),
                "secondary_bg_color": hex(panel), "header_bg_color": hex(bar), "bottom_bar_bg_color": hex(bar),
                "accent_text_color": button, "section_bg_color": hex(panel), "section_header_text_color": hex(title),
                "section_separator_color": hex(separator), "subtitle_text_color": hex(secondary),
                "destructive_text_color": hex(danger)]
    }
}

@available(iOS 17.0, *)
@MainActor
final class TGMiniApp: NSObject, ObservableObject, Identifiable {
    struct Page {
        let url: URL
        let script: String
        let rules: WKContentRuleList
    }

    let id = UUID()
    private weak var store: TGStore?
    private let client: TGClient
    private let account: String
    private let revision: Int
    private let peer: Int64?
    let link: URL?
    private let message: Int64?
    private let key: TGBotKey?
    private(set) var session: String?
    private let fromList: Bool
    @Published private(set) var fullscreen = false
    @Published private(set) var verified = false
    private var safe = EdgeInsets()
    private var retries = 0
    private var retrying = false
    private var simple = false
    private var stopped = false
    private var requested = false
    /// 5.1: a crashed page process is reloaded once before the app is given up.
    private var reloaded = false
    private var lastTouch: TimeInterval = 0
    private var size = CGSize.zero
    private(set) weak var browser: WKWebView?
    @Published private(set) var title: String
    @Published private(set) var bot = ""
    @Published private(set) var page: Page?
    @Published private(set) var failed = false
    @Published private(set) var loading = true
    @Published private(set) var sending = false
    /// 5.1: each «Retry» starts the launch again.
    @Published private(set) var attempt = 0
    @Published var opened = false
    /// 5.0.1: its sheet reached the screen. One that never did (another sheet was open) must not block the next.
    var presented = false
    @Published var detent = PresentationDetent.medium
    @Published private(set) var controls = TGMiniButtons()
    @Published var back = false
    @Published var settings = false
    @Published var confirmExit = false
    @Published var swipe = true
    @Published var header: JSONValue?
    @Published var background: String?
    @Published var bottom: String?
    @Published var external: URL?
    @Published var popup: JSONValue?
    @Published var active = true
    /// 5.1: the page's own `alert`, `confirm` and `prompt`. Without an answer to them a page waiting on one froze
    /// (or the call returned at once, and «Are you sure?» went ahead unasked).
    struct Dialog: Identifiable {
        enum Kind { case alert, confirm, prompt }
        let id = UUID()
        let kind: Kind
        let text: String
        var field: String
    }
    @Published var dialog: Dialog?
    private var answer: CheckedContinuation<(Bool, String?), Never>?

    init(store: TGStore, account: String, name: String, peer: Int64?, link: URL?, message: Int64?, key: TGBotKey?, main: Bool = false) {
        self.fromList = main
        self.store = store
        self.client = store.client.bound(to: account)
        self.account = account
        revision = store.revision
        title = name
        self.peer = peer
        self.link = link
        self.message = message
        self.key = key
    }

    private var current: Bool {
        guard let store else { return false }
        return !stopped && store.miniApp === self && !store.locked && store.stage == .ready
            && store.account == account && store.revision == revision
    }

    /// The network process applies these rules to resources as well as frames.
    /// Compile them before handing the signed URL to WebKit and fail closed.
    private static func makeRules() async throws -> WKContentRuleList {
        let filters = ["^http:", "^ws:", "^file:", "^ftp:",
                       #"^[a-z]+://([^/]*@)?[0-9.]+[:/]"#, #"^[a-z]+://([^/]*@)?\["#,
                       #"^[a-z]+://([^/]*@)?localhost\.?[:/]"#, #"^[a-z]+://[^/]+\.localhost\.?[:/]"#,
                       #"^[a-z]+://[^/]+\.local\.?[:/]"#]
        let rules = filters.map { ["trigger": ["url-filter": $0], "action": ["type": "block"]] }
        let text = String(decoding: try JSONEncoder().encode(rules), as: UTF8.self)
        return try await withCheckedThrowingContinuation { continuation in
            WKContentRuleListStore.default().compileContentRuleList(forIdentifier: "TeleGraphMiniApp43",
                                                                   encodedContentRuleList: text) { list, error in
                if let list { continuation.resume(returning: list) }
                else { continuation.resume(throwing: error ?? URLError(.badServerResponse)) }
            }
        }
    }

    private func launch(_ colors: [String: JSONValue]) async throws -> JSONValue {
        try await client.miniAppOpen(
            account: .string(account), platform: "ios", theme: .object(colors),
            peer: peer.map { .number(Double($0)) }, link: link.map { .string($0.absoluteString) },
            id: message.map { .number(Double($0)) }, row: key.map { .number(Double($0.row)) },
            column: key.map { .number(Double($0.column)) }, signature: key.map { .string($0.signature) }, main: .bool(fromList))
    }

    func run() async {
        guard current, opened, !requested, let store else { return }
        requested = true
        // 5.1: a launch cancelled before its page arrived (the sheet redrawn, the app sent to the background)
        // left the spinner forever, as the next appearance found it already requested.
        defer { if page == nil && !failed { requested = false } }
        do {
            let rules = try await Self.makeRules()
            guard current, !Task.isCancelled else { return }
            let colors = store.theme.miniColors.mapValues(JSONValue.string)
            let result: JSONValue
            do {
                result = try await launch(colors)
            } catch {
                // 5.1: one quiet second try. A dropped connection used to need closing and opening the app again.
                guard current, !Task.isCancelled else { throw error }
                try await Task.sleep(for: .milliseconds(800))
                guard current, !Task.isCancelled else { return }
                result = try await launch(colors)
            }
            guard let token = result["session"]?.string, !token.isEmpty else { failed = true; return }
            session = token
            guard current, !Task.isCancelled else { stop(); return }
            guard let url = result["url"]?.string.flatMap(URL.init(string:)), TGMiniLinks.secure(url),
                  let script = result["bridge"]?.string, !script.isEmpty else { failed = true; stop(); return }
            simple = result["simple"]?.bool == true
            if let value = result["title"]?.string, !value.isEmpty { title = value }
            bot = result["bot"]?.string ?? ""
            verified = result["verified"]?.bool == true
            fullscreen = result["fullscreen"]?.bool == true
            if result["fullsize"]?.bool == true || result["fullscreen"]?.bool == true { detent = .large }
            page = Page(url: url, script: script, rules: rules)
            // 5.1: a page that never finishes loading left the spinner for good; after 30 s it offers «Retry».
            let watched = attempt
            Task { [weak self] in
                try? await Task.sleep(for: .seconds(30))
                guard let self, self.current, self.attempt == watched, self.loading, !self.failed else { return }
                self.failed = true
                self.stop()
            }
            while current {
                try await Task.sleep(for: .seconds(50))
                guard current, !Task.isCancelled else { return }
                if sending { continue }
                // 5.1: a lost answer (a moment without connection) no longer ends a working app: the next one decides.
                guard let result = try? await client.miniAppSession(account: .string(account), session: .string(token),
                                                                    action: "prolong") else { continue }
                if result["active"]?.bool == false { close(); return }
            }
        } catch {
            if current, !Task.isCancelled { failed = true; stop() }
        }
    }

    func close() {
        if store?.miniApp === self { store?.miniApp = nil }
        stop()
    }

    /// 5.1: start the launch again in the same sheet, with a new session.
    func retry() {
        guard let store, store.miniApp === self, !store.locked, store.stage == .ready,
              store.account == account, store.revision == revision else { close(); return }
        stop()
        stopped = false
        retries = 0
        retrying = false
        fullscreen = false
        requested = false
        reloaded = false
        failed = false
        loading = true
        landing = nil
        page = nil
        controls = TGMiniButtons(); back = false; settings = false
        header = nil; background = nil; bottom = nil; popup = nil; external = nil
        attempt += 1
    }

    /// 5.1: the «Reload» of the menu, as in Telegram.
    func reload() {
        guard current, let browser else { return }
        controls = TGMiniButtons()
        loading = true
        if browser.url != nil { browser.reload() } else if let home { browser.load(URLRequest(url: home)) }
    }

    /// The answer to the page's dialog on show (or, when the app goes, a refusal: the page never waits forever).
    func answerDialog(_ accepted: Bool, _ text: String? = nil) {
        dialog = nil
        let waiting = answer
        answer = nil
        waiting?.resume(returning: (accepted, accepted ? text : nil))
    }

    fileprivate func ask(_ kind: Dialog.Kind, _ text: String, field: String = "") async -> (Bool, String?) {
        guard current, active, answer == nil, popup == nil, external == nil else { return (false, nil) }
        return await withCheckedContinuation { continuation in
            answer = continuation
            dialog = Dialog(kind: kind, text: String(text.prefix(1024)), field: String(field.prefix(1024)))
        }
    }

    func stop() {
        stopped = true
        answerDialog(false)
        if let browser { detach(browser) }
        guard let token = session else { return }
        session = nil
        Task { [client, account] in
            _ = try? await client.miniAppSession(account: .string(account), session: .string(token), action: "close")
        }
    }

    private func send(_ text: String) {
        guard simple, !sending, let session, !text.isEmpty, text.utf8.count <= 4096 else { return }
        sending = true
        Task {
            defer { sending = false }
            do {
                _ = try await client.miniAppSession(account: .string(account), session: .string(session),
                                                    action: "send", data: .string(text))
                close()
            } catch {
                if current { failed = true; stop() }
            }
        }
    }

    func emit(_ event: String, _ data: [String: Any] = [:]) {
        guard current, let browser, let url = browser.url, sameOrigin(url) else { return }
        browser.callAsyncJavaScript(
            "const p = window.Telegram?.WebView || window.TelegramGameProxy; p?.receiveEvent?.(name, data);",
            arguments: ["name": event, "data": data], in: nil, in: .page) { _ in }
    }

    func themeChanged() {
        if let store { emit("theme_changed", ["theme_params": store.theme.miniColors]) }
    }

    func viewport(_ value: CGSize? = nil) {
        if let value { size = value }
        guard size.height > 0 else { return }
        emit("viewport_changed", ["width": size.width, "height": size.height,
                                  "is_state_stable": true, "is_expanded": detent == .large])
    }

    func updateSafeArea(_ value: EdgeInsets) {
        safe = value
        sendInsets()
    }

    private func sendInsets() {
        let edges = fullscreen ? safe : EdgeInsets()
        emit("safe_area_changed", ["top": edges.top, "bottom": edges.bottom, "left": edges.leading, "right": edges.trailing])
        emit("content_safe_area_changed", ["top": fullscreen ? 52 : 0, "bottom": 0, "left": 0, "right": 0])
    }

    func setFullscreen(_ value: Bool) {
        if value && fullscreen { emit("fullscreen_failed", ["error": "ALREADY_FULLSCREEN"]); return }
        fullscreen = value
        if value { detent = .large }
        fullscreenChanged()
    }

    private func fullscreenChanged() {
        emit("fullscreen_changed", ["is_fullscreen": fullscreen, "blur_enabled": false])
        sendInsets()
        viewport()
    }

    func pressed(_ event: String) {
        lastTouch = ProcessInfo.processInfo.systemUptime
        emit(event)
    }

    /// 5.0.1: where the app really is: a bot's address that redirects at the start (to `www.`, to its own domain)
    /// lands somewhere else, and that place is then the app's origin. Before, the redirect closed the app.
    private var landing: URL?
    private var home: URL? { landing ?? page?.url }

    private func sameOrigin(_ url: URL) -> Bool {
        guard let origin = home, TGMiniLinks.secure(url) else { return false }
        return TGMiniLinks.matches(origin, scheme: url.scheme ?? "", host: url.host ?? "", port: url.port ?? 443)
    }

    private func offer(_ url: URL?) {
        guard current, active, lastTouch > 0, ProcessInfo.processInfo.systemUptime - lastTouch <= 1,
              external == nil, popup == nil, let url, TGMiniLinks.secure(url),
              url.absoluteString.utf8.count <= 8192, !url.absoluteString.lowercased().contains("tgwebappdata") else { return }
        lastTouch = 0
        external = url
    }

    func follow(_ url: URL) {
        guard current, active, TGMiniLinks.secure(url), let store else { return }
        store.expectExternal()
        UIApplication.shared.open(url)
    }

    private func received(_ event: TGMiniEvent) {
        let value = event.data
        switch event.type {
        case "web_app_ready":
            loading = false
            reloaded = false
            themeChanged()
            fullscreenChanged()
        case "web_app_request_theme": themeChanged()
        case "web_app_request_viewport": viewport()
        case "web_app_request_safe_area", "web_app_request_content_safe_area":
            sendInsets()
        case "web_app_setup_main_button", "web_app_setup_secondary_button":
            var next = controls
            next.receive(event)
            if controls != next { controls = next }
        case "web_app_setup_back_button": back = value["is_visible"]?.bool == true
        case "web_app_setup_settings_button": settings = value["is_visible"]?.bool == true
        case "web_app_setup_closing_behavior": confirmExit = value["need_confirmation"]?.bool == true
        case "web_app_setup_swipe_behavior": swipe = value["allow_vertical_swipe"]?.bool != false
        case "web_app_set_header_color": header = value
        case "web_app_set_background_color": background = TGMiniEvent.color(value["color"])
        case "web_app_set_bottom_bar_color": bottom = TGMiniEvent.color(value["color"])
        case "web_app_close": if !sending { close() }
        case "web_app_expand": detent = .large
        case "web_app_request_fullscreen": setFullscreen(true)
        case "web_app_exit_fullscreen": setFullscreen(false)
        case "web_app_data_send":
            if active, let text = value["data"]?.string { send(text) }
        case "web_app_open_link":
            offer(value["url"]?.string.flatMap(URL.init(string:)))
        case "web_app_open_tg_link":
            if let path = value["path_full"]?.string, path.hasPrefix("/"), !path.hasPrefix("//"),
               let url = URL(string: "https://t.me" + path), url.host == "t.me" { offer(url) }
        case "web_app_open_popup":
            if active, popup == nil, external == nil, dialog == nil, let text = value["message"]?.string,
               !text.isEmpty, text.count <= 256, (1...3).contains(value["buttons"]?.array?.count ?? 0) { popup = value }
            // 5.1: a popup that cannot show is answered as closed, so the page's own promise does not wait forever.
            else { emit("popup_closed", [:]) }
        case "web_app_trigger_haptic_feedback":
            guard active else { return }
            if value["type"]?.string == "selection_change" { TGHaptics.select() }
            else if value["notification_type"]?.string == "success" { TGHaptics.success() }
            else if value["notification_type"]?.string == "error" { TGHaptics.error() }
            else { TGHaptics.tap() }
        case "web_app_request_write_access": emit("write_access_requested", ["status": "cancelled"])
        case "web_app_request_phone": emit("phone_requested", ["status": "cancelled"])
        case "web_app_read_text_from_clipboard":
            if let id = value["req_id"]?.string { emit("clipboard_text_received", ["req_id": id]) }
        case "web_app_open_invoice": emit("invoice_closed", ["slug": value["slug"]?.string ?? "", "status": "cancelled"])
        default: unsupported(event.type, value)
        }
    }

    /// 5.1: what TeleGraph does not offer is answered as Telegram answers it when it is unavailable. Unanswered,
    /// pages awaiting the reply (storage, biometrics, location, a custom method…) stayed on their spinner for good.
    private func unsupported(_ type: String, _ value: JSONValue) {
        let request = value["req_id"]?.string
        let failure: [String: Any] = ["error": "UNSUPPORTED"]
        func withRequest(_ data: [String: Any]) -> [String: Any] {
            guard let request else { return data }
            return data.merging(["req_id": request]) { first, _ in first }
        }
        switch type {
        case "web_app_invoke_custom_method": emit("custom_method_invoked", withRequest(["error": "UNSUPPORTED"]))
        case "web_app_biometry_get_info", "web_app_biometry_request_access":
            emit("biometry_info_received", ["available": false])
        case "web_app_biometry_request_auth": emit("biometry_auth_requested", ["status": "failed"])
        case "web_app_device_storage_save_key", "web_app_device_storage_get_key", "web_app_device_storage_clear":
            emit("device_storage_failed", withRequest(failure))
        case "web_app_secure_storage_save_key", "web_app_secure_storage_get_key", "web_app_secure_storage_restore_key",
             "web_app_secure_storage_clear":
            emit("secure_storage_failed", withRequest(failure))
        case "web_app_check_home_screen": emit("home_screen_checked", ["status": "unsupported"])
        case "web_app_add_to_home_screen": emit("home_screen_failed", failure)
        case "web_app_check_location": emit("location_checked", ["available": false])
        case "web_app_request_location": emit("location_requested", ["available": false])
        case "web_app_open_scan_qr_popup": emit("scan_qr_popup_closed")
        case "web_app_start_accelerometer": emit("accelerometer_failed", failure)
        case "web_app_start_gyroscope": emit("gyroscope_failed", failure)
        case "web_app_start_device_orientation": emit("device_orientation_failed", failure)
        case "web_app_request_emoji_status_access": emit("emoji_status_access_requested", ["status": "cancelled"])
        case "web_app_set_emoji_status": emit("emoji_status_failed", failure)
        case "web_app_send_prepared_message": emit("prepared_message_failed", failure)
        case "web_app_request_file_download": emit("file_download_requested", ["status": "cancelled"])
        default: break
        }
    }
}

@available(iOS 17.0, *)
extension TGMiniApp: WKNavigationDelegate, WKUIDelegate, WKScriptMessageHandler, UIGestureRecognizerDelegate {
    func attach(_ web: WKWebView) {
        browser = web
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsLinkPreview = false
        web.scrollView.contentInsetAdjustmentBehavior = .never
        let tap = UITapGestureRecognizer(target: self, action: #selector(touched))
        tap.cancelsTouchesInView = false
        tap.delaysTouchesEnded = false
        tap.delegate = self
        web.addGestureRecognizer(tap)
    }

    func detach(_ web: WKWebView) {
        web.configuration.userContentController.removeScriptMessageHandler(forName: "TeleGraph")
        web.configuration.userContentController.removeAllUserScripts()
        web.navigationDelegate = nil
        web.uiDelegate = nil
        web.stopLoading()
        if browser === web { browser = nil }
    }

    @objc private func touched() { lastTouch = ProcessInfo.processInfo.systemUptime }

    func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer,
                           shouldRecognizeSimultaneouslyWith otherGestureRecognizer: UIGestureRecognizer) -> Bool { true }

    func userContentController(_ userContentController: WKUserContentController, didReceive message: WKScriptMessage) {
        let origin = message.frameInfo.securityOrigin
        guard current, message.name == "TeleGraph", message.frameInfo.isMainFrame,
              let browser, message.webView === browser, let url = home,
              TGMiniLinks.matches(url, scheme: origin.protocol, host: origin.host, port: origin.port),
              let event = TGMiniEvent(message.body) else { return }
        received(event)
    }

    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction) async -> WKNavigationActionPolicy {
        guard current, let url = action.request.url, !action.shouldPerformDownload else { return .cancel }
        // 5.0.1: frames inside the page may also be the blank or inline documents widgets build (about:blank,
        // srcdoc, data:, blob:), which were turned away and left payment and captcha widgets empty.
        if action.targetFrame?.isMainFrame == false {
            return TGMiniLinks.secure(url) || ["about", "data", "blob"].contains(url.scheme?.lowercased() ?? "") ? .allow : .cancel
        }
        guard TGMiniLinks.secure(url) else { return .cancel }
        if action.targetFrame != nil, sameOrigin(url) { return .allow }
        if loading, action.targetFrame?.isMainFrame == true, action.navigationType == .other {
            // A redirect while the app first loads: it lands there.
            if let from = home { rebridge(webView, from: from, to: url) }
            landing = url
            return .allow
        }
        if action.sourceFrame.isMainFrame, action.navigationType == .linkActivated || action.targetFrame == nil {
            offer(url)
        } else if loading, action.targetFrame?.isMainFrame == true {
            failed = true
        }
        return .cancel
    }

    func webView(_ webView: WKWebView, decidePolicyFor response: WKNavigationResponse) async -> WKNavigationResponsePolicy {
        guard webView === browser, current else { return .cancel }
        if response.isForMainFrame, loading, let http = response.response as? HTTPURLResponse,
           [408, 500, 502, 503, 504].contains(http.statusCode) {
            if !retryInitialLoad() { failed = true }
            return .cancel
        }
        guard current, response.canShowMIMEType, let url = response.response.url, TGMiniLinks.secure(url),
              !response.isForMainFrame || sameOrigin(url) else {
            if response.isForMainFrame { failed = true }
            return .cancel
        }
        return .allow
    }

    func webView(_ webView: WKWebView, didCommit navigation: WKNavigation!) {
        // A new top-level document owns its buttons. A hash change or a
        // cancelled navigation leaves the current document intact.
        guard webView === browser, current else { return }
        if controls != TGMiniButtons() { controls = TGMiniButtons() }
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard webView === browser, current else { return }
        loading = false
        fullscreenChanged()
        // 5.1: a page that loaded again after a crash may be reloaded once more if it crashes later.
        reloaded = false
        themeChanged()
        viewport()
    }

    /// The bridge only speaks from the origin it was written for. 5.1: after a redirect at launch the page
    /// lived on another origin, never got `TelegramWebviewProxy`, and its buttons and «ready» never arrived.
    private func rebridge(_ web: WKWebView, from: URL, to: URL) {
        func origin(_ url: URL) -> String {
            let port = url.port.flatMap { $0 == 443 ? nil : $0 }
            return "\"https://" + (url.host ?? "").lowercased() + (port.map { ":\($0)" } ?? "") + "\""
        }
        guard let page, origin(from) != origin(to), page.script.contains(origin(from)) else { return }
        let script = page.script.replacingOccurrences(of: origin(from), with: origin(to))
        let controller = web.configuration.userContentController
        controller.removeAllUserScripts()
        controller.addUserScript(WKUserScript(source: script, injectionTime: .atDocumentStart, forMainFrameOnly: true))
    }

    /// 5.1: only a failure of the first load means the app is unavailable. Turning a navigation away (an outside
    /// link, offered instead) ends it with «Frame load interrupted», which used to replace a working app with
    /// the error, and a later failed navigation leaves the page that was already there.
    // Retry only the initial GET. A form, a data send or a later navigation
    // must never be replayed. Keep the bot session and the original signed URL.
    private func retryInitialLoad() -> Bool {
        guard current, loading, !sending, !failed, let browser, let page else { return false }
        if retrying { return true }
        guard retries < 2 else { return false }
        retries += 1
        retrying = true
        let wait = 500 * retries
        Task { [weak self, weak browser] in
            try? await Task.sleep(for: .milliseconds(wait))
            guard let self, self.current, let browser, self.browser === browser else { return }
            self.retrying = false
            guard self.loading, !self.failed, !self.sending else { return }
            if let previous = self.landing { self.rebridge(browser, from: previous, to: page.url) }
            self.landing = nil
            browser.load(URLRequest(url: page.url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 12))
        }
        return true
    }

    private func navigationFailed(_ error: Error) {
        let error = error as NSError
        if error.domain == NSURLErrorDomain && error.code == NSURLErrorCancelled { return }
        if error.domain == "WebKitErrorDomain" && error.code == 102 { return }
        if error.domain == NSURLErrorDomain,
           [NSURLErrorTimedOut, NSURLErrorNetworkConnectionLost, NSURLErrorNotConnectedToInternet,
            NSURLErrorCannotConnectToHost, NSURLErrorCannotFindHost, NSURLErrorDNSLookupFailed].contains(error.code),
           retryInitialLoad() { return }
        if loading { failed = true }
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        if webView === browser { navigationFailed(error) }
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if webView === browser { navigationFailed(error) }
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        // iOS ends the page's process under memory pressure: load it again once before giving up.
        guard current, webView === browser else { return }
        guard !reloaded else { failed = true; return }
        reloaded = true
        controls = TGMiniButtons()
        loading = true
        if webView.url != nil { webView.reload() } else if let home { webView.load(URLRequest(url: home)) }
    }

    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo) async {
        guard frame.isMainFrame, webView === browser else { return }
        _ = await ask(.alert, message)
    }

    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo) async -> Bool {
        guard frame.isMainFrame, webView === browser else { return false }
        return await ask(.confirm, message).0
    }

    func webView(_ webView: WKWebView, runJavaScriptTextInputPanelWithPrompt prompt: String, defaultText: String?,
                 initiatedByFrame frame: WKFrameInfo) async -> String? {
        guard frame.isMainFrame, webView === browser else { return nil }
        return await ask(.prompt, prompt, field: defaultText ?? "").1
    }

    func webView(_ webView: WKWebView, decideMediaCapturePermissionsFor origin: WKSecurityOrigin,
                 initiatedBy frame: WKFrameInfo, type: WKMediaCaptureType) async -> WKPermissionDecision { .deny }

    func webView(_ webView: WKWebView, requestDeviceOrientationAndMotionPermissionFor origin: WKSecurityOrigin,
                 initiatedByFrame frame: WKFrameInfo, decisionHandler: @escaping @MainActor (WKPermissionDecision) -> Void) {
        decisionHandler(.deny)
    }

    @available(iOS 27.0, *)
    func webView(_ webView: WKWebView, requestGeolocationPermissionFor origin: WKSecurityOrigin,
                 initiatedBy frame: WKFrameInfo) async -> WKPermissionDecision { .deny }
}

@available(iOS 17.0, *)
private struct TGMiniBrowser: UIViewRepresentable {
    let app: TGMiniApp
    let page: TGMiniApp.Page
    let color: Color
    func makeCoordinator() -> TGMiniApp { app }
    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.allowsInlineMediaPlayback = true
        config.allowsAirPlayForMediaPlayback = false
        config.allowsPictureInPictureMediaPlayback = false
        config.preferences.javaScriptCanOpenWindowsAutomatically = false
        config.userContentController.add(page.rules)
        config.userContentController.addUserScript(WKUserScript(source: page.script, injectionTime: .atDocumentStart,
                                                              forMainFrameOnly: true))
        config.userContentController.add(app, name: "TeleGraph")
        let browser = WKWebView(frame: .zero, configuration: config)
        browser.isOpaque = false
        app.attach(browser)
        browser.load(URLRequest(url: page.url))
        return browser
    }

    func updateUIView(_ web: WKWebView, context: Context) {
        web.backgroundColor = UIColor(color)
        web.scrollView.backgroundColor = UIColor(color)
    }

    static func dismantleUIView(_ web: WKWebView, coordinator: TGMiniApp) { coordinator.detach(web) }
}

@available(iOS 17.0, *)
private struct TGMiniAppSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var app: TGMiniApp
    @Environment(\.scenePhase) private var phase
    @State private var closing = false
    /// 5.1: the room either side of the title grows with the text size («Close» was cut to «Cl…» with larger text).
    @ScaledMetric(relativeTo: .body) private var side: CGFloat = 96
    private var theme: TGTheme { store.theme }
    private var heading: String? {
        if let color = TGMiniEvent.color(app.header?["color"]) { return color }
        if let key = app.header?["color_key"]?.string, ["bg_color", "secondary_bg_color"].contains(key) {
            return theme.miniColors[key]
        }
        return nil
    }
    private var canvas: Color { app.background.map(Color.init(hex:)) ?? theme.background }

    private func close() {
        if app.confirmExit && !app.failed { closing = true } else { app.close() }
    }

    /// 5.1: as in Telegram, «Close» (or «Back» when the app asks for it) in words on the left and every other
    /// action, named, in the menu on the right. The bare symbols did not say what they did.
    private var header: some View {
        let ink = app.fullscreen ? Color.primary : heading.map { TGTheme.gradientInk([$0]) } ?? theme.text
        let label = theme.modern ? Font.body : theme.ems(1)
        return HStack(spacing: 0) {
                Button {
                    if app.back { app.pressed("back_button_pressed") } else { close() }
                } label: {
                    Group {
                        if app.back { Label(store.t("Back"), systemImage: "chevron.backward") }
                        else if theme.modern || app.fullscreen { Image(systemName: "xmark").accessibilityLabel(store.t("Close")) }
                        else { Text(store.t("Close")) }
                    }
                    .font(label).lineLimit(1).minimumScaleFactor(0.7)
                    .frame(minHeight: 44, alignment: .leading)
                    .padding(.horizontal, 10).contentShape(Rectangle())
                }
                .background(.regularMaterial.opacity(app.fullscreen || theme.modern ? 1 : 0), in: Capsule())
                .frame(width: side, alignment: .leading)
                VStack(spacing: 1) {
                    HStack(spacing: 4) {
                        Text(app.title).font(theme.modern ? .headline : theme.ems(1, bold: true))
                            .accessibilityAddTraits(.isHeader)
                        if app.verified { Image(systemName: "checkmark.seal.fill").foregroundStyle(theme.controlStrongStyle) }
                    }
                    if theme.modern { Text(store.t("Mini app")).font(.caption).opacity(0.8) }
                    else if !app.bot.isEmpty {
                        Text(app.bot.hasPrefix("@") ? app.bot : "@" + app.bot).font(.caption).opacity(0.82)
                    }
                }
                .lineLimit(1).frame(maxWidth: .infinity)
                .accessibilityElement(children: .combine)
                .opacity(app.fullscreen ? 0 : 1)
                Menu {
                    Button(store.t(app.fullscreen ? "Exit full screen" : "Full screen"),
                           systemImage: app.fullscreen ? "arrow.down.right.and.arrow.up.left" : "arrow.up.left.and.arrow.down.right") {
                        app.setFullscreen(!app.fullscreen)
                    }
                    if app.settings {
                        Button(store.t("Settings"), systemImage: "gearshape") { app.pressed("settings_button_pressed") }
                    }
                    Button(store.t("Reload"), systemImage: "arrow.clockwise") { app.reload() }
                        .disabled(app.page == nil || app.failed)
                    if app.detent != .large {
                        Button(store.t("Expand"), systemImage: "arrow.up.left.and.arrow.down.right") { app.detent = .large }
                    } else if app.swipe && !app.fullscreen {
                        Button(store.t("Minimize"), systemImage: "arrow.down.right.and.arrow.up.left") { app.detent = .medium }
                    }
                    Divider()
                    Button(store.t("Close"), systemImage: "xmark") { close() }
                } label: {
                    Image(systemName: "ellipsis.circle").font(.title3)
                        .frame(width: 44, height: 44).contentShape(Rectangle())
                }
                .background(.regularMaterial.opacity(app.fullscreen || theme.modern ? 1 : 0), in: Circle())
                .accessibilityLabel(store.t("More options"))
                .padding(.trailing, 4)
                .frame(width: side, alignment: .trailing)
        }
        .buttonStyle(.plain)
        .padding(.vertical, 4)
        .foregroundStyle(ink)
        .padding(.horizontal, 8)
        .background(app.fullscreen ? Color.clear : heading.map(Color.init(hex:)) ?? theme.bar)
        .simultaneousGesture(DragGesture(minimumDistance: theme.presentation.gestures.drag(14)).onEnded { value in
            guard app.swipe && !app.fullscreen && !app.sending else { return }
            if value.translation.height < -theme.presentation.gestures.swipe(40) { app.detent = .large }
            if value.translation.height > theme.presentation.gestures.swipe(55) {
                if app.detent == .large { app.detent = .medium } else { close() }
            }
        })
    }

    private var question: some View {
        ScrollView {
            VStack(spacing: 16) {
                Image(systemName: "square.grid.2x2.fill").font(.largeTitle).foregroundStyle(theme.controlStrongStyle)
                    .accessibilityHidden(true)
                Text(store.t("Open mini app?")).font(theme.modern ? .title3.bold() : theme.ems(1.1, bold: true))
                Text(app.title).font(theme.modern ? .headline : theme.ems(1)).textSelection(.enabled)
                if let link = app.link {
                    Text(link.absoluteString).font(.footnote).foregroundStyle(theme.secondaryStyle)
                        .lineLimit(3).truncationMode(.middle)
                }
                Button { app.opened = true } label: {
                    Text(store.t("Open")).bold().frame(maxWidth: .infinity, minHeight: 48)
                        .foregroundStyle(theme.background)
                        .background(theme.controlStrong, in: RoundedRectangle(cornerRadius: theme.modern ? 18 : theme.buttonRadius))
                }
                Button(store.t("Cancelar")) { app.close() }.frame(minHeight: 44)
            }.padding(24).frame(maxWidth: 450).frame(maxWidth: .infinity)
        }.multilineTextAlignment(.center).foregroundStyle(theme.textStyle).background(theme.backgroundStyle)
    }

    private func button(_ data: JSONValue, event: String) -> some View {
        let color = TGMiniEvent.color(data["color"]) ?? theme.miniColors["button_color"] ?? "#2481CC"
        let ink = TGMiniEvent.color(data["text_color"]).flatMap { text -> Color? in
            let a = TGTheme.relativeLight(text) + 0.05, b = TGTheme.relativeLight(color) + 0.05
            return max(a, b) / min(a, b) >= 4.5 ? Color(hex: text) : nil
        } ?? TGTheme.gradientInk([color])
        let enabled = data["is_active"]?.bool != false && !app.sending
        return Button { app.pressed(event) } label: {
            HStack(spacing: 6) {
                if let icon = data["icon_custom_emoji_id"]?.string, let id = Int64(icon), id > 0 {
                    TGReactionEmoji(store: store, value: String(id), font: .body, side: 24)
                }
                Text(String((data["text"]?.string ?? "").prefix(128)))
                    .font(theme.modern ? .headline : theme.ems(1, bold: true)).lineLimit(2)
                if data["is_progress_visible"]?.bool == true { ProgressView().tint(ink) }
            }
            .padding(.horizontal, 10).frame(maxWidth: .infinity, minHeight: 48)
            .foregroundStyle(ink)
            .background(Color(hex: color), in: RoundedRectangle(cornerRadius: theme.modern ? 15 : theme.buttonRadius))
        }
        .buttonStyle(.plain).disabled(!enabled).opacity(enabled ? 1 : 0.55)
    }

    @ViewBuilder private func buttons(_ insets: EdgeInsets) -> some View {
        if app.controls.main != nil || app.controls.secondary != nil {
            let position = app.controls.secondary?["position"]?.string ?? "left"
            let before = position == "left" || position == "top"
            let layout = position == "top" || position == "bottom"
                ? AnyLayout(VStackLayout(spacing: 8)) : AnyLayout(HStackLayout(spacing: 8))
            layout {
                if before, let secondary = app.controls.secondary { button(secondary, event: "secondary_button_pressed") }
                if let main = app.controls.main { button(main, event: "main_button_pressed") }
                if !before, let secondary = app.controls.secondary { button(secondary, event: "secondary_button_pressed") }
            }
            .padding(10)
            .padding(EdgeInsets(top: 0, leading: insets.leading, bottom: insets.bottom, trailing: insets.trailing))
            .background(app.bottom.map(Color.init(hex:)) ?? theme.bar)
        }
    }

    @ViewBuilder private func content(_ insets: EdgeInsets) -> some View {
        if app.failed {
            VStack(spacing: 16) {
                Image(systemName: "exclamationmark.triangle").font(.title).accessibilityHidden(true)
                Text(store.t("Mini app unavailable.")).multilineTextAlignment(.center)
                Button { app.retry() } label: {
                    Text(store.t("Retry")).bold().frame(minWidth: 160, minHeight: 44)
                        .foregroundStyle(TGTheme.gradientInk([theme.miniColors["button_color"] ?? "#2481CC"]))
                        .background(theme.controlStrong, in: RoundedRectangle(cornerRadius: theme.modern ? 22 : theme.buttonRadius))
                }.buttonStyle(.plain)
                Button(store.t("Close")) { app.close() }.frame(minHeight: 44)
            }.padding(24).foregroundStyle(theme.textStyle).frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if let page = app.page {
            GeometryReader { proxy in
                TGMiniBrowser(app: app, page: page, color: canvas)
                    .onChange(of: proxy.size, initial: true) { _, size in app.viewport(size) }
                    .overlay {
                        if app.loading || app.sending {
                            ProgressView().tint(theme.controlStrong).accessibilityLabel(store.t("Cargando..."))
                        }
                    }
            }
            buttons(insets)
        } else {
            ProgressView().tint(theme.controlStrong).frame(maxWidth: .infinity, maxHeight: .infinity)
                .accessibilityLabel(store.t("Cargando..."))
        }
    }

    @ViewBuilder private func popupButtons(_ popup: JSONValue) -> some View {
        let items = popup["buttons"]?.array ?? []
        ForEach(Array(items.enumerated()), id: \.offset) { _, info in
            let type = info["type"]?.string ?? ""
            let label = type == "cancel" ? store.t("Cancelar") : type == "close" ? store.t("Close")
                : type == "ok" ? store.t("Confirm") : String((info["text"]?.string ?? "").prefix(64))
            Button(label.isEmpty ? store.t("Confirm") : label, role: type == "destructive" ? .destructive : nil) {
                app.emit("popup_closed", ["button_id": info["id"]?.string ?? ""])
            }
        }
    }

    var body: some View {
        GeometryReader { geo in
            let full = app.fullscreen
            let expanded = full || app.detent == .large || geo.size.height < 500
            ZStack(alignment: .bottom) {
                Color.black.opacity(0.28).ignoresSafeArea().onTapGesture {
                    if app.swipe && !app.sending { close() }
                }
                VStack(spacing: 0) {
                    if !app.opened {
                        question
                    } else {
                        // The web view keeps its identity across all three sizes.
                        let margins = full ? geo.safeAreaInsets : EdgeInsets()
                        VStack(spacing: 0) { content(margins) }
                            .padding(.top, full ? 0 : 52)
                            .overlay(alignment: .top) {
                                header.padding(EdgeInsets(top: margins.top, leading: margins.leading,
                                                          bottom: 0, trailing: margins.trailing))
                            }
                    }
                }
                .frame(maxWidth: full ? .infinity : 680)
                .frame(height: expanded ? nil : max(330, geo.size.height * 0.58))
                .frame(maxHeight: expanded ? .infinity : nil)
                .background(!app.opened || app.failed ? theme.background : canvas)
                .clipShape(UnevenRoundedRectangle(topLeadingRadius: full ? 0 : 24, topTrailingRadius: full ? 0 : 24))
            }
            // Let the browser reach the glass. The reader above still measures the real
            // insets for Telegram's bridge and for the native buttons above the page.
            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottom)
            .ignoresSafeArea(.container, edges: full ? .all : [])
            .onChange(of: geo.safeAreaInsets, initial: true) { _, edges in app.updateSafeArea(edges) }
        }
        .presentationBackground(.clear)
        .tint(theme.controlStrong)
        .interactiveDismissDisabled(app.confirmExit || !app.swipe || app.sending)
        .task(id: "\(app.opened)-\(app.attempt)") { if app.opened { await app.run() } }
        .onChange(of: theme) { app.themeChanged() }
        .onChange(of: app.detent) { app.viewport() }
        .onChange(of: phase, initial: true) { _, value in
            app.active = value == .active
            app.emit(app.active ? "activated" : "deactivated")
        }
        .onAppear { app.presented = true }
        .onDisappear { app.stop() }
        .accessibilityAction(.escape, close)
        .alert(store.t("Close mini app?"), isPresented: $closing) {
            Button(store.t("Cerrar"), role: .destructive) { app.close() }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
        .alert(store.t("Open link?"), isPresented: Binding(get: { app.external != nil }, set: { if !$0 { app.external = nil } }),
               presenting: app.external) { url in
            Button(store.t("Open")) { app.follow(url) }
            Button(store.t("Cancelar"), role: .cancel) {}
        } message: { url in Text(url.absoluteString) }
        .alert(app.title, isPresented: Binding(get: { app.popup != nil }, set: { if !$0 { app.popup = nil } }),
               presenting: app.popup) { popup in
            popupButtons(popup)
        } message: { value in
            Text([value["title"]?.string, value["message"]?.string].compactMap { $0 }.joined(separator: "\n"))
        }
        .alert(app.title, isPresented: Binding(get: { app.dialog != nil }, set: { if !$0, app.dialog != nil { app.answerDialog(false) } }),
               presenting: app.dialog) { dialog in
            switch dialog.kind {
            case .alert:
                Button(store.t("Close")) { app.answerDialog(true) }
            case .confirm:
                Button(store.t("Cancelar"), role: .cancel) { app.answerDialog(false) }
                Button(store.t("Confirm")) { app.answerDialog(true) }
            case .prompt:
                TextField("", text: Binding(get: { app.dialog?.field ?? "" }, set: { app.dialog?.field = $0 }))
                Button(store.t("Cancelar"), role: .cancel) { app.answerDialog(false) }
                Button(store.t("Confirm")) { app.answerDialog(true, app.dialog?.field ?? "") }
            }
        } message: { dialog in
            Text(verbatim: dialog.text)
        }
    }
}
