// 5.3.2. The title, the expanding strip and the rings share one account-bound feed.
// Neither the list nor the rows outside the visible area observe the pull gesture.
import SwiftUI

@available(iOS 17.0, *)
@MainActor
final class TGListStoryDeck: ObservableObject {
    weak var owner: TGStories?
    let motion = TGStoryPull()
    @Published private(set) var peers: [Int64: TGStoryGroup] = [:]
    var current: Bool {
        guard let owner else { return false }
        return !owner.store.locked && owner.store.account == owner.account
    }
    private(set) var order: [Int64] = []
    private(set) var own: TGStoryGroup?
    private(set) var zoom: (peer: Int64, source: Namespace.ID)?
    private var lastRequest: ContinuousClock.Instant?
    private var loading = false

    func bind(_ stories: TGStories) {
        guard owner !== stories else { return }
        owner?.close()
        owner = stories
        motion.reset()
        zoom = nil
        loading = false
        lastRequest = nil
        adopt(stories)
    }

    func adopt(_ stories: TGStories) {
        guard owner === stories else { return }
        var fresh: [Int64: TGStoryGroup] = [:]
        var pending: [Int64] = [], seen: [Int64] = []
        own = nil
        for group in stories.groups ?? [] where !group.hidden && !group.stories.isEmpty && fresh[group.peer] == nil {
            fresh[group.peer] = group
            if group.own { own = group }
            else if group.unread { pending.append(group.peer) }
            else { seen.append(group.peer) }
        }
        let sorted = pending + seen
        guard peers != fresh || order != sorted else { return }
        order = sorted
        peers = fresh
    }

    func refresh(force: Bool = false) async {
        guard let owner, !owner.store.locked, owner.account == owner.store.account,
              !loading, !owner.viewing, !owner.uploading else { return }
        let now = ContinuousClock.now
        if let lastRequest, now - lastRequest < .seconds(force ? 10 : 90) { return }
        lastRequest = now
        loading = true
        await owner.refresh(passive: true)
        guard self.owner === owner else { return }
        loading = false
        // A failed first fetch leaves groups nil. A valid empty feed is [].
        // Allow a pull or reconnect to retry after an initial failure.
        if Task.isCancelled || owner.groups == nil { lastRequest = nil }
    }

    func open(_ peer: Int64, source: Namespace.ID) {
        guard let owner, !owner.store.locked, !owner.viewing, owner.account == owner.store.account,
              let index = owner.groups?.firstIndex(where: { $0.peer == peer && !$0.hidden && !$0.stories.isEmpty }) else { return }
        if #available(iOS 18.0, *), !owner.store.theme.reduceMotion, !UIAccessibility.isReduceMotionEnabled {
            zoom = (peer, source)
            owner.open(index)
        } else {
            zoom = nil
            var transaction = Transaction()
            transaction.disablesAnimations = true
            withTransaction(transaction) { owner.open(index) }
        }
    }
}

@available(iOS 17.0, *)
struct TGListStorySource: View {
    let store: TGStore
    let deck: TGListStoryDeck
    @ObservedObject var stories: TGStories
    let showHeader: Bool
    let openRoute: (TGRoute) -> Void
    @State private var destination: TGStoryDestination?
    @Environment(\.tgTheme) private var theme
    @Environment(\.scenePhase) private var phase

    var body: some View {
        Color.clear
            .onChange(of: stories.groups, initial: true) { _, _ in
                deck.bind(stories)
                deck.adopt(stories)
            }
            .onChange(of: showHeader) { _, visible in if !visible { deck.motion.reset() } }
            .task(id: phase == .active && !store.locked && store.connection != "offline" && (theme.presentation.listAvatars || showHeader)) {
                guard phase == .active, !store.locked, store.connection != "offline",
                      theme.presentation.listAvatars || showHeader else { return }
                deck.bind(stories)
                var backoff = 15
                while !Task.isCancelled {
                    await deck.refresh()
                    let missing = stories.groups == nil
                    let delay = missing ? backoff : 360
                    backoff = missing ? min(360, backoff * 2) : 15
                    do { try await Task.sleep(for: .seconds(delay)) } catch { break }
                }
            }
            .fullScreenCover(isPresented: $stories.viewing, onDismiss: {
                defer { destination = nil }
                guard deck.owner === stories, let target = destination, target.valid(stories) else { return }
                openRoute(target.route)
            }) {
                if let zoom = deck.zoom {
                    viewer.tgZoom(zoom.peer, in: zoom.source, true)
                } else { viewer }
            }
    }

