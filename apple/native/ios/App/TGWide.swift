// 4.0 phase 4a: iPad, wide windows and a phone in landscape with «Vista: doble». The list stays on
// one side and the conversation opens beside it, as app.js render() does when WIDE() holds:
// - «Vista» (automatic, single or double) and the window's width decide it (TGWindows.wide), live:
//   turning the device, Split View and Stage Manager;
// - the divider between both is dragged and keeps its place in `side_width` (1: the list is hidden;
//   a list that covers nearly all the window opens chats full screen); a double tap puts it back;
// - on one stack (a phone), the same routes go one over another, as before.
import SwiftUI

private enum TGSystemTab: Hashable {
    case destination(TGTab), search
}

/// 4.0.1: the bottom tabs («Pestañas inferiores», a native option): the chats and the screens the list's menu
/// opened, each the root of its own stack. Stories and calls only when their settings keep them.
enum TGTab: String, CaseIterable, Hashable, Sendable {
    case chats, contacts, calls, stories, news, settings

    /// The screen at the tab's root (nil: the chat list).
    var route: TGRoute? {
        switch self {
        case .chats: nil
        case .contacts: .contacts
        case .calls: .calls
        case .stories: .stories
        case .news: .news
        case .settings: .settings(nil)
        }
    }

    /// The tab's name, a key the list's menu already translated.
    var label: String {
        switch self {
        case .chats: "Chats"
        case .contacts: "Contactos"
        case .calls: "Calls"
        case .stories: "Stories"
        case .news: "Noticias"
        case .settings: "Ajustes"
        }
    }

    /// Modern's symbol (filled when chosen).
    var symbol: String {
        switch self {
        case .chats: "bubble.left.and.bubble.right"
        case .contacts: "person.crop.circle"
        case .calls: "phone"
        case .stories: "circle.dashed"
        case .news: "newspaper"
        case .settings: "gearshape"
        }
    }

    /// Explicit order also records which tabs were selected in Settings. Missing = original design order.
    static func configured(_ look: TGPresentation) -> [TGTab] {
        let custom = look.tabOrder.split(separator: ",").compactMap { TGTab(rawValue: String($0)) }
        if !custom.isEmpty, Set(custom).count == custom.count { return custom }
        return look.tabStyle == "telegram" ? [.calls, .news, .chats, .settings] : allCases
    }

    /// The tabs `store` offers, in Telegram's order with Settings last; none when the option is off.
    @available(iOS 17.0, *) @MainActor
    static func shown(_ store: TGStore, _ theme: TGTheme) -> [TGTab] {
        guard theme.tabBar else { return [] }
        let look = theme.presentation
        let all = configured(look).filter {
            ($0 != .calls || store.calls.historyOn) && ($0 != .stories || store.storiesOn)
        }.filter { !store.hiddenTabs.contains($0.rawValue) }
        // A single tab has no bar. Keep its destination available from the list's menu.
        if all.count == 1, all.first != .chats { return [] }
        // 4.0.2: Moderno on iOS 26 uses the system's tab bar, which holds five on an iPhone (a sixth would make «More»):
        // Stories then leaves the bar and opens from the list's menu, as when its tab is off (Miguel's choice).
        if #available(iOS 26.0, *), theme.modern, look.tabOrder.isEmpty, all.count > systemRoom { return all.filter { $0 != .stories } }
        return all
    }

    /// The tabs the system's bar shows side by side on an iPhone.
    static let systemRoom = 5
    static let overflowNotice = "The system bar fits five buttons, including Search. Choose how to show the rest."
    static let customOption = "Use the custom bar only on overflow"
    static let moreOption = "Use the system More tab"
    static let chooseOption = "Choose visible tabs"

    @available(iOS 17.0, *)
    static func usesSystemBar(_ theme: TGTheme) -> Bool {
        if #available(iOS 26.0, *) {
            return theme.tabBar && (theme.modern || theme.presentation.tabStyle == "telegram")
                && theme.presentation.tabStyle != "custom"
        }
        return false
    }

    /// The detached search button still occupies one of UIKit's five compact slots.
    static func overflows(_ count: Int, search: Bool) -> Bool {
        count + (search ? 1 : 0) > systemRoom
    }
}

extension EnvironmentValues {
    /// 4.0.1: the screen is a bottom tab's root: Clásico leaves out its «<».
    @Entry var tgTabRoot = false
    /// 4.0.1: where Moderno's contact card zooms from (none in Clásico, side by side or without animations).
    @Entry var tgHero: TGHero? = nil
    /// 5.1: side by side, the chat open beside the list: its row stays marked, as in Telegram for iPad and Mac.
    @Entry var tgComposerFocus: TGComposerFocus? = nil
    @Entry var tgOpenChat: Int64? = nil
    /// nil outside the home stacks. Each stack keeps its underlying chat
    /// alive until its profile actually pops, including a cancelled back swipe.
    @Entry var tgChatProfileIDs: Set<Int64>? = nil
    @Entry var tgChatProfileSpace: Namespace.ID? = nil
    /// 5.1: ⌘F with a keyboard: the chat list's search takes the focus each time this changes.
    @Entry var tgSearchRequest = TGListRequest()
    /// 5.1: «Chats» touched again while it is shown: the list goes back to its top, as every iOS tab bar does.
    @Entry var tgScrollTopRequest = TGListRequest()

}

/// 5.1: a request to a list (search, back to the top). `at` tells a fresh one from an old one when the list is built
/// for it (a tab opened by the shortcut itself).
struct TGListRequest: Equatable {
    var count = 0
    var at = Date.distantPast

    func next() -> TGListRequest { TGListRequest(count: count &+ 1, at: Date()) }
    /// Made a moment ago: a list that appears now is what it was for.
    var fresh: Bool { count > 0 && Date().timeIntervalSince(at) < 1 }
}

/// Empty = automatic participation for every section. An explicit selection keeps
/// Chats even if a setting from a different edition omitted it.
struct TGSplitSections: Equatable {
    static let tabs: [TGTab] = [.chats, .contacts, .news, .calls, .stories, .settings]
    var all: Bool
    private var selected: Set<TGTab>

    init(_ csv: String) {
        all = csv.isEmpty
        selected = csv.isEmpty ? Set(Self.tabs) : Set(csv.split(separator: ",").compactMap { TGTab(rawValue: String($0)) })
    }

    func includes(_ tab: TGTab) -> Bool { all || tab == .chats || selected.contains(tab) }

    mutating func set(_ tab: TGTab, enabled: Bool) {
        guard tab != .chats else { return }
        if enabled { selected.insert(tab) } else { selected.remove(tab) }
    }

    var csv: String { all ? "" : Self.tabs.filter(includes).map(\.rawValue).joined(separator: ",") }
}

private extension TGRoute {
    var section: TGTab? {
        switch self {
        case .contacts: .contacts
        case .calls: .calls
        case .stories: .stories
        case .news: .news
        case .settings, .devices: .settings
        default: nil
        }
    }

    /// The same identity used by TGConversationHold, including comments and topics.
    var conversationTarget: String? {
        switch self {
        case .chat(let chat): "\(chat.id)/0"
        case .topic(let chat, let topic): "\(chat.id)/\(topic.id)"
        case .comments(let chat, let post): "\(chat.id)/comments/\(post)"
        default: nil
        }
    }
}

/// A return address only. The live chat, draft and read session all close. Re-resolve
/// its chat in the same unlocked account, never carrying a message preview or draft.
@available(iOS 17.0, *)
@MainActor
private struct TGSuspendedDetail {
    let owner: String
    let revision: Int
    let peer: Int64
    let preview: Bool
    private let listed: Bool
    private let seed: TGChat
    private var topic: TGForumTopic?
    private var post: Int64?

    init?(_ routes: [TGRoute], store: TGStore) {
        guard !store.locked, store.stage == .ready, let account = store.account,
              let route = routes.last(where: { $0.conversationTarget != nil }) else { return nil }
        let chat: TGChat
        switch route {
        case .chat(let value): chat = value
        case .topic(let value, var part):
            chat = value
            part.draft = ""
            topic = part
        case .comments(let value, let id):
            chat = value
            post = id
        default: return nil
        }
        owner = account
        revision = store.revision
        peer = chat.id
        listed = store.chats.chat(chat.id) != nil
        var fallback = TGChat(id: chat.id, name: chat.name, isSelf: chat.isSelf)
        fallback.kind = chat.kind
        fallback.forum = chat.forum
        fallback.forumAsMessages = chat.forumAsMessages
        fallback.protected = chat.protected
        seed = fallback
        let live = store.conversation
        preview = live.previewNext == chat.id || (live.peer == chat.id && live.preview)
    }

    func route(_ store: TGStore) -> TGRoute? {
        guard !store.locked, store.stage == .ready, store.account == owner, store.revision == revision,
              let chat = store.chats.chat(peer) ?? (listed ? nil : seed) else { return nil }
        if let topic { return .topic(chat, topic) }
        if let post { return .comments(chat, post) }
        if preview { store.conversation.previewNext = peer }
        return .chat(chat)
    }
}

/// Where the home's screens go: one stack (`path`), or the list's (`side`) and the conversation's (`main`).
@available(iOS 17.0, *)
@MainActor
final class TGHomeRouter: ObservableObject {
    // Only a repeat is written back: passed inout, the @Published value was set again on every change, which
    // ran didSet again, endlessly (opening any chat overflowed the stack).
    @Published var path: [TGRoute] = [] { didSet { if TGHomeRouter.repeats(path, oldValue) { path.removeLast() }; relayoutSoon() } }
    @Published var side: [TGRoute] = [] { didSet { if TGHomeRouter.repeats(side, oldValue) { side.removeLast() }; relayoutSoon() } }
    @Published var main: [TGRoute] = [] { didSet { if TGHomeRouter.repeats(main, oldValue) { main.removeLast() }; relayoutSoon() } }

    /// 5.0.1: a quick double tap pushed the same screen twice (two conversations sharing one model, two
    /// animations at once). A push that repeats the screen on top is undone.
    static func repeats(_ stack: [TGRoute], _ before: [TGRoute]) -> Bool {
        guard stack.count == before.count + 1, let top = before.last, let new = stack.last else { return false }
        switch (top, new) {
        case let (.chat(a), .chat(b)): return a.id == b.id
        default: return top == new
        }
    }
    @Published private(set) var wide = false
    /// 4.0.1: the bottom tab chosen, and the tabs on offer (none: the list's menu, as in 4.0).
    @Published var tab: TGTab = .chats
    /// 5.1: ⌘F asks the list for its search field.
    @Published var searchRequest = TGListRequest()
    /// 5.1: the list's tab touched again at its root.
    @Published var scrollTopRequest = TGListRequest()
    var tabs: [TGTab] = [] { didSet { if !tabs.contains(tab), tab != home { choose(home) } } }
    // When Chats itself is hidden the system bar must still select an existing tab.
    private var home: TGTab { tabs.contains(.chats) ? .chats : tabs.first ?? .chats }
    let composerFocus = TGComposerFocus()
    private var canBeWide = false, coversAll = false, pending = false
    private weak var store: TGStore?
    private var sections = TGSplitSections("")
    private var suspended: TGSuspendedDetail?
    private(set) var detailEpoch = 0

    /// A menu destination (e.g. Stories on a five-tab iPhone) follows the same
    /// preference as the corresponding tab. A chat pushed from Contacts stays there.
    var sectionAllowsSplit: Bool {
        let stack = wide ? side : path
        return sections.includes(stack.reversed().lazy.compactMap(\.section).first ?? tab)
    }

    func configure(_ store: TGStore, sections csv: String) {
        self.store = store
        sections = TGSplitSections(csv)
        composerFocus.allowsTarget = { [weak self] target in
            guard let self, self.suspended == nil, let store = self.store, !store.locked else { return false }
            if self.sections.all && self.detailEpoch == 0 { return true }
            return (self.wide ? self.main : self.path).contains { $0.conversationTarget == target }
        }
        relayout()
    }

    func discardSuspended() { suspended = nil }

    private func suspendDetail() {
        guard let store else { return }
        suspended = TGSuspendedDetail(main, store: store)
        // Do not wait for SwiftUI's disappearance or the rotation handoff. A
        // close and immediate return may even be coalesced into one render.
        detailEpoch &+= 1
        composerFocus.abandon()
        store.conversation.previewNext = nil
        store.conversation.close()
    }

    private func restoreDetail() {
        guard let suspended, !coversAll, wide, main.isEmpty else { return }
        self.suspended = nil
        if let store, let route = suspended.route(store) { main = [route] }
    }

    private func beside(_ route: TGRoute) -> Bool {
        // A pushed News list used to replace an open chat. Keep its default
        // placement when empty, but never replace a conversation to show a section.
        if case .news = route, !sections.all || !main.isEmpty || suspended != nil { return false }
        return Self.beside(route)
    }

    /// What opens beside the list (render(): chat, profile, shared); the rest are lists and stay on its side.
    static func beside(_ route: TGRoute) -> Bool {
        switch route {
        case .chat, .topic, .comments, .profile, .news: true
        case .archive, .contacts, .settings, .devices, .stories, .calls: false
        }
    }

    /// The list is on screen with nothing over it: the floating button's place.
    var atList: Bool { tab == .chats && atRoot }

    /// A tab's root is on screen with nothing over it: the tab bar's place.
    var atRoot: Bool { wide ? side.isEmpty : path.isEmpty }

    /// A tab touched: its root (touched again: back to it, as Telegram).
    func choose(_ next: TGTab) {
        // 5.1: touched again where it already is: back to the top of the list.
        if next == tab, atRoot { scrollTopRequest = scrollTopRequest.next() }
        if wide { side = [] } else { path = [] }
        tab = next
        relayout()
    }

