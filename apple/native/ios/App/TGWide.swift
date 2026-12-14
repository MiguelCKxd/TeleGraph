// 4.0 phase 4a: iPad, wide windows and a phone in landscape with «Vista: doble». The list stays on
// one side and the conversation opens beside it, as app.js render() does when WIDE() holds:
// - «Vista» (automatic, single or double) and the window's width decide it (TGWindows.wide), live:
//   turning the device, Split View and Stage Manager;
// - the divider between both is dragged and keeps its place in `side_width` (1: the list is hidden;
//   a list that covers nearly all the window opens chats full screen); a double tap puts it back;
// - on one stack (a phone), the same routes go one over another, as before.
import SwiftUI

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

    /// The tabs `store` offers, in Telegram's order with Settings last; none when the option is off.
    @available(iOS 17.0, *) @MainActor
    static func shown(_ store: TGStore, _ theme: TGTheme) -> [TGTab] {
        guard theme.tabBar else { return [] }
        let all: [TGTab] = ([.chats, .contacts] + (store.calls.historyOn ? [.calls] : []) + (store.storiesOn ? [.stories] : [])
            + [.news, .settings]).filter { !store.hiddenTabs.contains($0.rawValue) }
        // A single tab has no bar. Keep its destination available from the list's menu.
        if all.count == 1, all.first != .chats { return [] }
        // 4.0.2: Moderno on iOS 26 uses the system's tab bar, which holds five on an iPhone (a sixth would make «More»):
        // Stories then leaves the bar and opens from the list's menu, as when its tab is off (Miguel's choice).
        if #available(iOS 26.0, *), theme.modern, all.count > systemRoom { return all.filter { $0 != .stories } }
        return all
    }

    /// The tabs the system's bar shows side by side on an iPhone.
    static let systemRoom = 5
}

extension EnvironmentValues {
    /// 4.0.1: the screen is a bottom tab's root: Clásico leaves out its «<».
    @Entry var tgTabRoot = false
    /// 4.0.1: where Moderno's contact card zooms from (none in Clásico, side by side or without animations).
    @Entry var tgHero: TGHero? = nil
}