    private var viewer: some View {
        TGStoryViewer(store: store, stories: stories, modern: theme.modern) { destination = $0 }
        .environment(\.tgTheme, theme)
    }
}

/// The row button, selection, menu and accessibility actions remain separate.
/// The overlay occupies the avatar alone and never changes the requested row height.
@available(iOS 17.0, *)
struct TGListStoryRing: View {
    @ObservedObject var deck: TGListStoryDeck
    let chat: TGChat
    let modern: Bool
    @Namespace private var source
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if deck.current, let group = deck.peers[chat.id], !group.own, !chat.isSelf, let owner = deck.owner {
            let size = theme.listAvatar(modern: modern)
            Button { deck.open(chat.id, source: source) } label: {
                TGStorySegments(group: group, presence: theme.listActivity && chat.online ? TGOnlineDot.diameter(size) : 0)
                    .frame(width: size + 6, height: size + 6)
                    .contentShape(Circle())
            }
            .buttonStyle(.plain)
            .tgZoomSource(chat.id, in: source, !theme.reduceMotion, circle: size + 6)
            .frame(width: size, height: size)
            .accessibilityLabel(owner.t("Stories") + ", " + chat.name)
            .accessibilityIdentifier("TG.chatList.storyRing")
            .accessibilityValue(owner.subtitle(group))
            .padding(.leading, modern ? 0 : min(theme.listRowTheme.emLength(0.7), 16))
        }
    }
}

@available(iOS 17.0, *)
private struct TGStorySegments: View {
    let group: TGStoryGroup
    var small = false
    var presence: CGFloat = 0
    @Environment(\.layoutDirection) private var direction
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let accent = theme.accentFill(theme.strong)
        let seen = AnyShapeStyle(theme.text.opacity(0.35))
        Canvas { context, size in
            let count = small ? 1 : min(48, group.stories.count)
            guard count > 0 else { return }
            let center = CGPoint(x: size.width / 2, y: size.height / 2)
            let radius = min(center.x, center.y) - 1
            guard radius > 0 else { return }
            // The ring extends 3 pt beyond the avatar. Keep the existing online
            // indicator (including its border) in front, with no second hit target.
            if presence > 0 {
                let x = direction == .rightToLeft ? 3 : size.width - 3 - presence
                let dot = CGRect(x: x, y: size.height - 3 - presence, width: presence, height: presence)
                context.clip(to: Path(ellipseIn: dot.insetBy(dx: -0.5, dy: -0.5)), options: .inverse)
            }
            let sweep = 360 / Double(count)
            let gap = count == 1 ? 0 : min(sweep * 0.22, 145 / Double(radius))
            let firstUnread = count - min(count, group.unseen)
            for i in 0..<count {
                let fresh = group.unread && !group.own && (small || i >= firstUnread)
                let start = -90 + Double(i) * sweep
                var arc = Path()
                arc.addArc(center: center, radius: radius, startAngle: .degrees(start + gap),
                           endAngle: .degrees(start + sweep - gap), clockwise: false)
                context.stroke(arc, with: .style(fresh ? accent : seen),
                               style: StrokeStyle(lineWidth: fresh ? (small ? 1.5 : 2) : 1, lineCap: .round))
            }
        }
        .accessibilityHidden(true)
    }
}

@available(iOS 17.0, *)
private struct TGStoryFace: View {
    let store: TGStore
    let group: TGStoryGroup?
    let size: CGFloat

    var body: some View {
        let account = store.accounts.first { $0.key == store.account }
        let id = group?.peer ?? account?.userID ?? 0
        let photo = store.chats.chat(id)?.photo
        var avatar = TGChat(id: id, name: group?.name ?? account?.title ?? store.t("Your stories"))
        avatar.photo = photo ?? ""
        return TGModernChatAvatar(store: store, chat: avatar, size: size)
            .overlay {
                if let group { TGStorySegments(group: group, small: size <= 24).padding(size <= 24 ? -2 : -4) }
            }
            .overlay(alignment: .bottom) {
                if group?.live == true { TGStoryLiveBadge(title: store.t("Live"), compact: size <= 24) }
            }
    }
}