    /// A screen pushed from the list, or `fromMain` from the conversation's side (a chat that a mention opens
    /// goes over the chat, not in its place).
    func go(_ route: TGRoute, fromMain: Bool = false) {
        if route.conversationTarget != nil { discardSuspended() }
        guard wide else { path.append(route); if route.section != nil { relayout() }; return }
        if !beside(route) { side.append(route); relayout() }
        else if case .profile(_, true) = route { main.append(route) }
        else if fromMain { main.append(route) }
        else if main != [route] { replaceMain(route) }
    }

    /// 5.0: the chat beside the list is swapped in place, as Telegram for iPad and Messages on the Mac do: no
    /// slide in from the side (that slide, repeated at every chat chosen, made the column jump).
    private func replaceMain(_ route: TGRoute) {
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) { main = [route] }
    }

    /// In place of what was on screen (a tapped notice, a design that opens Settings again).
    func show(_ route: TGRoute) {
        // 4.0.1: a tab's own screen is that tab; anything else opens over the chats.
        if let shown = tabs.first(where: { $0.route == route }) { choose(shown); return }
        if route.conversationTarget != nil { discardSuspended() }
        // Select the root and pushed destination together. Choosing Chats first
        // would briefly restore its suspended conversation under a single section.
        if tab != home { tab = home; if wide { side = [] } else { path = [] } }
        if wide {
            if beside(route) { if main.last != route { replaceMain(route) } } else { side = [route] }
        } else if path.last != route { path = [route] }
        relayout()
    }

    /// A chat from a window, «Nuevo chat» or a form: over the list, or beside it.
    func open(_ chat: TGChat) {
        discardSuspended()
        if tab != home && !wide && path.isEmpty && sectionAllowsSplit { tab = home }
        guard wide else { if path.last != .chat(chat) { path.append(.chat(chat)) }; return }
        if main.last != .chat(chat) { replaceMain(.chat(chat)) }
    }

    func remove(peer: Int64) {
        if suspended?.peer == peer { discardSuspended() }
        path.removeAll { $0.peer == peer }
        side.removeAll { $0.peer == peer }
        main.removeAll { $0.peer == peer }
    }

    func reset() {
        discardSuspended()
        path = []; side = []; main = []; tab = home
        relayout()
    }

    /// 5.1: a chat deleted or left from the list: beside it, its screens close (the empty placeholder, not a chat
    /// that no longer exists). On one stack the chat's own screen goes back by itself.
    func closeBeside(_ peer: Int64) {
        if suspended?.peer == peer { discardSuspended() }
        guard wide, main.contains(where: { $0.peer == peer }) else { return }
        main.removeAll { $0.peer == peer }
    }

    /// 5.1: the chat on screen (beside the list, or on top of the one stack), for ⌥↑ and ⌥↓.
    var shownChat: Int64? {
        if case .chat(let chat) = (wide ? main.last : path.last) { return chat.id }
        return nil
    }

    /// 5.1: ⌥↑ / ⌥↓ with a keyboard: the chat above or below in the list, in place of the one shown (or the first).
    func step(_ offset: Int, in rows: [TGChat]) {
        guard tab == .chats, !rows.isEmpty else { return }
        let next: TGChat
        if let shown = shownChat, let index = rows.firstIndex(where: { $0.id == shown }) {
            let target = index + offset
            guard rows.indices.contains(target) else { return }
            next = rows[target]
        } else {
            guard (wide ? main.isEmpty : path.isEmpty || path.last == .archive),
                  let first = offset > 0 ? rows.first : rows.last else { return }
            next = first
        }
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) {
            if wide { main = [.chat(next)] }
            else if shownChat != nil { path[path.count - 1] = .chat(next) }
            else { path.append(.chat(next)) }
        }
    }

    /// 5.0: Esc or ⌘[ with a keyboard (iPad, and the app on a Mac): the screen on top goes back, and a chat
    /// beside the list closes, as in Telegram for Mac.
    func back() {
        if wide {
            if !main.isEmpty { main.removeLast() } else if !side.isEmpty { side.removeLast() }
        } else if !path.isEmpty {
            path.removeLast()
        }
    }

    /// The list's own pushes (`path.append` in the list views): sorted to its side or beside it.
    var listPath: Binding<[TGRoute]> {
        Binding(get: { self.wide ? self.side : self.path }, set: { next in
            guard self.wide else {
                if next.last?.conversationTarget != nil { self.discardSuspended() }
                self.path = next
                return
            }
            if next.count > self.side.count, Array(next.prefix(self.side.count)) == self.side {
                for route in next.dropFirst(self.side.count) { self.go(route) }
            } else {
                self.side = next.filter { !self.beside($0) }
            }
        })
    }

    /// The window's width and «Vista» say whether it can be wide; a list dragged over nearly all of it
    /// opens a chat full screen (listCoversAll), as the web.
    func update(wide canBeWide: Bool, coversAll: Bool) {
        self.canBeWide = canBeWide
        self.coversAll = coversAll
        relayout()
    }

    private func relayoutSoon() {
        guard !pending else { return }
        pending = true
        Task { @MainActor in
            pending = false
            relayout()
        }
    }

    /// From one stack to two and back: what was on the list's side stays there, the rest goes beside it.
    private func relayout() {
        let allowed = sectionAllowsSplit
        let detail = wide ? !main.isEmpty : path.contains(where: beside)
        let next = allowed && canBeWide && !(coversAll && detail)
        if !wide, path.contains(where: { $0.conversationTarget != nil }) { discardSuspended() }
        guard next != wide else {
            if next { restoreDetail() }
            return
        }
        if !allowed { suspendDetail() } else { composerFocus.transfer() }
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) {
            if next {
                let split = path.firstIndex(where: beside) ?? path.count
                side = Array(path[..<split])
                main = Array(path[split...])
                path = []
            } else {
                path = allowed ? side + main : side
                side = []
                main = []
            }
            wide = next
            if next { restoreDetail() }
        }
    }
}

/// During a split change the navigation stacks exchange the chat. The old
/// history, including its rotation view, disappears before the new one lays
/// out. Keep the current home visible only for this UIKit transition.
@available(iOS 17.0, *)
private struct TGPaneTransfer: UIViewControllerRepresentable {
    let owner: String?
    let backdrop: Color
    let route: TGRoute?
    let changesColumns: (CGFloat) -> Bool

    final class Bridge: UIViewController {
        var config: TGPaneTransfer?
        private var page: UIView?

        override func viewWillTransition(to size: CGSize, with coordinator: UIViewControllerTransitionCoordinator) {
            defer { super.viewWillTransition(to: size, with: coordinator) }
            finish()
            guard let config, config.owner != nil, let route = config.route,
                  coordinator.isAnimated, !UIAccessibility.isReduceMotionEnabled,
                  config.changesColumns(size.width), let window = viewIfLoaded?.window,
                  window.windowScene?.activationState == .foregroundActive,
                  let home = parent?.viewIfLoaded, home.window === window,
                  !view.bounds.isEmpty, !home.bounds.isEmpty else { return }
            switch route {
            case .chat, .topic: break
            default: return
            }
            let area = view.convert(view.bounds, to: home).intersection(home.bounds)
            guard !area.isEmpty, let page = home.resizableSnapshotView(
                from: area, afterScreenUpdates: false, withCapInsets: .zero
            ) else { return }
            self.page = page
            page.frame = home.convert(area, to: view)
            page.autoresizingMask = [.flexibleLeftMargin, .flexibleRightMargin, .flexibleTopMargin, .flexibleBottomMargin]
            view.backgroundColor = UIColor(config.backdrop)
            view.addSubview(page)
            let accepted = coordinator.animate(alongsideTransition: nil) { [weak self, weak page] _ in
                guard let self, self.page === page else { return }
                self.finish()
            }
            if !accepted { finish() }
        }

        func finish() {
            viewIfLoaded?.backgroundColor = .clear
            page?.removeFromSuperview()
            page = nil
        }

        override func viewWillDisappear(_ animated: Bool) {
            finish()
            super.viewWillDisappear(animated)
        }

        @objc func inactive() { finish() }
    }

    func makeUIViewController(context: Context) -> Bridge {
        let bridge = Bridge()
        bridge.view.isUserInteractionEnabled = false
        bridge.view.accessibilityElementsHidden = true
        bridge.view.clipsToBounds = true
        bridge.view.backgroundColor = .clear
        NotificationCenter.default.addObserver(bridge, selector: #selector(Bridge.inactive),
                                               name: UIApplication.willResignActiveNotification, object: nil)
        return bridge
    }

    func updateUIViewController(_ bridge: Bridge, context: Context) {
        if bridge.config?.owner != owner || bridge.config?.route != route { bridge.finish() }
        bridge.config = self
    }

    static func dismantleUIViewController(_ bridge: Bridge, coordinator: ()) {
        NotificationCenter.default.removeObserver(bridge)
        bridge.finish()
        bridge.config = nil
    }
}

/// The home's stacks: one, or two side by side. `list` is the list's root, `destination` every screen,
/// `floating` the floating button (over the list only).
@available(iOS 17.0, *)
struct TGHomeStacks<List: View, Destination: View, Floating: View>: View {
    @ObservedObject var store: TGStore
    @ObservedObject var router: TGHomeRouter
    @ObservedObject var windows: TGWindows
    let modern: Bool
    /// 4.0.1: the bottom tabs (none: no bar), the unread chats on «Chats» and whether the list hides the bar
    /// (a search or a selection under way).
    var tabs: [TGTab] = []
    var unread = 0
    var barHidden = false
    /// 5.1: ⌘N with a keyboard.
    var compose: () -> Void = {}
    @ViewBuilder let list: () -> List
    @ViewBuilder let destination: (TGRoute) -> Destination
    @ViewBuilder let floating: () -> Floating
    @Environment(\.tgTheme) private var theme
    @State private var keyboard = false
    @State private var keyboardHost = TGKeyboardHost()
    @State private var searchSelected = false
    @State private var editingFolders = false
    /// 4.0.2: the account's own photo, round, for the «Settings» tab (nil: the gear).
    @State private var myPhoto: UIImage?
    @State private var menuArtwork: [String: TGAccountMenuArt] = [:]
    private var menuRevision: TGAccountMenuRevision {
        TGAccountMenuRevision(owner: store.account, accounts: store.accounts, generation: store.revision,
                              visible: !store.locked && tabs.contains(.settings),
                              mode: theme.presentation.accountMenuStatus, accent: theme.strong, gradient: theme.accentPaint)
    }

    private func loadMenuArtwork() async {
        guard !store.locked, let owner = store.account, tabs.contains(.settings) else {
            menuArtwork = [:]
            return
        }
        let mode = theme.presentation.accountMenuStatus
        var next: [String: TGAccountMenuArt] = [:]
        for account in store.accounts {
            if let art = await TGAccountMenuArt.load(store, account: account, mode: mode) {
                next[account.key] = art
            }
            guard !Task.isCancelled, !store.locked, store.account == owner else { return }
        }
        menuArtwork = next
    }
    private var settingsPhoto: UIImage? { store.locked ? nil : TGAccountPhotos.last[store.account ?? ""] ?? myPhoto }
    /// 4.0.2: the tab bar's height, so the end of every tab's screen can scroll clear of it.
    @State private var barHeight: CGFloat = 0
    /// 4.0.1: the chat whose card was opened from a row marked with `tgHeroSource`.
    @State private var heroFrom: Int64?
    @Namespace private var heroSpace
    @Namespace private var chatProfileSpace

    init(store: TGStore, router: TGHomeRouter, modern: Bool, tabs: [TGTab] = [], unread: Int = 0, barHidden: Bool = false,
         compose: @escaping () -> Void = {}, @ViewBuilder list: @escaping () -> List,
         @ViewBuilder destination: @escaping (TGRoute) -> Destination, @ViewBuilder floating: @escaping () -> Floating) {
        self.store = store
        self.router = router
        windows = store.windows
        self.modern = modern
        self.tabs = tabs
        self.unread = unread
        self.barHidden = barHidden
        self.compose = compose
        self.list = list
        self.destination = destination
        self.floating = floating
    }

    /// 5.1: the tabs opened so far. Each keeps its own stack, hidden while another tab is chosen: rebuilt at every
    /// change of tab, the chat list came back at the top, out of «Editar» and with its search gone.
    @State private var visited: [TGTab] = []

    private var kept: [TGTab] {
        let all = tabs.contains(router.tab) ? tabs : [router.tab]
        return all.filter { $0 == router.tab || visited.contains($0) }
    }

    /// One tab's stack: only the chosen one holds the router's path (the others are at their root).
    @ViewBuilder private func tabStack(_ tab: TGTab) -> some View {
        let chosen = tab == router.tab
        NavigationStack(path: chosen ? (router.wide ? $router.side : $router.path) : .constant([])) {
            tabRoot(tab)
                // 5.1: a hidden tab's lists let the status bar's tap through to the shown one's (two of them on
                // screen and UIKit scrolls neither).
                .background(TGScrollsToTop(on: chosen))
                // 4.0.2: an inset outside the NavigationStack never reaches its lists and scroll views, so their last
                // row stayed under the bar. The room goes inside, on the tab's screen: content still scrolls under the
                // bar, and at the end it stops above it.
                .safeAreaInset(edge: .bottom, spacing: 0) { Color.clear.frame(height: barSpace).allowsHitTesting(false) }
                .navigationDestination(for: TGRoute.self, destination: screen)
        }
        .opacity(chosen ? 1 : 0)
        .allowsHitTesting(chosen)
        .accessibilityHidden(!chosen)
        .zIndex(chosen ? 1 : 0)
    }