/// Where the home's screens go: one stack (`path`), or the list's (`side`) and the conversation's (`main`).
@available(iOS 17.0, *)
@MainActor
final class TGHomeRouter: ObservableObject {
    @Published var path: [TGRoute] = [] { didSet { relayoutSoon() } }
    @Published var side: [TGRoute] = []
    @Published var main: [TGRoute] = [] { didSet { relayoutSoon() } }
    @Published private(set) var wide = false
    /// 4.0.1: the bottom tab chosen, and the tabs on offer (none: the list's menu, as in 4.0).
    @Published var tab: TGTab = .chats
    var tabs: [TGTab] = [] { didSet { if !tabs.contains(tab) { tab = home } } }
    // When Chats itself is hidden the system bar must still select an existing tab.
    private var home: TGTab { tabs.first ?? .chats }
    private var canBeWide = false, coversAll = false, pending = false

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
        if wide { side = [] } else { path = [] }
        tab = next
    }

    /// A screen pushed from the list, or `fromMain` from the conversation's side (a chat that a mention opens
    /// goes over the chat, not in its place).
    func go(_ route: TGRoute, fromMain: Bool = false) {
        guard wide else { path.append(route); return }
        if !Self.beside(route) { side.append(route) }
        else if fromMain { main.append(route) }
        else if main != [route] { main = [route] }
    }

    /// In place of what was on screen (a tapped notice, a design that opens Settings again).
    func show(_ route: TGRoute) {
        // 4.0.1: a tab's own screen is that tab; anything else opens over the chats.
        if let shown = tabs.first(where: { $0.route == route }) { choose(shown); return }
        if tab != home { choose(home) }
        guard wide else { if path.last != route { path = [route] }; return }
        if Self.beside(route) { if main.last != route { main = [route] } } else { side = [route] }
    }

    /// A chat from a window, «Nuevo chat» or a form: over the list, or beside it.
    func open(_ chat: TGChat) {
        if tab != home && !wide && path.isEmpty { tab = home }
        guard wide else { if path.last != .chat(chat) { path.append(.chat(chat)) }; return }
        if main.last != .chat(chat) { main = [.chat(chat)] }
    }

    func remove(peer: Int64) {
        path.removeAll { $0.peer == peer }
        side.removeAll { $0.peer == peer }
        main.removeAll { $0.peer == peer }
    }

    func reset() { path = []; side = []; main = []; tab = home }

    /// The list's own pushes (`path.append` in the list views): sorted to its side or beside it.
    var listPath: Binding<[TGRoute]> {
        Binding(get: { self.wide ? self.side : self.path }, set: { next in
            guard self.wide else { self.path = next; return }
            if next.count > self.side.count, Array(next.prefix(self.side.count)) == self.side {
                for route in next.dropFirst(self.side.count) { self.go(route) }
            } else {
                self.side = next.filter { !Self.beside($0) }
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
        let detail = wide ? !main.isEmpty : path.contains(where: Self.beside)
        let next = canBeWide && !(coversAll && detail)
        guard next != wide else { return }
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) {
            if next {
                let split = path.firstIndex(where: Self.beside) ?? path.count
                side = Array(path[..<split])
                main = Array(path[split...])
                path = []
            } else {
                path = side + main
                side = []
                main = []
            }
            wide = next
        }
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
    @ViewBuilder let list: () -> List
    @ViewBuilder let destination: (TGRoute) -> Destination
    @ViewBuilder let floating: () -> Floating
    @Environment(\.tgTheme) private var theme
    @State private var keyboard = false
    @State private var editingFolders = false
    /// 4.0.2: the account's own photo, round, for the «Settings» tab (nil: the gear).
    @State private var myPhoto: UIImage?
    /// 4.0.2: the tab bar's height, so the end of every tab's screen can scroll clear of it.
    @State private var barHeight: CGFloat = 0
    /// 4.0.1: the chat whose card was opened from a row marked with `tgHeroSource`.
    @State private var heroFrom: Int64?
    @Namespace private var heroSpace

    init(store: TGStore, router: TGHomeRouter, modern: Bool, tabs: [TGTab] = [], unread: Int = 0, barHidden: Bool = false,
         @ViewBuilder list: @escaping () -> List,
         @ViewBuilder destination: @escaping (TGRoute) -> Destination, @ViewBuilder floating: @escaping () -> Floating) {
        self.store = store
        self.router = router
        windows = store.windows
        self.modern = modern
        self.tabs = tabs
        self.unread = unread
        self.barHidden = barHidden
        self.list = list
        self.destination = destination
        self.floating = floating
    }

    /// The tab's root: the list, or the screen the tab names (pushed screens still come from `destination`).
    @ViewBuilder private var root: some View {
        Group {
            if let route = router.tab.route, tabs.contains(router.tab) {
                destination(route).environment(\.tgTabRoot, true).id(router.tab)
            } else {
                list()
            }
        }
        // 4.0.2: an inset outside the NavigationStack never reaches its lists and scroll views, so their last row
        // stayed under the bar. The room goes inside, on the tab's screen: content still scrolls under the bar,
        // and at the end it stops above it.
        .safeAreaInset(edge: .bottom, spacing: 0) { Color.clear.frame(height: barSpace).allowsHitTesting(false) }
    }

    /// The room the bar takes over a tab's screen (none while it is hidden).
    private var barSpace: CGFloat { showsBar ? barHeight : 0 }

    /// Moderno, one column and with animations: the card zooms from the row that opened it.
    private var hero: TGHero? {
        guard modern, !router.wide, !theme.reduceMotion else { return nil }
        return TGHero(space: heroSpace) { heroFrom = $0 }
    }

    @ViewBuilder private func screen(_ route: TGRoute) -> some View {
        if case .profile(let chat) = route, let hero, heroFrom == chat.id {
            destination(route).tgZoom(chat.id, in: hero.space, true).modifier(TGLeavingStopsTouches())
        } else {
            destination(route)
        }
    }

    /// Over a tab's root, without the keyboard up: Telegram's bar goes with the first push.
    private var showsBar: Bool {
        // 4.3 (point 20): on two columns too, the system's bar (in the list's column) instead of the old one.
        if #available(iOS 26.0, *), systemTabs { return false }
        return tabs.count > 1 && router.atRoot && !barHidden && !keyboard
    }

    @ViewBuilder private var bar: some View {
        if showsBar {
            TGTabBar(store: store, tabs: tabs, chosen: router.tab, unread: unread, modern: modern) { router.choose($0) }
                .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { barHeight = $0 }
                .transition(.move(edge: .bottom).combined(with: .opacity))
                // 4.1: «Noticias» starts loading in the background, so it is ready when opened.
                .task(id: store.account) {
                    guard #available(iOS 17.0, *), tabs.contains(.news) else { return }
                    try? await Task.sleep(nanoseconds: 1_500_000_000)
                    await TGNews.warm(store)
                }
        }
    }

    /// 4.0.2: Moderno on iOS 26 in one column uses the system's own tab bar (SwiftUI's TabView): its Liquid Glass,
    /// the drop that a held finger carries along it and everything else exactly as in Apple's apps.
    private var systemTabs: Bool { modern && tabs.count > 1 }

    /// 4.3 (point 20): [wide] puts it in the list's column of the two: the column's own path, and the iPhone's bar at
    /// its foot (the column is narrow, but an iPad would otherwise float the tabs at the top).
    @available(iOS 26.0, *)
    private func systemTabView(wide: Bool = false) -> some View {
        TabView(selection: Binding(get: { router.tab }, set: { if $0 != router.tab { TGHaptics.tap(); router.choose($0) } })) {
            ForEach(tabs, id: \.self) { tab in
                Tab(value: tab) {
                    // Only the open tab holds the path: the others stay at their root.
                    NavigationStack(path: tab == router.tab ? (wide ? $router.side : $router.path) : .constant([])) {
                        tabRoot(tab)
                            .toolbar(barHidden || !router.atRoot ? .hidden : .visible, for: .tabBar)
                            .navigationDestination(for: TGRoute.self) { route in
                                // Telegram's bar goes with the first push.
                                Group { if wide { destination(route) } else { screen(route) } }
                                    .toolbar(.hidden, for: .tabBar)
                            }
                    }
                    .environment(\.tgHero, wide ? nil : hero)
                    .environment(\.tgNavigate) { router.go($0) }
                    .overlay { if tab == .chats { floating() } }
                } label: {
                    // 4.0.2: «Settings» shows the account's own photo, as Telegram's bar.
                    if tab == .settings, let photo = myPhoto {
                        Label { Text(store.t(tab.label)) } icon: { Image(uiImage: photo) }
                    } else {
                        Label(store.t(tab.label), systemImage: tab.symbol)
                    }
                }
                .badge(tab == .chats ? unread : 0)
            }
        }
        .tint(theme.strong)
        .task(id: store.account) {
            // 4.1: the account's photo, or Telegram's default (its initials on its colour) when it has none.
            myPhoto = await tgAccountAvatarImage(store)
            // 4.1: «Noticias» starts loading in the background, so it is ready when opened.
            if tabs.contains(.news) {
                try? await Task.sleep(nanoseconds: 1_500_000_000)
                await TGNews.warm(store)
            }
        }
        // 4.0.2: a tab held down opens its menu right there, as Telegram's bar: nothing lifts and nothing dims.
        .background(TGTabBarMenus(count: tabs.count, compact: wide) { index in tabs.indices.contains(index) ? tabMenu(tabs[index]) : nil })
    }

    /// 4.0.2: what a tab held down offers, as Telegram's own bar: the folders on «Chats», the accounts on «Settings»,
    /// a new call on «Calls», the sections on «News»; and hiding the tab (it stays in the list's menu).
    private func tabMenu(_ tab: TGTab) -> UIMenu? {
        let t = store.t
        func action(_ title: String, _ symbol: String?, on: Bool = false, danger: Bool = false,
                    _ run: @escaping @MainActor () -> Void) -> UIAction {
            UIAction(title: title, image: symbol.flatMap { UIImage(systemName: $0) },
                     attributes: danger ? .destructive : [], state: on ? .on : .off) { _ in MainActor.assumeIsolated { run() } }
        }
        let go: (TGTab) -> Void = { next in if next != router.tab { router.choose(next) } }
        var items: [UIMenuElement] = []
        switch tab {
        case .chats:
            let chats = store.chats
            items.append(action(t("Edit folders"), "folder.badge.gearshape") { editingFolders = true })
            var folders: [UIMenuElement] = [action(t("Todos los chats"), "bubble.left.and.bubble.right", on: chats.folder == nil) {
                go(.chats); chats.folder = nil
            }]
            for folder in chats.folders {
                let item = action(folder.title, "folder", on: chats.folder == folder.id) { go(.chats); chats.folder = folder.id }
                let count = chats.chats.lazy.filter { folder.chats.contains($0.id) && $0.hasUnread && !$0.muted }.count
                if count > 0 { item.subtitle = String(count) }
                folders.append(item)
            }
            items.append(UIMenu(options: .displayInline, children: folders))
        case .contacts:
            items.append(action(t("Add contact"), "person.crop.circle.badge.plus") {
                go(.contacts)
                store.contacts.form = .contact(peer: nil, first: "", last: "", phone: "", adding: true)
            })
        case .calls:
            items.append(action(t("New call"), "phone.badge.plus") { go(.contacts) })
        case .news:
            items.append(action(t("Actualizar"), "arrow.clockwise") {
                go(.news); NotificationCenter.default.post(name: .tgNewsCommand, object: "refresh")
            })
            items.append(UIMenu(options: .displayInline, children: TGNews.sections.map { key, label in
                action(t(label), nil) { go(.news); NotificationCenter.default.post(name: .tgNewsCommand, object: key) }
            }))
            // 4.3: Telegram's News settings, from the tab as in the original Android app.
            items.append(action(t("News settings"), "gearshape") { go(.news); store.openNewsSettings() })
        case .settings:
            items.append(action(t("Añadir cuenta"), "plus") { Task { _ = try? await store.client.accountAdd() } })
            items.append(UIMenu(options: .displayInline, children: store.accounts.map { account in
                action(tgAccountName(account), "person.crop.circle", on: account.current) {
                    if !account.current { Task { await store.select(account) } }
                }
            }))
        case .stories:
            break
        }
        if store.hiddenTabs.contains(TGTab.chats.rawValue) {
            items.append(action(t("Chats"), TGTab.chats.symbol) {
                store.hiddenTabs.remove(TGTab.chats.rawValue)
                router.choose(.chats)
            })
        }
        if !store.hiddenTabs.isEmpty {
            items.append(action(t("Show hidden tabs"), "eye") { store.hiddenTabs = [] })
        }
        items.append(UIMenu(options: .displayInline, children: [action(t("Hide tab"), "eye.slash", danger: true) {
            if router.tab == tab { router.choose(tabs.first { $0 != tab } ?? .chats) }
            store.hiddenTabs.insert(tab.rawValue)
        }]))
        return items.isEmpty ? nil : UIMenu(children: items)
    }

    /// A tab's own root, for the system's tab view (each tab draws its own).
    @ViewBuilder private func tabRoot(_ tab: TGTab) -> some View {
        if let route = tab.route {
            destination(route).environment(\.tgTabRoot, true)
        } else {
            list()
        }
    }

    /// render(): WIDE() and listCoversAll(). A window of its own (a scene with one chat) is never wide.
    private var canBeWide: Bool { windows.wide && store.client.windowAccount == nil }
    private var coversAll: Bool { windows.sideWidth >= 2 && windows.sideWidth >= windows.viewport.width - 160 * windows.textScale }

    var body: some View {
        Group {
            if router.wide {
                TGWideSplit(store: store, windows: windows, modern: modern) {
                    if #available(iOS 26.0, *), systemTabs {
                        // 4.3 (punto 20): the tab controller drops the column's top inset
                        // (status bar), so it is given back as padding.
                        systemTabView(wide: true)
                            .safeAreaPadding(.top, tgWindowTop())
                    } else {
                        NavigationStack(path: $router.side) {
                            root.navigationDestination(for: TGRoute.self, destination: destination)
                        }
                        .environment(\.tgNavigate) { router.go($0) }
                        .overlay { floating().padding(.bottom, barSpace) }
                        .overlay(alignment: .bottom) { bar }
                    }
                } main: {
                    NavigationStack(path: $router.main) {
                        TGWidePlaceholder(store: store, modern: modern)
                            .navigationDestination(for: TGRoute.self, destination: destination)
                    }
                    .environment(\.tgNavigate) { router.go($0, fromMain: true) }
                }
                .transition(.opacity)
            } else if #available(iOS 26.0, *), systemTabs {
                systemTabView().transition(.opacity)
            } else {
                NavigationStack(path: $router.path) {
                    root.navigationDestination(for: TGRoute.self, destination: screen)
                }
                .environment(\.tgHero, hero)
                .environment(\.tgNavigate) { router.go($0) }
                .overlay { floating().padding(.bottom, barSpace) }
                .overlay(alignment: .bottom) { bar }
                .transition(.opacity)
            }
        }
        .onChange(of: canBeWide, initial: true) { _, wide in router.update(wide: wide, coversAll: coversAll) }
        .onChange(of: coversAll) { _, covers in router.update(wide: canBeWide, coversAll: covers) }
        .onChange(of: tabs, initial: true) { _, tabs in router.tabs = tabs }
        .sheet(isPresented: $editingFolders) { TGFoldersScreen(store: store, modern: modern) }
        .onChange(of: store.account) { _, _ in editingFolders = false }
        .animation(theme.spring, value: showsBar)
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillShowNotification)) { _ in keyboard = true }
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillHideNotification)) { _ in keyboard = false }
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