/// Telegram-iOS StoryPeerListComponent uses 24 pt avatars, a 14 pt step and
/// a maximum of three in the title. Give the title room on narrow toolbars.
@available(iOS 17.0, *)
struct TGCompactStories: View {
    @ObservedObject var deck: TGListStoryDeck
    @ObservedObject var motion: TGStoryPull
    let store: TGStore
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if deck.current && (!deck.order.isEmpty || deck.own != nil) {
            Button { motion.toggle() } label: {
                // Keep one group per peer even when a status emoji or custom
                // title competes for width. Compress the step, never the feed.
                ViewThatFits(in: .horizontal) {
                    cluster(diameter: 24, step: 14)
                    cluster(diameter: 22, step: 11)
                    cluster(diameter: 18, step: 9)
                }
                .frame(height: 40)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(store.t("Stories"))
            .accessibilityIdentifier("TG.chatList.storyHeader")
            .accessibilityHidden(motion.expanded)
            .allowsHitTesting(!motion.expanded)
            .opacity(max(0, 1 - (motion.reduced ? 1 : 2.5) * motion.progress))
            .frame(width: motion.expanded ? 0 : nil)
            .layoutPriority(2)
        }
    }

    private func cluster(diameter: CGFloat, step: CGFloat) -> some View {
        let groups = deck.order.isEmpty ? [deck.own].compactMap { $0 } : deck.order.prefix(3).compactMap { deck.peers[$0] }
        return HStack(spacing: step - diameter) {
            ForEach(groups) { group in
                TGStoryFace(store: store, group: group, size: diameter)
                    .onGeometryChange(for: CGPoint.self) { proxy in
                        let frame = proxy.frame(in: .global)
                        return CGPoint(x: frame.midX, y: frame.midY)
                    } action: { point in
                        if motion.progress == 0 { motion.origins[group.peer] = point }
                    }
                    .zIndex(group.peer == groups.first?.peer ? 2 : group.peer == groups.last?.peer ? 0 : 1)
            }
        }
        .padding(.horizontal, 2)
        .fixedSize()
    }
}

// MARK: Expanding the tray without inserting or replacing list rows

@available(iOS 17.0, *)
@MainActor
final class TGStoryPull: ObservableObject {
    static let height: CGFloat = 96
    @Published private(set) var expanded = false
    @Published private(set) var progress: CGFloat = 0
    var reduced = false
    var origins: [Int64: CGPoint] = [:]
    weak var scroll: UIScrollView?

    func revealTop() {
        guard expanded, let scroll, !scroll.isTracking, !scroll.isDragging else { return }
        let top = -scroll.adjustedContentInset.top
        if abs(scroll.contentOffset.y - top) > 0.5 {
            scroll.setContentOffset(CGPoint(x: scroll.contentOffset.x, y: top), animated: !reduced)
        }
    }

    @Published private(set) var refreshNonce = 0
    private var armed = false
    private var refreshing = false

    func reset() {
        origins.removeAll()
        armed = false
        refreshing = false
        expanded = false
        progress = 0
    }

    func change(distance: CGFloat) {
        if expanded {
            refreshing = distance > 65
        } else {
            // The official chat list unlocks at 65 and relocks at 61 to avoid chatter.
            if !armed && distance >= 65 { armed = true; TGHaptics.tap() }
            else if armed && distance < 61 { armed = false }
        }
        let next = min(1, max(0, (expanded ? 1 : 0) + distance / Self.height))
        if next != progress { progress = next }
    }

    func end(cancelled: Bool) {
        let next = cancelled ? expanded : expanded ? progress >= 0.67 : armed
        if !cancelled && (refreshing || (!expanded && next)) { refreshNonce &+= 1 }
        settle(next)
    }

    func toggle() { settle(!expanded) }

    private func settle(_ open: Bool) {
        armed = false
        refreshing = false
        withAnimation(reduced ? nil : .spring(response: 0.3, dampingFraction: 0.9)) {
            expanded = open
            progress = open ? 1 : 0
        }
    }
}

/// Observe the list's existing pan. A second recognizer would compete with
/// horizontal swipes, long-press previews and iOS drag-to-reorder.
@available(iOS 17.0, *)
struct TGStoryPullProbe: UIViewRepresentable {
    let motion: TGStoryPull