    /// The list's column (the whole screen on one stack): the tabs' stacks, the floating button and the bar.
    private var column: some View {
        ZStack {
            ForEach(kept, id: \.self) { tab in tabStack(tab) }
        }
        .environment(\.tgHero, hero)
        .tgNavigation(router)
        .environment(\.tgOpenChat, openChat)
        .overlay { floating().padding(.bottom, showsBar ? barHeight : 0).animation(theme.spring, value: showsBar) }
        .overlay(alignment: .bottom) {
            // Only the bar slides; the screens under it keep the system's push and keyboard animations.
            ZStack(alignment: .bottom) { bar }.modifier(barMotion)
        }
    }

    /// The room the bar takes over a tab's screen. 5.0: it no longer follows pushes and the keyboard (the root is
    /// covered then); following them made the whole screen spring under the system's own push and keyboard motion.
    private var barSpace: CGFloat {
        if #available(iOS 26.0, *), systemTabs { return 0 }
        return tabs.count > 1 && !barHidden ? barHeight : 0
    }

    /// Moderno, one column and with animations: the card zooms from the row that opened it.
    private var hero: TGHero? {
        guard modern, !router.wide, !theme.reduceMotion else { return nil }
        return TGHero(space: heroSpace) { heroFrom = $0 }
    }

    @ViewBuilder private func screen(_ route: TGRoute) -> some View {
        if case .profile(let chat, true) = route, modern {
            destination(route).tgZoom(chat.id, in: chatProfileSpace, !theme.reduceMotion).modifier(TGLeavingStopsTouches())
        } else if case .profile(let chat, _) = route, let hero, heroFrom == chat.id {
            destination(route).tgZoom(chat.id, in: hero.space, true).modifier(TGLeavingStopsTouches())
        } else {
            destination(route)
        }
    }

    /// Over a tab's root, without the keyboard up: Telegram's bar goes with the first push.
    private var showsBar: Bool {
        // 4.3 (point 20): on two columns too, the system's bar (in the list's column) instead of the old one.
        router.atRoot && barWanted
    }

    /// The bar's place, whatever is on top of the root: changes here (the keyboard, a selection) slide it with the
    /// theme's spring, while a push or a pop only fades it quickly (see `barMotion`).
    private var barWanted: Bool {
        if #available(iOS 26.0, *), systemTabs { return false }
        return tabs.count > 1 && !barHidden && !keyboard
    }

    @ViewBuilder private var bar: some View {
        if showsBar {
            TGTabBar(store: store, tabs: tabs, chosen: router.tab, unread: unread, modern: modern,
                     actions: { tabActions($0) }, search: openListSearch) { router.choose($0) }
                // 5.1: as the system's own tab bar, it stops growing at the largest standard text size; with the
                // accessibility sizes Clásico's labels and symbols pushed the bar over a fifth of the screen.
                .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
                .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { barHeight = $0 }
                .transition(.move(edge: .bottom).combined(with: .opacity))
                .task(id: store.revision) {
                    if tabs.contains(.news) { await TGNews.prefetch(store) }
                }
        }
    }

    /// 5.1: opening a chat used to slide the bar down with the spring for over half a second, so it sat on the
    /// composer of the chat coming in; Telegram's goes with the list at once. A push or a pop now fades it in 0.16 s.
    private var barMotion: TGBarMotion { TGBarMotion(spring: theme.spring, reduce: theme.reduceMotion, wanted: barWanted,
                                                     atRoot: router.atRoot) }

    private func openListSearch() {
        if router.tab != .chats { router.choose(.chats) }
        router.searchRequest = router.searchRequest.next()
    }

    private var overflow: Bool { TGTab.overflows(tabs.count, search: store.listOptions.tabSearch) }

    /// Keep the controller and all its stacks when the search button changes. If a fifth
    /// tab plus Search no longer fits, only the visible bar needs to be swapped.
    private var systemHost: Bool {
        TGTab.usesSystemBar(theme) && tabs.count > 1
            && (tabs.count <= TGTab.systemRoom || store.listOptions.tabOverflow == "more")
    }

    private var systemTabs: Bool { systemHost && (!overflow || store.listOptions.tabOverflow == "more") }
    private var systemSearch: Bool { systemTabs && store.listOptions.tabSearch }

    @available(iOS 26.0, *)
    private func systemStack(_ tab: TGTab, wide: Bool) -> some View {
        // Only the open tab holds the path: the others stay at their root.
        NavigationStack(path: tab == router.tab ? (wide ? $router.side : $router.path) : .constant([])) {
            tabRoot(tab)
                .safeAreaInset(edge: .bottom, spacing: 0) {
                    if !systemTabs { Color.clear.frame(height: barSpace).allowsHitTesting(false) }
                }
                .toolbar(!systemTabs || barHidden || !router.atRoot ? .hidden : .visible, for: .tabBar)
                .navigationDestination(for: TGRoute.self) { route in
                    // Telegram's bar goes with the first push.
                    Group { if wide { destination(route) } else { screen(route) } }
                        .toolbar(.hidden, for: .tabBar)
                }
        }
        .environment(\.tgHero, wide ? nil : hero)
        .tgNavigation(router)
        // 5.1: the open chat's row stays marked here too, as in the column without the system's bar.
        .environment(\.tgOpenChat, wide ? openChat : nil)
        .overlay { if tab == .chats { floating().padding(.bottom, showsBar ? barHeight : 0) } }
    }

    /// In the narrow column of iPad and Mac the controller also uses its compact bar.
    /// Search acts on the existing Chats stack, including its folder and scroll position.
    @available(iOS 26.0, *)
    private func systemTabView(wide: Bool = false) -> some View {
        TabView(selection: Binding<TGSystemTab>(get: {
            if systemSearch && (searchSelected || !tabs.contains(router.tab)) { return .search }
            return .destination(router.tab)
        }, set: { chosen in
            switch chosen {
            case .destination(let tab):
                searchSelected = false
                if tab != router.tab { TGHaptics.tap(); router.choose(tab) }
            case .search:
                // UIKit must see the selection before redirecting, particularly from
                // the native More stack where selecting the previous tab is a no-op.
                searchSelected = true
                Task { @MainActor in
                    await Task.yield()
                    guard searchSelected else { return }
                    searchSelected = false
                    if systemSearch { openListSearch() }
                }
            }
        })) {
            ForEach(tabs, id: \.self) { tab in
                Tab(value: TGSystemTab.destination(tab)) {
                    systemStack(tab, wide: wide)
                } label: {
                    // 4.0.2: «Settings» shows the account's own photo, as Telegram's bar.
                    if tab == .settings, let photo = settingsPhoto {
                        Label { Text(store.t(tab.label)) } icon: { Image(uiImage: photo) }
                    } else {
                        Label(store.t(tab.label), systemImage: tab.symbol)
                    }
                }
                .badge(tab == .chats ? unread : 0)
            }
            if systemSearch {
                Tab(value: TGSystemTab.search, role: .search) {
                    if !tabs.contains(.chats) { systemStack(.chats, wide: wide) } else { theme.backdrop.ignoresSafeArea() }
                }
            }
        }
        .tabViewSearchActivation(.searchTabSelection)
        .overlay(alignment: .bottom) {
            if !systemTabs { ZStack(alignment: .bottom) { bar }.modifier(barMotion) }
        }
        .tint(theme.strong)
        .task(id: "\(store.account ?? "")|\(store.stage == .ready)") {
            // 4.1: the account's photo, or Telegram's default (its initials on its colour) when it has none.
            let account = store.account ?? ""
            let photo = await tgAccountAvatarImage(store)
            guard !Task.isCancelled, store.account ?? "" == account else { return }
            if let photo { TGAccountPhotos.last[account] = photo }
            myPhoto = photo
        }
        // A missing avatar or slow image transfer must not hold up the feed.
        .task(id: store.revision) {
            if tabs.contains(.news) { await TGNews.prefetch(store) }
        }
        // 4.0.2: a tab held down opens its menu right there, as Telegram's bar: nothing lifts and nothing dims.
        .background(TGTabBarMenus(count: min(TGTab.systemRoom, tabs.count + (systemSearch ? 1 : 0)),
                                  compact: wide, badge: systemCounter) { index in
            let visible = overflow ? TGTab.systemRoom - 1 - (systemSearch ? 1 : 0) : tabs.count
            return index < visible && tabs.indices.contains(index) ? tabMenu(tabs[index]) : nil
        })
    }

    @available(iOS 26.0, *)
    private var systemCounter: TGTabBarMenus.Badge? {
        let look = theme.presentation
        let digitsOnly = look.tabBadgeShape == .number
        guard systemTabs, unread > 0, let index = tabs.firstIndex(of: .chats),
              digitsOnly || look.tabBadgeColor != nil || look.tabBadgeTextColor != nil else { return nil }
        return TGTabBarMenus.Badge(index: index, title: store.t(TGTab.chats.label), unread: unread,
                                   background: digitsOnly ? .clear : look.tabBadgeColor,
                                   text: look.tabBadgeTextColor ?? (digitsOnly ? theme.strong : nil))
    }

    /// 4.0.2: what a tab held down offers, as Telegram's own bar: the folders on «Chats», the accounts on «Settings»,
    /// a new call on «Calls», the sections on «News»; and hiding the tab (it stays in the list's menu).
    /// 5.0: one list of sections for both designs: Moderno shows it as the system's menu, Clásico as its own sheet.
    private func tabActions(_ tab: TGTab) -> [[TGTabAction]] {
        let t = store.t
        let go: (TGTab) -> Void = { next in if next != router.tab { router.choose(next) } }
        var sections: [[TGTabAction]] = []
        switch tab {
        case .chats:
            let chats = store.chats
            sections.append([TGTabAction(t("Edit folders"), "folder.badge.gearshape") { editingFolders = true }])
            var folders = [TGTabAction(t("Todos los chats"), "bubble.left.and.bubble.right", on: chats.folder == nil) {
                go(.chats); chats.folder = nil
            }]
            for folder in chats.folders {
                let count = chats.chats.lazy.filter { folder.chats.contains($0.id) && $0.hasUnread && !$0.muted }.count
                folders.append(TGTabAction(folder.title, "folder", on: chats.folder == folder.id, note: count > 0 ? String(count) : nil) {
                    go(.chats); chats.folder = folder.id
                })
            }
            sections.append(folders)
        case .contacts:
            sections.append([TGTabAction(t("Add contact"), "person.crop.circle.badge.plus") {
                go(.contacts)
                store.contacts.form = .contact(peer: nil, first: "", last: "", phone: "", adding: true)
            }])
        case .calls:
            if store.calls.featureOn {
                sections.append([TGTabAction(t("New call"), "phone.badge.plus") {
                    go(.calls)
                    TGTabModels.shared(store, revision: store.revision) { TGCallHistory(store: store) }.choosing = true
                }])
            }
        case .news:
            sections.append([TGTabAction(t("Actualizar"), "arrow.clockwise") {
                go(.news); NotificationCenter.default.post(name: .tgNewsCommand, object: "refresh")
            }])
            sections.append(TGNews.sections.map { key, label in
                TGTabAction(t(label), nil) { go(.news); NotificationCenter.default.post(name: .tgNewsCommand, object: key) }
            })
            // 4.3: Telegram's News settings, from the tab as in the original Android app.
            sections.append([TGTabAction(t("News settings"), "gearshape") { go(.news); store.openNewsSettings() }])
        case .settings:
            sections.append([TGTabAction(t("Añadir cuenta"), "plus") { Task { _ = try? await store.client.accountAdd() } }])
            sections.append(store.accounts.map { account in
                let art = menuArtwork[account.key].flatMap {
                    !store.locked && $0.account == account && $0.mode == theme.presentation.accountMenuStatus ? $0 : nil
                }
                let expired = (account.emojiStatus?.until ?? .infinity) <= Date().timeIntervalSince1970
                let suffix = expired ? "" : (art?.suffix ?? "")
                return TGTabAction(tgAccountName(account) + suffix, "person.crop.circle", on: account.current,
                                   photo: expired ? art?.photo : art?.image) {
                    if !account.current { Task { await store.select(account) } }
                }
            })
        case .stories:
            break
        }
        var shown: [TGTabAction] = []
        if store.hiddenTabs.contains(TGTab.chats.rawValue) {
            shown.append(TGTabAction(t("Chats"), TGTab.chats.symbol) {
                store.hiddenTabs.remove(TGTab.chats.rawValue)
                router.choose(.chats)
            })
        }
        if !store.hiddenTabs.isEmpty {
            shown.append(TGTabAction(t("Show hidden tabs"), "eye") { store.hiddenTabs = [] })
        }
        if !shown.isEmpty { sections.append(shown) }
        sections.append([TGTabAction(t("Hide tab"), "eye.slash", danger: true) {
            if router.tab == tab { router.choose(tabs.first { $0 != tab } ?? .chats) }
            store.hiddenTabs.insert(tab.rawValue)
        }])
        return sections.filter { !$0.isEmpty }
    }

    private func tabMenu(_ tab: TGTab) -> UIMenu? {
        let sections = tabActions(tab)
        guard !sections.isEmpty else { return nil }
        func action(_ item: TGTabAction) -> UIAction {
            let run = item.run
            let action = UIAction(title: item.title, image: item.photo ?? item.symbol.flatMap { UIImage(systemName: $0) },
                                  attributes: item.danger ? .destructive : [], state: item.on ? .on : .off) { _ in
                MainActor.assumeIsolated { run() }
            }
            action.subtitle = item.note
            return action
        }
        // The first section stays at the menu's top level, as before; the rest are inline groups.
        var items: [UIMenuElement] = sections[0].map(action)
        for section in sections.dropFirst() { items.append(UIMenu(options: .displayInline, children: section.map(action))) }
        return UIMenu(children: items)
    }

    @Environment(\.layoutDirection) private var pagingDirection