/// 4.0.1: Moderno's contact card opens from where it is touched: the row (its photo) marks itself before it opens
/// the card, which zooms out of it (iOS 18) and back into it when it closes.
struct TGHero {
    let space: Namespace.ID
    let mark: (Int64) -> Void
}

@available(iOS 17.0, *)
extension View {
    /// The photo or row a contact card may zoom from.
    @ViewBuilder
    func tgHeroSource(_ hero: TGHero?, _ id: Int64) -> some View {
        if let hero { tgZoomSource(id, in: hero.space, true) } else { self }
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
    let choose: (TGTab) -> Void
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if modern { modernBar } else { classicBar }
    }

    private func count(_ tab: TGTab) -> String? {
        guard tab == .chats, unread > 0 else { return nil }
        return unread > 99 ? "99+" : String(unread)
    }

    private func tap(_ tab: TGTab) {
        TGHaptics.tap()
        withAnimation(theme.spring) { choose(tab) }
    }

    /// 4.0.2: where the finger is while it drags the drop along the bar, and the tab under it.
    @State private var finger: CGFloat?
    @State private var over: TGTab?

    /// The tab under `x`, from the bar's leading edge.
    private func tab(at x: CGFloat, _ width: CGFloat) -> TGTab {
        guard tabs.count > 1, width > 0 else { return tabs.first ?? chosen }
        let slot = width / CGFloat(tabs.count)
        let index = min(max(Int(x / slot), 0), tabs.count - 1)
        return tabs[index]
    }