    final class Probe: UIView {
        weak var motion: TGStoryPull?
        private weak var scroll: UIScrollView?
        override func didMoveToWindow() {
            super.didMoveToWindow()
            scroll?.panGestureRecognizer.removeTarget(self, action: #selector(observe(_:)))
            scroll = nil
            guard window != nil else { return }
            var view = superview
            while let parent = view {
                if let list = parent as? UIScrollView {
                    scroll = list
                    motion?.scroll = list
                    list.panGestureRecognizer.addTarget(self, action: #selector(observe(_:)))
                    break
                }
                view = parent.superview
            }
        }
        @objc private func observe(_ pan: UIPanGestureRecognizer) {
            guard let motion, let scroll else { return }
            switch pan.state {
            case .changed:
                let distance = -scroll.contentOffset.y - scroll.adjustedContentInset.top
                if motion.expanded && distance < -33 {
                    // A fast swipe can recycle this first row before the pan ends.
                    motion.change(distance: distance)
                    motion.end(cancelled: false)
                } else {
                    motion.change(distance: distance)
                }
            case .cancelled, .failed, .ended:
                motion.end(cancelled: pan.state != .ended)
            default: break
            }
        }
    }

    func makeUIView(context: Context) -> Probe {
        let view = Probe()
        view.isUserInteractionEnabled = false
        view.motion = motion
        return view
    }

    func updateUIView(_ uiView: Probe, context: Context) { uiView.motion = motion }
}

@available(iOS 17.0, *)
struct TGListStoryRefresh: ViewModifier {
    let deck: TGListStoryDeck
    let available: Bool
    let enabled: Bool
    let store: TGStore
    @Binding var picker: Bool
    let refresh: @MainActor () async -> Void
    @Environment(\.tgTheme) private var theme
    @Environment(\.accessibilityReduceMotion) private var reduced
    @State private var reveal = false

    @ViewBuilder private func list(_ content: Content) -> some View {
        if available && theme.presentation.headerStories {
            content
        } else {
            content.refreshable {
                await refresh()
                await deck.refresh(force: true)
            }
        }
    }

    func body(content: Content) -> some View {
        list(content)
            // Move the entire list, including any pinned section header. Its
            // scroll-content margins do not move that header in iOS 17–27.
            .padding(.top, enabled && reveal ? TGStoryPull.height : 0)
            .overlay(alignment: .top) {
                if enabled {
                    TGExpandedStories(store: store, deck: deck, motion: deck.motion, picker: $picker, refresh: refresh)
                }
            }
            .onReceive(deck.motion.$expanded.removeDuplicates()) { value in
                guard reveal != value else { return }
                withAnimation(deck.motion.reduced ? nil : .spring(response: 0.3, dampingFraction: 0.9)) { reveal = value }
            }
            .onChange(of: enabled) { _, show in if !show { deck.motion.reset() } }
            .onChange(of: reduced || theme.reduceMotion, initial: true) { _, value in deck.motion.reduced = value }
    }
}

@available(iOS 17.0, *)
private struct TGExpandedStories: View {
    let store: TGStore
    @ObservedObject var deck: TGListStoryDeck
    @ObservedObject var motion: TGStoryPull
    @Binding var picker: Bool
    let refresh: @MainActor () async -> Void
    @Namespace private var source
    @Environment(\.tgTheme) private var theme
    @Environment(\.layoutDirection) private var direction

    /// Left and right refer to physical edges; do not reverse the stories or
    /// alter the scrolling order in right-to-left languages.
    private var trayAlignment: Alignment {
        switch theme.presentation.storyAlignment {
        case "left": direction == .rightToLeft ? .trailing : .leading
        case "right": direction == .rightToLeft ? .leading : .trailing
        default: .center
        }
    }