    private func sectionTurn(_ tab: TGTab) -> TGSectionTurn? {
        guard router.tab == tab, router.atRoot, !barHidden, !keyboard, !editingFolders, !searchSelected,
              tabs.count > 1, tabs.contains(tab), theme.tabBar,
              let mode = TGFolderSwipeMode(rawValue: theme.presentation.chatSwipeMode), mode != .actions else { return nil }
        return TGSectionTurn(store: store, router: router, source: tab, order: tabs, mode: mode,
                             rtl: pagingDirection == .rightToLeft, gestures: theme.presentation.gestures)
    }

    /// The bar remains the only source of destinations, including a custom order.
    @ViewBuilder private func tabRoot(_ tab: TGTab) -> some View {
        let turn = sectionTurn(tab)
        Group {
            if let route = tab.route, tabs.contains(tab) {
                destination(route).environment(\.tgTabRoot, true)
            } else {
                list()
                    .environment(\.tgSearchRequest, router.searchRequest)
                    .environment(\.tgScrollTopRequest, router.scrollTopRequest)
                    .environment(\.tgSectionTurn, turn)
            }
        }
        .background { if let turn { TGSectionPaging(turn: turn) } }
    }

    /// render(): WIDE() and listCoversAll(). A window of its own (a scene with one chat) is never wide.
    /// 5.1: the chat shown in the main column (the last one pushed there).
    private var openChat: Int64? {
        // A forum's topic marks its forum's row too.
        for route in router.main.reversed() {
            switch route {
            case .chat(let chat), .topic(let chat, _): return chat.id
            default: continue
            }
        }
        return nil
    }

    /// 5.1: decided by the width this home really has. Measured on the whole window, the docked floating windows'
    /// column was counted in: on an 11" iPad in portrait with one window docked the chat was left some 160 points
    /// beside the list (some 50 with two).
    /// 5.1.1: kept, not observed. A window's resize on a Mac changes it on every frame, and as state it redrew the whole
    /// home (every row of the list) on each one; `widthRevision` redraws it only when one of its decisions changes.
    @State private var origin = TGWindowReference()
    @State private var measured = TGMeasuredWidth()
    @State private var widthRevision = 0
    private var ownWidth: CGFloat { measured.width > 0 ? measured.width : windows.viewport.width }
    private var canBeWide: Bool {
        _ = widthRevision
        return canBeWide(ownWidth)
    }
    private var coversAll: Bool {
        _ = widthRevision
        return coversAll(ownWidth)
    }
    private func canBeWide(_ width: CGFloat) -> Bool {
        windows.layout != "single" && store.client.windowAccount == nil
            && width / windows.textScale >= (windows.layout == "double" ? 560 : 760)
    }
    private func coversAll(_ width: CGFloat) -> Bool {
        windows.sideWidth >= 2 && windows.sideWidth >= width - 160 * windows.textScale
    }

    var body: some View {
        // 5.1: one tree for one column and for two: crossing the width at which the chat goes beside the list (a turn,
        // Split View, Stage Manager) keeps the list's column as it was (scroll, search, selection) instead of
        // building another one; only the routes move between the stacks.
        TGWideSplit(store: store, windows: windows, modern: modern, wide: router.wide) {
            if #available(iOS 26.0, *), systemHost {
                // 4.3 (punto 20): beside the chat, the tab controller drops the column's top inset (status bar), so it
                // is given back as padding.
                systemTabView(wide: router.wide)
                    .safeAreaPadding(.top, router.wide ? tgWindowTop() : 0)
            } else {
                column
            }
        } main: {
            // As on iPhone the conversation is a destination, so the system Back button
            // dismisses the keyboard and pops exactly one screen. replaceMain still swaps
            // chats without animating a push every time a different row is selected.
            // SwiftUI can write the same route list back while presenting a local
            // profile destination. Re-publishing it invalidates both split panes.
            NavigationStack(path: Binding(get: { router.main }, set: { [epoch = router.detailEpoch] value, transaction in
                guard router.wide, router.detailEpoch == epoch, router.main != value else { return }
                withTransaction(transaction) { router.main = value }
            })) {
                TGWidePlaceholder(store: store, modern: modern)
                    .navigationDestination(for: TGRoute.self, destination: destination)
            }
            .id(router.detailEpoch)
            .tgNavigation(router, detail: true)
        }
        .overlay {
            if !TGMac.running && windows.layout != "single" {
                TGPaneTransfer(owner: store.locked ? nil : store.account, backdrop: theme.background,
                               route: (router.wide ? router.main : router.path).last) { [wide = router.wide] width in
                    wide != (router.sectionAllowsSplit && canBeWide(width) && !coversAll(width))
                }
                .ignoresSafeArea()
                .allowsHitTesting(false)
                .accessibilityHidden(true)
            }
        }
        .environment(\.tgChatProfileSpace, router.wide ? nil : chatProfileSpace)
        .environment(\.tgChatProfileIDs, Set((router.wide ? router.main : router.path).compactMap { route -> Int64? in
            guard case .profile(let chat, true) = route else { return nil }
            return chat.id
        }))
        .environment(\.tgComposerFocus, router.composerFocus)
        .task(id: menuRevision) { await loadMenuArtwork() }
        .background {
            TGWindowAnchor(owner: origin).frame(width: 0, height: 0)
            TGHomeKeys(store: store, router: router, tabs: tabs, compose: compose, origin: origin)
        }
        .onChange(of: router.tab, initial: true) { _, tab in
            if !visited.contains(tab) { visited.append(tab) }
        }
        .onChange(of: router.tab) {
            // 5.1: the list stays alive under another tab: its typing and selection end with it, or the keyboard
            // and the hidden bar would follow into the other tab.
            _ = TGFirstResponder.endTyping(in: origin.window)
            if !store.chats.selection.isEmpty { store.chats.selection.removeAll() }
        }
        // Another account (or none): the tabs kept from the last one go, so none shows its screens.
        .onChange(of: store.account) { visited = [router.tab] }
        .onGeometryChange(for: CGFloat.self) { $0.size.width } action: { width in
            guard width.isFinite, width > 0, width != measured.width else { return }
            let before = (canBeWide(ownWidth), coversAll(ownWidth))
            measured.width = width
            if before != (canBeWide(width), coversAll(width)) || widthRevision == 0 { widthRevision &+= 1 }
        }
        .onChange(of: theme.presentation.splitSections, initial: true) { _, csv in router.configure(store, sections: csv) }
        .onChange(of: store.revision) { router.discardSuspended() }
        .onChange(of: windows.layout) { _, layout in if layout == "single" { router.discardSuspended() } }
        .onChange(of: canBeWide, initial: true) { _, wide in router.update(wide: wide, coversAll: coversAll) }
        .onChange(of: coversAll) { _, covers in router.update(wide: canBeWide, coversAll: covers) }
        .onChange(of: tabs, initial: true) { _, tabs in router.tabs = tabs }
        .sheet(isPresented: $editingFolders) { TGFoldersScreen(store: store, modern: modern) }
        .onChange(of: store.account) { _, _ in editingFolders = false }
        .background { TGKeyboardAnchor(host: keyboardHost) }
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillChangeFrameNotification)) { note in
            // Docking can change without another show/hide pair. A floating
            // keyboard or the hardware shortcut strip leaves the tabs usable.
            let up: Bool
            if let (frame, window) = keyboardHost.frame(note) {
                up = frame.height > 120 && TGKeyboardFootprint.docked(frame, in: window.bounds)
            } else { up = false }
            if keyboard != up { keyboard = up }
        }
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillHideNotification)) { _ in
            if keyboard { keyboard = false }
        }
    }
}

/// 4.3 (point 16): a screen that is going away no longer takes touches. iOS keeps the contact card under the finger
/// until its zoom back has finished, so quick taps after starting to push it away still landed on it: from the
/// moment it starts to leave (the system tells its controller), the card lets them through; if the gesture is
/// abandoned and the card stays, it takes them again.
@available(iOS 17.0, *)
struct TGLeavingStopsTouches: ViewModifier {
    @State private var leaving = false

    func body(content: Content) -> some View {
        content
            .allowsHitTesting(!leaving)
            .background(TGLeavingWatch { leaving = $0 }.frame(width: 0, height: 0).accessibilityHidden(true))
    }
}

/// A controller inside the screen's own: the system forwards it the screen's appearing and disappearing.
private struct TGLeavingWatch: UIViewControllerRepresentable {
    let changed: (Bool) -> Void

    final class Watch: UIViewController {
        var changed: (Bool) -> Void = { _ in }

        override func viewWillAppear(_ animated: Bool) {
            super.viewWillAppear(animated)
            changed(false)
        }

        override func viewWillDisappear(_ animated: Bool) {
            super.viewWillDisappear(animated)
            changed(true)
            transitionCoordinator?.animate(alongsideTransition: nil) { [weak self] context in
                if context.isCancelled { self?.changed(false) }
            }
        }
    }

    func makeUIViewController(context: Context) -> Watch {
        let watch = Watch()
        watch.view.isUserInteractionEnabled = false
        watch.changed = changed
        return watch
    }

    func updateUIViewController(_ watch: Watch, context: Context) { watch.changed = changed }
}

/// 5.0: the last photo of each account this session, so the «Settings» tab shows it at once on the next home
/// (another design, an account switched back) instead of the gear until it loads again.
@MainActor enum TGAccountPhotos {
    static var last: [String: UIImage] = [:]
}

/// 4.0.1: Moderno's contact card opens from where it is touched: the row (its photo) marks itself before it opens
/// the card, which zooms out of it (iOS 18) and back into it when it closes.
struct TGHero: Equatable {
    let space: Namespace.ID
    let mark: (Int64) -> Void

    /// 5.0: the same namespace is the same hero. `mark` is a new closure on every redraw of the home, and every
    /// Moderno row reads this value: without this they were all redrawn with it.
    static func == (lhs: TGHero, rhs: TGHero) -> Bool { lhs.space == rhs.space }
}

@available(iOS 17.0, *)
extension View {
    /// The photo or row a contact card may zoom from.
    @ViewBuilder
    func tgHeroSource(_ hero: TGHero?, _ id: Int64) -> some View {
        if let hero { tgZoomSource(id, in: hero.space, true) } else { self }
    }
}

/// 5.0: a tab held down in Clásico opens its sheet (`.sheet(item:)`).
extension TGTab: Identifiable { var id: String { rawValue } }

/// 5.0: one action of a tab held down, for either design's menu.
struct TGTabAction {
    let title: String
    let symbol: String?
    var on = false
    var danger = false
    var note: String?
    var photo: UIImage?
    let run: @MainActor () -> Void

    init(_ title: String, _ symbol: String?, on: Bool = false, danger: Bool = false, note: String? = nil, photo: UIImage? = nil,
         run: @escaping @MainActor () -> Void) {
        self.title = title; self.symbol = symbol; self.on = on; self.danger = danger; self.note = note; self.photo = photo; self.run = run
    }
}

/// 4.0.1: the bottom tabs. Moderno: a floating bar of Liquid Glass (a material before iOS 26), as Telegram's on
/// iOS 26, with the chosen tab on a lighter pill and, 4.0.2, the drop that follows a held finger along it. Clásico: a terminal line, «[Chats]  Contactos  Ajustes».
@available(iOS 17.0, *)
struct TGTabBar: View {
    @ObservedObject var store: TGStore
    let tabs: [TGTab]
    let chosen: TGTab
    let unread: Int
    let modern: Bool
    /// 5.0: what a tab held down offers (Clásico shows it in its own sheet).
    var actions: (TGTab) -> [[TGTabAction]] = { _ in [] }
    var search: () -> Void = {}
    let choose: (TGTab) -> Void
    @State private var avatar: UIImage?
    private var showLabels: Bool { theme.presentation.tabStyle != "custom" || store.listOptions.tabLabels }
    private var accent: AnyShapeStyle {
        if theme.presentation.tabStyle == "custom", let color = store.listOptions.tabColor {
            return theme.swatch("p:tab_color", color)
        }
        return theme.accentFill(theme.strong)
    }
    @Environment(\.tgTheme) private var theme
    @Environment(\.layoutDirection) private var direction
    @State private var held: TGTab?
    /// 5.1: the chosen action, run once the sheet has really gone. On the next turn of the run loop the sheet was
    /// still sliding away, so a sheet the action opened («Editar carpetas») was refused and could not open again.
    @State private var picked: TGAfterMenu?

    var body: some View {
        HStack(spacing: 8) {
            if modern || theme.presentation.tabStyle == "telegram" {
                modernBar.task(id: store.account) {
                    avatar = nil
                    let image = await tgAccountAvatarImage(store)
                    if !Task.isCancelled { avatar = image }
                }
            } else {
                classicWithMenu
            }
            if store.listOptions.tabSearch {
                Button(action: search) {
                    Image(systemName: "magnifyingglass").font(.system(size: 21, weight: .medium))
                        .foregroundStyle(theme.textStyle).frame(width: 56, height: 56).contentShape(Circle())
                }
                .buttonStyle(.plain)
                .tgGlass(theme, in: Circle())
                .accessibilityLabel(store.t("Buscar"))
            }
        }
        .padding(.horizontal, store.listOptions.tabSearch ? 12 : 0)
    }

    private var classicWithMenu: some View {
        classicBar
                .sheet(item: $held, onDismiss: {
                    let action = picked
                    picked = nil
                    action?.run()
                }) { tab in
                    TGSheet(title: store.t(tab.label)) {
                        let sections = actions(tab)
                        ForEach(sections.indices, id: \.self) { index in
                            if index > 0 { Rectangle().fill(theme.line).frame(height: 1).padding(.vertical, theme.emLength(0.3)) }
                            ForEach(sections[index].indices, id: \.self) { row in
                                let item = sections[index][row]
                                HStack(spacing: 6) {
                                    if let photo = item.photo { Image(uiImage: photo).accessibilityHidden(true) }
                                    TGSheetItem((item.on ? "✓ " : "") + item.title + (item.note.map { " (\($0))" } ?? ""),
                                            danger: item.danger) {
                                    // The sheet goes first, so what the action opens is not hidden under it.
                                    picked = TGAfterMenu(run: item.run)
                                    held = nil
                                }
                                    .accessibilityAddTraits(item.on ? .isSelected : [])
                                }
                            }
                        }
                        TGSheetItem(store.t("Cancelar")) { held = nil }
                    }
                }
    }