    /// As iOS 26's own bar: hold and slide along it, and a drop of glass follows the finger over the tabs,
    /// ticking at each; letting go chooses the one under it. A tap still chooses at once.
    private func slide(_ width: CGFloat) -> some Gesture {
        DragGesture(minimumDistance: 6, coordinateSpace: .named("tgTabBar"))
            .onChanged { value in follow(value.location.x, width) }
            .onEnded { _ in letGo() }
    }

    /// 4.0.2: holding a tab still (a quarter of a second) lifts the drop at once, without waiting for the finger to move.
    private func hold(_ width: CGFloat) -> some Gesture {
        LongPressGesture(minimumDuration: 0.25)
            .sequenced(before: DragGesture(minimumDistance: 0, coordinateSpace: .named("tgTabBar")))
            .onChanged { value in
                if case .second(true, let drag?) = value { follow(drag.location.x, width) }
            }
            .onEnded { _ in letGo() }
    }

    private func follow(_ location: CGFloat, _ width: CGFloat) {
        let x = min(max(location, 0), width)
        let now = tab(at: x, width)
        if finger == nil { withAnimation(theme.spring) { finger = x } } else { finger = x }
        if now != over { over = now; TGHaptics.select() }
    }

    private func letGo() {
        let picked = over
        withAnimation(theme.spring) {
            finger = nil
            over = nil
            if let picked, picked != chosen { choose(picked) }
        }
    }