    var body: some View {
        Group {
            if deck.current && (motion.progress > 0 || motion.expanded) {
                GeometryReader { proxy in
                    let count = min(deck.order.count + 1, 5)
                    let itemWidth = min(88, max(68, (proxy.size.width - 16) / CGFloat(count)))
                    ScrollView(.horizontal) {
                        LazyHStack(alignment: .top, spacing: 0) {
                            item(deck.own, width: itemWidth)
                            ForEach(deck.order, id: \.self) { peer in
                                if let group = deck.peers[peer] { item(group, width: itemWidth) }
                            }
                        }
                        // During a pull the initial proposed height is zero.
                        // Pin the lazy stack too, or it can centre 94 pt buttons
                        // in a single line of text, behind the navigation bar.
                        .frame(height: TGStoryPull.height - 2, alignment: .top)
                        .padding(.horizontal, 8)
                        .frame(minWidth: proxy.size.width, alignment: trayAlignment)
                    }
                    .scrollIndicators(.hidden)
                    .scrollClipDisabled(motion.progress < 1)
                    // Keep the horizontal scroll view inside the 96 pt tray.
                    // A scroll view flush to the edge expands into the top
                    // safe area and centres the photos behind the toolbar.
                    .padding(.vertical, 1)
                    .simultaneousGesture(DragGesture(minimumDistance: theme.presentation.gestures.drag(12)).onEnded { value in
                        let delta = value.translation
                        if motion.expanded && delta.height < -theme.presentation.gestures.swipe(32) && abs(delta.height) > abs(delta.width) {
                            motion.toggle()
                        }
                    })
                }
                .frame(height: TGStoryPull.height)
                .transition(.opacity)
            }
        }
        .frame(height: motion.expanded ? TGStoryPull.height : 0, alignment: .top)
        .task(id: motion.expanded) {
            guard motion.expanded else { return }
            // UIKit preserves the visible content when an inset appears during
            // deceleration. Settle at the new top, including the search row.
            do { try await Task.sleep(for: .milliseconds(90)) } catch { return }
            motion.revealTop()
        }
        .allowsHitTesting(motion.expanded)
        .accessibilityHidden(!motion.expanded)
        .onChange(of: motion.refreshNonce) {
            Task { await refresh(); await deck.refresh(force: true) }
        }
    }

    private func item(_ group: TGStoryGroup?, width: CGFloat) -> some View {
        let name = group?.own == false ? group?.name ?? "" : store.t("Your stories")
        return Button {
            if let group { deck.open(group.peer, source: source) }
            else { picker = true }
        } label: {
            VStack(spacing: 8) {
                TGStoryFace(store: store, group: group, size: 52)
                    .overlay(alignment: .bottomTrailing) {
                        if group == nil {
                            Image(systemName: "plus.circle.fill").font(.system(size: 19, weight: .bold))
                                .symbolRenderingMode(.palette).foregroundStyle(.white, theme.strong)
                        }
                    }
                    .padding(4)
                    .tgZoomSource(group?.peer ?? 0, in: source, !theme.reduceMotion, circle: 60)
                    .modifier(TGStoryFan(origin: group.flatMap { motion.origins[$0.peer] },
                                         progress: motion.progress, reduced: motion.reduced))
                Text(verbatim: name).font(theme.font(.caption))
                    .opacity(motion.progress)
                    .foregroundStyle(group?.unread == true && group?.own == false ? theme.text : theme.secondary)
                    .minimumScaleFactor(group?.own == false ? 1 : 0.78)
                    .lineLimit(1).truncationMode(.tail)
            }
            .frame(width: width, height: TGStoryPull.height - 2)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(group == nil ? store.t("Publish story") : name)
        .accessibilityValue(group?.live == true ? store.t("Live") : "")
        .overlay(alignment: .top) {
            if group?.own == true {
                // The avatar still opens my existing stories. Only the plus adds another one.
                Button { picker = true } label: {
                    Image(systemName: "plus.circle.fill").font(.system(size: 19, weight: .bold))
                        .symbolRenderingMode(.palette).foregroundStyle(.white, theme.strong)
                        .frame(width: 30, height: 30).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(store.t("Publish story"))
                .frame(width: 64, height: 66, alignment: .bottomTrailing)
                .opacity(motion.progress)
            }
        }
    }
}

/// The title is hosted by UINavigationBar, outside the list's SwiftUI tree.
/// Interpolate between actual window coordinates, also in split view or RTL.
@available(iOS 17.0, *)
private struct TGStoryFan: ViewModifier {
    let origin: CGPoint?
    let progress: CGFloat
    let reduced: Bool
    @State private var target: CGPoint?

    func body(content: Content) -> some View {
        let travel = reduced ? 0 : 1 - progress
        let delta = CGSize(width: ((origin?.x ?? 0) - (target?.x ?? 0)) * travel,
                           height: ((origin?.y ?? 0) - (target?.y ?? 0)) * travel)
        return content
            .scaleEffect(1 - (1 - 24.0 / 52.0) * travel)
            .offset(origin != nil && target != nil ? delta : .zero)
            .opacity(origin == nil || reduced ? progress : min(1, progress * 2.5))
            .background {
                if progress < 1 && origin != nil && !reduced {
                    Color.clear.onGeometryChange(for: CGPoint.self) { proxy in
                        let frame = proxy.frame(in: .global)
                        return CGPoint(x: frame.midX, y: frame.midY)
                    } action: { target = $0 }
                }
            }
    }
}