    private func count(_ tab: TGTab) -> String? {
        guard tab == .chats, unread > 0 else { return nil }
        return unread > 99 ? "99+" : String(unread)
    }

    @ViewBuilder private func counter(_ count: String, modern: Bool) -> some View {
        let shape = theme.presentation.tabBadgeShape
        let fill = theme.tabBadgeFill(modern: modern)
        let digits = Text(count)
            .font(modern ? .system(size: 11, weight: .bold) : theme.ems(0.6, bold: true))
            .foregroundStyle(theme.tabBadgeInk)
            .lineLimit(1)
        switch shape {
        case .number:
            digits.fixedSize()
        case .auto where !modern:
            digits.padding(.horizontal, 3).background(fill).fixedSize()
        case .auto, .capsule:
            digits.padding(.horizontal, 5).frame(minWidth: 17, minHeight: 17)
                .background(fill, in: Capsule()).fixedSize()
        case .square, .rounded:
            let side: CGFloat = count.count > 2 ? 22 : 18
            digits.minimumScaleFactor(0.55).padding(.horizontal, 1)
                .frame(width: side, height: side)
                .background(fill, in: RoundedRectangle(cornerRadius: shape == .rounded ? 5 : 0, style: .continuous))
        }
    }

    private func tap(_ tab: TGTab) {
        TGHaptics.tap()
        // 5.0: the screens change at once, as the system's tab bars do; only the bar's own marker moves (its
        // `.animation(value: chosen)`). Cross-fading two whole screens with a spring dropped frames.
        choose(tab)
    }

    private func open(_ tab: TGTab) {
        guard !actions(tab).isEmpty else { return }
        TGHaptics.tap()
        held = tab
    }

    /// 4.0.2: where the finger is while it drags the drop along the bar, and the tab under it.
    @State private var finger: CGFloat?
    @State private var over: TGTab?
    // UIKit can cancel either recognizer without delivering onEnded. Track
    // both so lifting a stationary hold into a slide keeps the same lens.
    @GestureState private var sliding = false
    @GestureState private var holding = false
    @Environment(\.scenePhase) private var tabPhase
    @State private var interrupted = false
    /// 5.0.1: where a hold began and when, to tell a still hold (the tab's actions) from a slide.
    @State private var pressed: (tab: TGTab?, at: Date)?

    /// 5.1: the tabs from left to right as drawn. The bar measures the finger and places the pill and the lens in
    /// left-to-right points, so in Arabic, Hebrew or Persian it is laid out left to right with the tabs reversed;
    /// mirrored by SwiftUI instead, the drop slid the opposite way to the finger and letting go chose the wrong tab.
    private var ordered: [TGTab] { direction == .rightToLeft ? tabs.reversed() : tabs }

    /// The tab under `x`, from the bar's left edge.
    private func tab(at x: CGFloat, _ width: CGFloat) -> TGTab {
        let ordered = ordered
        guard ordered.count > 1, width.isFinite, width >= 1, x.isFinite else { return ordered.first ?? chosen }
        let slot = width / CGFloat(ordered.count)
        let index = min(Int(min(max(x, 0), width) / slot), ordered.count - 1)
        return ordered[index]
    }

    /// As iOS 26's own bar: hold and slide along it, and a drop of glass follows the finger over the tabs,
    /// ticking at each; letting go chooses the one under it. A tap still chooses at once.
    private func slide(_ width: CGFloat) -> some Gesture {
        DragGesture(minimumDistance: theme.presentation.gestures.drag(6), coordinateSpace: .named("tgTabBar"))
            .updating($sliding) { _, active, _ in active = true }
            .onChanged { value in follow(value.location.x, width) }
            .onEnded { _ in letGo() }
    }

    /// 4.0.2: holding a tab still (a quarter of a second) lifts the drop at once, without waiting for the finger to move.
    private func hold(_ width: CGFloat) -> some Gesture {
        LongPressGesture(minimumDuration: theme.presentation.gestures.tabHold.lift)
            .sequenced(before: DragGesture(minimumDistance: 0, coordinateSpace: .named("tgTabBar")))
            .updating($holding) { _, active, _ in active = true }
            .onChanged { value in
                if case .second(true, let drag) = value, !interrupted {
                    if pressed == nil, let drag {
                        pressed = (tab(at: min(max(drag.startLocation.x, 0), width), width), Date())
                    }
                    if let drag { follow(drag.location.x, width) }
                }
            }
            .onEnded { _ in letGo() }
    }

    private func cancelTabGesture(_ blockUntilLift: Bool) {
        interrupted = blockUntilLift && (sliding || holding)
        finger = nil
        over = nil
        pressed = nil
    }

    private func follow(_ location: CGFloat, _ width: CGFloat) {
        guard !interrupted, tabPhase == .active, !store.locked, !tabs.isEmpty,
              location.isFinite, width.isFinite, width >= 1 else { cancelTabGesture(true); return }
        let x = min(max(location, 0), width)
        let now = tab(at: x, width)
        if finger == nil { withAnimation(theme.spring) { finger = x } } else { finger = x }
        if now != over { over = now; TGHaptics.select() }
    }

    private func letGo() {
        // The drag and hold recognizers may finish in different callbacks.
        // Only their joint release may rearm a gesture that was interrupted.
        guard !interrupted else { return }
        guard tabPhase == .active, !store.locked,
              let picked = over, tabs.contains(picked) else { cancelTabGesture(false); return }
        let press = pressed
        pressed = nil
        withAnimation(theme.spring) {
            finger = nil
            over = nil
        }
        // 5.0.1: held still on one tab (over half a second in all), it offers the tab's actions, as Clásico and
        // iOS 26's own bar do; iOS 17 to 25 had no way to reach them. A slide to another tab still chooses it.
        if let press, let start = press.tab, picked == start, Date().timeIntervalSince(press.at) >= theme.presentation.gestures.tabHold.menu,
           !actions(start).isEmpty {
            open(start)
            return
        }
        if picked != chosen { choose(picked) }
    }

    private var modernBar: some View {
        GeometryReader { geo in
            let width = geo.size.width
            let slot = width / CGFloat(max(tabs.count, 1))
            let rest = CGFloat(ordered.firstIndex(of: chosen) ?? 0) * slot + slot / 2
            let lit = over ?? chosen
            ZStack(alignment: .leading) {
                if finger == nil {
                    drop(dragging: false)
                        .frame(width: slot, height: geo.size.height)
                        .offset(x: rest - slot / 2)
                        .allowsHitTesting(false)
                }
                HStack(spacing: 0) {
                    ForEach(ordered, id: \.self) { tab in
                        item(tab, lit: tab == lit, selected: tab == chosen).environment(\.layoutDirection, direction)
                    }
                }
            }
            .coordinateSpace(name: "tgTabBar")
            .highPriorityGesture(slide(width))
            .simultaneousGesture(hold(width))
            .onChange(of: width) { _, _ in cancelTabGesture(true) }
            // 4.0.2: the held drop is a lens over the bar, larger than it, as the system's own glass:
            // it stands out above, below and at the ends instead of staying inside the bar.
            .overlay(alignment: .leading) {
                if let finger {
                    let lens = CGSize(width: min(slot * 1.45, width * 0.6), height: geo.size.height * 1.55)
                    drop(dragging: true)
                        .frame(width: lens.width, height: lens.height)
                        .offset(x: min(max(finger - lens.width / 2, -14), width - lens.width + 14))
                        .allowsHitTesting(false)
                        .transition(.scale(scale: 0.7).combined(with: .opacity))
                }
            }
            .environment(\.layoutDirection, .leftToRight)
        }
        .onChange(of: sliding || holding) { _, active in
            if !active { cancelTabGesture(false) }
        }
        .onChange(of: ordered) { _, _ in cancelTabGesture(true) }
        .onChange(of: store.account) { _, _ in cancelTabGesture(true); held = nil }
        .onChange(of: store.locked) { _, _ in cancelTabGesture(true); held = nil }
        .onChange(of: tabPhase) { _, phase in if phase != .active { cancelTabGesture(true) } }
        .onDisappear { cancelTabGesture(false) }
        .animation(theme.spring, value: chosen)
        .frame(height: 50)
        .padding(4)
        .confirmationDialog(held.map { store.t($0.label) } ?? "", isPresented: Binding(get: { held != nil },
                                                                                      set: { if !$0 { held = nil } }),
                            titleVisibility: .visible, presenting: held) { tab in
            ForEach(Array(actions(tab).joined().enumerated()), id: \.offset) { _, action in
                Button(role: action.danger ? .destructive : nil) { action.run() } label: {
                    if let image = action.photo {
                        Label { Text((action.on ? "✓ " : "") + action.title) } icon: { Image(uiImage: image) }
                    } else { Text((action.on ? "✓ " : "") + action.title) }
                }
            }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
        .tgGlass(theme, in: Capsule())
        .padding(.horizontal, store.listOptions.tabSearch ? 0 : (tabs.count > 4 ? 12 : 24))
        .padding(.bottom, 2)
    }

    /// The pill under the chosen tab; while dragged, a lens of clear glass a little larger than the bar.
    @ViewBuilder
    private func drop(dragging: Bool) -> some View {
        if dragging {
            if #available(iOS 26.0, *) {
                Capsule().fill(.clear).glassEffect(.clear.interactive(), in: Capsule())
                    .shadow(color: .black.opacity(0.15), radius: 10, y: 3)
            } else {
                Capsule().fill(.thinMaterial)
                    .overlay(Capsule().stroke(theme.line.opacity(0.5), lineWidth: 0.5))
                    .shadow(color: .black.opacity(0.18), radius: 10, y: 3)
            }
        } else {
            Capsule().fill(theme.text.opacity(0.1))
        }
    }

    private func item(_ tab: TGTab, lit: Bool, selected: Bool) -> some View {
        Button { tap(tab) } label: {
            VStack(spacing: 2) {
                Group {
                    if tab == .settings, let avatar, !store.locked {
                        Image(uiImage: avatar).resizable().scaledToFit()
                    } else {
                        Image(systemName: tab.symbol).symbolVariant(lit ? .fill : .none)
                    }
                }
                    .font(.system(size: 19, weight: .medium))
                    .frame(height: 24)
                    .overlay(alignment: .topTrailing) {
                        if let count = count(tab) {
                            counter(count, modern: true)
                                .offset(x: direction == .rightToLeft ? -12 : 12, y: -6)
                        }
                    }
                if showLabels {
                    Text(store.t(tab.label)).font(.system(size: 10, weight: .semibold)).lineLimit(1).minimumScaleFactor(0.7)
                }
            }
            .foregroundStyle(lit ? accent : theme.textStyle)
            .scaleEffect(finger != nil && lit ? 1.08 : 1)
            .frame(maxWidth: .infinity, minHeight: 50)
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .tgSecondaryClick { open(tab) }
        .accessibilityLabel(store.t(tab.label))
        .accessibilityValue(count(tab) ?? "")
        .accessibilityAddTraits(selected ? .isSelected : [])
        .accessibilityAction(named: store.t("More options")) { open(tab) }
    }

    /// 4.1: Clásico's bar, cleaner and aligned: every tab the same width, its symbol over its name, the chosen one
    /// marked by a line above it and in the strong colour; the unread count in a small box by the symbol, as the
    /// list's own counts. Nothing changes width when the tab changes, so the names never move.
    private var classicBar: some View {
        HStack(spacing: 0) {
            ForEach(tabs, id: \.self) { tab in classicItem(tab, selected: tab == chosen) }
        }
        .animation(theme.spring, value: chosen)
        .padding(.horizontal, 6)
        .padding(.top, 6)
        .padding(.bottom, 4)
        .background(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
        .overlay(alignment: .top) { Rectangle().fill(theme.line).frame(height: 1) }
    }

    private func classicItem(_ tab: TGTab, selected: Bool) -> some View {
        VStack(spacing: 5) {
                Image(systemName: tab.symbol)
                    .font(.system(size: 19, weight: selected ? .semibold : .light))
                    .frame(height: 24)
                    .overlay(alignment: .topTrailing) {
                        if let count = count(tab) {
                            counter(count, modern: false)
                                .offset(x: direction == .rightToLeft ? -14 : 14, y: -4)
                        }
                    }
                if showLabels {
                    Text(store.t(tab.label))
                        .font(theme.ems(0.68, bold: selected))
                        .lineLimit(1)
                        .minimumScaleFactor(0.75)
                }
            }
            .foregroundStyle(selected ? accent : theme.secondaryStyle)
            .frame(maxWidth: .infinity, minHeight: 50)
            .overlay(alignment: .top) {
                Rectangle().fill(selected ? accent : AnyShapeStyle(Color.clear)).frame(height: 2).padding(.horizontal, 12).offset(y: -6)
            }
            .contentShape(Rectangle())
        // 5.0: a tap chooses the tab; held, it opens the tab's actions, as Moderno's bar does.
        .onTapGesture { tap(tab) }
        .onLongPressGesture(minimumDuration: theme.presentation.gestures.hold(0.4)) { open(tab) }
        .tgSecondaryClick { open(tab) }
        .accessibilityElement(children: .ignore)
        .accessibilityAddTraits(.isButton)
        .accessibilityAction { tap(tab) }
        .accessibilityAction(named: store.t("More options")) { open(tab) }
        .accessibilityLabel(store.t(tab.label))
        .accessibilityValue(count(tab) ?? "")
        .accessibilityAddTraits(selected ? .isSelected : [])
    }
}

@available(iOS 17.0, *)
extension View {
    /// The navigation bar of Moderno's screens: the palette's colour or the material; with «Modo transparente» none
    /// on iOS 26, where its title and buttons float as islands of Liquid Glass (the material before it).
    @ViewBuilder
    func tgBarBackground(_ theme: TGTheme, chatGradient: Bool = false) -> some View {
        if chatGradient { toolbarBackground(.hidden, for: .navigationBar) }
        else if theme.glassBars {
            if #available(iOS 26.0, *) { toolbarBackground(.hidden, for: .navigationBar) }
            else { toolbarBackground(.ultraThinMaterial, for: .navigationBar) }
        } else {
            toolbarBackground(theme.barFill, for: .navigationBar)
        }
    }

    /// 4.0.2: with «Modo transparente» and «Translúcido», the chat's name on a pill of glass; as it was without them.
    @ViewBuilder
    func tgGlassPill(_ theme: TGTheme) -> some View {
        if theme.glassChat { padding(.leading, 5).padding(.trailing, 14).padding(.vertical, 4).tgGlass(theme, in: Capsule()) }
        else { self }
    }

    /// 4.0.2: with «Modo transparente» and «Translúcido», a bar under the navigation one (the pinned messages) as a
    /// floating island of glass.
    @ViewBuilder
    func tgGlassIsland(_ theme: TGTheme) -> some View {
        if theme.glassChat {
            tgGlass(theme, in: RoundedRectangle(cornerRadius: 20, style: .continuous)).padding(.horizontal, 12).padding(.top, 4)
        } else { self }
    }

    /// 4.0.2: with «Modo transparente» and «Translúcido», a round button of glass.
    @ViewBuilder
    func tgGlassCircle(_ theme: TGTheme) -> some View {
        if theme.glassChat { tgGlass(theme, in: Circle()) } else { self }
    }

    /// 4.0.2: with «Modo transparente» and «Translúcido» on iOS 26, no blurred band under the bar: the messages reach the top and
    /// only its islands of glass float over them.
    @ViewBuilder
    func tgNoTopBlur(_ theme: TGTheme) -> some View {
        tgCustomEdge(theme.glassChat || theme.presentation.chatTopGradient)
    }

    /// A field or bar of Moderno: on `fill`, or an island of glass with «Modo transparente».
    @ViewBuilder
    func tgIsland<S: Shape>(_ theme: TGTheme, fill: AnyShapeStyle, in shape: S) -> some View {
        if theme.glassBars { tgGlass(theme, in: shape) } else { background(fill, in: shape) }
    }

    /// 4.0.1: Liquid Glass on iOS 26 (it follows Reduce Transparency itself), the system's material before it.
    @ViewBuilder
    func tgGlass<S: Shape>(_ theme: TGTheme, in shape: S) -> some View {
        if #available(iOS 26.0, *) {
            glassEffect(.regular.interactive(), in: shape)
        } else {
            background(.regularMaterial, in: shape)
                .overlay(shape.stroke(theme.line.opacity(0.4), lineWidth: 0.5))
                .shadow(color: .black.opacity(0.12), radius: 12, y: 4)
        }
    }
}

/// 5.1: what keeps a pane of the split inside its width while letting it draw above and below its frame, into the
/// screen's top and bottom safe areas, as the system's bars and the panels that reach the edge do.
/// 5.1.1: with «Bandas de margen» it also cuts at the top and/or the bottom of the safe area, which leaves the black
/// bands of 5.1's first builds there, now only when chosen.
struct TGSidesClip: Shape {
    var top = false, bottom = false
    var sideInsets = EdgeInsets()