    private var modernBar: some View {
        GeometryReader { geo in
            let width = geo.size.width
            let slot = width / CGFloat(max(tabs.count, 1))
            let rest = CGFloat(tabs.firstIndex(of: chosen) ?? 0) * slot + slot / 2
            let lit = over ?? chosen
            ZStack(alignment: .leading) {
                if finger == nil {
                    drop(dragging: false)
                        .frame(width: slot, height: geo.size.height)
                        .offset(x: rest - slot / 2)
                        .allowsHitTesting(false)
                }
                HStack(spacing: 0) {
                    ForEach(tabs, id: \.self) { tab in item(tab, lit: tab == lit, selected: tab == chosen) }
                }
            }
            .coordinateSpace(name: "tgTabBar")
            .highPriorityGesture(slide(width))
            .simultaneousGesture(hold(width))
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
        }
        .frame(height: 50)
        .padding(4)
        .tgGlass(theme, in: Capsule())
        .padding(.horizontal, tabs.count > 4 ? 12 : 24)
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
                Image(systemName: lit ? tab.symbol + ".fill" : tab.symbol)
                    .font(.system(size: 19, weight: .medium))
                    .frame(height: 24)
                    .overlay(alignment: .topTrailing) {
                        if let count = count(tab) {
                            Text(count).font(.system(size: 11, weight: .bold)).foregroundStyle(theme.background)
                                .padding(.horizontal, 5).frame(minWidth: 17, minHeight: 17)
                                .background(theme.modernBadge, in: Capsule())
                                .offset(x: 12, y: -6)
                        }
                    }
                Text(store.t(tab.label)).font(.system(size: 10, weight: .semibold)).lineLimit(1).minimumScaleFactor(0.7)
            }
            .foregroundStyle(lit ? theme.strong : theme.text)
            .scaleEffect(finger != nil && lit ? 1.08 : 1)
            .frame(maxWidth: .infinity, minHeight: 50)
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(store.t(tab.label))
        .accessibilityValue(count(tab) ?? "")
        .accessibilityAddTraits(selected ? .isSelected : [])
    }

    /// 4.1: Clásico's bar, cleaner and aligned: every tab the same width, its symbol over its name, the chosen one
    /// marked by a line above it and in the strong colour; the unread count in a small box by the symbol, as the
    /// list's own counts. Nothing changes width when the tab changes, so the names never move.
    private var classicBar: some View {
        HStack(spacing: 0) {
            ForEach(tabs, id: \.self) { tab in classicItem(tab, selected: tab == chosen) }
        }
        .padding(.horizontal, 6)
        .padding(.top, 6)
        .padding(.bottom, 4)
        .background(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
        .overlay(alignment: .top) { Rectangle().fill(theme.line).frame(height: 1) }
    }

    private func classicItem(_ tab: TGTab, selected: Bool) -> some View {
        Button { tap(tab) } label: {
            VStack(spacing: 5) {
                Image(systemName: tab.symbol)
                    .font(.system(size: 19, weight: selected ? .semibold : .light))
                    .frame(height: 24)
                    .overlay(alignment: .topTrailing) {
                        if let count = count(tab) {
                            Text(count)
                                .font(theme.ems(0.6, bold: true))
                                .foregroundStyle(theme.background)
                                .padding(.horizontal, 3)
                                .background(theme.strong)
                                .fixedSize()
                                .offset(x: 14, y: -4)
                        }
                    }
                Text(store.t(tab.label))
                    .font(theme.ems(0.68, bold: selected))
                    .lineLimit(1)
                    .minimumScaleFactor(0.75)
            }
            .foregroundStyle(selected ? theme.strong : theme.secondary)
            .frame(maxWidth: .infinity, minHeight: 50)
            .overlay(alignment: .top) {
                Rectangle().fill(selected ? theme.strong : .clear).frame(height: 2).padding(.horizontal, 12).offset(y: -6)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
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
    func tgBarBackground(_ theme: TGTheme) -> some View {
        if theme.glassBars {
            if #available(iOS 26.0, *) { toolbarBackground(.hidden, for: .navigationBar) }
            else { toolbarBackground(.ultraThinMaterial, for: .navigationBar) }
        } else {
            toolbarBackground(theme.fill(theme.bar), for: .navigationBar)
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
        if #available(iOS 26.0, *), theme.glassChat { scrollEdgeEffectHidden(true, for: .top) } else { self }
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

/// The list's side, the divider and the conversation's side (`#app.wide`).
@available(iOS 17.0, *)
struct TGWideSplit<Side: View, Main: View>: View {
    @ObservedObject var store: TGStore
    @ObservedObject var windows: TGWindows
    let modern: Bool
    @ViewBuilder let side: () -> Side
    @ViewBuilder let main: () -> Main
    @Environment(\.tgTheme) private var theme
    @Environment(\.layoutDirection) private var direction
    /// The width while the divider is dragged.
    @State private var dragging: CGFloat?
    @State private var start: CGFloat = 0

    /// What the divider takes: the web's 7 px bar in Clásico, a hairline with room for a finger in Moderno.
    private var grip: CGFloat { modern ? 14 : 7 }

    /// `.side`'s width: clamp(300px, 34vw, 430px) by default, `side_width` once dragged, nothing when hidden.
    private func base(_ total: CGFloat) -> CGFloat {
        let saved = CGFloat(windows.sideWidth)
        if saved == 1 { return 0 }
        if saved >= 2 { return min(saved, total - grip) }
        let text = windows.textScale
        return min(max(300 * text, windows.viewport.width * 0.34), 430 * text, total - grip)
    }

    var body: some View {
        GeometryReader { geo in
            // The panes reach the screen's edges, as one screen does: the list's bar keeps clear of the
            // camera in landscape by its own safe area, and the chat's by its own on the other side.
            let lead = geo.safeAreaInsets.leading
            let total = geo.size.width
            let width = dragging ?? base(total)
            HStack(spacing: 0) {
                if width >= 1 {
                    side()
                        .frame(width: width + lead)
                        .clipped()
                        .transition(.move(edge: .leading))
                } else if lead > 0 {
                    theme.background.frame(width: lead)
                }
                divider(total: total, width: width)
                main()
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .clipped()
            }
            .animation(dragging == nil ? theme.spring : nil, value: width)
            .ignoresSafeArea(.container, edges: .horizontal)
        }
    }

    private func divider(total: CGFloat, width: CGFloat) -> some View {
        let active = dragging != nil
        return ZStack {
            if modern {
                Rectangle().fill(theme.separator).frame(width: active ? 2 : 1 / UIScreen.main.scale)
                Capsule().fill(theme.muted).frame(width: 4, height: 40).opacity(active ? 0.9 : 0.35)
            } else {
                Rectangle().fill(active ? theme.text : theme.line).opacity(active ? 1 : 0.35)
            }
        }
        .frame(width: grip)
        .frame(maxHeight: .infinity)
        .contentShape(Rectangle().inset(by: -6))
        .gesture(
            DragGesture(minimumDistance: 1, coordinateSpace: .global)
                .onChanged { value in
                    if dragging == nil { start = width }
                    let moved = direction == .rightToLeft ? -value.translation.width : value.translation.width
                    let next = max(0, min(total - grip, start + moved))
                    dragging = next < 80 ? 0 : next
                }
                .onEnded { _ in
                    guard let final = dragging else { return }
                    // 1 = the list is hidden; a width close to the window hides the chat instead.
                    let saved = final < 80 ? 1 : Double(final.rounded())
                    windows.saveSide(width: saved)
                    TGHaptics.tap()
                    dragging = nil
                }
        )
        .onTapGesture(count: 2) { windows.saveSide(width: 0) }
        .accessibilityElement()
        .accessibilityLabel(store.t("Reset panel sizes"))
        .accessibilityValue("\(Int(width))")
        .accessibilityAddTraits(.isButton)
        .accessibilityAction { windows.saveSide(width: 0) }
        .accessibilityAdjustableAction { step in
            let change: CGFloat = step == .increment ? 60 : -60
            let next = max(0, min(total - grip, width + change))
            windows.saveSide(width: next < 80 ? 1 : Double(next.rounded()))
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
        .background(theme.background)
        .toolbar(.hidden, for: .navigationBar)
        .accessibilityElement(children: .combine)
    }
}

/// Phase 4a: who holds a conversation open. When the wide layout regroups its panes (the list grows over
/// everything, the phone turns), the chat's screen shows in its new place while the old one is still
/// there, in either order: the conversation closes only when the last screen showing it goes.
@available(iOS 17.0, *)
struct TGConversationHold: ViewModifier {
    let conversation: TGConversation
    /// What the screen shows (a chat, a topic, a post's comments): screens of other things do not count.
    let target: String
    let covered: Bool
    let open: () -> Void
    let close: () -> Void
    @State private var id = UUID()

    @MainActor private static var holders: [String: Set<UUID>] = [:]

    private var key: String { "\(ObjectIdentifier(conversation).hashValue)/\(target)" }

    func body(content: Content) -> some View {
        content
            .onAppear {
                Self.holders[key, default: []].insert(id)
                open()
            }
            .onDisappear {
                Self.holders[key]?.remove(id)
                if Self.holders[key]?.isEmpty == true { Self.holders[key] = nil }
                guard !covered, Self.holders[key] == nil else { return }
                close()
            }
            // 4.1: on a wide iPad, choosing another chat may reuse this screen for it (no new appearance):
            // the hold moves to the new chat and opens it, or the screen stayed on its spinner.
            .onChange(of: target) { old, _ in
                let before = "\(ObjectIdentifier(conversation).hashValue)/\(old)"
                Self.holders[before]?.remove(id)
                if Self.holders[before]?.isEmpty == true { Self.holders[before] = nil }
                Self.holders[key, default: []].insert(id)
                open()
            }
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
    let count: Int
    /// 4.3 (point 20): in the list's column of the two, an iPad would float its tabs at the top (and here they
    /// did not show at all): told it is narrow, the controller puts the iPhone's bar at the column's foot.
    var compact = false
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
        context.coordinator.compact = compact
        view.install()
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
            func find(_ controller: UIViewController?) -> UITabBarController? {
                guard let controller else { return nil }
                if let tabs = controller as? UITabBarController { return tabs }
                for child in controller.children { if let found = find(child) { return found } }
                return find(controller.presentedViewController)
            }
            let controller = find(window?.rootViewController)
            if let controller, coordinator.compact, !controller.traitOverrides.contains(UITraitHorizontalSizeClass.self) {
                controller.traitOverrides.horizontalSizeClass = .compact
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
        var menu: (Int) -> UIMenu? = { _ in nil }
        var tries = 0
        private weak var bar: UITabBar?
        private let press = UILongPressGestureRecognizer()
        /// The clear button whose menu opens: a new one each time, because a menu button remembers where it last
        /// opened and would show the next tab's menu over the previous tab.
        private var button: UIButton?

        func attach(to bar: UITabBar) {
            guard self.bar !== bar else { return }
            self.bar?.removeGestureRecognizer(press)
            button?.removeFromSuperview()
            button = nil
            self.bar = bar
            press.minimumPressDuration = 0.45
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
                guard let (index, frame) = tab(in: bar, at: press.location(in: bar)) else { return }
                for other in bar.gestureRecognizers ?? [] where other !== press {
                    if other.isEnabled { other.isEnabled = false; other.isEnabled = true }
                }
                release(bar)
                UIImpactFeedbackGenerator(style: .medium).impactOccurred()
                open(index, over: frame, in: bar)
                press.isEnabled = false
                press.isEnabled = true
            default:
                break
            }
        }

        /// The menu of tab `index`, from a clear button laid just above it in the tab view's own view (a menu needs a
        /// controller above it): it opens over the bar, lined up with that tab, never on it.
        private func open(_ index: Int, over frame: CGRect, in bar: UITabBar) {
            guard let menu = menu(index), let host = bar.superview else { return }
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
