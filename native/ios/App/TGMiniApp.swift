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

@available(iOS 17.0, *)
@MainActor extension TGStore {
    @discardableResult
    func openMiniApp(_ url: URL, peer: Int64? = nil) -> Bool {
        guard let bot = TGMiniLinks.bot(url) else { return false }
        presentMiniApp(name: "@" + bot, peer: peer, link: url)
        return true
    }

    func presentMiniApp(name: String, peer: Int64?, link: URL? = nil, message: Int64? = nil, key: TGBotKey? = nil) {
        guard stage == .ready, !locked, let account else { return }
        // 5.0.1: an app asked for while another sheet was open never appeared, but held `miniApp`, and every
        // app opened after it was ignored until TeleGraph restarted.
        if let old = miniApp {
            guard !old.presented else { return }
            old.stop()
        }
        miniApp = TGMiniApp(store: self, account: account, name: name, peer: peer, link: link, message: message, key: key)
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

    var body: some View {
        ZStack {
            if let menu, loaded == chat.id, let title = menu["text"]?.string {
                let text = title.isEmpty ? store.t("Open app") : title
                Button {
                    store.presentMiniApp(name: menu["bot"]?.string ?? chat.name, peer: chat.id)
                } label: {
                    Label(text, systemImage: "square.grid.2x2.fill")
                        .font(theme.modern ? theme.font(.subheadline, bold: true) : theme.ems(0.9, bold: true))
                        .lineLimit(1).foregroundStyle(theme.controlStrong)
                        .padding(.horizontal, 16).frame(minHeight: 44)
                        .background(theme.controlStrong.opacity(0.12),
                                    in: RoundedRectangle(cornerRadius: theme.modern ? 22 : theme.buttonRadius))
                }.buttonStyle(.plain)
            }
        }
        .task(id: "\(chat.id)-\(store.revision)") {
            menu = nil
            guard chat.kind == "bot", let account = store.account, !store.locked else { return }
            let client = store.client.bound(to: account)
            let value = try? await client.miniAppMenu(peer: .number(Double(chat.id)), account: .string(account))
            guard !Task.isCancelled, store.account == account, !store.locked else { return }
            loaded = chat.id
            menu = value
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
            .sheet(item: presented) { app in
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
    private var simple = false
    private var stopped = false
    private var requested = false
    private var lastTouch: TimeInterval = 0
    private var size = CGSize.zero
    private(set) weak var browser: WKWebView?
    @Published private(set) var title: String
    @Published private(set) var bot = ""
    @Published private(set) var page: Page?
    @Published private(set) var failed = false
    @Published private(set) var loading = true
    @Published private(set) var sending = false
    @Published var opened = false
    /// 5.0.1: its sheet reached the screen. One that never did (another sheet was open) must not block the next.
    var presented = false
    @Published var detent = PresentationDetent.medium
    @Published var main: JSONValue?
    @Published var secondary: JSONValue?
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

    init(store: TGStore, account: String, name: String, peer: Int64?, link: URL?, message: Int64?, key: TGBotKey?) {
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

    func run() async {
        guard current, opened, !requested, let store else { return }
        requested = true
        do {
            let rules = try await Self.makeRules()
            guard current, !Task.isCancelled else { return }
            let colors = store.theme.miniColors.mapValues(JSONValue.string)
            let result = try await client.miniAppOpen(
                account: .string(account), platform: "ios", theme: .object(colors),
                peer: peer.map { .number(Double($0)) }, link: link.map { .string($0.absoluteString) },
                id: message.map { .number(Double($0)) }, row: key.map { .number(Double($0.row)) },
                column: key.map { .number(Double($0.column)) }, signature: key.map { .string($0.signature) })
            guard let token = result["session"]?.string, !token.isEmpty else { failed = true; return }
            session = token
            guard current, !Task.isCancelled else { stop(); return }
            guard let url = result["url"]?.string.flatMap(URL.init(string:)), TGMiniLinks.secure(url),
                  let script = result["bridge"]?.string, !script.isEmpty else { failed = true; stop(); return }
            simple = result["simple"]?.bool == true
            if let value = result["title"]?.string, !value.isEmpty { title = value }
            bot = result["bot"]?.string ?? ""
            if result["fullsize"]?.bool == true || result["fullscreen"]?.bool == true { detent = .large }
            page = Page(url: url, script: script, rules: rules)
            while current {
                try await Task.sleep(for: .seconds(50))
                guard current, !Task.isCancelled else { return }
                if sending { continue }
                let result = try await client.miniAppSession(account: .string(account), session: .string(token), action: "prolong")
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

    func stop() {
        stopped = true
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
            themeChanged()
            viewport()
        case "web_app_request_theme": themeChanged()
        case "web_app_request_viewport": viewport()
        case "web_app_request_safe_area", "web_app_request_content_safe_area":
            // The WKWebView is entirely inside the safe area and the native bars.
            emit(event.type == "web_app_request_safe_area" ? "safe_area_changed" : "content_safe_area_changed",
                 ["top": 0, "bottom": 0, "left": 0, "right": 0])
        case "web_app_setup_main_button", "web_app_setup_secondary_button":
            let visible = value["is_visible"]?.bool == true
                && !(value["text"]?.string ?? "").trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
            if event.type == "web_app_setup_main_button" { main = visible ? value : nil }
            else { secondary = visible ? value : nil }
        case "web_app_setup_back_button": back = value["is_visible"]?.bool == true
        case "web_app_setup_settings_button": settings = value["is_visible"]?.bool == true
        case "web_app_setup_closing_behavior": confirmExit = value["need_confirmation"]?.bool == true
        case "web_app_setup_swipe_behavior": swipe = value["allow_vertical_swipe"]?.bool != false
        case "web_app_set_header_color": header = value
        case "web_app_set_background_color": background = TGMiniEvent.color(value["color"])
        case "web_app_set_bottom_bar_color": bottom = TGMiniEvent.color(value["color"])
        case "web_app_close": if !sending { close() }
        case "web_app_expand": detent = .large
        case "web_app_request_fullscreen":
            detent = .large
            emit("fullscreen_failed", ["error": "UNSUPPORTED"])
        case "web_app_exit_fullscreen": emit("fullscreen_changed", ["is_fullscreen": false])
        case "web_app_data_send":
            if active, let text = value["data"]?.string { send(text) }
        case "web_app_open_link":
            offer(value["url"]?.string.flatMap(URL.init(string:)))
        case "web_app_open_tg_link":
            if let path = value["path_full"]?.string, path.hasPrefix("/"), !path.hasPrefix("//"),
               let url = URL(string: "https://t.me" + path), url.host == "t.me" { offer(url) }
        case "web_app_open_popup":
            if active, popup == nil, external == nil, let text = value["message"]?.string,
               !text.isEmpty, text.count <= 256, (1...3).contains(value["buttons"]?.array?.count ?? 0) { popup = value }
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
        guard current, response.canShowMIMEType, let url = response.response.url, TGMiniLinks.secure(url),
              !response.isForMainFrame || sameOrigin(url) else {
            if response.isForMainFrame { failed = true }
            return .cancel
        }
        return .allow
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        loading = false
        themeChanged()
        viewport()
    }

    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) {
        if (error as? URLError)?.code != .cancelled { failed = true }
    }

    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
        if (error as? URLError)?.code != .cancelled { failed = true }
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { failed = true }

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

    private func control(_ symbol: String, _ key: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: symbol).frame(width: 44, height: 44).contentShape(Rectangle())
        }.accessibilityLabel(store.t(key))
    }

    private var header: some View {
        HStack(spacing: 0) {
            control("xmark", "Close", action: close)
            if app.back { control("chevron.backward", "Back") { app.pressed("back_button_pressed") } }
            VStack(spacing: 1) {
                Text(app.title).font(theme.modern ? .headline : theme.ems(1, bold: true))
                if !app.bot.isEmpty {
                    Text(app.bot.hasPrefix("@") ? app.bot : "@" + app.bot).font(.caption).opacity(0.82)
                }
            }
            .frame(maxWidth: .infinity).lineLimit(1)
            if app.settings { control("gearshape", "Settings") { app.pressed("settings_button_pressed") } }
            if app.detent == .large && app.swipe {
                control("arrow.down.right.and.arrow.up.left", "Minimize") { app.detent = .medium }
            } else if app.detent != .large {
                control("arrow.up.left.and.arrow.down.right", "Expand") { app.detent = .large }
            }
        }
        .buttonStyle(.plain)
        .padding(.horizontal, 6).padding(.vertical, 4)
        .foregroundStyle(heading.map { TGTheme.gradientInk([$0]) } ?? theme.text)
        .background(heading.map(Color.init(hex:)) ?? theme.bar)
    }

    private var question: some View {
        ScrollView {
            VStack(spacing: 16) {
                Image(systemName: "square.grid.2x2.fill").font(.largeTitle).foregroundStyle(theme.controlStrong)
                Text(store.t("Open mini app?")).font(theme.modern ? .title3.bold() : theme.ems(1.1, bold: true))
                Text(app.title).font(theme.modern ? .headline : theme.ems(1)).textSelection(.enabled)
                if let link = app.link {
                    Text(link.absoluteString).font(.footnote).foregroundStyle(theme.secondary)
                        .lineLimit(3).truncationMode(.middle)
                }
                Button { app.opened = true } label: {
                    Text(store.t("Open")).bold().frame(maxWidth: .infinity, minHeight: 48)
                        .foregroundStyle(theme.background)
                        .background(theme.controlStrong, in: RoundedRectangle(cornerRadius: theme.modern ? 18 : theme.buttonRadius))
                }
                Button(store.t("Cancelar")) { app.close() }.frame(minHeight: 44)
            }.padding(24).frame(maxWidth: 450).frame(maxWidth: .infinity)
        }.multilineTextAlignment(.center).foregroundStyle(theme.text).background(theme.background)
    }

    private func button(_ data: JSONValue, event: String) -> some View {
        let color = TGMiniEvent.color(data["color"]) ?? theme.miniColors["button_color"] ?? "#2481CC"
        let ink = TGMiniEvent.color(data["text_color"]).map(Color.init(hex:)) ?? TGTheme.gradientInk([color])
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

    @ViewBuilder private var buttons: some View {
        if app.main != nil || app.secondary != nil {
            let position = app.secondary?["position"]?.string ?? "left"
            let before = position == "left" || position == "top"
            let layout = position == "top" || position == "bottom"
                ? AnyLayout(VStackLayout(spacing: 8)) : AnyLayout(HStackLayout(spacing: 8))
            layout {
                if before, let secondary = app.secondary { button(secondary, event: "secondary_button_pressed") }
                if let main = app.main { button(main, event: "main_button_pressed") }
                if !before, let secondary = app.secondary { button(secondary, event: "secondary_button_pressed") }
            }
            .padding(10).background(app.bottom.map(Color.init(hex:)) ?? theme.bar)
        }
    }

    @ViewBuilder private var content: some View {
        if app.failed {
            VStack(spacing: 16) {
                Image(systemName: "exclamationmark.triangle").font(.title)
                Text(store.t("Mini app unavailable."))
                Button(store.t("Close")) { app.close() }
            }.foregroundStyle(theme.text).frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if let page = app.page {
            GeometryReader { proxy in
                TGMiniBrowser(app: app, page: page, color: canvas)
                    .onChange(of: proxy.size, initial: true) { _, size in app.viewport(size) }
                    .overlay { if app.loading || app.sending { ProgressView().tint(theme.controlStrong) } }
            }
            buttons
        } else {
            ProgressView().tint(theme.controlStrong).frame(maxWidth: .infinity, maxHeight: .infinity)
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
        Group {
            if !app.opened {
                question
            } else {
                VStack(spacing: 0) { header; content }
                    .background(app.failed ? theme.background : canvas)
            }
        }
        .tint(theme.controlStrong)
        .presentationDetents(!app.swipe && app.detent == .large ? [.large] : [.medium, .large], selection: $app.detent)
        .presentationDragIndicator(app.swipe ? .visible : .hidden)
        .presentationContentInteraction(.resizes)
        .interactiveDismissDisabled(app.confirmExit || !app.swipe || app.sending)
        .task(id: app.opened) { if app.opened { await app.run() } }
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
    }
}