    @available(iOS 17.0, *)
    var layoutDirectionBehavior: LayoutDirectionBehavior { .mirrors }

    func includingSides(_ insets: EdgeInsets) -> Self {
        var copy = self
        copy.sideInsets = insets
        return copy
    }

    func path(in rect: CGRect) -> Path {
        let room = max(rect.height, 4000)
        let minY = top ? rect.minY : rect.minY - room
        let maxY = bottom ? rect.maxY : rect.maxY + room
        let left = max(0, sideInsets.leading), right = max(0, sideInsets.trailing)
        return Path(CGRect(x: rect.minX - left, y: minY, width: rect.width + left + right, height: maxY - minY))
    }
}

/// 5.1.1: a width read by a view without redrawing it each time it changes (TGHomeStacks).
@MainActor
final class TGMeasuredWidth {
    var width: CGFloat = 0
}

/// SwiftUI resets the transient drag on cancellation, including when a
/// rotation removes the divider. Only an ended gesture persists a width.
struct TGDividerDrag {
    let start: CGFloat
    var width: CGFloat

    static func fit(_ value: CGFloat, total: CGFloat, grip: CGFloat) -> CGFloat {
        let next = max(0, min(total - grip, value))
        return next < 80 ? 0 : next
    }

    static func adjusted(_ width: CGFloat, increment: Bool, total: CGFloat, grip: CGFloat) -> Double {
        // A 60 pt step alone cannot cross the hidden range [0, 80).
        let next = increment ? max(80, width + 60) : width - 60
        return max(1, Double(fit(next, total: total, grip: grip).rounded()))
    }
}

/// The list's side, the divider and the conversation's side (`#app.wide`).
@available(iOS 17.0, *)
struct TGWideSplit<Side: View, Main: View>: View {
    @ObservedObject var store: TGStore
    @ObservedObject var windows: TGWindows
    let modern: Bool
    /// 5.1: false: one column, the side alone over the whole width (the same view, so it keeps its state).
    var wide = true
    @ViewBuilder let side: () -> Side
    @ViewBuilder let main: () -> Main
    @Environment(\.tgTheme) private var theme
    @Environment(\.layoutDirection) private var direction
    @Environment(\.displayScale) private var displayScale
    /// The width while the divider is dragged.
    @GestureState private var drag: TGDividerDrag?
    private var dragging: CGFloat? { drag?.width }

    private var swapped: Bool { wide && theme.presentation.swapPanels }
    private var sideOnRight: Bool { (direction == .rightToLeft) != swapped }

    /// What the divider takes: the web's 7 px bar in Clásico, a hairline with room for a finger in Moderno.
    private var grip: CGFloat { modern ? 14 : 7 }

    /// `.side`'s width: clamp(300px, 34vw, 430px) by default, `side_width` once dragged, nothing when hidden.
    private func base(_ total: CGFloat) -> CGFloat {
        let saved = CGFloat(windows.sideWidth)
        if saved == 1 { return 0 }
        if saved >= 2 { return min(saved, total - grip) }
        let text = windows.textScale
        // 5.1: a third of the width the split has (the window's whole width counted the docked windows' column).
        return min(max(300 * text, total * 0.34), 430 * text, total - grip)
    }

    var body: some View {
        // 5.1.1: the panes are made once per update of the split, outside the reader: made inside it, a window's resize
        // on a Mac (every frame) made both again and redrew the list and the chat whole, not only their layout.
        let sidePane = side(), mainPane = main()
        GeometryReader { geo in
            // The panes reach the screen's edges, as one screen does: the list's bar keeps clear of the
            // camera in landscape by its own safe area, and the chat's by its own on the other side.
            let lead = wide ? (swapped ? geo.safeAreaInsets.trailing : geo.safeAreaInsets.leading) : 0
            let outer = EdgeInsets(top: 0, leading: wide && swapped ? 0 : geo.safeAreaInsets.leading,
                                   bottom: 0, trailing: wide && !swapped ? 0 : geo.safeAreaInsets.trailing)
            let total = geo.size.width
            let width = wide ? max(0, min(dragging ?? base(total), total - grip)) : total
            HStack(spacing: 0) {
                // 5.1: kept while it is dragged shut, at no width: removed, dragging it open again rebuilt the list
                // at the top with its selection gone.
                if width >= 1 || dragging != nil {
                    sidePane
                        .environment(\.layoutDirection, direction)
                        .environment(\.tgListOuterInsets, outer)
                        .frame(width: max(width, 0) + (width >= 1 ? lead : 0))
                        // 5.1: cut at the sides only. `.clipped()` also cut at the foot of the safe area: the system's
                        // tab bar lost its rounded bottom and its labels' descenders, and the composer's panel ended
                        // above the home indicator instead of reaching the screen's edge.
                        // A single pane's native toolbar can draw past the safe rectangle in landscape.
                        // Extend only its mask, never the pane, the two-column divider or its hit targets.
                        .clipShape(TGSidesClip(top: theme.presentation.bandTop, bottom: theme.presentation.bandBottom)
                            .includingSides(wide ? EdgeInsets() : geo.safeAreaInsets))
                        .opacity(width >= 1 ? 1 : 0)
                        .allowsHitTesting(width >= 1)
                        .accessibilityHidden(width < 1)
                        .transition(.move(edge: .leading))
                }
                if wide {
                    if width < 1 && lead > 0 {
                        theme.background.frame(width: lead)
                    }
                    divider(total: total, width: width)
                        .environment(\.layoutDirection, direction)
                    mainPane
                        .environment(\.layoutDirection, direction)
                        .frame(maxWidth: .infinity, maxHeight: .infinity)
                        .clipShape(TGSidesClip(top: theme.presentation.bandTop, bottom: theme.presentation.bandBottom))
                }
            }
            // Only reorder the stack. Neither navigation stack changes identity or text direction.
            .environment(\.layoutDirection, sideOnRight ? .rightToLeft : .leftToRight)
            // 5.0: keyed on the width the person chose (or hiding the list), not on the window's: during a Mac
            // resize, Stage Manager or a rotation every intermediate width was sprung and the column wobbled.
            .animation(dragging == nil ? theme.spring : nil, value: windows.sideWidth)
            // One column keeps the screen's own safe area (the notch of a phone in landscape).
            .ignoresSafeArea(.container, edges: wide ? .horizontal : [])
        }
    }

    private func divider(total: CGFloat, width: CGFloat) -> some View {
        let active = dragging != nil
        return ZStack {
            if modern {
                Rectangle().fill(theme.separator).frame(width: active ? 2 : 1 / max(1, displayScale))
                Capsule().fill(theme.muted).frame(width: 4, height: 40).opacity(active ? 0.9 : 0.35)
            } else {
                Rectangle().fill(active ? theme.text : theme.line).opacity(active ? 1 : 0.35)
            }
        }
        .frame(width: grip)
        .frame(maxHeight: .infinity)
        .contentShape(Rectangle().inset(by: -6))
        .gesture(
            DragGesture(minimumDistance: theme.presentation.gestures.drag(1), coordinateSpace: .global)
                .updating($drag) { value, state, _ in
                    let start = state?.start ?? width
                    let moved = sideOnRight ? -value.translation.width : value.translation.width
                    state = TGDividerDrag(start: start, width: TGDividerDrag.fit(start + moved, total: total, grip: grip))
                }
                .onEnded { value in
                    let moved = sideOnRight ? -value.translation.width : value.translation.width
                    let final = TGDividerDrag.fit((drag?.start ?? base(total)) + moved, total: total, grip: grip)
                    let saved = max(1, Double(final.rounded()))
                    windows.saveSide(width: saved)
                    TGHaptics.tap()
                }
        )
        .tgDoubleTap(theme.presentation.gestures) { windows.saveSide(width: 0) }
        .contextMenu {
            Button { windows.saveSide(width: 0) } label: {
                Label(store.t("Reset panel sizes"), systemImage: "arrow.counterclockwise")
            }
            Button { store.swapPanels() } label: {
                Label(store.t("Swap panels"), systemImage: "arrow.left.arrow.right")
            }
        }
        .accessibilityElement()
        .accessibilityAction(named: Text(store.t("Swap panels"))) { store.swapPanels() }
        .accessibilityLabel(store.t("Reset panel sizes"))
        .accessibilityValue("\(Int(width))")
        .accessibilityAddTraits(.isButton)
        .accessibilityAction { windows.saveSide(width: 0) }
        .accessibilityAdjustableAction { step in
            windows.saveSide(width: TGDividerDrag.adjusted(width, increment: step == .increment, total: total, grip: grip))
        }
    }
}

/// The conversation's side with no chat open: the app's logo, quiet, and «Chats» (`.placeholder`).
@available(iOS 17.0, *)
struct TGWidePlaceholder: View {
    @ObservedObject var store: TGStore
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(spacing: theme.emLength(1)) {
            TGLogo(store: store).frame(maxWidth: 300).opacity(0.55)
            Text(store.t("Chats"))
                .font(modern ? theme.font(.subheadline) : theme.ems(1))
                .foregroundStyle(theme.muted)
        }
        .padding(theme.emLength(2))
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(theme.backgroundStyle)
        .toolbar(.hidden, for: .navigationBar)
        .accessibilityElement(children: .combine)
    }
}

/// Phase 4a: who holds a conversation open. When the wide layout regroups its panes (the list grows over
/// everything, the phone turns), the chat's screen shows in its new place while the old one is still
/// there, in either order: the conversation closes only when the last screen showing it goes.
/// 5.1: one conversation serves every chat screen. A back swipe from chat B (opened from chat A) makes A appear while
/// B is still on screen: A opening at once turned B into a spinner, and a cancelled swipe left B stuck on it. A screen
/// that comes back under a newer one of another chat now waits until that one has gone (a finished pop), and gives up
/// if it goes first (a cancelled swipe), so B keeps its messages throughout.
@available(iOS 17.0, *)
struct TGConversationHold: ViewModifier {
    let conversation: TGConversation
    /// What the screen shows (a chat, a topic, a post's comments): screens of other things do not count.
    let target: String
    let covered: Bool
    let open: (TGHoldLife) -> Void
    let close: () -> Void
    @Environment(\.tgComposerFocus) private var layout
    @State private var appearanceLayout: Int?
    @State private var id = UUID()
    /// 5.1: when this screen first appeared; a later one stands above it in its stack.
    @State private var order: Int?
    /// 5.1: lives as long as the screen does. A covered screen (its profile or a viewer over it) waits to be shown
    /// again; if its stack is replaced meanwhile it never is, and the conversation stayed open with nothing showing it.
    @State private var life = TGHoldLife()

