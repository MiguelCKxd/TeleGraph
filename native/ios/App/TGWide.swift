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
        return [.chats, .contacts] + (store.calls.historyOn ? [.calls] : []) + (store.storiesOn ? [.stories] : [])
            + [.news, .settings]
    }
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
    var tabs: [TGTab] = [] { didSet { if !tabs.contains(tab) { tab = .chats } } }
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
        if tab != .chats { choose(.chats) }
        guard wide else { if path.last != route { path = [route] }; return }
        if Self.beside(route) { if main.last != route { main = [route] } } else { side = [route] }
    }

    /// A chat from a window, «Nuevo chat» or a form: over the list, or beside it.
    func open(_ chat: TGChat) {
        if tab != .chats && !wide && path.isEmpty { tab = .chats }
        guard wide else { if path.last != .chat(chat) { path.append(.chat(chat)) }; return }
        if main.last != .chat(chat) { main = [.chat(chat)] }
    }

    func remove(peer: Int64) {
        path.removeAll { $0.peer == peer }
        side.removeAll { $0.peer == peer }
        main.removeAll { $0.peer == peer }
    }

    func reset() { path = []; side = []; main = []; tab = .chats }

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
        if let route = router.tab.route, tabs.contains(router.tab) {
            destination(route).environment(\.tgTabRoot, true).id(router.tab)
        } else {
            list()
        }
    }

    /// Moderno, one column and with animations: the card zooms from the row that opened it.
    private var hero: TGHero? {
        guard modern, !router.wide, !theme.reduceMotion else { return nil }
        return TGHero(space: heroSpace) { heroFrom = $0 }
    }

    @ViewBuilder private func screen(_ route: TGRoute) -> some View {
        if case .profile(let chat) = route, let hero, heroFrom == chat.id {
            destination(route).tgZoom(chat.id, in: hero.space, true)
        } else {
            destination(route)
        }
    }

    /// Over a tab's root, without the keyboard up: Telegram's bar goes with the first push.
    private var showsBar: Bool { tabs.count > 1 && router.atRoot && !barHidden && !keyboard }

    @ViewBuilder private var bar: some View {
        if showsBar {
            TGTabBar(store: store, tabs: tabs, chosen: router.tab, unread: unread, modern: modern) { router.choose($0) }
                .transition(.move(edge: .bottom).combined(with: .opacity))
        }
    }

    /// render(): WIDE() and listCoversAll(). A window of its own (a scene with one chat) is never wide.
    private var canBeWide: Bool { windows.wide && store.client.windowAccount == nil }
    private var coversAll: Bool { windows.sideWidth >= 2 && windows.sideWidth >= windows.viewport.width - 160 * windows.textScale }

    var body: some View {
        Group {
            if router.wide {
                TGWideSplit(store: store, windows: windows, modern: modern) {
                    NavigationStack(path: $router.side) {
                        root.navigationDestination(for: TGRoute.self, destination: destination)
                    }
                    .environment(\.tgNavigate) { router.go($0) }
                    .overlay { floating() }
                    .safeAreaInset(edge: .bottom, spacing: 0) { bar }
                } main: {
                    NavigationStack(path: $router.main) {
                        TGWidePlaceholder(store: store, modern: modern)
                            .navigationDestination(for: TGRoute.self, destination: destination)
                    }
                    .environment(\.tgNavigate) { router.go($0, fromMain: true) }
                }
                .transition(.opacity)
            } else {
                NavigationStack(path: $router.path) {
                    root.navigationDestination(for: TGRoute.self, destination: screen)
                }
                .environment(\.tgHero, hero)
                .environment(\.tgNavigate) { router.go($0) }
                .overlay { floating() }
                .safeAreaInset(edge: .bottom, spacing: 0) { bar }
                .transition(.opacity)
            }
        }
        .onChange(of: canBeWide, initial: true) { _, wide in router.update(wide: wide, coversAll: coversAll) }
        .onChange(of: coversAll) { _, covers in router.update(wide: canBeWide, coversAll: covers) }
        .onChange(of: tabs, initial: true) { _, tabs in router.tabs = tabs }
        .animation(theme.spring, value: showsBar)
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillShowNotification)) { _ in keyboard = true }
        .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillHideNotification)) { _ in keyboard = false }
    }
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
/// iOS 26, with the chosen tab on a lighter pill. Clásico: a terminal line, «[Chats]  Contactos  Ajustes».
@available(iOS 17.0, *)
struct TGTabBar: View {
    @ObservedObject var store: TGStore
    let tabs: [TGTab]
    let chosen: TGTab
    let unread: Int
    let modern: Bool
    let choose: (TGTab) -> Void
    @Environment(\.tgTheme) private var theme
    @Namespace private var pill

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

    private var modernBar: some View {
        HStack(spacing: 0) {
            ForEach(tabs, id: \.self) { tab in
                let selected = tab == chosen
                Button { tap(tab) } label: {
                    VStack(spacing: 2) {
                        Image(systemName: selected ? tab.symbol + ".fill" : tab.symbol)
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
                    .foregroundStyle(selected ? theme.strong : theme.text)
                    .frame(maxWidth: .infinity, minHeight: 50)
                    .background {
                        if selected {
                            Capsule().fill(theme.text.opacity(0.1)).matchedGeometryEffect(id: "pill", in: pill)
                        }
                    }
                    .contentShape(Capsule())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(store.t(tab.label))
                .accessibilityValue(count(tab) ?? "")
                .accessibilityAddTraits(selected ? .isSelected : [])
            }
        }
        .padding(4)
        .tgGlass(theme, in: Capsule())
        .padding(.horizontal, tabs.count > 4 ? 12 : 24)
        .padding(.bottom, 2)
    }

    private var classicBar: some View {
        HStack(spacing: 0) {
            ForEach(tabs, id: \.self) { tab in
                let selected = tab == chosen
                let name = store.t(tab.label) + (count(tab).map { "(\($0))" } ?? "")
                Button { tap(tab) } label: {
                    Text(selected ? "[" + name + "]" : name)
                        .font(theme.ems(0.85, bold: selected))
                        .foregroundStyle(selected ? theme.strong : theme.secondary)
                        .lineLimit(1).minimumScaleFactor(0.6)
                        .frame(maxWidth: .infinity, minHeight: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(store.t(tab.label))
                .accessibilityValue(count(tab) ?? "")
                .accessibilityAddTraits(selected ? .isSelected : [])
            }
        }
        .padding(.horizontal, theme.emLength(0.3))
        .background(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
        .overlay(alignment: .top) { Rectangle().fill(theme.line).frame(height: 1) }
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
    }
}
