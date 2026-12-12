// 4.0 phase 4a: iPad, wide windows and a phone in landscape with «Vista: doble». The list stays on
// one side and the conversation opens beside it, as app.js render() does when WIDE() holds:
// - «Vista» (automatic, single or double) and the window's width decide it (TGWindows.wide), live:
//   turning the device, Split View and Stage Manager;
// - the divider between both is dragged and keeps its place in `side_width` (1: the list is hidden;
//   a list that covers nearly all the window opens chats full screen); a double tap puts it back;
// - on one stack (a phone), the same routes go one over another, as before.
import SwiftUI

/// Where the home's screens go: one stack (`path`), or the list's (`side`) and the conversation's (`main`).
@available(iOS 17.0, *)
@MainActor
final class TGHomeRouter: ObservableObject {
    @Published var path: [TGRoute] = [] { didSet { relayoutSoon() } }
    @Published var side: [TGRoute] = []
    @Published var main: [TGRoute] = [] { didSet { relayoutSoon() } }
    @Published private(set) var wide = false
    private var canBeWide = false, coversAll = false, pending = false

    /// What opens beside the list (render(): chat, profile, shared); the rest are lists and stay on its side.
    static func beside(_ route: TGRoute) -> Bool {
        switch route {
        case .chat, .topic, .comments, .profile, .news: true
        case .archive, .contacts, .settings, .devices, .stories, .calls: false
        }
    }

    /// The list is on screen with nothing over it: the floating button's place.
    var atList: Bool { wide ? side.isEmpty : path.isEmpty }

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
        guard wide else { if path.last != route { path = [route] }; return }
        if Self.beside(route) { if main.last != route { main = [route] } } else { side = [route] }
    }

    /// A chat from a window, «Nuevo chat» or a form: over the list, or beside it.
    func open(_ chat: TGChat) {
        guard wide else { if path.last != .chat(chat) { path.append(.chat(chat)) }; return }
        if main.last != .chat(chat) { main = [.chat(chat)] }
    }

    func remove(peer: Int64) {
        path.removeAll { $0.peer == peer }
        side.removeAll { $0.peer == peer }
        main.removeAll { $0.peer == peer }
    }

    func reset() { path = []; side = []; main = [] }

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
    @ViewBuilder let list: () -> List
    @ViewBuilder let destination: (TGRoute) -> Destination
    @ViewBuilder let floating: () -> Floating

    init(store: TGStore, router: TGHomeRouter, modern: Bool, @ViewBuilder list: @escaping () -> List,
         @ViewBuilder destination: @escaping (TGRoute) -> Destination, @ViewBuilder floating: @escaping () -> Floating) {
        self.store = store
        self.router = router
        windows = store.windows
        self.modern = modern
        self.list = list
        self.destination = destination
        self.floating = floating
    }

    /// render(): WIDE() and listCoversAll(). A window of its own (a scene with one chat) is never wide.
    private var canBeWide: Bool { windows.wide && store.client.windowAccount == nil }
    private var coversAll: Bool { windows.sideWidth >= 2 && windows.sideWidth >= windows.viewport.width - 160 * windows.textScale }

    var body: some View {
        Group {
            if router.wide {
                TGWideSplit(store: store, windows: windows, modern: modern) {
                    NavigationStack(path: $router.side) {
                        list().navigationDestination(for: TGRoute.self, destination: destination)
                    }
                    .environment(\.tgNavigate) { router.go($0) }
                    .overlay { floating() }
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
                    list().navigationDestination(for: TGRoute.self, destination: destination)
                }
                .environment(\.tgNavigate) { router.go($0) }
                .overlay { floating() }
                .transition(.opacity)
            }
        }
        .onChange(of: canBeWide, initial: true) { _, wide in router.update(wide: wide, coversAll: coversAll) }
        .onChange(of: coversAll) { _, covers in router.update(wide: canBeWide, coversAll: covers) }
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