    @MainActor private static var holders: [String: Set<UUID>] = [:]

    /// 5.1: the screens on screen now, by holder: their conversation, what they show and when they first appeared.
    private struct Shown {
        let conversation: ObjectIdentifier
        let target: String
        let order: Int
    }
    @MainActor private static var shown: [UUID: Shown] = [:]
    /// 5.1: the openings of screens waiting for a newer screen of another chat to go.
    @MainActor private static var waiting: [UUID: () -> Void] = [:]
    @MainActor private static var appeared = 0

    private var key: String { "\(ObjectIdentifier(conversation).hashValue)/\(target)" }

    /// A newer screen of the same conversation, showing something else, is still there.
    @MainActor private static func beneath(_ id: UUID) -> Bool {
        guard let mine = shown[id] else { return false }
        return shown.contains { other, entry in
            other != id && entry.conversation == mine.conversation && entry.target != mine.target && entry.order > mine.order
        }
    }

    /// The screens that waited for `conversation`'s newer screens to go open now, the topmost last.
    @MainActor private static func release(_ conversation: ObjectIdentifier) {
        let ready = waiting.keys.compactMap { id -> (UUID, Int)? in
            guard let entry = shown[id], entry.conversation == conversation, !beneath(id) else { return nil }
            return (id, entry.order)
        }
        for (id, _) in ready.sorted(by: { $0.1 < $1.1 }) {
            waiting.removeValue(forKey: id)?()
        }
    }

    func body(content: Content) -> some View {
        content
            .onAppear {
                life.ended = nil
                appearanceLayout = layout?.layoutRevision
                let rank: Int
                if let order { rank = order } else {
                    Self.appeared += 1
                    rank = Self.appeared
                    order = rank
                }
                Self.holders[key, default: []].insert(id)
                Self.shown[id] = Shown(conversation: ObjectIdentifier(conversation), target: target, order: rank)
                let open = { [layout, target, open, life] in
                    guard layout?.allowsTarget?(target) != false else { return }
                    open(life)
                }
                if Self.beneath(id) { Self.waiting[id] = open } else { open() }
            }
            .onDisappear {
                Self.shown[id] = nil
                // A screen that never opened (its back swipe was cancelled) has nothing to close.
                let opened = Self.waiting.removeValue(forKey: id) == nil
                Self.holders[key]?.remove(id)
                if Self.holders[key]?.isEmpty == true { Self.holders[key] = nil }
                if opened, Self.holders[key] == nil {
                    if !covered, let layout, appearanceLayout != layout.layoutRevision {
                        // A split transition can remove the source before the destination
                        // appears. Let the new stack claim this *same* session first.
                        let key = key, session = conversation.readingSession, close = close
                        Task { @MainActor in
                            try? await Task.sleep(for: .milliseconds(350))
                            guard conversation.readingSession == session, Self.holders[key] == nil else { return }
                            close()
                        }
                    } else if !covered { close() } else {
                        // 5.1: covered (its profile or a viewer over it): closed when the screen itself goes.
                        let key = key, close = close
                        life.ended = { if Self.holders[key] == nil { close() } }
                    }
                }
                Self.release(ObjectIdentifier(conversation))
            }
            // 4.1: on a wide iPad, choosing another chat may reuse this screen for it (no new appearance):
            // the hold moves to the new chat and opens it, or the screen stayed on its spinner.
            .onChange(of: target) { old, _ in
                let before = "\(ObjectIdentifier(conversation).hashValue)/\(old)"
                Self.holders[before]?.remove(id)
                if Self.holders[before]?.isEmpty == true { Self.holders[before] = nil }
                Self.holders[key, default: []].insert(id)
                if let entry = Self.shown[id] {
                    Self.shown[id] = Shown(conversation: entry.conversation, target: target, order: entry.order)
                }
                Self.waiting[id] = nil
                life.previewVisit = nil
                if layout?.allowsTarget?(target) != false { open(life) }
                Self.release(ObjectIdentifier(conversation))
            }
    }
}


/// 5.1: turns the «tap the status bar to go to the top» of the scroll views of a hidden tab off, and back on when it
/// is shown again (only those it turned off).
struct TGScrollsToTop: UIViewRepresentable {
    let on: Bool

    func makeUIView(context: Context) -> UIView {
        let view = UIView()
        view.isUserInteractionEnabled = false
        return view
    }

    func updateUIView(_ view: UIView, context: Context) {
        let coordinator = context.coordinator
        guard coordinator.on != on else { return }
        coordinator.on = on
        let on = on
        DispatchQueue.main.async { [weak view] in
            if on {
                for scroll in coordinator.off.allObjects { scroll.scrollsToTop = true }
                coordinator.off.removeAllObjects()
                return
            }
            // The tab's own stack: up to its navigation controller's view, then every scroll view under it.
            var node = view?.superview
            while let current = node, !(current.next is UINavigationController) { node = current.superview }
            guard let root = node else { return }
            var stack: [UIView] = [root], seen = 0
            while let next = stack.popLast(), seen < 4000 {
                seen += 1
                if let scroll = next as? UIScrollView, scroll.scrollsToTop {
                    scroll.scrollsToTop = false
                    coordinator.off.add(scroll)
                }
                stack.append(contentsOf: next.subviews)
            }
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator() }

    final class Coordinator {
        var on: Bool?
        let off = NSHashTable<UIScrollView>.weakObjects()
    }
}

/// 5.1: runs `ended` when the screen that holds it is gone for good (SwiftUI lets go of its state then).
final class TGHoldLife {
    var previewVisit: TGPreviewVisit?
    var ended: (@MainActor () -> Void)?

    deinit {
        guard let ended else { return }
        DispatchQueue.main.async { MainActor.assumeIsolated { ended() } }
    }
}

extension Notification.Name {
    /// 4.0.2: «Actualizar» or a section («added», «for_you») chosen from the held «News» tab.
    static let tgNewsCommand = Notification.Name("tgNewsCommand")
}

/// 4.0.2: the menus of the system's tab bar held down. SwiftUI's and UIKit's context menus lift what is held and dim
/// the screen; Telegram's bar only drops a menu from the tab. So a long press on the bar finds the tab under the
/// finger, puts the bar's own gesture (its lens) down, and opens the menu of a clear button laid over that tab, as a
/// menu button does.
@available(iOS 17.4, *)
struct TGTabBarMenus: UIViewRepresentable {
    @Environment(\.tgTheme) private var theme
    let count: Int
    /// 4.3 (point 20): in the list's column of the two, an iPad would float its tabs at the top (and here they
    /// did not show at all): told it is narrow, the controller puts the iPhone's bar at the column's foot.
    var compact = false
    struct Badge: Equatable {
        let index: Int
        let title: String
        let unread: Int
        let background: Color?
        let text: Color?
    }
    var badge: Badge?
    let menu: (Int) -> UIMenu?

    func makeCoordinator() -> Coordinator { Coordinator() }
    func makeUIView(context: Context) -> Finder {
        let view = Finder()
        view.coordinator = context.coordinator
        view.isUserInteractionEnabled = false
        return view
    }
    func updateUIView(_ view: Finder, context: Context) {
        context.coordinator.count = count
        context.coordinator.menu = menu
        context.coordinator.holdDuration = theme.presentation.gestures.hold(0.45)
        context.coordinator.compact = compact
        context.coordinator.badge = badge
        view.install()
    }

    static func dismantleUIView(_ view: Finder, coordinator: Coordinator) {
        coordinator.clearBadge()
    }

    final class Finder: UIView {
        weak var coordinator: Coordinator?
        override func didMoveToWindow() {
            super.didMoveToWindow()
            install()
        }

        /// Once per bar: the tab view's controller sits under the screen's root (the hosting controller holds it).
        func install() {
            guard let coordinator, window != nil else { return }
            // 5.1: already on a bar still on screen: nothing to look for. Every redraw of the home walked the whole
            // controller tree again.
            if let bar = coordinator.attached, bar.window != nil,
               coordinator.compact == (coordinator.overridden != nil) { return }
            func find(_ controller: UIViewController?) -> UITabBarController? {
                guard let controller else { return nil }
                if let tabs = controller as? UITabBarController { return tabs }
                for child in controller.children { if let found = find(child) { return found } }
                return find(controller.presentedViewController)
            }
            let controller = find(window?.rootViewController)
            // 5.0: reading or changing the controller's trait overrides while SwiftUI updates this view made UIKit
            // abort (seen on iPad and the Mac, when switching accounts updates the bar several times at once). It is
            // done once per controller, on the next turn of the main loop, outside the update.
            if let controller, coordinator.compact, coordinator.overridden !== controller {
                coordinator.overridden = controller
                DispatchQueue.main.async { [weak controller] in
                    guard let controller, !controller.traitOverrides.contains(UITraitHorizontalSizeClass.self) else { return }
                    controller.traitOverrides.horizontalSizeClass = .compact
                }
            }
            // 5.1: back to one column (the same tab view now), the controller gets the window's own width class again.
            if !coordinator.compact, let told = coordinator.overridden {
                coordinator.overridden = nil
                DispatchQueue.main.async { [weak told] in
                    guard let told, told.traitOverrides.contains(UITraitHorizontalSizeClass.self) else { return }
                    told.traitOverrides.remove(UITraitHorizontalSizeClass.self)
                }
            }
            guard let bar = controller?.tabBar else {
                // Not laid out yet: once more in a moment.
                if coordinator.tries < 5 {
                    coordinator.tries += 1
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { [weak self] in self?.install() }
                }
                return
            }
            coordinator.attach(to: bar)
        }
    }

    final class Coordinator: NSObject, UIGestureRecognizerDelegate {
        var count = 0
        var compact = false
        /// The tab controller already told it is narrow (5.0).
        weak var overridden: UITabBarController?
        var menu: (Int) -> UIMenu? = { _ in nil }
        var tries = 0
        private weak var bar: UITabBar?
        var attached: UITabBar? { bar }
        var badge: Badge? {
            didSet { if oldValue != badge { scheduleBadge() } }
        }
        private weak var painted: UITabBarItem?
        private var originalColor: UIColor?
        private var originalNormal: [NSAttributedString.Key: Any]?
        private var originalSelected: [NSAttributedString.Key: Any]?
        private var pendingBadge: Task<Void, Never>?

        func clearBadge() {
            pendingBadge?.cancel()
            pendingBadge = nil
            restoreBadge()
        }

        private func restoreBadge() {
            painted?.badgeColor = originalColor
            painted?.setBadgeTextAttributes(originalNormal, for: .normal)
            painted?.setBadgeTextAttributes(originalSelected, for: .selected)
            painted = nil
        }

        /// SwiftUI owns badgeValue and can replace a tab item as it commits the new order.
        /// Limit the change to that bar's actual Chats item, after the update has finished.
        private func scheduleBadge() {
            pendingBadge?.cancel()
            guard bar != nil, badge != nil || painted != nil else { return }
            pendingBadge = Task { @MainActor [weak self] in
                await Task.yield()
                guard !Task.isCancelled else { return }
                self?.applyBadge()
                try? await Task.sleep(for: .milliseconds(300))
                if !Task.isCancelled { self?.applyBadge() }
            }
        }

        private func applyBadge() {
            guard let badge, let items = bar?.items, items.indices.contains(badge.index),
                  items[badge.index].title == badge.title else {
                restoreBadge()
                return
            }
            let item = items[badge.index]
            if painted !== item {
                restoreBadge()
                painted = item
                originalColor = item.badgeColor
                originalNormal = item.badgeTextAttributes(for: .normal)
                originalSelected = item.badgeTextAttributes(for: .selected)
            }
            item.badgeColor = badge.background.map { UIColor($0) } ?? originalColor
            func ink(_ source: [NSAttributedString.Key: Any]?) -> [NSAttributedString.Key: Any]? {
                guard let text = badge.text else { return source }
                var attributes = source ?? [:]
                attributes[.foregroundColor] = UIColor(text)
                return attributes
            }
            item.setBadgeTextAttributes(ink(originalNormal), for: .normal)
            item.setBadgeTextAttributes(ink(originalSelected), for: .selected)
        }
        private let press = UILongPressGestureRecognizer()
        var holdDuration: Double = 0.45 {
            didSet { if oldValue != holdDuration { press.minimumPressDuration = holdDuration } }
        }
        /// The clear button whose menu opens: a new one each time, because a menu button remembers where it last
        /// opened and would show the next tab's menu over the previous tab.
        private var button: UIButton?

        func attach(to bar: UITabBar) {
            guard self.bar !== bar else { return }
            clearBadge()
            self.bar?.removeGestureRecognizer(press)
            button?.removeFromSuperview()
            button = nil
            self.bar = bar
            scheduleBadge()
            press.minimumPressDuration = holdDuration
            press.allowableMovement = 12
            press.delegate = self
            press.addTarget(self, action: #selector(held(_:)))
            bar.addGestureRecognizer(press)
        }

        func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer,
                               shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool { true }

        /// Every control in the bar stops tracking the touch, and so does every gesture inside it.
        private func release(_ view: UIView) {
            (view as? UIControl)?.cancelTracking(with: nil)
            for other in view.gestureRecognizers ?? [] where other !== press && other.isEnabled {
                other.isEnabled = false
                other.isEnabled = true
            }
            view.subviews.forEach(release)
        }

        /// Held still: a tick, and the bar's own gestures (its lens) let go. The menu opens as the finger lifts: a menu
        /// opened under a finger that then lifts outside it would close again at once.
        @objc private func held(_ press: UILongPressGestureRecognizer) {
            guard let bar else { return }
            switch press.state {
            case .began:
                // As in Telegram, the menu opens while the finger is still down. The bar must not take the finger's
                // lift as a tap first (that would change tabs and close the menu): its own gestures and its tab
                // buttons let go of this touch now.
                guard let (index, frame) = tab(in: bar, at: press.location(in: bar)), let menu = menu(index) else { return }
                for other in bar.gestureRecognizers ?? [] where other !== press {
                    if other.isEnabled { other.isEnabled = false; other.isEnabled = true }
                }
                release(bar)
                UIImpactFeedbackGenerator(style: .medium).impactOccurred()
                open(menu, over: frame, in: bar)
                press.isEnabled = false
                press.isEnabled = true
            default:
                break
            }
        }

        /// The menu of tab `index`, from a clear button laid just above it in the tab view's own view (a menu needs a
        /// controller above it): it opens over the bar, lined up with that tab, never on it.
        private func open(_ menu: UIMenu, over frame: CGRect, in bar: UITabBar) {
            guard let host = bar.superview else { return }
            button?.removeFromSuperview()
            let tab = bar.convert(frame, to: host)
            let button = UIButton(frame: CGRect(x: tab.minX, y: tab.minY - 8 - 44, width: tab.width, height: 44))
            button.showsMenuAsPrimaryAction = true
            // As Telegram's: the menu reads top to bottom whatever side of the tab it opens on.
            button.preferredMenuElementOrder = .fixed
            button.backgroundColor = .clear
            button.isAccessibilityElement = false
            button.menu = menu
            host.addSubview(button)
            host.bringSubviewToFront(button)
            host.layoutIfNeeded()
            self.button = button
            button.performPrimaryAction()
            DispatchQueue.main.async { button.isUserInteractionEnabled = false }
        }

        /// The tab under `point` and its frame in the bar: the bar's tab buttons, left to right, else the bar's
        /// width shared evenly.
        private func tab(in bar: UIView, at point: CGPoint) -> (Int, CGRect)? {
            guard count > 0 else { return nil }
            var frames: [CGRect] = []
            func walk(_ view: UIView) {
                for child in view.subviews {
                    if String(describing: type(of: child)).contains("TabButton") {
                        let frame = child.convert(child.bounds, to: bar)
                        // The bar draws each tab twice (plain and lit under its lens): one per place.
                        if !frames.contains(where: { abs($0.midX - frame.midX) < frame.width / 3 }) { frames.append(frame) }
                    } else {
                        walk(child)
                    }
                }
            }
            walk(bar)
            frames.sort { $0.minX < $1.minX }
            if frames.count == count {
                let index = frames.firstIndex { $0.minX <= point.x && point.x < $0.maxX }
                    ?? frames.indices.min { abs(frames[$0].midX - point.x) < abs(frames[$1].midX - point.x) }!
                return (index, frames[index])
            }
            let width = bar.bounds.width / CGFloat(count)
            let index = min(max(Int(point.x / width), 0), count - 1)
            return (index, CGRect(x: CGFloat(index) * width, y: 0, width: width, height: bar.bounds.height))
        }
    }
}

/// 4.3 (punto 20): the window's top inset (status bar), read from UIKit because the system tab view
/// in the dual view's list column gets none from SwiftUI.
@MainActor func tgWindowTop() -> CGFloat {
    let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
    let windows = scenes.flatMap(\.windows)
    return (windows.first(where: \.isKeyWindow) ?? windows.first)?.safeAreaInsets.top ?? 0
}


/// Key windows are per scene. Keep a weak view in the originating hierarchy
/// so commands can resolve its window at click time, including after a move.
@MainActor final class TGWindowReference {
    weak var view: UIView?
    var window: UIWindow? { view?.window }
}

struct TGWindowAnchor: UIViewRepresentable {
    let owner: TGWindowReference

    func makeUIView(context: Context) -> UIView {
        let view = UIView()
        view.isUserInteractionEnabled = false
        view.accessibilityElementsHidden = true
        return view
    }

    func updateUIView(_ view: UIView, context: Context) { owner.view = view }
}

/// 5.0: the keys a Mac app (and an iPad with a keyboard) answers: Esc and ⌘[ go back, ⌘1… open the tabs in the
/// bar's order and ⌘, opens Settings. 5.1: ⌘F searches the list, ⌘N starts a new chat and ⌥↑ / ⌥↓ open the chat above
/// or below. Invisible buttons, so only their shortcuts count (each has its name, which the list of shortcuts shown
/// while ⌘ is held reads); a sheet over the home takes the keyboard while it is open.
@available(iOS 17.0, *)
private struct TGHomeKeys: View {
    let store: TGStore
    @ObservedObject var router: TGHomeRouter
    let tabs: [TGTab]
    let compose: () -> Void
    let origin: TGWindowReference

    var body: some View {
        ZStack {
            Button(store.t("Volver"), action: escape).keyboardShortcut(.escape, modifiers: [])
            Button(store.t("Volver")) { router.back() }.keyboardShortcut("[", modifiers: .command)
            ForEach(Array(tabs.prefix(9).enumerated()), id: \.element) { index, tab in
                Button(store.t(tab.label)) { router.choose(tab) }
                    .keyboardShortcut(KeyEquivalent(Character(String(index + 1))), modifiers: .command)
            }
            if tabs.contains(.settings) {
                Button(store.t("Ajustes")) { router.choose(.settings) }.keyboardShortcut(",", modifiers: .command)
            }
            Button(store.t("Buscar"), action: search).keyboardShortcut("f", modifiers: .command)
            Button(store.t("Nuevo chat"), action: compose).keyboardShortcut("n", modifiers: .command)
            Button(store.t("Previous")) { router.step(-1, in: rows) }.keyboardShortcut(.upArrow, modifiers: .option)
            Button(store.t("Next")) { router.step(1, in: rows) }.keyboardShortcut(.downArrow, modifiers: .option)
            // 5.1.1: on a Mac also ↑ / ↓ alone while nothing is being typed (a text field keeps its arrows), and
            // ⌃Tab / ⌃⇧Tab, as Telegram for macOS.
            if TGMac.running {
                Button(store.t("Previous")) { router.step(-1, in: rows) }.keyboardShortcut(.upArrow, modifiers: [])
                Button(store.t("Next")) { router.step(1, in: rows) }.keyboardShortcut(.downArrow, modifiers: [])
                Button(store.t("Previous")) { router.step(-1, in: rows) }.keyboardShortcut(.tab, modifiers: [.control, .shift])
                Button(store.t("Next")) { router.step(1, in: rows) }.keyboardShortcut(.tab, modifiers: .control)
            }
        }
        .frame(width: 0, height: 0)
        .opacity(0)
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }

    /// The list's rows as they are shown (folder and search; the archive's when it is the list on screen).
    private var rows: [TGChat] {
        let archive = (router.wide ? router.side : router.path).contains(.archive)
        guard archive || !store.chats.globalFilter.active else { return [] }
        return store.chats.rows(archive: archive, search: archive ? store.chats.archiveQuery : store.chats.query)
    }

    /// 5.1: Esc closes the innermost thing first: the message menu, a selection, the reply or edit bar, the typing
    /// (as everywhere on iPadOS); only then does the screen go back. It closed the chat with any of them open.
    private func escape() {
        if TGMessageMenuHost.closeMenu(in: origin.window) { return }
        let conversation = store.conversation
        if router.shownChat != nil || router.wide && !router.main.isEmpty {
            if conversation.selection != nil { conversation.clearSelection(); return }
            if conversation.editing != nil { conversation.cancelEditing(); return }
            if conversation.replyTo != nil { conversation.reply(nil); return }
        }
        if !store.chats.selection.isEmpty, router.atList || router.wide {
            store.chats.selection.removeAll()
            return
        }
        if TGFirstResponder.endTyping(in: origin.window) { return }
        router.back()
    }

    /// 5.1: ⌘F: the list's search, when the list is what is shown (a chat's own search belongs to the chat).
    private func search() {
        guard router.tab == .chats || !tabs.contains(router.tab) else {
            router.choose(.chats)
            router.searchRequest = router.searchRequest.next()
            return
        }
        if router.wide ? router.side.isEmpty : router.path.isEmpty { router.searchRequest = router.searchRequest.next() }
    }
}

/// 5.1: the models of the tab screens (Settings, Stories, Calls), kept per account. A tab's screen is made again
/// each time it is chosen, and with a model of its own every visit started from «Cargando…» and reloaded it all.
@available(iOS 17.0, *)
@MainActor
enum TGTabModels {
    private struct Key: Hashable {
        let type: ObjectIdentifier
        let store: ObjectIdentifier
    }
    private struct Entry {
        let account: String?
        let revision: Int?
        let model: AnyObject
    }
    private static var kept: [Key: Entry] = [:]

    static func shared<Model: AnyObject>(_ store: TGStore, revision: Int? = nil, make: () -> Model) -> Model {
        let key = Key(type: ObjectIdentifier(Model.self), store: ObjectIdentifier(store))
        if let entry = kept[key], entry.account == store.account, entry.revision == revision,
           let model = entry.model as? Model { return model }
        let model = make()
        kept[key] = Entry(account: store.account, revision: revision, model: model)
        return model
    }

    /// The app lock covers every scene. Opening or retiring a secondary
    /// scene must not separate the main tab's menu from its StateObject.
    static func forget() { kept.removeAll() }

    static func forget(_ store: TGStore) {
        kept = kept.filter { $0.key.store != ObjectIdentifier(store) }
    }
}

/// 5.1: the text field or view being typed in, if any, found through the responder chain.
@MainActor enum TGFirstResponder {
    fileprivate static weak var found: UIResponder?

    /// Ends the typing in progress; false when nothing was being typed.
    static func endTyping(in window: UIWindow?) -> Bool {
        found = nil
        UIApplication.shared.sendAction(#selector(UIResponder.tgReportFirstResponder), to: nil, from: nil, for: nil)
        guard let window, let field = found as? UIView, field.window === window,
              field is UITextField || field is UITextView else { return false }
        return field.resignFirstResponder()
    }
}

extension UIResponder {
    @objc fileprivate func tgReportFirstResponder() { MainActor.assumeIsolated { TGFirstResponder.found = self } }
}

/// 5.1: an invisible button that answers ⌘↩.
@available(iOS 17.0, *)
struct TGSendKey: View {
    let send: () -> Void

    var body: some View {
        Button("", action: send)
            .keyboardShortcut(.return, modifiers: .command)
            .frame(width: 0, height: 0)
            .opacity(0)
            .allowsHitTesting(false)
            .accessibilityHidden(true)
    }
}

/// 5.1.1: TeleGraph running on a Mac (the iPhone and iPad app on Apple silicon, or a Mac Catalyst build). Fixed for the
/// process, so a view that branches on it keeps one structure: nothing changes on an iPhone or an iPad.
enum TGMac {
    static let running = ProcessInfo.processInfo.isiOSAppOnMac || ProcessInfo.processInfo.isMacCatalystApp

    /// Whether stickers, animated emoji and other loops play in a window in this phase. On an iPhone or an iPad only the
    /// background stops them (Control Center or a notification pulled down leave the scene inactive for a moment). On a
    /// Mac a window stays inactive for as long as another app is in front, which is most of the time: there they play
    /// in the window being used only, as Telegram for macOS does, and the app stops drawing 30 times a second for
    /// each one while it sits behind another window.
    static func plays(in phase: ScenePhase) -> Bool { running ? phase == .active : phase != .background }
}

@available(iOS 17.0, *)
extension View {
    /// 5.1.1: lights up under an iPad's pointer. Not on a Mac: there the system draws no pointer effects, and each one
    /// still made every move of the mouse (and every frame of a scroll under a still pointer) hit-test the whole chat.
    @ViewBuilder func tgHoverHighlight() -> some View {
        if TGMac.running { self } else { hoverEffect(.highlight) }
    }

    /// 5.1.1: as `tgHoverHighlight()`, in `shape`.
    @ViewBuilder func tgHoverHighlight<S: Shape>(_ shape: S) -> some View {
        if TGMac.running { self } else { contentShape(.hoverEffect, shape).hoverEffect(.highlight) }
    }

    /// 5.1.1: `changed` runs when the window's scene phase changes, without this view reading it. A whole screen that
    /// read it (the chat, the home, the wallpaper) was made again each time a Mac window gained or lost the focus.
    func tgOnScenePhase(initial: Bool = false, _ changed: @escaping (ScenePhase) -> Void) -> some View {
        background { TGScenePhaseWatch(initial: initial, changed: changed) }
    }
}

/// 5.1.1: reads the scene phase for `tgOnScenePhase`, so only this empty view is made again when it changes.
@available(iOS 17.0, *)
struct TGScenePhaseWatch: View {
    var initial = false
    let changed: (ScenePhase) -> Void
    @Environment(\.scenePhase) private var phase

    var body: some View {
        Color.clear
            .frame(width: 0, height: 0)
            .allowsHitTesting(false)
            .accessibilityHidden(true)
            .onAppear { if initial { changed(phase) } }
            .onChange(of: phase) { _, now in changed(now) }
    }
}

/// 5.1: the tab bar's two animations: the spring for what changes over the root, a quick fade for a push or a pop.
private struct TGBarMotion: ViewModifier {
    let spring: Animation?
    let reduce: Bool
    let wanted: Bool
    let atRoot: Bool

    func body(content: Content) -> some View {
        content
            .animation(spring, value: wanted)
            // Coming back, it waits for the screen going away to be mostly gone, so it never lies on its composer.
            .animation(reduce ? nil : atRoot ? .easeOut(duration: 0.2).delay(0.15) : .easeOut(duration: 0.14), value: atRoot)
    }
}
