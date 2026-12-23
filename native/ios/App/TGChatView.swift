// 4.0 phase 2b: the open chat on iOS. The pieces both designs share (the conversation's list with
// earlier pages, following the newest message, swipe to reply, the composer's text and focus) and
// «Clásico»'s screen, drawn as app.js's chatView: «< Name» bar, the web's messages (`.msg`: who and
// time, «» forwarded», the reply quote, the text, reactions, «edited ✓✓»), the message's menu and
// the composer «… >». «Moderno» draws its own screen with the same pieces (TGModernChatView.swift).
// As native/android/App/TGChatView.kt.
import AVFoundation
import SwiftUI

// MARK: shared by both designs

/// LazyVStack may prepare rows before they are visible. Observe only crossings of the two edges,
/// not each point of a drag, and never install a gesture over the conversation.
private struct TGScrollEdges: Equatable {
    let top: Bool
    let bottom: Bool
    /// 5.1: far enough from the newest message (half a screen) for the button that goes down to it.
    var far = false
    /// 5.1: within a screen and a half of the oldest loaded message: the earlier page is fetched from here, so in
    /// normal reading it is there before the reader reaches the top (it was asked for only at the very top).
    var nearTop = false
    var needsPageNow = false
    var usableEnd: CGFloat = 0

    func coveredEnd(since last: Self) -> Bool {
        // SwiftUI first shortens the visible rect, then restores its height
        // while increasing the inset. Treat both reports as the same change.
        last.bottom && !bottom && usableEnd > 0 && usableEnd < last.usableEnd - 1
    }
}

/// The visible rect includes content under an overlaid composer. Use the same
/// inset-adjusted end for tracking and for correcting the first estimated page.
private enum TGHistoryEnd {
    static func offset(content: CGFloat, height: CGFloat, inset: CGFloat) -> CGFloat {
        content + inset - height
    }
}

/// In a Mac window a wheel or Page Up animation has an absolute destination. Prepending
/// messages during it moves that destination to a different message. Fetch immediately,
/// then use the first pause to insert the page while there's still space above the reader.
@MainActor private final class TGHistoryMotion {
    var anchor: (first: Int64, earliest: Int64, visible: Int64, point: UnitPoint)?
    var session: UUID?
    var downRevision = 0
    var jumpRevision = 0
    var placeholderDrag = false
    var finishWhenIdle = false
    var insetCorrection: Task<Void, Never>?
    var tracking = false
    var scrolling = false
    var animating = false
    var needsPageNow = false

    func beforeInsert() async {
        guard TGMac.running, scrolling, animating || !needsPageNow else { return }
        // Never hold the page through a long continuous scroll or when nearing the edge.
        for _ in 0..<24 {
            do { try await Task.sleep(nanoseconds: 16_000_000) } catch { return }
            if !scrolling || (!animating && needsPageNow) { return }
        }
    }
}

/// Capture the *old* geometry before UIKit rotates the scene. The scroll view
/// can also be recreated by split navigation, so keep the last idle point too.
@available(iOS 17.0, *)
private struct TGHistoryTransition: UIViewControllerRepresentable {
    let capture: () -> Void
    let probe: TGScrollProbeBox

    final class Observer: UIViewController {
        var capture: (() -> Void)?
        weak var probe: TGScrollProbeBox?
        private weak var history: UIScrollView?
        private var page: UIView?

        // Keep only an ephemeral system view of the existing viewport. UIKit
        // rotates that page while SwiftUI lays out the new widths behind it.
        override func viewWillTransition(to size: CGSize, with coordinator: UIViewControllerTransitionCoordinator) {
            defer { super.viewWillTransition(to: size, with: coordinator) }
            guard let window = viewIfLoaded?.window else { return }
            finish()
            capture?()
            guard coordinator.isAnimated, !UIAccessibility.isReduceMotionEnabled,
                  let list = probe?.scroll, list.window === window,
                  !list.isTracking, !list.isDecelerating, list.alpha == 1, !list.isHidden,
                  !list.bounds.isEmpty, let page = list.snapshotView(afterScreenUpdates: false) else { return }
            self.page = page
            history = list
            page.isUserInteractionEnabled = false
            page.accessibilityElementsHidden = true
            page.frame = list.convert(list.bounds, to: view)
            page.autoresizingMask = [.flexibleLeftMargin, .flexibleRightMargin, .flexibleTopMargin, .flexibleBottomMargin]
            view.clipsToBounds = true
            view.addSubview(page)
            UIView.performWithoutAnimation { list.alpha = 0 }
            let accepted = coordinator.animate(alongsideTransition: nil) { [weak self, weak page] _ in
                guard let self, self.page === page else { return }
                self.finish()
            }
            if !accepted { finish() }
        }

        func finish() {
            if let history { UIView.performWithoutAnimation { history.alpha = 1 } }
            page?.removeFromSuperview()
            page = nil
            history = nil
        }

        override func viewWillDisappear(_ animated: Bool) {
            finish()
            super.viewWillDisappear(animated)
        }
    }
    func makeUIViewController(context: Context) -> Observer {
        let observer = Observer()
        observer.view.isUserInteractionEnabled = false
        observer.view.backgroundColor = .clear
        return observer
    }
    func updateUIViewController(_ observer: Observer, context: Context) {
        observer.capture = capture
        observer.probe = probe
    }
    static func dismantleUIViewController(_ observer: Observer, coordinator: ()) { observer.finish(); observer.capture = nil }
}

/// 5.1: what decides whether the earlier page is wanted; the fetch runs again whenever any of it changes, so it
/// can never stay waiting with the reader at the top (a page that came, a request that ended or failed).
private struct TGEarlierKey: Hashable {
    let armed: Bool
    let first: TGMessage.ID?
    let loading: Bool
    let failures: Int
    let retry: Int
}

private struct TGScrollTracking: ViewModifier {
    let motion: TGHistoryMotion
    let coveredEnd: () -> Void
    let edges: (TGScrollEdges) -> Void
    let moving: (Bool) -> Void

    func body(content: Content) -> some View {
        if #available(iOS 18.0, *) {
            content
                .onScrollGeometryChange(for: TGScrollEdges.self) { geometry in
                    // SwiftUI reports a container already reduced by both insets.
                    // visibleRect reaches under the composer, so discount its
                    // bottom inset exactly once, including a docked keyboard.
                    let below = TGHistoryEnd.offset(content: geometry.contentSize.height, height: geometry.visibleRect.maxY,
                                                    inset: geometry.contentInsets.bottom)
                    // A Mac wheel can cover a whole window in one step. Start one window
                    // earlier once the reader actually leaves the bottom, never on open.
                    let height = geometry.visibleRect.height
                    let viewport = TGMac.running ? height : geometry.containerSize.height
                    let lead: CGFloat = TGMac.running && below > height * 0.4 ? 2.5 : 1.5
                    return TGScrollEdges(top: geometry.visibleRect.minY <= 8, bottom: below <= 16,
                                         far: below > max(160, viewport / 2),
                                         nearTop: geometry.visibleRect.minY <= height * lead,
                                         needsPageNow: TGMac.running && geometry.visibleRect.minY <= geometry.visibleRect.height * 0.4,
                                         usableEnd: (height - geometry.contentInsets.bottom).rounded())
                } action: { previous, next in
                    if next.coveredEnd(since: previous) { coveredEnd() }
                    motion.needsPageNow = next.needsPageNow
                    edges(next)
                }
                .onScrollPhaseChange { _, phase in
                    motion.tracking = phase == .tracking
                    motion.animating = phase == .animating
                    motion.scrolling = phase != .idle
                    if phase == .interacting { moving(true) }
                    if phase == .idle { moving(false) }
                }
        } else {
            content
        }
    }
}

/// 5.1: where the conversation's scroll view keeps its content. It opens at the newest message and a short chat sits
/// by the composer; when the content changes size it holds the bottom (new messages follow the reader there, an
/// earlier page and rows measured as they come grow above without moving what is read), except in the one update
/// where a message arrives below a reader scrolled up: from iOS 18 they keep the messages they read (the bottom
/// anchor moved them up by the new message's height).
@available(iOS 17.0, *)
private struct TGBottomAnchor: ViewModifier {
    let follow: UnitPoint?
    /// 5.1: iOS 17 has one anchor for everything: the bottom at the end, while scrolling and when a page lands above;
    /// the top while reading back and still, so a message, a reaction or a photo below no longer moves what is read.
    var legacy: UnitPoint = .bottom

    func body(content: Content) -> some View {
        if #available(iOS 18.0, *) {
            content
                .defaultScrollAnchor(.bottom, for: .initialOffset)
                .defaultScrollAnchor(.bottom, for: .alignment)
                .defaultScrollAnchor(follow, for: .sizeChanges)
        } else {
            content.defaultScrollAnchor(legacy)
        }
    }
}

/// 5.1: the UIKit scroll view under the conversation, for iOS 17, which has no scroll phases: whether it is held or
/// still gliding (a correction of the position then would stop the fling dead).
@available(iOS 17.0, *)
@MainActor private final class TGScrollProbeBox {
    weak var scroll: UIScrollView?
    var moving: Bool { scroll.map { $0.isDragging || $0.isDecelerating } ?? false }
    /// 5.1: iOS 17: whether the list is held or gliding, and whether it is half a screen or more from the newest
    /// message (the button down came after scrolling one point). Called when either changes.
    var report: ((_ moving: Bool, _ far: Bool) -> Void)?
    private var watch: NSKeyValueObservation?
    private var last: (moving: Bool, far: Bool) = (false, false)
    private var idle: Task<Void, Never>?

    func attach(_ list: UIScrollView) {
        guard scroll !== list else { return }
        scroll = list
        if #available(iOS 18.0, *) { return }
        watch = list.observe(\.contentOffset, options: []) { [weak self] _, _ in
            MainActor.assumeIsolated { self?.check() }
        }
    }

    func finishOpening() {
        guard let scroll, scroll.window != nil, !scroll.isTracking, !moving, scroll.bounds.height > 0 else { return }
        let end = TGHistoryEnd.offset(content: scroll.contentSize.height, height: scroll.bounds.height,
                                      inset: scroll.adjustedContentInset.bottom)
        guard end.isFinite, end - scroll.contentOffset.y > 1 else { return }
        scroll.setContentOffset(CGPoint(x: scroll.contentOffset.x, y: end), animated: false)
    }

    func check() {
        guard let scroll else { return }
        let moving = scroll.isDragging || scroll.isDecelerating
        let below = TGHistoryEnd.offset(content: scroll.contentSize.height, height: scroll.bounds.height,
                                        inset: scroll.adjustedContentInset.bottom) - scroll.contentOffset.y
        let viewport = scroll.bounds.height - scroll.adjustedContentInset.top - scroll.adjustedContentInset.bottom
        let far = below > max(160, (TGMac.running ? scroll.bounds.height : viewport) / 2)
        if moving != last.moving || far != last.far {
            last = (moving, far)
            report?(moving, far)
        }
        // The offset stops changing when a glide ends: look once more after it.
        idle?.cancel()
        guard moving else { return }
        idle = Task { [weak self] in
            try? await Task.sleep(for: .milliseconds(150))
            guard !Task.isCancelled else { return }
            self?.check()
        }
    }
}

@available(iOS 17.0, *)
private struct TGScrollProbe: UIViewRepresentable {
    let box: TGScrollProbeBox

    final class Probe: UIView {
        var box: TGScrollProbeBox?
        override func didMoveToWindow() {
            super.didMoveToWindow()
            var parent = superview
            while let view = parent {
                if let list = view as? UIScrollView { box?.attach(list); break }
                parent = view.superview
            }
        }
    }

    func makeUIView(context: Context) -> Probe {
        let view = Probe()
        view.box = box
        view.isUserInteractionEnabled = false
        return view
    }

    func updateUIView(_ uiView: Probe, context: Context) { uiView.box = box }
}

/// 5.1: down to the newest message, shown as soon as the reader is away from it (it only came after going to an old
/// message and waited for the network). It scrolls at once; after going to an old message it fetches the newest ones,
/// turning while they come, and goes down once.
@available(iOS 17.0, *)
private struct TGDownButton: View {
    let label: String
    let busy: Bool
    /// 5.1: messages that came in below while reading history, on the button as Telegram's.
    var count = 0
    var reaction = false
    var poll = false
    var mention = false
    let action: () -> Void
    @Environment(\.tgTheme) private var theme

    var body: some View {
        face
            .overlay(alignment: .top) {
                if count > 0 {
                    Text(verbatim: count > 999 ? "999+" : "\(count)")
                        .font(theme.modern ? .system(size: 12, weight: .semibold) : theme.ems(0.75, bold: true))
                        .monospacedDigit()
                        .foregroundStyle(reaction ? Color.white : theme.background)
                        .padding(.horizontal, 6).frame(minWidth: 20, minHeight: 20)
                        .background(reaction ? Color.blue : theme.strong, in: Capsule())
                        .offset(y: theme.modern ? 2 : 0)
                        .allowsHitTesting(false)
                        .transition(.scale.combined(with: .opacity))
                }
            }
            .animation(theme.reduceMotion ? nil : theme.spring, value: count > 0)
            .accessibilityValue(count > 0 ? "\(count)" : "")
    }

    @ViewBuilder private var face: some View {
        if theme.modern {
            Button(action: action) {
                ZStack {
                    if busy {
                        ProgressView().tint(theme.controlStrong)
                    } else {
                        Image(systemName: mention ? "at" : poll ? "chart.bar.fill" : reaction ? "heart" : "chevron.down").font(.system(size: 16, weight: .semibold))
                            .foregroundStyle(theme.controlStrongStyle)
                    }
                }
                .frame(width: 42, height: 42)
                .background(theme.fill(theme.panel), in: Circle())
                .overlay(Circle().stroke(theme.line, lineWidth: 0.5))
                .contentShape(Circle())
            }
            .buttonStyle(.plain)
            .padding(12)
            .accessibilityLabel(label)
        } else {
            TGButton(mention ? "@" : poll ? "▥" : reaction ? "♡" : "v", label: label, action: action)
                .opacity(busy ? 0 : 1)
                .overlay { if busy { TGSpinner(color: theme.muted, size: 0.85) } }
                .background(theme.barStyle)
                .padding(theme.emLength(0.6))
        }
    }
}

/// Only unread reaction chips participate in visibility tracking. A lazy row's
/// appearance is not proof that the reaction at the end of the row is on screen.
@available(iOS 17.0, *)
@MainActor private final class TGReactionViewport: ObservableObject {
    @Published private(set) var exposed: Set<Int64> = []
    @Published private(set) var busy = false
    private var sources: [UUID: Int64] = [:]
    private var request: Task<Void, Never>?
    private var token = UUID()
    private var attempted: Set<Int64> = []

    func update(_ key: UUID, _ id: Int64?) {
        guard sources[key] != id else { return }
        sources[key] = id
        let now = Set(sources.values)
        if now != exposed {
            attempted.formIntersection(now)
            exposed = now
        }
    }

    func submit(_ action: TGConversation.ReactionRead, to conversation: TGConversation,
                send: @escaping @MainActor (TGConversation, TGConversation.ReactionRead, Set<Int64>) async -> Void = {
                    await $0.readReactions($1, ids: $2)
                }) {
        guard !busy else { return }
        let ids = exposed.subtracting(attempted)
        if action == .seen {
            guard !ids.isEmpty else { return }
            // No retry loop if the connection drops. A fresh exposure retries.
            attempted.formUnion(ids)
        } else {
            attempted.removeAll()
        }
        let key = UUID()
        token = key
        busy = true
        request = Task { [weak self, weak conversation] in
            if let conversation { await send(conversation, action, ids) }
            guard let self, self.token == key else { return }
            self.request = nil
            self.busy = false
        }
    }

    func stop() {
        token = UUID()
        request?.cancel()
        request = nil
        attempted.removeAll()
        busy = false
    }
}

@available(iOS 17.0, *)
private struct TGReactionViewportKey: EnvironmentKey {
    static let defaultValue: TGReactionViewport? = nil
}

@available(iOS 17.0, *)
private extension EnvironmentValues {
    var tgReactionViewport: TGReactionViewport? {
        get { self[TGReactionViewportKey.self] }
        set { self[TGReactionViewportKey.self] = newValue }
    }
}

@available(iOS 17.0, *)
private struct TGReactionMarker: View {
    let id: Int64
    @Environment(\.tgReactionViewport) private var viewport
    @State private var key = UUID()

    var body: some View {
        Color.clear
            .onGeometryChange(for: Bool.self) { proxy in
                guard let visible = proxy.bounds(of: .scrollView), proxy.size.height > 0 else { return false }
                let rect = CGRect(origin: .zero, size: proxy.size)
                return rect.intersection(visible).height >= min(18, rect.height * 0.6)
            } action: { shown in viewport?.update(key, shown ? id : nil) }
            .onDisappear { viewport?.update(key, nil) }
            .allowsHitTesting(false)
            .accessibilityHidden(true)
    }
}

@available(iOS 17.0, *)
struct TGReactionExposure: ViewModifier {
    let id: Int64
    let unseen: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgMenuPreview) private var preview
    @State private var pulse = false

    init(message: TGMessage) {
        id = message.id
        unseen = message.unseenReaction
    }

    func body(content: Content) -> some View {
        content
            .background { if unseen && !preview { TGReactionMarker(id: id).id(id) } }
            .scaleEffect(pulse ? 1.14 : 1)
            .onChange(of: unseen) { before, after in
                guard before, !after, !preview, !theme.reduceMotion else { return }
                withAnimation(.easeOut(duration: 0.14)) { pulse = true }
                completion: { withAnimation(.easeInOut(duration: 0.21)) { pulse = false } }
            }
    }
}

/// Keep scene phase, badge updates and exposure changes local to the floating
/// buttons. They never invalidate the conversation list while it scrolls.
@available(iOS 17.0, *)
private struct TGReactionNavigation: View {
    @ObservedObject var conversation: TGConversation
    @ObservedObject var chats: TGChatList
    @ObservedObject var viewport: TGReactionViewport
    let settled: Bool
    var votes = false
    var mentions = false

    private struct PollOffer: Equatable {
        let session: Int
        let peer: Int64?
        let topic: Int64?
    }
    private var context: PollOffer {
        PollOffer(session: conversation.store.revision, peer: conversation.peer, topic: conversation.threadRoot)
    }
    @State private var offer: PollOffer?

    private func submit(_ action: TGConversation.ReactionRead) {
        let origin = context
        viewport.submit(action, to: conversation) { [votes, mentions] model, operation, ids in
            await model.readReactions(operation, ids: ids, votes: votes, mentions: mentions) {
                if phase == .active, context == origin { offer = origin }
            }
        }
    }
    @State private var phase: ScenePhase = .inactive
    @Environment(\.tgTheme) private var theme

    private struct Batch: Equatable {
        let account: String?
        let peer: Int64?
        let topic: Int64?
        let revision: Int
        let ids: Set<Int64>
    }

    var body: some View {
        let store = conversation.store
        let count = mentions ? conversation.unreadMentionCount : votes ? conversation.unreadPollCount : conversation.unreadReactionCount
        let enabled = count > 0 && !conversation.loading && !conversation.finding && phase == .active
        let ready = enabled && settled && !viewport.busy
        let batch = Batch(account: conversation.account, peer: conversation.peer, topic: conversation.topic?.id,
                          revision: conversation.focusRevision, ids: ready ? viewport.exposed : [])
        ZStack {
            if count > 0 && !conversation.finding {
                TGDownButton(label: store.t(mentions ? "Next mention" : votes ? "Next poll" : "Next reaction"), busy: viewport.busy, count: count, reaction: !votes, poll: votes, mention: mentions) {
                    if enabled { submit(.next) }
                }
                .accessibilityIdentifier(mentions ? "mentions.next" : votes ? "poll.next" : "reactions.next")
                .accessibilityHint(store.t(mentions ? "Mentions" : votes ? "Unread poll votes" : "Unread reactions"))
                .contextMenu {
                    Button {
                        if mentions { offer = context } else { submit(.all) }
                    } label: { Label(store.t(mentions ? "Mark all mentions as read" : votes ? "Mark all poll votes as read" : "Mark all reactions as read"), systemImage: "checkmark.circle") }
                }
                .accessibilityAction(named: store.t(mentions ? "Mark all mentions as read" : votes ? "Mark all poll votes as read" : "Mark all reactions as read")) {
                    if enabled { if mentions { offer = context } else { submit(.all) } }
                }
                .disabled(!enabled || viewport.busy)
                .transition(.scale.combined(with: .opacity))
            }
        }
        .animation(theme.reduceMotion ? nil : theme.spring, value: count > 0)
        .task(id: batch) {
            // Poll jumps never clear votes implicitly. Only the explicit action
            // in the menu acts on the entire chat or topic.
            guard !votes, !batch.ids.isEmpty else { return }
            do { try await Task.sleep(for: .milliseconds(260)) } catch { return }
            guard !Task.isCancelled, batch.ids == viewport.exposed,
                  conversation.focusRevision == batch.revision else { return }
            submit(.seen)
        }
        .alert(store.t(mentions ? "Mark all mentions as read" : "Mark all poll votes as read"), isPresented: Binding(
            get: { (votes || mentions) && count > 0 && offer == context },
            set: { if !$0 { offer = nil } }
        ), presenting: offer) { origin in
            Button(store.t(mentions ? "Mark all mentions as read" : "Mark all poll votes as read")) {
                if enabled, context == origin { submit(.all) }
            }
            .accessibilityIdentifier(mentions ? "mentions.all" : "poll.all")
            Button(store.t("Cancelar"), role: .cancel) {}
        }
        .tgOnScenePhase(initial: true) { next in
            phase = next
            if phase != .active { offer = nil; viewport.stop() }
        }
        .onChange(of: context) { offer = nil; viewport.stop() }
        .onChange(of: conversation.account) { offer = nil; viewport.stop() }
        .onChange(of: count) { if count == 0 { offer = nil } }
        .onDisappear { offer = nil; viewport.stop() }
    }
}

/// The conversation's lines in a scroll view: oldest at the top, the newest by the composer; the
/// page before when the top comes into view, and down to new messages when it was at the bottom.
@available(iOS 17.0, *)
struct TGConversationList<Row: View>: View {
    @ObservedObject var conversation: TGConversation
    let menuHost: TGMessageMenuHost
    let spacing: CGFloat
    let padding: EdgeInsets
    @ViewBuilder let row: (TGChatLine) -> Row
    @Environment(\.tgTheme) private var theme
    @State private var atBottom = true
    @State private var settled = false
    @State private var interacted = false
    @State private var rebuilt = false
    @State private var lit: Int64?
    @State private var going = false
    @State private var topInView = false
    /// 5.1: the row heading the history (loading, retry or «Beginning of the conversation») is on screen: the
    /// floating day stays away so the two never overlap.
    @State private var edgeInView = false
    /// 5.1: near enough to the top to fetch the earlier page (iOS 18; iOS 17 has only `topInView`).
    @State private var nearTop = false
    /// 5.1: iOS 17: the rows among the first `nearRows` in view (forgotten when a page lands above them).
    @State private var nearIDs = Set<TGChatRows.Key>()
    private static var nearRows: Int { 15 }
    /// 5.1: «Reintentar» tapped on the top row after the earlier page failed a few times.
    @State private var retry = 0
    /// The last tap of «Reintentar» already answered (kept out of the task's key so answering it does not cancel it).
    @State private var retried = 0
    @State private var moving = false
    /// 5.1: iOS 17: the list held or gliding (from its scroll view; iOS 18 has `moving`).
    @State private var gliding = false
    /// 5.1: away from the newest message (the button down shows), and the newest page being fetched for it.
    @State private var far = false
    @State private var fetchingLatest = false
    /// 5.1 (C3-9): the newest message when the reader left the bottom; what came after it is counted on «Bajar».
    @State private var bottomMark: Int64?
    @State private var probe = TGScrollProbeBox()
    /// 5.1: the list's ends as last drawn, to tell a message that just arrived below (TGBottomAnchor).
    @State private var seenNewest: TGMessage.ID?
    @State private var seenOldest: TGMessage.ID?
    /// 5.1: the day of the top message in view, shown over the list while the reader scrolls (iOS 18).
    @State private var motion = TGHistoryMotion()
    @State private var visible = TGVisibleRows()
    @State private var reactionViewport = TGReactionViewport()
    @State private var mentionViewport = TGReactionViewport()
    @State private var pollViewport = TGReactionViewport()
    @State private var compactNavigation = false
    @State private var topDay: String?
    @State private var showsDay = false
    @State private var historyWidth: CGFloat = 0

    private func rememberPosition() {
        guard !TGMac.running, motion.session == conversation.readingSession, settled, !going,
              !fetchingLatest, historyWidth > 0 else { return }
        if atBottom, !conversation.detached {
            conversation.readingPoint = .init(id: nil, fraction: 1, screen: 1, width: historyWidth, focus: conversation.focusRevision)
        } else if let point = menuHost.readingPoint(width: historyWidth, focus: conversation.focusRevision) {
            conversation.readingPoint = point
        } else {
            // Selection mode disables the message menus and their bubble geometry.
            let ids = visible.ids.sorted()
            conversation.readingPoint = ids.isEmpty ? nil : .init(id: ids[ids.count / 2], fraction: 0.5,
                screen: 0.5, width: historyWidth, focus: conversation.focusRevision)
        }
    }

    // A delayed layout pass must not compete with fingers, a trackpad,
    // a restored position, a jump, or the first unread message.
    private var canFollowEnd: Bool {
        motion.session == conversation.readingSession && !going && !moving && !gliding &&
        !motion.scrolling && !motion.tracking && !motion.animating && !fetchingLatest &&
        !probe.moving && probe.scroll?.isTracking != true && !conversation.detached && conversation.focus == nil
    }

    private var canCorrectOpening: Bool {
        canFollowEnd && !interacted && !conversation.rowsEmpty && conversation.pending.isEmpty &&
        conversation.firstUnread == nil && !conversation.unreadPlaced && conversation.readingPoint?.id == nil
    }

    private func restorePosition(_ proxy: ScrollViewProxy) async {
        guard historyWidth > 0, let point = conversation.readingPoint,
              point.width != historyWidth, !going, !moving, !gliding else { return }
        // Refine after the first layout and again as the transition settles.
        // Width changes cancel this task. A drag, jump or chat change invalidates the point.
        for delay in [0, 32, 90, 230] {
            if delay > 0 {
                do { try await Task.sleep(for: .milliseconds(delay)) } catch { return }
            }
            guard !Task.isCancelled, conversation.readingPoint == point,
                  motion.session == conversation.readingSession, !motion.tracking, probe.scroll?.isTracking != true,
                  conversation.focusRevision == point.focus,
                  !going, !moving, !gliding, !fetchingLatest else { return }
            if let id = point.id {
                guard conversation.message(id) != nil else { return }
                // A new split column can discard the first request while its initial
                // bottom anchor is applied. Retry only while the target is off screen.
                if !menuHost.alignReadingPoint(point), delay == 0 || !visible.ids.contains(id) {
                    proxy.scrollTo(conversation.rows.rowID(id), anchor: .center)
                }
            } else if !conversation.detached, delay == 0 || !atBottom {
                proxy.scrollTo("bottom", anchor: .bottom)
            }
            interacted = true
            settled = true
        }
        rememberPosition()
    }

    /// 5.1: a chat with unread messages opens at the first of them, under «Unread messages», as Telegram and
    /// WhatsApp do (it opened at the newest, and the reader had to look for where they stopped).
    private func placeUnread(_ proxy: ScrollViewProxy) {
        guard !conversation.unreadPlaced, !moving, conversation.focus == nil, let first = conversation.firstUnread,
              conversation.message(first) != nil else { return }
        conversation.unreadPlaced = true
        proxy.scrollTo(conversation.rows.rowID(first), anchor: .top)
    }

    private func seen(_ id: Int64, _ shown: Bool) {
        if shown { visible.ids.insert(id) } else { visible.ids.remove(id) }
        guard let top = visible.ids.min(), let seconds = conversation.message(top)?.date else { return }
        let day = TGClock.day(seconds, conversation.store)
        if day != topDay { topDay = day }
    }

    /// 5.1: what stays put when rows change height. At the end, the newest message. While reading back and the list
    /// is still, the top: a reaction, an edit or a photo below no longer moves what is read. While scrolling (rows
    /// above are measured as they come) and when an earlier page lands above, the bottom.
    private var sizeAnchor: UnitPoint? {
        if atBottom || moving { return holdsBottom ? .bottom : nil }
        let prepended = seenOldest != nil && conversation.messages.first?.id != seenOldest
        return prepended ? .bottom : .top
    }

    /// 5.1: iOS 17's one anchor (TGBottomAnchor.legacy): the top only for a reader scrolled up and still, when no
    /// earlier page landed above in this update.
    private var legacyAnchor: UnitPoint {
        let prepended = seenOldest != nil && conversation.messages.first?.id != seenOldest
        return atBottom || gliding || going || prepended ? .bottom : .top
    }

    /// 5.1: false only in the update where a message arrives below a reader scrolled up and nothing changed above.
    private var holdsBottom: Bool {
        let newest = conversation.messages.last?.id
        let arrivedBelow = seenNewest != nil && newest != seenNewest && conversation.messages.first?.id == seenOldest
        return atBottom || !arrivedBelow
    }

    /// 5.1: down to the newest message: at once when it is loaded, after fetching it after going to an old one.
    private func down(_ proxy: ScrollViewProxy) {
        motion.downRevision &+= 1
        let request = motion.downRevision, session = conversation.readingSession, focus = conversation.focusRevision
        conversation.readingPoint = nil
        // 5.1: back first to where the reader went to a reply's original from.
        while let back = conversation.returnTo.popLast() {
            if conversation.message(back) != nil {
                Task { await conversation.jump(back) }
                return
            }
        }
        if conversation.detached {
            guard !fetchingLatest else { return }
            fetchingLatest = true
            Task {
                await conversation.latest()
                fetchingLatest = false
            }
        } else {
            going = false
            withAnimation(theme.reduceMotion ? nil : .easeInOut(duration: 0.3)) { proxy.scrollTo("bottom", anchor: .bottom) }
            // 5.1 (C3-9): a long way up, the rows on the way were only estimated and the animated scroll stopped a
            // screen or more short: once it ends, the bottom again, without animation.
            Task { @MainActor in
                do { try await Task.sleep(for: .milliseconds(theme.reduceMotion ? 50 : 340)) } catch { return }
                guard request == motion.downRevision, motion.session == session, session == conversation.readingSession,
                      focus == conversation.focusRevision, !moving, !gliding, !going, !motion.tracking,
                      !probe.moving, probe.scroll?.isTracking != true, !conversation.detached else { return }
                if !atBottom { proxy.scrollTo("bottom", anchor: .bottom) }
            }
        }
    }

    /// Messages from others that arrived below while the reader was up in the history.
    private var unseenBelow: Int {
        guard let mark = bottomMark, !conversation.detached else { return 0 }
        var count = 0
        for message in conversation.messages.reversed() {
            if message.id <= mark { break }
            if !message.out, !message.service { count += 1 }
        }
        return count
    }

    // Start near the edge, including while decelerating. Waiting for idle here
    // would cancel the same page each time the next swipe begins. Leaving the
    // edge or jumping elsewhere supersedes the request and its anchor.
    /// 5.1: one page per run; the task runs again when a page lands, a request ends or fails (TGEarlierKey), so
    /// while the reader stays near the top the next page follows, and once the page pushed the top a screen and a
    /// half away it stops (a long chat does not drain). A failed request is retried after 1, 2 and 4 seconds, then
    /// waits for «Reintentar».
    private var wantsEarlier: Bool { settled && (topInView || nearTop) && !going && !conversation.loading }

    private func earlier() async {
        guard wantsEarlier, !conversation.loadingOlder, !conversation.reachedStart, !conversation.messages.isEmpty else { return }
        let failures = conversation.olderFailures
        if failures > 0 {
            let tapped = retry != retried
            guard failures < Self.retries || tapped else { return }
            if !tapped {
                do { try await Task.sleep(for: .seconds(1 << (failures - 1))) } catch { return }
            }
            retried = retry
        } else {
            // A page that just landed moves the top away a frame later: let the edges catch up before asking for the
            // next one, so a reader who is no longer near the top does not get a second page.
            do { try await Task.sleep(for: .milliseconds(TGMac.running ? 40 : 120)) } catch { return }
        }
        guard wantsEarlier, !conversation.loadingOlder else { return }
        // The request itself is not this task's: the task's key changes as soon as it starts (`loadingOlder`), and
        // cancelling it with the key cancelled the request too, which then counted as a failure.
        await Task {
            await conversation.older(beforeInsert: motion.beforeInsert) { first, earliest in
                motion.anchor = nil
                if TGMac.running, !motion.scrolling, !going, !atBottom, let top = visible.ids.min() {
                    let target = menuHost.readingAnchor(visible.ids)
                    motion.anchor = (first, earliest, target?.id ?? top, target?.point ?? .top)
                }
            }
        }.value
    }

    /// Failed earlier pages retried by themselves (after 1, 2 and 4 seconds) before the top row asks for a tap.
    private static var retries: Int { 4 }

    private func jump(_ proxy: ScrollViewProxy) async {
        motion.jumpRevision &+= 1
        let request = motion.jumpRevision, session = conversation.readingSession
        let focus = conversation.focusRevision, activity = motion.downRevision
        lit = nil
        guard let id = conversation.focus else {
            going = false
            if settled, !moving, !gliding, !motion.tracking, !probe.moving, probe.scroll?.isTracking != true {
                proxy.scrollTo("bottom", anchor: .bottom)
            }
            return
        }
        going = true
        // A wheel, trackpad or finger can interrupt the refinement pass.
        // Clear its highlight and busy state without clearing a newer jump.
        defer {
            if motion.jumpRevision == request {
                going = false
                if lit == id { withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.4)) { lit = nil } }
            }
        }
        func canLand() -> Bool {
            !Task.isCancelled && motion.jumpRevision == request && motion.downRevision == activity &&
            motion.session == session && conversation.readingSession == session && conversation.focusRevision == focus &&
            going && !moving && !gliding && !motion.tracking && !probe.moving && probe.scroll?.isTracking != true
        }
        // Allow the newly installed page to lay out. A second request or a drag supersedes this one.
        await Task.yield()
        guard canLand() else { return }
        let row = conversation.rows.rowID(id)
        withAnimation(theme.reduceMotion ? nil : .easeInOut(duration: 0.25)) { proxy.scrollTo(row, anchor: .center) }
        lit = id
        // 5.1: the rows on the way were only estimated: once the animation ended and they are measured, land on the
        // message again (it often stopped a little above or below it).
        do { try await Task.sleep(for: .milliseconds(theme.reduceMotion ? 60 : 300)) } catch { return }
        guard canLand(), conversation.message(id) != nil else { return }
        proxy.scrollTo(row, anchor: .center)
        do { try await Task.sleep(nanoseconds: 1_200_000_000) } catch { return }
    }

    var body: some View {
        let lines = conversation.rows
        let highlighted = lit.map { lines.rowID($0) }
        let unreadKey = conversation.firstUnread.map { lines.rowID($0) }
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(spacing: spacing) {
                    if #unavailable(iOS 18.0) {
                        Color.clear.frame(height: 1)
                            .onAppear { topInView = true }
                            .onDisappear { topInView = false }
                    }
                    // 5.0.1.1: the top of what is loaded says what lies above it. While older messages remain, the
                    // loading row is already there as the reader scrolls up (shown only once the request began, it
                    // came a second before the page did); the real top says it is the beginning.
                    if !conversation.messages.isEmpty {
                        Group {
                        if !conversation.reachedStart && conversation.olderFailures >= Self.retries && !conversation.loadingOlder {
                            // 5.1: the earlier page failed again and again (offline): a tap asks once more.
                            Button { retry += 1 } label: {
                                TGHistoryEdge(text: conversation.store.t("La conexión falló durante la solicitud."), busy: false,
                                              action: conversation.store.t("Reintentar"))
                            }
                            .buttonStyle(.plain)
                            .frame(maxWidth: .infinity).padding(.vertical, 6)
                        } else if !conversation.reachedStart {
                            TGHistoryEdge(text: conversation.store.t("Loading earlier messages…"), busy: true)
                                .frame(maxWidth: .infinity).padding(.vertical, 6)
                        } else if !conversation.detached {
                            TGHistoryEdge(text: conversation.store.t("Beginning of the conversation"), busy: false)
                                .frame(maxWidth: .infinity).padding(.vertical, 6)
                        }
                        }
                        .onAppear { edgeInView = true }
                        .onDisappear { edgeInView = false }
                    }
                    ForEach(lines) { item in
                        // Give LazyVStack one child per message, including during selection.
                        VStack(spacing: 0) {
                            if item.id == unreadKey {
                                TGHistoryEdge(text: conversation.store.t("Unread messages"), busy: false)
                                    .accessibilityAddTraits(.isHeader)
                                    .frame(maxWidth: .infinity).padding(.vertical, 6)
                            }
                            // 5.1: the day above its first message, as in Telegram and WhatsApp.
                            if let day = lines.dayStart(item, fromStart: conversation.reachedStart) {
                                TGHistoryEdge(text: TGClock.day(day, conversation.store), busy: false)
                                    .accessibilityAddTraits(.isHeader)
                                    .frame(maxWidth: .infinity).padding(.vertical, 6)
                            }
                            let line = lines.line(item)
                            row(line)
                                .background {
                                    if case .message(let message) = line {
                                        if message.canSeeMention {
                                            TGReactionMarker(id: message.id)
                                                .environment(\.tgReactionViewport, mentionViewport)
                                        }
                                        ForEach(message.albumItems.filter { $0.id != message.id && $0.canSeeMention }) { child in
                                            TGReactionMarker(id: child.id)
                                                .environment(\.tgReactionViewport, mentionViewport)
                                        }
                                    }
                                    // Some old pages lack reaction chips, even when
                                    // Telegram identifies a message as the next target.
                                    if case .message(let message) = line,
                                       message.unseenReaction, message.albumReactor.reactions.isEmpty {
                                        TGReactionMarker(id: message.id)
                                    }
                                }
                                .background(highlighted == item.id ? theme.selected : .clear)
                        }
                            .id(item.id)
                            .modifier(TGRowVisibility(seen: { shown in
                                if case .message(let id) = item.id { seen(id, shown) }
                            }, legacy: { shown in
                                if shown {
                                    if item.index < Self.nearRows { nearIDs.insert(item.id); nearTop = true }
                                } else if nearIDs.remove(item.id) != nil { nearTop = !nearIDs.isEmpty }
                            }))
                    }
                    // Match the real content end, including composer clearance.
                    // Otherwise every explicit scroll or rotation loses this gap.
                    Color.clear.frame(height: 1 + padding.bottom).id("bottom")
                        .onAppear { if #unavailable(iOS 18.0) { atBottom = true; far = false } }
                        // 5.1: «Bajar» from half a screen away (TGScrollProbeBox), not one point.
                        .onDisappear { if #unavailable(iOS 18.0) { atBottom = false; if probe.scroll == nil { far = true } else { probe.check() } } }
                }
                .padding(EdgeInsets(top: padding.top, leading: padding.leading, bottom: 0, trailing: padding.trailing))
                .background { if !TGMac.running { TGScrollProbe(box: probe) } else if #unavailable(iOS 18.0) { TGScrollProbe(box: probe) } }
            }
            .environment(\.tgReactionViewport, reactionViewport)
            .onGeometryChange(for: Bool.self) { $0.size.height < 274 } action: { compactNavigation = $0 }
            .id(rebuilt)
            .background {
                if !TGMac.running { TGHistoryTransition(capture: rememberPosition, probe: probe).allowsHitTesting(false) }
            }
            .onGeometryChange(for: CGFloat.self) { $0.size.width.rounded() } action: { width in
                if !TGMac.running, width > 0 { historyWidth = width }
            }
            .onAppear { motion.session = conversation.readingSession }
            .onDisappear {
                motion.session = nil
                motion.insetCorrection?.cancel()
                motion.insetCorrection = nil
                motion.downRevision &+= 1
                motion.placeholderDrag = false
                motion.finishWhenIdle = false
                probe.report = nil
            }
            .task(id: historyWidth) { await restorePosition(proxy) }
            .modifier(TGBottomAnchor(follow: sizeAnchor, legacy: legacyAnchor))
            .onAppear {
                guard #unavailable(iOS 18.0) else { return }
                probe.report = { moving, away in
                    let stopped = gliding && !moving
                    gliding = moving
                    if moving, motion.session == conversation.readingSession {
                        motion.downRevision &+= 1
                        conversation.readingPoint = nil
                    }
                    if stopped { rememberPosition() }
                    if !atBottom { far = away }
                }
            }
            .modifier(TGScrollBoundary())
            .modifier(TGFloatingNoteLayer(store: conversation.store))
            .overlay(alignment: .top) {
                // 5.0.1.1: the loading row heads the list itself (above). This only covers a chat that has
                // nothing to show yet while its first older page is on its way.
                // 5.1: and a chat opening with nothing to show yet: the list, the composer and this row are there
                // from the first frame instead of a spinner over the whole screen.
                if conversation.firstPage == .retry, !conversation.loading, conversation.messages.isEmpty {
                    Button { conversation.retryOpening() } label: {
                        TGHistoryEdge(text: conversation.store.t(conversation.firstPageFailed ? "La conexión falló durante la solicitud." : "Cargando..."), busy: false,
                                      action: conversation.store.t("Reintentar"))
                            .padding(8).frame(minHeight: 44)
                    }
                    .buttonStyle(.plain)
                } else if conversation.loadingOlder || conversation.loading || conversation.firstPage == .waiting,
                          conversation.rowsEmpty {
                    TGDelayedLoading {
                        TGHistoryEdge(text: conversation.store.t(conversation.loadingOlder ? "Loading earlier messages…" : "Cargando..."),
                                      busy: true)
                            .padding(8).allowsHitTesting(false)
                    }
                }
            }
            .overlay(alignment: .top) {
                // 5.1: while the reader scrolls, the day of what is at the top stays over the list, and fades away a
                // moment after the list stops.
                if showsDay, !edgeInView, let topDay, !conversation.rowsEmpty {
                    TGHistoryEdge(text: topDay, busy: false)
                        .padding(.top, 6).allowsHitTesting(false).accessibilityHidden(true)
                        .transition(.opacity)
                }
            }
            .task(id: conversation.firstPage) {
                guard conversation.firstPage == .waiting else { return }
                let session = conversation.readingSession
                do { try await Task.sleep(for: .seconds(6)) } catch { return }
                conversation.allowFirstPageRetry(session: session)
            }
            .task(id: moving) {
                if moving {
                    withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.15)) { showsDay = true }
                    return
                }
                guard showsDay else { return }
                do { try await Task.sleep(for: .seconds(1.2)) } catch { return }
                withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.3)) { showsDay = false }
            }
            .overlay(alignment: .bottomTrailing) {
                // Only the button springs: animating the whole list on the jump moved every message with it.
                let stack = compactNavigation ? AnyLayout(HStackLayout(spacing: 0)) : AnyLayout(VStackLayout(spacing: 0))
                stack {
                    TGReactionNavigation(conversation: conversation, chats: conversation.store.chats,
                        viewport: mentionViewport, settled: settled && !moving && !gliding && !going && !fetchingLatest, mentions: true)
                    TGReactionNavigation(conversation: conversation, chats: conversation.store.chats,
                        viewport: pollViewport, settled: settled && !moving && !gliding && !going && !fetchingLatest, votes: true)
                    TGReactionNavigation(conversation: conversation, chats: conversation.store.chats,
                        viewport: reactionViewport, settled: settled && !moving && !gliding && !going && !fetchingLatest)
                    if (far || conversation.detached), !conversation.rowsEmpty {
                        TGDownButton(label: conversation.store.t("Bajar"), busy: fetchingLatest, count: unseenBelow) { down(proxy) }
                            .transition(.scale.combined(with: .opacity))
                    }
                }
                .animation(theme.spring, value: far || conversation.detached)
            }
            .scrollDismissesKeyboard(.interactively)
            .modifier(TGScrollTracking(motion: motion, coveredEnd: {
                // Inset-only changes (reply + keyboard) can cover the last
                // bubble without triggering SwiftUI's sizeChanges anchor.
                // Use the real end, never an animated scroll through the list.
                guard canFollowEnd, conversation.readingPoint?.id == nil else { return }
                let session = conversation.readingSession, revision = motion.downRevision
                let focus = conversation.focusRevision
                motion.insetCorrection?.cancel()
                motion.insetCorrection = Task { @MainActor in
                    await Task.yield()
                    guard !Task.isCancelled, motion.downRevision == revision, conversation.readingSession == session,
                          focus == conversation.focusRevision, canFollowEnd else { return }
                    proxy.scrollTo("bottom", anchor: .bottom)
                    // The system can settle the predictive bar separately. Repair
                    // only the remaining measured gap, without starting a second animation.
                    do { try await Task.sleep(for: .milliseconds(140)) } catch { return }
                    guard !Task.isCancelled, motion.downRevision == revision, conversation.readingSession == session,
                          focus == conversation.focusRevision, canFollowEnd, conversation.readingPoint?.id == nil else { return }
                    if !TGMac.running { probe.finishOpening() }
                }
            }, edges: { position in
                topInView = position.top
                atBottom = position.bottom
                far = position.far
                nearTop = position.nearTop
            }, moving: { active in
                moving = active
                if active {
                    motion.downRevision &+= 1
                    motion.placeholderDrag = conversation.rowsEmpty
                    guard !conversation.rowsEmpty else { return }
                    if motion.session == conversation.readingSession { conversation.readingPoint = nil }
                    interacted = true
                    settled = true
                    going = false
                } else if motion.placeholderDrag {
                    // The page can land between interacting and idle. An empty
                    // drag must not save a spurious position or swallow unread.
                    motion.placeholderDrag = false
                    placeUnread(proxy)
                    if motion.finishWhenIdle {
                        motion.finishWhenIdle = false
                        if !TGMac.running, !interacted, !going, conversation.focus == nil, !conversation.detached,
                           conversation.pending.isEmpty, conversation.readingPoint?.id == nil,
                           conversation.firstUnread == nil, !conversation.unreadPlaced { probe.finishOpening() }
                    }
                } else if !conversation.rowsEmpty {
                    rememberPosition()
                }
            }))
            .task {
                // Default anchoring handles the first frame. Correct a genuinely missed end once
                // (a delayed composer on wide iPad), never after a drag or a jump.
                do { try await Task.sleep(nanoseconds: 180_000_000) } catch { return }
                guard !Task.isCancelled, motion.session == conversation.readingSession else { return }
                if !settled, !atBottom, canCorrectOpening {
                    if #available(iOS 18.0, *) { proxy.scrollTo("bottom", anchor: .bottom) }
                }
                settled = true
            }
            // Large histories with tall media sometimes open past the estimated end.
            // Retest when the first actual page arrives, even if it missed the initial 180 ms.
            .task(id: !conversation.loading && !conversation.messages.isEmpty) {
                guard #available(iOS 18.0, *), !conversation.loading, !conversation.messages.isEmpty else { return }
                do { try await Task.sleep(for: .milliseconds(350)) } catch { return }
                if moving, motion.placeholderDrag { motion.finishWhenIdle = true; return }
                guard !Task.isCancelled, motion.session == conversation.readingSession, !gliding,
                      !rebuilt, !interacted, !moving, !going, !motion.tracking, !motion.animating,
                      conversation.focus == nil, !conversation.detached, conversation.pending.isEmpty,
                      conversation.readingPoint?.id == nil, conversation.firstUnread == nil,
                      !conversation.unreadPlaced else { return }
                if !visible.ids.isEmpty {
                    // LazyVStack may revise its estimated height after the first
                    // anchor. Only the opening page may still follow this end.
                    if !TGMac.running { probe.finishOpening() }
                    return
                }
                let focus = conversation.focusRevision
                let session = conversation.readingSession
                await Task.yield()
                guard !Task.isCancelled, session == conversation.readingSession,
                      focus == conversation.focusRevision, visible.ids.isEmpty, canCorrectOpening else { return }
                rebuilt = true
                proxy.scrollTo("bottom", anchor: .bottom)
            }
            // 5.1: at the bottom of an old stretch the next page comes, as the earlier one does at the top.
            .task(id: TGNewerKey(armed: settled && atBottom && conversation.detached && !going && !conversation.loading,
                                 last: conversation.newerAfter, loading: conversation.loadingNewer, failures: conversation.newerFailures)) {
                guard settled, atBottom, conversation.detached, !going, !conversation.loading, !conversation.loadingNewer,
                      conversation.newerAfter != nil, conversation.threadRoot == nil,
                      conversation.newerFailures < Self.retries else { return }
                let session = conversation.readingSession
                if conversation.newerFailures > 0 {
                    do { try await Task.sleep(for: .seconds(1 << (conversation.newerFailures - 1))) } catch { return }
                }
                guard !Task.isCancelled, motion.session == session else { return }
                await Task {
                    guard motion.session == session, conversation.readingSession == session, atBottom, !going else { return }
                    await conversation.newer()
                }.value
            }
            // While the chat opens on the messages it showed last time, `older()` waits for the first page.
            .task(id: TGEarlierKey(armed: wantsEarlier, first: conversation.messages.first?.id,
                                   loading: conversation.loadingOlder, failures: conversation.olderFailures, retry: retry)) {
                await earlier()
            }
            .onAppear {
                seenNewest = conversation.messages.last?.id
                seenOldest = conversation.messages.first?.id
                placeUnread(proxy)
            }
            .onChange(of: conversation.firstUnread) { _, _ in placeUnread(proxy) }
            .onChange(of: atBottom, initial: true) { _, bottom in
                conversation.readingHistory = !bottom
                bottomMark = bottom ? nil : (bottomMark ?? conversation.messages.last?.id)
            }
            .onChange(of: conversation.loading) { _, _ in placeUnread(proxy) }
            .onChange(of: conversation.messages.last?.id) { _, newest in seenNewest = newest }
            .onChange(of: conversation.messages.first?.id) { previous, current in
                seenOldest = current
                // On Mac, the lazy stack can retain the old absolute offset after a prepend,
                // skipping straight past the entire page. Restore the matching reading position
                // after the new indices exist, never interrupting another gesture or a jump.
                if TGMac.running, let anchor = motion.anchor {
                    motion.anchor = nil
                    if anchor.first == previous, anchor.earliest == current,
                       !motion.scrolling, !going, !atBottom, conversation.message(anchor.visible) != nil {
                        proxy.scrollTo(conversation.rows.rowID(anchor.visible), anchor: anchor.point)
                    }
                }
                // The rows that were first are no longer near the top once a page landed above them.
                if #unavailable(iOS 18.0), !nearIDs.isEmpty { nearIDs.removeAll(); nearTop = false }
                // 5.1: from iOS 18 the bottom anchor (TGBottomAnchor) keeps what is read in place as the earlier page
                // grows above it; scrolling here stopped the reader's fling dead. iOS 17 still needs it, only while
                // the list is neither held nor gliding.
                guard #unavailable(iOS 18.0) else { return }
                // Wait for ForEach to have the new indices. Scrolling inside
                // older() would still resolve the old first message to index 0.
                guard settled, topInView, !going, !probe.moving, let previous, let current, current < previous,
                      conversation.message(previous) != nil else { return }
                proxy.scrollTo(conversation.rows.rowID(previous), anchor: .top)
            }
            .onChange(of: lines.last?.id) { previous, _ in
                // 5.1: iOS 17 has no scroll phases: the probe says whether the list is held or gliding, so a new
                // message never yanks it from under the finger.
                guard !going, !moving, !probe.moving, !conversation.detached,
                      !motion.tracking, probe.scroll?.isTracking != true, !gliding else { return }
                // A delivered copy replaces a pending row. Don't animate a second time or pull the
                // reader back if they already scrolled away while the message was in flight.
                let replacing = previous?.isPending == true && conversation.pending.isEmpty
                // 5.1: only what was sent from here pulls the reader down (TGConversation.justSent).
                let mine = conversation.justSent && (!conversation.pending.isEmpty || conversation.messages.last?.out == true)
                if mine && !replacing { conversation.justSent = false; conversation.readingPoint = nil }
                guard atBottom || (mine && !replacing) else { return }
                let animate = settled && !replacing && !theme.reduceMotion
                withAnimation(animate ? .easeOut(duration: 0.2) : nil) { proxy.scrollTo("bottom", anchor: .bottom) }
            }
            .onChange(of: [theme.em, theme.presentation.messageFontSize]) { _, _ in
                // Reflow on a settings change keeps the newest message in view only for readers at the end.
                if atBottom, canFollowEnd { proxy.scrollTo("bottom", anchor: .bottom) }
            }
            .onChange(of: conversation.pinned.isEmpty) { _, _ in
                if atBottom, canFollowEnd { proxy.scrollTo("bottom", anchor: .bottom) }
            }
            .task(id: conversation.focusRevision) {
                // Recreating a stack must not replay a search result the reader has since scrolled past.
                if conversation.focusRevision != 0, conversation.readingPoint?.focus != conversation.focusRevision {
                    await jump(proxy)
                }
            }
        }
    }
}

/// Phase 4b: the conversation's scroll view behind a boundary SwiftUI does not see through. With the accessibility
/// text sizes the list guessed the rows it had not drawn so tall that a chat with tall media (a photo, an album)
/// opened some 1500 points past its last row and drew nothing at all, though it said it had reached its end;
/// behind it the same chat opens on its newest messages (iOS 27, text at AX-XL). Neither going to the end again
/// nor stepping first to a row before it helped without it.
@available(iOS 17.0, *)
private struct TGScrollBoundary: ViewModifier {
    func body(content: Content) -> some View { AnyView(content) }
}

/// A message slides towards its start to be answered (as app.js: 60 pt is enough, a tap of the haptic engine when it
/// is enough). Vertical drags stay the scroll view's.
/// Phase 4b: from iOS 18 a SwiftUI drag on the message kept every drag that began on it, so the chat did not
/// scroll from a message nor go back with a swipe towards its end; there a UIKit pan that only begins sideways
/// towards the start answers instead, and the other drags stay the scroll view's and the back swipe's.
/// 5.1: it follows the finger one to one up to 70 pt and resists beyond (it stopped dead at 90), measured in the
/// window so moving the message does not feed back into the measure; a drag that starts upright stays the scroll's for
/// good; and the message goes back with a spring that carries on from the finger's speed.
@available(iOS 17.0, *)
struct TGSwipeToReply: ViewModifier {
    @Environment(\.tgTheme) private var theme
    let enabled: Bool
    let rtl: Bool
    let reply: () -> Void
    @State private var shift: CGFloat = 0
    /// iOS 17: the drag's direction, decided by its first steps (true: sideways, the answer's; false: the scroll's).
    @State private var sideways: Bool?
    /// iOS 17: a drag is under way. A drag the scroll view takes over ends without `onEnded`: this resets with it,
    /// so the message never stays pulled aside nor the next drag inherits this one's direction.
    @GestureState private var dragging = false

    private var direction: CGFloat { rtl ? 1 : -1 }
    private var threshold: CGFloat { max(theme.presentation.gestures.drag(0), theme.presentation.gestures.swipe(60)) }
    private var free: CGFloat { max(70, threshold + 10) }

    func body(content: Content) -> some View {
        if #available(iOS 18.0, *) {
            content
                .gesture(TGReplyPan(enabled: enabled, direction: direction, changed: follow, ended: finish))
                .offset(x: shift * direction)
                .overlay { arrow }
        } else {
            content
                .simultaneousGesture(DragGesture(minimumDistance: theme.presentation.gestures.drag(14), coordinateSpace: .global)
                    .updating($dragging) { _, active, _ in active = true }
                    .onChanged { drag in
                        guard enabled else { return }
                        if sideways == nil {
                            sideways = abs(drag.translation.width) > abs(drag.translation.height) * 1.2
                                && drag.translation.width * direction > 0
                        }
                        guard sideways == true else { return }
                        follow(drag.translation.width)
                    }
                    .onEnded { drag in
                        let was = sideways
                        sideways = nil
                        guard was == true else { return }
                        finish(true, drag.velocity.width)
                    })
                .onChange(of: dragging) { _, active in
                    guard !active else { return }
                    sideways = nil
                    finish(false, 0)
                }
                .offset(x: shift * direction)
                .overlay { arrow }
        }
    }

    /// 5.1 (C3-18): Telegram's reply arrow in the room the message leaves, growing with the pull and full at the
    /// point where letting go replies. Sides are fixed (the pull is), whatever the layout direction.
    @ViewBuilder private var arrow: some View {
        if shift > 0 {
            let grown = min(1, shift / threshold)
            HStack(spacing: 0) {
                if !rtl { Spacer(minLength: 0) }
                Image(systemName: "arrowshape.turn.up.left.fill")
                    .font(.system(size: 14, weight: .semibold))
                    .foregroundStyle(theme.background)
                    .frame(width: 30, height: 30)
                    .background(theme.muted.opacity(0.8), in: Circle())
                    .scaleEffect(shift > threshold ? 1.1 : 0.4 + 0.6 * grown)
                    .opacity(grown)
                    .padding(.horizontal, 8)
                if rtl { Spacer(minLength: 0) }
            }
            .environment(\.layoutDirection, .leftToRight)
            .allowsHitTesting(false)
            .accessibilityHidden(true)
            .animation(theme.reduceMotion ? nil : .spring(duration: 0.2), value: shift > threshold)
        }
    }

    /// Past `free` points the message resists the finger more and more, as a scroll view's edge does.
    private func follow(_ width: CGFloat) {
        let pulled = max(0, width * direction)
        guard shift > 0 || pulled >= theme.presentation.gestures.drag(0) else { return }
        let next = pulled <= free ? pulled : free + 40 * (1 - 1 / ((pulled - free) / 80 + 1))
        guard next != shift else { return }
        if next > threshold && shift <= threshold { TGHaptics.tap() }
        shift = next
    }

    private func finish(_ completed: Bool, _ velocity: CGFloat) {
        guard shift > 0 else { return }
        if completed && enabled && shift > threshold { reply() }
        guard !theme.reduceMotion else {
            shift = 0
            return
        }
        // The spring starts at the finger's speed: its velocity is in shares of the way back per second (bounded, so
        // a hard flick back does not throw the message past its place).
        let speed = velocity * direction
        let share = min(8, max(-8, -speed / max(shift, 1)))
        withAnimation(.interpolatingSpring(stiffness: 420, damping: 41, initialVelocity: Double(share))) {
            shift = 0
        }
    }
}

/// The pan of the swipe to answer: it begins only when the finger goes sideways towards the message's start.
@available(iOS 18.0, *)
private struct TGReplyPan: UIGestureRecognizerRepresentable {
    let enabled: Bool
    let direction: CGFloat
    let changed: (CGFloat) -> Void
    let ended: (Bool, CGFloat) -> Void

    func makeCoordinator(converter: CoordinateSpaceConverter) -> Coordinator { Coordinator() }

    func makeUIGestureRecognizer(context: Context) -> UIPanGestureRecognizer {
        let pan = UIPanGestureRecognizer()
        // The trackpad's two-finger scroll must stay with the scroll view. A horizontal drag
        // made with a pressed primary button can still reply, as can a direct touch.
        pan.allowedScrollTypesMask = []
        pan.cancelsTouchesInView = false
        pan.maximumNumberOfTouches = 1
        pan.delegate = context.coordinator
        return pan
    }

    func updateUIGestureRecognizer(_ recognizer: UIPanGestureRecognizer, context: Context) {
        context.coordinator.enabled = enabled
        context.coordinator.direction = direction
    }

    func handleUIGestureRecognizerAction(_ recognizer: UIPanGestureRecognizer, context: Context) {
        // 5.1: in the window's coordinates: the message moves with the finger, so its own space would shift under it.
        switch recognizer.state {
        case .began, .changed: changed(recognizer.translation(in: nil).x)
        case .ended: ended(true, recognizer.velocity(in: nil).x)
        case .cancelled, .failed: ended(false, recognizer.velocity(in: nil).x)
        default: break
        }
    }

    @MainActor final class Coordinator: NSObject, UIGestureRecognizerDelegate {
        var enabled = true
        var direction: CGFloat = -1

        func gestureRecognizerShouldBegin(_ recognizer: UIGestureRecognizer) -> Bool {
            guard enabled, let pan = recognizer as? UIPanGestureRecognizer else { return false }
            let speed = pan.velocity(in: nil)
            return abs(speed.x) > abs(speed.y) * 1.2 && speed.x * direction > 0
        }
    }
}

/// A message as wide as what it holds, up to `fraction` of the row, at its start or its end
/// (app.css: `.bubbles .msg { max-width: 88% }` and align-self).
@available(iOS 17.0, *)
struct TGBubbleWidth: Layout {
    var fraction: CGFloat = 0.88
    var trailing = false
    /// 5.1: no wider than Telegram's bubbles (about 480 points, more with larger text) on an iPad or in landscape,
    /// where lines of 120 characters were hard to read.
    private var cap: CGFloat { UIFontMetrics.default.scaledValue(for: 480) }

    private func limit(_ width: CGFloat) -> CGFloat { min(width * fraction, max(cap, 0)) }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        guard let child = subviews.first else { return .zero }
        let width = proposal.width ?? .infinity
        let size = child.sizeThatFits(ProposedViewSize(width: width.isFinite ? limit(width) : nil, height: nil))
        return CGSize(width: width.isFinite ? width : size.width, height: size.height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        guard let child = subviews.first else { return }
        child.place(at: CGPoint(x: trailing ? bounds.maxX : bounds.minX, y: bounds.minY),
                    anchor: trailing ? .topTrailing : .topLeading,
                    proposal: ProposedViewSize(width: limit(bounds.width), height: nil))
    }
}

/// 4.3: «👁 Vista previa: no se marca como leído» over a chat opened from the list's «Vista previa»
/// (Web's strip); «Marcar como leído» ends the preview.
@available(iOS 17.0, *)
struct TGPreviewStrip: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var marking = false

    var body: some View {
        HStack(spacing: 10) {
            Text("👁 " + store.t("Preview: not marked as read"))
                .font(modern ? theme.font(.footnote) : theme.ems(0.9))
                .foregroundStyle(modern ? theme.secondary : theme.muted)
                .lineLimit(2)
                .frame(maxWidth: .infinity, alignment: .leading)
            Button(store.t("Mark as read")) {
                guard !marking else { return }
                marking = true
                Task { await conversation.endPreview(); marking = false }
            }
            .font(modern ? theme.font(.footnote, bold: true) : theme.ems(0.9))
            .foregroundStyle(theme.accentFill(theme.strong))
            .disabled(marking)
        }
        .padding(.horizontal, modern ? 14 : theme.emLength(0.7))
        .padding(.vertical, modern ? 8 : theme.emLength(0.45))
        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
        .background(modern && theme.glassChat ? AnyShapeStyle(Color.clear) : theme.barStyle)
        .modifier(TGPreviewStripChrome(modern: modern))
    }
}

@available(iOS 17.0, *)
private struct TGPreviewStripChrome: ViewModifier {
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    func body(content: Content) -> some View {
        if modern { content.tgGlassIsland(theme) } else { content.tgSeparator(theme, style: "solid", color: theme.line) }
    }
}

@available(iOS 17.0, *)
extension View {
    func tgSwipeToReply(_ enabled: Bool = true, rtl: Bool, reply: @escaping () -> Void) -> some View {
        modifier(TGSwipeToReply(enabled: enabled, rtl: rtl, reply: reply))
    }

    /// Opens the conversation of `peer` while this screen shows it; closes it when the screen goes
    /// (its text stays as the draft), not while the chat's profile covers it.
    func tgConversation(_ conversation: TGConversation, peer: Int64, topic: TGForumTopic? = nil, covered: Bool = false) -> some View {
        modifier(TGConversationHold(conversation: conversation, target: "\(peer)/\(topic?.id ?? 0)", covered: covered) { life in
            life.previewVisit = conversation.openVisit(peer, topic: topic, returning: life.previewVisit)
        } close: {
            // A post's comments opened over the channel have its id until the core answers: they stay.
            if conversation.peer == peer, conversation.topic?.id == topic?.id, conversation.discussion == nil {
                conversation.close()
            }
        })
    }

    /// Phase 3j: the same for a channel post's comments (`source` is the channel).
    func tgComments(_ conversation: TGConversation, source: Int64, post: Int64, channel: String, covered: Bool = false) -> some View {
        modifier(TGConversationHold(conversation: conversation, target: "\(source)/comments/\(post)", covered: covered) { _ in
            conversation.openComments(source, post: post, channel: channel)
        } close: {
            if conversation.discussion?.source == source, conversation.discussion?.post == post { conversation.close() }
        })
    }

    /// Opens a chat's conversation, a topic's, or a post's comments, as the screen shows.
    @ViewBuilder
    func tgConversation(_ conversation: TGConversation, peer: Int64, topic: TGForumTopic?, comments: Int64?, channel: String,
                        covered: Bool) -> some View {
        if let comments {
            tgComments(conversation, source: peer, post: comments, channel: channel, covered: covered)
        } else {
            tgConversation(conversation, peer: peer, topic: topic, covered: covered)
        }
    }

    /// iOS 18's zoom from the chat's photo in the header into its profile (a push before, or with
    /// «Desactivar todas las animaciones»).
    @ViewBuilder
    func tgZoomSource(_ id: Int64, in space: Namespace.ID, _ enabled: Bool, circle: CGFloat? = nil) -> some View {
        if #available(iOS 18.0, *), enabled {
            if let circle {
                matchedTransitionSource(id: id, in: space) { $0.clipShape(RoundedRectangle(cornerRadius: circle / 2)) }
            }
            else { matchedTransitionSource(id: id, in: space) }
        } else { self }
    }

    @ViewBuilder
    func tgZoom(_ id: Int64, in space: Namespace.ID, _ enabled: Bool) -> some View {
        if #available(iOS 18.0, *), enabled { navigationTransition(.zoom(sourceID: id, in: space)) } else { self }
    }
}

/// The composer's text kept with the conversation: replaced when the conversation says so (opening,
/// editing, after sending), the keyboard up when answering or editing.
@available(iOS 17.0, *)
struct TGComposerText: ViewModifier {
    @ObservedObject var conversation: TGConversation
    @Binding var text: String
    var focus: Binding<Bool>

    func body(content: Content) -> some View {
        content
            .onAppear { text = conversation.composerText }
            .onChange(of: conversation.composerRevision) { _, _ in text = conversation.composerText }
            .onChange(of: text) { _, value in conversation.edited(value) }
            // 5.1: only a reply or an edit started now raises the keyboard (TGConversation bumps `composerFocus`): an
            // answer kept in the draft raised it by itself every time its chat was opened.
            .onChange(of: conversation.composerFocus) { _, _ in focus.wrappedValue = true }
    }
}

// MARK: «Clásico»

/// The open chat as the web draws it.
@available(iOS 17.0, *)
struct TGChatScreen: View {
    @Environment(\.tgWindowWide) private var wideWindows
    @ObservedObject var store: TGStore
    let chats: TGChatList
    /// 5.0.1: this chat's entry and «typing», not the whole list (see TGChatWatch).
    @StateObject private var watch: TGChatWatch
    let seed: TGChat
    /// Phase 3e: the forum topic shown instead of the chat itself.
    var topic: TGForumTopic?
    /// Phase 3j: the channel post whose comments are shown (`seed` is then the channel).
    var comments: Int64?
    @ObservedObject private var conversation: TGConversation
    @ObservedObject private var wallpapers: TGWallpapers
    @Environment(\.tgTheme) private var baseTheme
    private var theme: TGTheme {
        themeMemo.theme(baseTheme, wallpapers.look.palette(chat.id, dark: baseTheme.dark),
                        source: wallpapers.look.source(chat.id, dark: baseTheme.dark))
    }
    /// 5.1: the chat's theme made once, not on each of the many times the screen reads it while drawing.
    @State private var themeMemo = TGChatThemeMemo()
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgNavigate) private var navigate
    /// 5.1: the chat beside the list on iPad is its column's root: no «<» to go back from.
    @StateObject private var messageMenu = TGMessageMenuHost()
    /// Phase 3j: «Clear history», «Leave» or «Delete chat», asked before it happens.
    @State private var ending: TGEnding?
    @State private var cloud: TGCloudEntry?
    @State private var profile = false
    @State private var saved = TGSavedMode()
    private var isSaved: Bool { topic == nil && comments == nil && whole.isSelf }
    @State private var viewer: TGViewerRequest?
    @State private var stickerPhoto: TGStickerRequest?
    /// Phase 3c: the selection's «Actions», the pinned messages' list and the question before deleting several.
    @State private var acting = false
    @State private var pinnedList = false
    @State private var deleting: Bool?
    /// Phase 3i: the header's «⋯» (app.js conversationMenu): «Buscar en el chat», the profile and the pinned messages.
    @State private var chatMenu = false
    /// What a sheet's choice does once the sheet has gone.
    @State private var then: (() -> Void)?
    /// 5.1: the keyboard's height kept while the sticker panel stands in for it (TGKeyboardHold).
    @State private var keyboardHold: CGFloat = 0
    @Namespace private var hero
    /// 5.1 (M23): a chat photo grows into the viewer and the viewer shrinks back into the tile of the page it closes
    /// on (iOS 18 and later; not with Reduce Motion, where the viewer fades as before).
    @Namespace private var media
    @State private var mediaFocus = TGViewerFocus()
    private var mediaZoom: TGViewerZoom? { theme.reduceMotion ? nil : TGViewerZoom(space: media, focus: mediaFocus) }

    init(store: TGStore, chats: TGChatList, seed: TGChat, topic: TGForumTopic? = nil, comments: Int64? = nil) {
        self.store = store
        self.chats = chats
        _watch = StateObject(wrappedValue: TGChatWatch(chats, peer: seed.id))
        self.seed = seed
        self.topic = topic
        self.comments = comments
        conversation = store.conversation
        wallpapers = store.wallpapers
    }

    /// The chat as the list knows it (the channel, for a post's comments).
    private var whole: TGChat { watch.peer == seed.id ? watch.chat ?? seed : chats.chat(seed.id) ?? seed }
    /// The chat the messages are in: for a post's comments, its discussion group.
    private var chat: TGChat { comments == nil ? whole : conversation.discussionChat(whole) }
    private var mine: Bool { conversation.shows(seed.id, topic: topic, comments: comments) }
    /// 5.1.1: Telegram's search in this chat is open.
    private var searching: Bool { mine && conversation.finding }
    /// The header's name: the topic's (as it is now), «Comments», or the chat's.
    private var heading: String {
        if comments != nil { return store.t("Comments") }
        if let topic { return (mine ? conversation.topic?.title : nil) ?? topic.title }
        return chat.isSelf ? store.t("Saved Messages") : chat.name
    }

    var body: some View {
        screen
            .environment(\.tgTheme, theme)
            .tint(theme.controlStrong)
            .modifier(TGChatAudioScope(store: store, revision: store.revision, active: mine && viewer == nil && stickerPhoto == nil))
            .fullScreenCover(item: $stickerPhoto) { request in
                TGPhotoEditor(store: store, sticker: request).environment(\.tgTheme, theme)
            }
            .fullScreenCover(item: $viewer) { request in
                TGViewer(store: store, request: request, jumpInChat: { id in
                    guard mine, conversation.peer == request.peer else { return }
                    await conversation.jump(id)
                }) { tgPresentViewer($viewer, nil, zoom: mediaZoom?.focus) }
                .environment(\.tgTheme, theme)
                .tgViewerZoomTarget(mediaZoom)
            }
            // Above the cover, so the list's tiles and the viewer in the cover both see it.
            .environment(\.tgViewerZoom, mediaZoom)
            .background { Color.clear.tgArticleReader(store, conversation, peer: chat.id, modern: false) }
            .background { Color.clear.tgMessageTools(store, conversation, modern: false) }
            .sheet(isPresented: $acting, onDismiss: run) { selectionSheet }
            .sheet(isPresented: $chatMenu, onDismiss: run) {
                TGScrollableChatMenu(title: heading) {
                    conversationMenu
                    TGSheetItem(store.t("Cancelar")) { chatMenu = false }
                }
            }
            .tgEndingQuestion(store, $ending, modern: false) { done in if !done.clear { dismiss() } }
            .sheet(isPresented: $pinnedList, onDismiss: run) {
                TGSheet(title: store.t("Pinned messages")) {
                    ScrollView {
                        VStack(spacing: 0) {
                            ForEach(conversation.pinned) { message in
                                TGSheetItem(message.quote(store), label: TGInlineLabel(store: store, text: message.quote(store).isEmpty ? "…" : String(message.quote(store).prefix(90)), emoji: message.emoji)) {
                                    choose { Task { await conversation.jump(message.id) } }
                                }
                            }
                        }
                    }
                    .frame(maxHeight: tgWindowHeight() * 0.5)
                    TGSheetItem(store.t("Cancelar")) { pinnedList = false }
                }
            }
            .modifier(TGDeleteQuestion(store: store, conversation: conversation, modern: false,
                                       peerName: chat.kind == "user" && !whole.isSelf ? whole.name : nil))
            .sheet(isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } })) {
                let everyone = deleting ?? false
                // 5.1: the way chosen and how many, said the same for one message or several.
                TGSheet(title: store.t(everyone ? "Delete for everyone" : "Delete for me")
                        + " (\(conversation.selection?.count ?? 0))") {
                    TGSheetItem(store.t("Confirm"), danger: true) {
                        deleting = nil
                        Task { await conversation.deleteSelected(everyone: everyone) }
                    }
                    TGSheetItem(store.t("Cancelar")) { deleting = nil }
                }
            }
    }

    @ViewBuilder private var conversationMenu: some View {
        let main = topic == nil && comments == nil
        let tools = main ? store.chatTools(chat, inChat: true) { started in navigate(.chat(started)) } : []
        let entries = comments == nil ? TGCloudEntry.tools(for: chat) : []
        ForEach(theme.menuOrder(.conversation).visible, id: \.self) { id in
            switch id {
            case "as_messages", "as_chats":
                if isSaved {
                    let value = id == "as_chats"
                    TGSheetItem((saved.preferred == value ? "✓ " : "") + store.t(value ? "View as Chats" : "View as Messages")) {
                        choose { saved.display(value, store: store, remember: true) }
                    }
                    .disabled(saved.saving)
                    .accessibilityIdentifier(value ? "saved.asChats" : "saved.asMessages")
                }
            case "search_tags" where isSaved:
                TGSheetItem(store.t("Search by tags")) { choose { saved.search() } }
            case "search":
                TGSheetItem(store.t("Buscar en el chat")) {
                    let classic = theme.presentation.classicChatSearch
                    choose {
                        if isSaved { saved.display(false, store: store) }
                        conversation.findInChat(classic: classic)
                    }
                }
            case "profile":
                TGSheetItem(store.t("Profile")) { choose { profile = true } }
            case "pin" where !conversation.pinned.isEmpty:
                TGSheetItem(store.t("Pinned messages")) { choose { pinnedList = true } }
            case "scheduled" where chat.kind != "secret":
                TGSheetItem(store.t(chat.isSelf ? "Reminders" : "Scheduled messages")) { choose { conversation.showScheduled(chat) } }
            case "folder" where main:
                TGSheetItem(store.t("Add to folder")) {
                    let request = chats.request(.folders, peers: [chat.id])
                    choose { chats.present(request) }
                }
            case "tv_disconnect" where main:
                TGSheetItem(store.t("Desconectar Apple TV")) {
                    let request = chats.request(.television(chat, nil), peers: [chat.id])
                    choose { Task { await chats.disconnectTV(request) } }
                }
            case "tv" where comments == nil && chat.kind != "secret":
                TGSheetItem(store.t(topic == nil ? "Mostrar en Apple TV" : "Compartir con Apple TV")) {
                    let request = chats.request(.television(chat, topic), peers: [chat.id])
                    choose { chats.present(request) }
                }
            case "discussion" where main && chat.hasLink:
                TGSheetItem(store.t("Debate vinculado")) {
                    choose { Task { if let linked = await chats.linkedDiscussion(chat) { navigate(.chat(linked)) } } }
                }
            default:
                if let item = entries.first(where: { $0.id == id }) {
                    TGSheetItem(store.panelText(item.title)) { choose { cloud = item } }
                } else if let tool = tools.first(where: { $0.menuID == id }) {
                    TGSheetItem(tool.title(modern: false)) { choose { Task { await tool.work() } } }
                } else if main, id == "clear" || id == "delete",
                          let item = store.endings(chat).first(where: { $0.ending.clear == (id == "clear") }) {
                    TGSheetItem(item.label, danger: true) { choose { ending = item.ending } }
                }
            }
        }
    }

    /// A sheet's choice: the sheet goes, then the choice happens.
    private func choose(_ action: @escaping () -> Void) {
        then = action
        acting = false
        pinnedList = false
        chatMenu = false
    }

    private func run() {
        let action = then
        then = nil
        action?()
    }

    /// «Selected: n»: the tools for the chosen messages (app.js selectionMenu).
    @ViewBuilder private var selectionSheet: some View {
        let chosen = conversation.selected
        TGSheet(title: store.t("Selected") + ": \(chosen.count)") {
            ForEach(theme.menuOrder(.messageSelection).visible, id: \.self) { id in
                switch id {
                case "select_all":
                    TGSheetItem(store.t("Select all")) { choose { conversation.selectAll() } }
                case "copy":
                    TGSheetItem(store.t("Copy text")) {
                        choose {
                            UIPasteboard.general.string = conversation.transcript(chosen, chat: chat)
                            store.toast = store.t("Copiado.")
                            conversation.clearSelection()
                        }
                    }
                case "forward" where chat.forwards(chosen):
                    TGSheetItem(store.t("Forward message")) {
                        choose {
                            store.sharing.show(.messages(peer: chat.id, ids: chosen.map(\.id)))
                            conversation.clearSelection()
                        }
                    }
                case "save_messages" where chat.forwards(chosen):
                    TGSheetItem(store.t("Save to Saved Messages")) {
                        choose {
                            Task { if await conversation.saveToSaved(chosen.map(\.id)) { conversation.clearSelection() } }
                        }
                    }
                case "delete" where chat.deletesForMe:
                    TGSheetItem(store.t("Delete for me"), danger: true) { choose { deleting = false } }
                case "delete_everyone" where chosen.allSatisfy({ chat.deletesForEveryone($0) }):
                    TGSheetItem(store.t("Delete for everyone"), danger: true) { choose { deleting = true } }
                default: EmptyView()
                }
            }
            TGSheetItem(store.t("Cancelar")) { acting = false }
        }
    }

    /// `.selection-bar`: how many, «Select all», «Actions» and «x».
    private func selectionBar(_ chosen: Set<Int64>) -> some View {
        TGFlow(spacing: theme.emLength(0.3)) {
            Text(store.t("Selected") + ": \(chosen.count)").font(theme.ems(0.9)).foregroundStyle(theme.textStyle)
                .frame(minHeight: theme.emLength(2.2))
            if theme.menuOrder(.messageSelection).visible.contains("select_all") {
                TGButton(store.t("Select all")) { conversation.selectAll() }
            }
            TGButton(store.t("Actions"), primary: true) { acting = true }
            TGSymbolButton("x", label: store.t("Cancelar")) { conversation.clearSelection() }
        }
        .padding(.horizontal, theme.emLength(0.6))
        .padding(.vertical, theme.emLength(0.4))
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.barStyle)
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    /// `.pinned`: «📌 Pinned messages (2): the latest one»; a tap goes to it, or lists them when there are several.
    private func pinnedBar(_ latest: TGMessage) -> some View {
        let count = conversation.pinned.count
        return Button {
            if count > 1 { pinnedList = true } else { Task { await conversation.jump(latest.id) } }
        } label: {
            // Phase 4b: like the system's bars it stops growing at the largest standard text size (with the
            // accessibility sizes it took a third of the screen); held, it shows its words large.
            // 5.1: two lines of fixed height, as Moderno's bar: what it is, then the message cut short with «…».
            // It wrapped the message under the pin, so the bar was ragged and its height changed with the text.
            TGStandardSize { theme in
                VStack(alignment: .leading, spacing: 0) {
                    Text("📌 " + store.t("Pinned messages") + (count > 1 ? " (\(count))" : ""))
                        .foregroundStyle(theme.muted)
                    TGInlineLabel(store: store, text: String(latest.quote(store).prefix(120)), emoji: latest.emoji)
                        .foregroundStyle(theme.textStyle)
                }
                .font(theme.ems(0.9)).lineLimit(1).truncationMode(.tail)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.horizontal, theme.emLength(0.7))
                .padding(.vertical, theme.emLength(0.35))
                .contentShape(Rectangle())
            }
            .accessibilityShowsLargeContentViewer { Text(store.t("Pinned messages") + ": " + latest.quote(store)) }
        }
        .buttonStyle(TGItemPressStyle())
        .background(theme.barStyle)
        .tgSeparator(theme, style: "solid", color: theme.line)
        .accessibilityHint(store.t("Go to message"))
    }

    /// The chat's photos and videos in the viewer, from `message`; older pages load at the start.
    /// Phase 3h: a sticker opens its whole pack instead (app.js mediaNode).
    private func view(_ message: TGMessage) {
        if message.kind == "sticker", let sticker = message.stickerID {
            conversation.tool = .pack(id: sticker, custom: false)
            return
        }
        let conversation = conversation
        var reply: (@MainActor (TGMessage) -> Void)?
        if conversation.canWrite { reply = { (picture: TGMessage) in conversation.reply(picture.id, focusAfter: .milliseconds(450)) } }
        tgPresentViewer($viewer, TGViewerRequest(peer: chat.id, title: heading,
                                                 selected: message, items: { conversation.messages },
                                                 more: { await conversation.older(); return !conversation.reachedStart },
                                                 reply: reply), zoom: mediaZoom?.focus)
    }

    @ViewBuilder private var screen: some View {
        let typing = comments == nil && watch.typing
        // In a topic, under its name: the group's; in a post's comments, the channel's.
        // 5.1: until the chat says its status, a blank line holds its place (except in «Saved Messages», which has
        // none): the title came centred and jumped up when the status arrived just after the push.
        let status = comments != nil ? whole.name : topic != nil ? chat.name : typing ? store.t("Typing…")
            : mine && !conversation.status.isEmpty ? conversation.status : chat.online ? store.t("Online")
            : whole.isSelf || !(conversation.statusPending || !mine) ? nil : " "
        VStack(spacing: 0) {
            TGBar(chat: true) {
              if searching {
                // 5.1.1: while searching, the search field and «Cancelar» stand in the header (Telegram's).
                TGChatFinderField(store: store, finder: conversation.finder, modern: false)
                    .transition(.opacity)
              } else {
                TGSymbolButton("<", label: store.t("Volver")) { dismiss() }
                if isSaved {
                    Button { profile = true } label: {
                        TGChatAvatar(store: store, chat: whole, size: theme.emLength(2.1))
                            .tgZoomSource(whole.id, in: hero, !theme.reduceMotion)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(store.t("Profile"))
                    .accessibilityIdentifier("saved.avatar")
                    Button { saved.display(!saved.chats, store: store) } label: {
                        TGBarTitle(heading, conversation: true).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityHint(store.t(saved.chats ? "View as Messages" : "View as Chats"))
                    .accessibilityIdentifier("saved.title")
                    .disabled(!mine)
                } else {
                    Button { profile = true } label: {
                        TGBarTitle(text: heading, sub: status, subColor: typing && topic == nil ? theme.strong : nil,
                                   label: topic == nil && comments == nil ? TGInlineLabel(store: store, text: heading, emoji: chat.nameEmoji, status: chat.emojiStatus) : nil,
                                   titleColor: topic == nil && comments == nil && !chat.isSelf ? chat.peerStyle.nameColor(dark: theme.dark, enabled: theme.presentation.peerColors) : nil,
                                   conversation: true) {
                            if let topic {
                                TGTopicIcon(store: store, topic: (mine ? conversation.topic : nil) ?? topic, size: theme.emLength(2.1), square: true)
                            } else {
                                TGChatAvatar(store: store, chat: whole, size: theme.emLength(2.1))
                                    .tgZoomSource(whole.id, in: hero, !theme.reduceMotion)
                            }
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityHint(store.t("Profile"))
                }
                Spacer(minLength: 0)
                if wideWindows, comments == nil {
                    TGSymbolButton("⧉", label: store.t("Open chat in new window")) { Task { await store.windows.open(whole) } }
                }
                // Phase 3k: a secret chat's key and timer (app.js «🔒» in the header).
                if whole.kind == "secret" && comments == nil {
                    TGSymbolButton("🔒", label: store.t("Clave de cifrado y autodestrucción")) { Task { await store.secrets.show(whole) } }
                }
                // 5.1: there from the first frame, usable once the chat is open (it appeared late, moving the title).
                TGSymbolButton("⋯", label: store.t("More options")) { chatMenu = true }.disabled(!mine)
              }
            }
            .animation(theme.reduceMotion ? nil : .easeInOut(duration: 0.18), value: searching)
            VStack(spacing: 0) {
                if mine, conversation.preview { TGPreviewStrip(store: store, conversation: conversation, modern: false) }
                if mine, !searching, let latest = conversation.pinned.first { pinnedBar(latest) }
                // 5.1 (C3-13): only the bar springs. The whole screen in one spring moved every message and re-wrapped
                // it inside the animation while the list held its bottom, so the chat slid (Moderno dropped it in 5.0.1).
                VStack(spacing: 0) {
                    if mine, let chosen = conversation.selection {
                        selectionBar(chosen).transition(.move(edge: .top).combined(with: .opacity))
                    }
                }
                .animation(theme.reduceMotion ? nil : theme.spring, value: conversation.selection == nil)
                Group {
                    if !mine {
                        // 5.1: another chat's messages are still in the conversation: an empty list with the loading row
                        // where the list draws it, instead of a spinner over the whole screen.
                        TGOpeningList(store: store)
                    } else if conversation.rowsEmpty && !conversation.loading && conversation.firstPage == .ready {
                        TGGreeting(store: store, chat: whole, conversation: conversation)
                    } else {
                        let look = TGRowLook(store)
                        TGConversationList(conversation: conversation, menuHost: messageMenu, spacing: theme.emLength(0.45),
                                           padding: EdgeInsets(top: 8, leading: 8, bottom: 8, trailing: 8)) { line in
                            row(line, look: look)
                        }
                    }
                }
                .frame(maxHeight: .infinity)
                // 5.1.1: the search's results as a list, over the chat.
                .overlay { if searching { TGChatFinderResults(store: store, finder: conversation.finder, modern: false) } }
                if !mine {
                    TGComposerShell(store: store, modern: false)
                } else {
                    if searching {
                        // 5.1.1: while searching, the search's bar stands for the composer (Telegram's).
                        TGChatFinderBar(store: store, finder: conversation.finder, modern: false)
                    } else if conversation.canJoin, conversation.topic == nil {
                        TGJoinBar(store: store, conversation: conversation, modern: false)
                    } else if let reason = conversation.sendBlocked {
                        TGReadOnlyBar(store: store, chats: store.chats, chat: chat, reason: reason, modern: false)
                    } else if conversation.canWrite {
                        TGChatComposer(store: store, chat: chat, conversation: conversation, menu: messageMenu, hold: $keyboardHold)
                            .modifier(TGCornerRoom())
                    } else {
                        // forums.js: a closed topic, or one that is gone, cannot be written to.
                        Text(store.t(conversation.topicGone ? "This topic is no longer available." : "No puedes enviar mensajes a este tema"))
                            .font(theme.ems(0.9)).foregroundStyle(theme.muted)
                            .frame(maxWidth: .infinity)
                            .padding(theme.emLength(0.8))
                            .background(theme.barStyle)
                            .tgSeparator(theme, style: "solid", color: theme.line)
                    }
                }
            }
            .modifier(TGSavedShelf(store: store, mode: saved, peer: isSaved && mine ? whole.id : nil,
                                   modern: false, focusRevision: conversation.focusRevision))
        }
        .tgKeyboardHeld($keyboardHold)
        // Phase 3l: the chat's own background (or the interface's picture).
        .background { ZStack { theme.backdrop; TGChatBackdropView(store: store, wallpapers: store.wallpapers, peer: chat.id) }.ignoresSafeArea() }
        .tgIncomingSurface(store.wallpapers, peer: chat.id)
        .toolbar(.hidden, for: .navigationBar)
        .onChange(of: seed.id) { _, peer in watch.follow(peer) }
        .tgCloud(store, $cloud, peer: seed.id, topic: topic?.id)
        .tgConversation(conversation, peer: seed.id, topic: topic, comments: comments, channel: whole.name,
                        covered: profile || viewer != nil || stickerPhoto != nil)
        .navigationDestination(isPresented: $profile) {
            TGProfileScreen(store: store, chats: chats, seed: whole, fromChat: true).tgZoom(whole.id, in: hero, !theme.reduceMotion)
        }
        .onDisappear { messageMenu.dismiss() }
        .onChange(of: store.locked) { if store.locked { messageMenu.dismiss() } }
        .onChange(of: conversation.peer) { messageMenu.dismiss() }
        .onChange(of: store.revision) { messageMenu.dismiss() }
        // 5.1: the draft is saved as the app leaves (it waited 0.8 s, and a phone call or the Home gesture lost it).
        // 5.1.1: watched apart (`tgOnScenePhase`): read by this screen, it was made again whole each time a Mac window
        // gained or lost the focus.
        .tgOnScenePhase { phase in
            if phase != .active { messageMenu.dismiss(); conversation.flushDraft() } else { conversation.refreshPinnedSoon() }
        }
    }

    /// 5.1: one row of the list, on its own so the compiler checks it apart from the screen (in one piece the
    /// release build gave up on the screen without saying why).
    @ViewBuilder private func row(_ line: TGChatLine, look: TGRowLook) -> some View {
        switch line {
        case .message(let message):
            // 5.1: one structure while choosing or not: only «☐ » / «☑ » before the message comes and
            // goes, and the message keeps its identity (a sticker no longer restarts, nothing snaps).
            // What choosing turns off is turned off by flags, not by another view.
            let chosen = conversation.selection
            let selecting = chosen != nil
            let picked = chosen.map { message.albumIDs.allSatisfy($0.contains) } ?? false
            let mark = Text(picked ? "☑ " : "☐ ").font(theme.ems(1.1)).foregroundStyle(picked ? theme.strong : theme.muted)
            HStack(alignment: .top, spacing: 0) {
                // 5.1 (C3-13): with bubbles, the mark sits in a gutter that only moves the bubbles from the left (as
                // Telegram's); a bubble keeps its width and its lines. The lines of the terminal look still make room.
                if selecting && !message.service && !theme.bubbles {
                    mark.transition(.opacity)
                }
                bubble(message, chosen: chosen, look: look)
                    .padding(.leading, selecting && !message.service && theme.bubbles && !message.out ? theme.emLength(1.6) : 0)
            }
            .overlay(alignment: .topLeading) {
                if selecting && !message.service && theme.bubbles { mark.transition(.opacity).allowsHitTesting(false) }
            }
            .background(picked ? theme.selected : .clear)
            .contentShape(Rectangle())
            // While choosing, a tap chooses; otherwise the row takes no tap of its own (`.subviews`).
            .gesture(TapGesture().onEnded { conversation.toggleSelected(message.albumIDs) },
                     including: selecting ? .all : .subviews)
            .accessibilityAddTraits(selecting ? (picked ? [.isButton, .isSelected] : .isButton) : [])
        case .pending(let pending):
            TGPendingView(store: store, conversation: conversation, chat: chat, pending: pending, look: look)
        }
    }

    /// A message of the list with its menu, reply swipe and actions (off while choosing messages).
    private func bubble(_ message: TGMessage, chosen: Set<Int64>?, look: TGRowLook) -> some View {
        let selecting = chosen != nil
        let shown = message.albumCarrier
        let host = messageMenu
        let id = message.id
        let open: @MainActor @Sendable () -> Void = { @MainActor @Sendable in host.open(id) }
        let menu = selecting ? nil : open
        let link: TGMenuLink? = selecting ? nil : TGMenuLink(host: messageMenu, message: message, modern: false) {
            let commands = TGMenuCommands(store: store, conversation: conversation, chat: chat) {
                stickerPhoto = $0
            }
            return TGMenuContent(store: store, conversation: conversation, chat: chat,
                                 message: message, actions: commands.actions(message))
        }
        let replies = !message.service && !selecting && conversation.canReply
        let run = theme.bubbles ? conversation.rows.run(message.id, tails: theme.presentation.bubbleTails,
                                                         saved: chat.isSelf, unread: conversation.firstUnread) : nil
        return TGChatMessageView(store: store, chat: chat, message: message, runStart: run?.top ?? true,
                                  runEnd: run?.bottom ?? true,
                                  replied: conversation.message(message.replyTo),
                                  translation: conversation.translation(shown),
                                  showsOriginal: conversation.originals.contains(shown.id),
                                  menu: menu,
                                  quickReact: { if conversation.selection == nil { TGHaptics.tap(); react(message, conversation.doubleTapReaction) } },
                                  react: { react(message, $0) }, view: { view(message) }, viewItem: { view($0) },
                                  picked: message.visualAlbum ? chosen : nil,
                                  pick: { conversation.toggleSelected([$0]) },
                                  jump: { if let id = message.replyTo { conversation.returnTo.append(message.id); Task { await conversation.jump(id) } } },
                                  forward: { conversation.openForwardOrigin(message.id, navigate: navigate) },
                                  look: look)
                    .equatable()
                    .allowsHitTesting(!selecting || message.visualAlbum)
                    .environment(\.tgMenuLink, link)
                    .tgSwipeToReply(replies, rtl: store.rtl) { conversation.reply(message.id) }
                    .accessibilityActions {
                        if replies {
                            Button(store.t("Responder")) { conversation.reply(message.id) }
                        }
                    }
    }

    private func react(_ message: TGMessage, _ value: String?) {
        guard let value else { return }
        // 4.3: a reaction to an album goes to the message that carries its reactions.
        Task { await conversation.react(message.albumReactor.id, value) }
    }
}

extension TGChat {
    /// What a message's row reads of its chat: who wrote it, the colours and the kind of chat. Its unread count,
    /// preview, date, draft and status change all the time and redrew every message with them.
    func drawsMessagesAs(_ other: TGChat) -> Bool {
        id == other.id && name == other.name && kind == other.kind && peerStyle == other.peerStyle
    }
}

/// Match Telegram's large-emoji scale using the longer axis, counting grapheme clusters,
/// including flags and joined families, once. Custom ranges use the original UTF-16 offsets.
struct TGLargeEmoji {
    let text: String
    let custom: [TGDraftEmoji]
    let side: CGFloat
    let single: String?

    init?(_ text: String, _ custom: [TGDraftEmoji]) {
        guard !text.isEmpty else { return nil }
        var lines = 1, widest = 0, column = 0, count = 0, at = 0, next = 0
        var last = ""
        for char in text {
            defer { at += char.utf16.count }
            if char.isNewline { lines += 1; column = 0; continue }
            if char.isWhitespace { continue }
            let mark = String(char)
            if next < custom.count, custom[next].at == at, custom[next].alt == mark { next += 1 }
            else if !mark.tgSingleEmoji { return nil }
            count += 1
            column += 1
            widest = max(widest, column)
            last = mark
        }
        guard count > 0, next == custom.count else { return nil }
        let sizes: [CGFloat] = [1, 0.84, 0.69, 0.53, 0.46, 0.38, 0.32, 0.27, 0.24, 0.21]
        side = floor(94 * sizes[min(10, max(lines, widest)) - 1])
        self.text = text
        self.custom = custom
        single = count == 1 ? last : nil
    }
}

@available(iOS 17.0, *)
extension TGMessage {
    @MainActor func bigEmoji(_ store: TGStore, translated: Bool) -> TGLargeEmoji? {
        let shown = albumCarrier
        guard !store.asciiText, !translated, shown.formats.isEmpty, poll == nil, !visual,
              !fileBox, !service, webpage == nil else { return nil }
        return TGLargeEmoji(shown.body, shown.emoji)
    }

    func bareEmoji(_ big: TGLargeEmoji?) -> Bool { big != nil }
}

@available(iOS 17.0, *)
struct TGBigEmoji: View {
    let store: TGStore
    let marks: TGLargeEmoji
    let out: Bool
    @State private var replay = 0

    var body: some View {
        let side = marks.side
        Group {
            if let mark = marks.single {
                let id = marks.custom.first?.id
                TGStickerFrames(url: store.animationURL(id: id, emoji: mark), size: 192, replay: replay) { frame in
                    if let frame { Image(uiImage: frame).resizable().scaledToFit() }
                    else if let id { TGStickerImage(store: store, id: id, emoji: mark, side: side, animated: false) }
                    else { Text(mark).font(.system(size: side * 0.86)).lineLimit(1).minimumScaleFactor(0.5) }
                }
                .frame(width: side, height: side)
                .overlay { TGMessageEffect(store: store, emoji: mark, out: out, replay: replay) }
                .contentShape(Rectangle())
                .onTapGesture { replay &+= 1 }
                .accessibilityAddTraits(.isButton)
            } else {
                TGInlineLabel(store: store, text: marks.text, emoji: marks.custom, glyphSize: side)
                    .font(.system(size: side)).fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(marks.text)
    }
}

/// 5.1: what a message's row takes from the store besides its message: the texts' language and the name colours,
/// plain text, links and pictures in the text, the direction and group calls. The rows no longer observe the store:
/// a toast, the busy mark or the connection redrew every visible message (mid-scroll too); they draw again when
/// one of these changes instead.
@available(iOS 17.0, *)
struct TGRowLook: Equatable {
    var looks = 0
    var ascii = false
    var links = true
    var media = true
    var rtl = false
    var groupCalls = false
    var seconds = false

    init() {}

    @MainActor init(_ store: TGStore) {
        looks = store.rowLooks
        ascii = store.asciiText
        links = store.textLinks
        media = store.inlineMedia
        rtl = store.rtl
        groupCalls = store.calls.groupAvailable
        seconds = store.settings["show_seconds"]?.bool == true
    }
}

/// A message (`.msg`), as app.js's messageNode draws it.
@available(iOS 17.0, *)
struct TGChatMessageView: View, Equatable {
    @Environment(\.horizontalSizeClass) private var widthClass
    private var photoWidth: CGFloat { widthClass == .regular ? 440 : 300 }
    // Used only on interactive rows within the same conversation. Actions use
    // the live conversation and store. Their observed and environment values
    // still invalidate the row directly, even when its messages didn't change.
    nonisolated static func == (lhs: Self, rhs: Self) -> Bool {
        lhs.message == rhs.message && lhs.replied == rhs.replied && lhs.chat.drawsMessagesAs(rhs.chat)
            && lhs.translation == rhs.translation && lhs.showsOriginal == rhs.showsOriginal && lhs.picked == rhs.picked
            && (lhs.menu == nil) == (rhs.menu == nil) && lhs.look == rhs.look && lhs.runStart == rhs.runStart
            && lhs.runEnd == rhs.runEnd
    }

    let store: TGStore
    let chat: TGChat
    let message: TGMessage
    /// 5.1 (C3-19): the first message of a run by the same author (see TGConversation.run).
    var runStart = true
    var runEnd = true
    let replied: TGMessage?
    /// Phase 3l: its words' translation while the chat is translated, and «Mostrar original» (the album's text).
    var translation: TGTranslation?
    var showsOriginal = false
    var menu: (@MainActor @Sendable () -> Void)?
    var quickReact: () -> Void = {}
    var react: (String) -> Void = { _ in }
    /// Opens the photo or video in the viewer.
    var view: (() -> Void)?
    /// 4.3: opens one picture of an album in the viewer.
    var viewItem: ((TGMessage) -> Void)?
    /// 4.3: while choosing messages, the chosen ones; an album's pictures can then be chosen one by one.
    var picked: Set<Int64>?
    var pick: ((Int64) -> Void)?
    /// Goes to the message this one answers.
    var jump: (() -> Void)?
    /// 5.1.1: opens the chat or channel it was forwarded from («Reenviado de X»).
    var forward: (() -> Void)?
    /// 5.1: what it takes from the store (TGRowLook).
    var look = TGRowLook()
    @Environment(\.tgTheme) private var theme
    /// 5.1: a finger is down on the bubble (it gives a little under it).
    @State private var pressing = false

    var body: some View {
        if message.service {
            VStack(spacing: 0) {
                Text(message.text).font(theme.ems(0.85)).foregroundStyle(theme.muted).multilineTextAlignment(.center)
                // Phase 3s: a conference invitation (a service message from Telegram) can be joined from here.
                if message.kind == "conference", store.calls.groupAvailable {
                    TGConferenceButton(store: store, peer: chat.id, message: message, modern: false)
                }
            }
            .tgMenuTarget()
            .onLongPressGesture(minimumDuration: theme.presentation.gestures.hold(0.5)) { menu?() }
            .tgSecondaryClick { menu?() }
            .frame(maxWidth: .infinity).padding(.vertical, theme.emLength(0.2))
        } else {
            if theme.bubbles {
                TGBubbleWidth(fraction: 0.88, trailing: message.out) { bubble }
            } else {
                bubble.frame(maxWidth: .infinity, alignment: .leading)
            }
        }
    }

    private var bubble: some View {
        // The chosen bubble colour's ink for the text, who and time (app.js: --bubble-in-ink, --bubble-out-ink).
        let author = store.peerPalette.apply(message.authorStyle(in: chat))
        let ink = theme.bubbleInk(out: message.out, boxed: theme.bubbles && !message.round)
        let base = RoundedRectangle(cornerRadius: theme.bubbleRadius, style: .continuous)
        let fill = (message.out ? theme.bubbleOut : theme.bubbleIn) ?? (message.out ? theme.selected : theme.panel)
        let big = theme.presentation.largeEmoji ? message.bigEmoji(store, translated: translation != nil) : nil
        // 5.1: a sticker on its own goes without a filled bubble, as in Moderno and Telegram.
        let boxed = theme.bubbles && !message.round && !message.bareEmoji(big)
            && !(message.kind == "sticker" && message.body.isEmpty && message.replyTo == nil && message.forwarded == nil)
        let shape = TGChatBubbleOutline(base: base, out: message.out, rtl: store.rtl,
                                        tail: boxed && theme.presentation.bubbleTails && runEnd
                                            && message.kind != "sticker" && message.keyboard.isEmpty,
                                        radius: theme.bubbleRadius)
        // 4.3: an album's text and reactions are those of one of its messages (TGMessage.albumCarrier).
        let shown = message.albumCarrier
        let above = (message.captionAbove || shown.captionAbove) && message.poll == nil && big == nil
        let words = TGBubbleSection {
                // Phase 3i: its formatting, links and quotes.
                // Phase 3l: or its translation, while the chat is translated.
                TGMessageBody(store: store, conversation: store.conversation, message: shown, translation: translation,
                              original: showsOriginal, font: theme.messageFont, ink: ink ?? theme.text,
                              linkColor: theme.chatLink(out: message.out, fallback: ink ?? theme.strong), quiet: ink?.opacity(0.75) ?? theme.muted, modern: false, quoteStyle: author,
                              look: look)
                    .textSelection(.disabled)
        }
        let preview = TGBubbleSection {
            if let page = message.webpage {
                TGLinkPreviewCard(store: store, chat: chat, message: message, page: page, author: author,
                                  modern: false, fallback: ink ?? theme.strong, ink: ink ?? theme.text)
            }
        }
        let reactions = message.albumReactor.reactions
        let photoInset = boxed && message.kind != "sticker" ? 2 - theme.emLength(0.45) : 0
        // 5.1: a channel post's signature and views before the time, as in Telegram.
        let views = message.viewCount(store)
        let said = [message.postAuthor, views.map { "👁 " + $0.shown }, message.edited ? store.t("editado") : nil,
                    theme.bubbles ? message.clock(store) : nil].compactMap { $0 }
        let spoken = [message.postAuthor, views?.spoken, message.edited ? store.t("editado") : nil,
                      theme.bubbles ? message.clock(store) : nil].compactMap { $0 }
        // 5.1: the time and ticks at the end of the last line when it has room, as Telegram does (a line of their own
        // made every short message twice as tall).
        let inline = !(above && message.webpage == nil) && message.effectID == nil && boxed && big == nil && !said.isEmpty && message.endsInWords(translated: translation != nil)
            // A message written the other way round ends its last line on the other side.
            && (message.albumCarrier.body.tgWritingDirection ?? .leftToRight) == (store.rtl ? .rightToLeft : .leftToRight)
        let room = TGTrailingRoom(words: "\u{2003}\u{2002}" + said.joined(separator: " ") + (message.out ? " ✓✓" : "") + "\u{2002}",
                                  font: theme.ems(0.78))
        // 5.1: the ticks in a slot as wide as «✓✓», apart from the time: being read no longer moves the time nor widens
        // the bubble. Phase 4b: a screen reader does not read the ticks as marks (the menu has the read time).
        let footer = HStack(spacing: theme.emLength(0.25)) {
            if !said.isEmpty {
                Text(said.joined(separator: " ")).accessibilityLabel(spoken.joined(separator: ", "))
            }
            if message.out { TGClassicTicks(mark: message.read ? "✓✓" : "✓").accessibilityHidden(true) }
        }
        .font(theme.ems(0.78))
        .foregroundStyle(theme.metadataStyle(out: message.out, ink: theme.messageMetadata(out: message.out) ?? (message.out ? theme.chatLink(out: true, fallback: ink ?? theme.muted) : ink ?? theme.muted)))
        .accessibilityElement(children: .combine)
        .accessibilityHidden(said.isEmpty)
        return VStack(alignment: .trailing, spacing: theme.emLength(0.15)) {
          VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
            TGBubbleSection {
                // 5.1 (C3-19): with «Burbujas», the name only on others' messages in groups, once per run (as Telegram):
                // a private chat or one's own bubbles said who wrote them on every message.
                let named = !theme.bubbles || (runStart && !message.out && chat.kind == "group")
                if named, let tag = message.memberTag, chat.kind == "group" {
                    Text(verbatim: tag).font(theme.ems(0.76, bold: true)).foregroundStyle(ink ?? theme.muted).lineLimit(1)
                }
                if named || message.viaBot != nil || !theme.bubbles {
                HStack(spacing: theme.emLength(0.6)) {
                    if named {
                    Text(message.who(store, chat)).font(theme.ems(0.82, bold: true))
                        .foregroundStyle(author.nameColor(dark: theme.dark, enabled: theme.presentation.peerColors) ?? ink ?? theme.strong).tgReadableLines()
                    }
                    // 5.1: sent with an inline bot («via @gif»), as Telegram says it.
                    if let bot = message.viaBot {
                        TGInlineBotLabel(store: store, chat: chat, bot: bot).font(theme.ems(0.82)).foregroundStyle(ink ?? theme.muted).lineLimit(1)
                    }
                    // With «Burbujas» the time goes to the footer (app.css: .bubbles .header-clock).
                    if !theme.bubbles { Text(message.clock(store)).font(theme.ems(0.82)).foregroundStyle(theme.metadataStyle(out: message.out, ink: theme.messageMetadata(out: message.out) ?? ink ?? theme.muted)) }
                }
                }
                if message.forwarded != nil {
                    Text("» " + message.forwardLine(store)).font(theme.ems(0.8)).foregroundStyle(ink ?? theme.muted).lineLimit(2)
                        .tgForwardHeader(store, open: forward)
                }
                if message.replyTo != nil {
                    TGReplyPreview(store: store, chat: chat, original: replied, reply: message,
                                   modern: false, fallback: ink ?? theme.strong, quiet: ink ?? theme.muted, jump: jump)
                }
            }
            TGBubbleSection {
                if above {
                    if message.webpage != nil { preview }
                    else if !shown.body.isEmpty { words }
                }
            }
            TGBubbleSection {
                if message.round {
                    TGNoteBubble(store: store, peer: chat.id, message: message)
                    if message.transcriptOpen {
                        TGTranscript(store: store, message: message, ink: ink ?? theme.text, modern: false)
                    }
                } else if message.visualAlbum {
                    TGAlbumGrid(store: store, peer: chat.id, items: message.albumItems, side: photoWidth,
                                radius: theme.bubbles ? max(0, theme.bubbleRadius - 4) : 0, border: theme.line,
                                fill: theme.panel, ink: ink ?? theme.muted, open: { viewItem?($0) }, hold: menu,
                                picked: picked, pick: pick, look: look)
                        .padding(.horizontal, photoInset)
                        .padding(.vertical, boxed ? 0 : theme.emLength(0.3))
                } else if message.visual {
                    TGMediaPreview(store: store, peer: chat.id, message: message,
                                   side: message.kind == "sticker" ? theme.emLength(9) : photoWidth,
                                   shape: AnyShape(RoundedRectangle(cornerRadius: theme.bubbles ? max(0, theme.bubbleRadius - 4) : 0,
                                                                    style: .continuous)),
                                   border: theme.line, fill: theme.panel, ink: ink ?? theme.muted, look: look)
                        .padding(.horizontal, photoInset)
                        .padding(.vertical, boxed ? 0 : theme.emLength(0.3))
                        // Its tap would keep the row's long press from starting: the picture opens the menu too.
                        .tgTapHold(tap: { if !message.stickerEffect && (message.viewable || message.stickerID != nil) { view?() } }, hold: menu)
                        .accessibilityAddTraits(message.viewable || message.stickerID != nil ? .isButton : [])
                }
            }
            TGBubbleSection {
                if !message.albumItems.isEmpty && !message.visualAlbum {
                    TGAlbumFiles(items: message.albumItems) { item in
                        if item.fileBox { TGFileBox(store: store, peer: chat.id, message: item, ink: ink, look: look) }
                    }
                } else if message.fileBox {
                    TGFileBox(store: store, peer: chat.id, message: message, ink: ink, look: look)
                }
                // A poll is drawn instead of its text (app.js: !message.poll).
                if let poll = message.poll {
                    TGPollBox(store: store, peer: chat.id, message: message, poll: poll, modern: false, ink: ink,
                              quiet: ink?.opacity(0.75), look: look)
                } else if let big {
                    TGBigEmoji(store: store, marks: big, out: message.out)
                } else if !shown.body.isEmpty && (!above || message.webpage != nil) {
                    words
                }
                if !above { preview }
            }
            TGBubbleSection {
                if message.effectID != nil { TGEffectReplay(store: store, peer: chat.id, message: message) }
                // Phase 3j: a bot's buttons, and a channel post's comments.
                if !message.keyboard.isEmpty { TGBotKeyboard(store: store, message: message, modern: false, ink: ink) }
                if message.kind == "article" { TGArticleButton(store: store, message: message, modern: false, ink: ink) }
                if message.kind == "conference", store.calls.groupAvailable {
                    TGConferenceButton(store: store, peer: chat.id, message: message, modern: false, ink: ink)
                }
                if message.comments != nil { TGCommentsButton(store: store, chat: chat, message: message, modern: false, ink: ink) }
            }
            TGBubbleSection {
                if chat.isSelf, !message.albumReactor.savedTags.isEmpty {
                    Button {
                        store.conversation.tool = .savedTags(message.albumReactor, chat.id)
                    } label: {
                        TGSavedChips(store: store, values: message.albumReactor.savedTags,
                                     titles: store.conversation.savedBook.titles, modern: false)
                    }
                    .buttonStyle(.plain)
                    .accessibilityHint(store.t("Edit tags"))
                } else if !reactions.isEmpty {
                    TGReactionsRow(store: store, reactions: reactions, react: react, look: look) { value in
                        store.conversation.showReactors(message.albumReactor, value: value)
                    }
                    .modifier(TGReactionExposure(message: message.albumReactor))
                }
            }
          }
          .environment(\.tgTrailingRoom, inline ? room : nil)
          .overlay(alignment: .bottomTrailing) { if inline { footer } }
          .frame(maxWidth: theme.bubbles ? nil : .infinity, alignment: .leading)
            if !inline && (!said.isEmpty || message.out) { footer }
        }
        .frame(maxWidth: boxed && message.visual && message.kind != "sticker" && !message.photoFitsAlone ? photoWidth + 2 * photoInset : nil, alignment: .leading)
        .padding(.horizontal, theme.emLength(0.45))
        .padding(.vertical, theme.emLength(0.35))
        .frame(maxWidth: theme.bubbles ? nil : .infinity, alignment: .leading)
        .padding(shape.edge, shape.extra)
        .tgChatBubble(theme, out: message.out && boxed, fill: boxed ? fill : .clear, shape: shape)
        .overlay { if boxed { shape.stroke(theme.line, lineWidth: 1) } }
        .overlay(alignment: .leading) { if message.out && !theme.bubbles && !message.round { Rectangle().fill(theme.line).frame(width: 2) } }
        .tgMenuTarget()
        .padding(shape.edge, -shape.extra)
        // 5.1: the bubble gives a little under the finger from the touch on, as the system's lift does, so the
        // hold is felt before the menu comes (it showed nothing until then).
        // A touch that turns into a scroll lets go within the short wait, so the list does not flicker as it scrolls.
        .scaleEffect(pressing ? 0.97 : 1)
        .animation(theme.reduceMotion ? nil : pressing ? .easeOut(duration: 0.3).delay(0.1) : .easeOut(duration: 0.15),
                   value: pressing)
        .contentShape(Rectangle())
        // 5.1: under an iPad's pointer the message lights up, as the system's lists do.
        .tgHoverHighlight()
        .tgDoubleTap(theme.presentation.gestures, perform: quickReact)
        .onLongPressGesture(minimumDuration: theme.presentation.gestures.hold(0.45)) {
            guard let menu else { return }
            TGHaptics.tap()
            TGAlbumTile.pressed = nil  // pressed outside the album's pictures
            // The menu measures the bubble where it is: at its own size, not pressed in.
            var still = Transaction()
            still.disablesAnimations = true
            withTransaction(still) { pressing = false }
            DispatchQueue.main.async { menu() }
        } onPressingChanged: { down in
            pressing = down && menu != nil
        }
        .tgSecondaryClick {
            TGAlbumTile.pressed = nil
            menu?()
        }
        // A poll's answers, «Read article», a bot's buttons and «Comments» stay buttons of their own.
        .accessibilityElement(children: message.ownButtons ? .contain : .combine)
        .accessibilityActions {
            if let menu { Button(store.t("More options"), action: menu) }
            Button(store.t("React"), action: quickReact)
        }
    }
}

/// The reactions under a message: «👍 2», mine framed; a tap toggles it.
@available(iOS 17.0, *)
struct TGReactionsRow: View {
    /// 5.1: not observed (TGRowLook).
    let store: TGStore
    let reactions: [TGReaction]
    let react: (String) -> Void
    var look = TGRowLook()
    /// 4.3 (point 10): a long press on a reaction lists who reacted.
    var hold: ((String) -> Void)?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        // 5.1: on as many lines as they need inside the bubble (a single line ran past it and off the screen).
        TGWrap(spacing: theme.emLength(0.3), lineSpacing: theme.emLength(0.3)) {
            ForEach(reactions, id: \.value) { reaction in
                // A tap toggles it; a long press lists who reacted (a button would also toggle it on release).
                HStack(spacing: theme.emLength(0.2)) {
                    TGReactionEmoji(store: store, value: reaction.value, font: theme.ems(0.85), side: theme.emLength(1.1))
                    Text("\(reaction.count)")
                }
                .font(theme.ems(0.85))
                .foregroundStyle(reaction.chosen ? theme.strong : theme.text)
                .padding(.horizontal, theme.emLength(0.35)).padding(.vertical, theme.emLength(0.1))
                .overlay(theme.buttonShape.stroke(reaction.chosen ? theme.strong : theme.line, lineWidth: 1))
                .contentShape(Rectangle())
                .tgHoverHighlight()
                .onTapGesture { react(reaction.value) }
                .onLongPressGesture(minimumDuration: theme.presentation.gestures.hold(0.45)) {
                    TGHaptics.tap()
                    hold?(reaction.value)
                }
                .accessibilityElement(children: .combine)
                .accessibilityAddTraits(reaction.chosen ? [.isButton, .isSelected] : .isButton)
                .accessibilityAction { react(reaction.value) }
                .accessibilityAction(named: store.t("Reactions")) { hold?(reaction.value) }
            }
        }
    }
}

/// 5.1: children side by side, on to the next line when the width runs out, and only as wide as the widest line
/// (a bubble keeps hugging its content). Reactions under a message.
@available(iOS 17.0, *)
struct TGWrap: Layout {
    var spacing: CGFloat
    var lineSpacing: CGFloat

    private func lines(_ width: CGFloat, _ subviews: Subviews) -> [[(index: Int, size: CGSize)]] {
        var lines: [[(index: Int, size: CGSize)]] = [[]]
        var x: CGFloat = 0
        for (index, view) in subviews.enumerated() {
            let size = view.sizeThatFits(.unspecified)
            if x > 0, x + size.width > width {
                lines.append([])
                x = 0
            }
            lines[lines.count - 1].append((index, size))
            x += size.width + spacing
        }
        return lines
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let all = lines(proposal.width ?? .infinity, subviews)
        let widths = all.map { line in line.reduce(0) { $0 + $1.size.width } + spacing * CGFloat(max(0, line.count - 1)) }
        let heights = all.map { $0.map(\.size.height).max() ?? 0 }
        return CGSize(width: widths.max() ?? 0,
                      height: heights.reduce(0, +) + lineSpacing * CGFloat(max(0, heights.count - 1)))
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var y = bounds.minY
        for line in lines(bounds.width, subviews) {
            let height = line.map(\.size.height).max() ?? 0
            var x = bounds.minX
            for item in line {
                subviews[item.index].place(at: CGPoint(x: x, y: y + (height - item.size.height) / 2), anchor: .topLeading,
                                           proposal: ProposedViewSize(item.size))
                x += item.size.width + spacing
            }
            y += height + lineSpacing
        }
    }
}

/// A message on its way, drawn as the message that takes its place (5.1): the same bubble, side and header, «◷» where
/// the ticks go (or «⚠» when it failed, with «No enviado» and why), and, unless it is going right now,
/// «[ Reintentar ]», «[ Editar ]» and «[ Eliminar ]» (app.js drawOutbox). It was plain text at the right, so the
/// message jumped from one side and one look to the other when Telegram's copy came.
@available(iOS 17.0, *)
struct TGPendingView: View {
    /// 5.1: not observed (TGRowLook).
    let store: TGStore
    let conversation: TGConversation
    let chat: TGChat
    let pending: TGPending
    var look = TGRowLook()
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if theme.bubbles {
            TGBubbleWidth(fraction: 0.88, trailing: true) { bubble }
        } else {
            bubble.frame(maxWidth: .infinity, alignment: .leading)
        }
    }

    private var bubble: some View {
        let ink = theme.bubbleInk(out: true, boxed: theme.bubbles)
        let tail = theme.bubbles && theme.presentation.bubbleTails && conversation.rows.pendingRun(pending, saved: chat.isSelf).bottom
            && !pending.media.contains { ["round", "sticker"].contains($0.kind) }
        let shape = TGChatBubbleOutline(base: RoundedRectangle(cornerRadius: theme.bubbleRadius, style: .continuous),
                                        out: true, rtl: store.rtl, tail: tail, radius: theme.bubbleRadius)
        let fill = theme.bubbleOut ?? theme.selected
        // My name in the colour my sent messages carry, so the header does not change when the copy comes.
        let author = conversation.messages.last(where: { $0.out && !$0.service })
            .map { store.peerPalette.apply($0.authorStyle(in: chat)) }
        let time = pending.time(store)
        return VStack(alignment: .trailing, spacing: theme.emLength(0.15)) {
            VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
                HStack(spacing: theme.emLength(0.6)) {
                    Text(pending.senderName.isEmpty ? store.t("Tú") : pending.senderName).font(theme.ems(0.82, bold: true))
                        .foregroundStyle(author?.nameColor(dark: theme.dark, enabled: theme.presentation.peerColors) ?? ink ?? theme.strong).tgReadableLines()
                    if !theme.bubbles, let time { Text(time).font(theme.ems(0.82)).foregroundStyle(theme.metadataStyle(out: true, ink: theme.messageMetadata(out: true) ?? ink ?? theme.muted)) }
                }
                let pictured = !pending.visualMedia.isEmpty && look.media
                if pictured {
                    TGPendingMediaBox(store: store, conversation: conversation, pending: pending,
                                      side: theme.emLength(22), radius: theme.bubbles ? max(0, theme.bubbleRadius - 4) : 0,
                                      fill: theme.panel, modern: false)
                        .padding(.vertical, theme.emLength(0.3))
                }
                if !pending.text.isEmpty || (pending.files && !pictured) {
                    Text((pending.files && !pictured ? "📎 " : "") + pending.text).font(theme.messageFont).foregroundStyle(theme.messageStyle(out: true, ink: ink ?? theme.text))
                        .tgTextAlignment(theme, .message, width: nil)
                }
                if !pending.settled, pending.progress >= 0, !pictured {
                    Text(verbatim: "\(pending.progress)%").font(theme.ems(0.78)).monospacedDigit().foregroundStyle(ink ?? theme.muted)
                }
                if pending.failed {
                    Text(pending.note(store)).font(theme.ems(0.8)).foregroundStyle(theme.danger)
                }
                if pending.settled {
                    HStack(spacing: theme.emLength(0.3)) {
                        if pending.failed {
                            TGButton(store.t("Reintentar")) { Task { await conversation.retryPending(pending.key) } }
                        }
                        if !pending.files { TGButton(store.t("Editar")) { conversation.tool = .editPending(pending) } }
                        TGButton(store.t("Eliminar"), danger: true) { Task { await conversation.removePending(pending.key) } }
                    }
                }
            }
            .frame(maxWidth: theme.bubbles ? nil : .infinity, alignment: .leading)
            HStack(spacing: theme.emLength(0.25)) {
                if theme.bubbles, let time { Text(time) }
                TGClassicTicks(mark: pending.failed ? "⚠" : "◷")
            }
            .font(theme.ems(0.78))
            .foregroundStyle(pending.failed ? AnyShapeStyle(theme.danger)
                             : theme.metadataStyle(out: true, ink: theme.messageMetadata(out: true) ?? theme.chatLink(out: true, fallback: ink ?? theme.muted)))
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(pending.note(store))
        }
        .padding(.horizontal, theme.emLength(0.45))
        .padding(.vertical, theme.emLength(0.35))
        .frame(maxWidth: theme.bubbles ? nil : .infinity, alignment: .leading)
        .padding(shape.edge, shape.extra)
        .tgChatBubble(theme, out: true, fill: theme.bubbles ? fill : .clear, shape: shape)
        .overlay { if theme.bubbles { shape.stroke(theme.line, lineWidth: 1) } }
        .padding(shape.edge, -shape.extra)
        .overlay(alignment: .leading) { if !theme.bubbles { Rectangle().fill(theme.line).frame(width: 2) } }
    }
}

/// 5.1 (C3-M4): the pictures and videos of a message on its way, at the size the sent message will have (the core
/// gives each one's size as shown), with Telegram's ring filling as they upload and its ✕ to stop them. The sent copy
/// then takes the same room: nothing jumps when it comes.
@available(iOS 17.0, *)
struct TGPendingMediaBox: View {
    let store: TGStore
    let conversation: TGConversation
    let pending: TGPending
    let side: CGFloat
    let radius: CGFloat
    let fill: Color
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let items = pending.visualMedia
        Group {
            if items.count == 1, let item = items.first {
                tile(item).frame(width: size(item).width, height: size(item).height)
                    .clipShape(item.kind == "round" ? AnyShape(Circle()) : AnyShape(RoundedRectangle(cornerRadius: radius, style: .continuous)))
            } else {
                let cell = (side - 2) / 2
                LazyVGrid(columns: [GridItem(.fixed(cell), spacing: 2), GridItem(.fixed(cell), spacing: 2)], spacing: 2) {
                    ForEach(Array(items.prefix(4).enumerated()), id: \.offset) { _, item in
                        tile(item).frame(width: cell, height: cell).clipped()
                    }
                }
                .frame(width: side)
                .clipShape(RoundedRectangle(cornerRadius: radius, style: .continuous))
            }
        }
        .overlay { ring }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(store.t(items.first?.kind == "round" ? "Video message" : items.first?.kind == "video" ? "Vídeo" : "Foto") + (items.count > 1 ? " ×\(items.count)" : ""))
        .accessibilityValue(pending.progress >= 0 ? "\(pending.progress) %" : pending.note(store))
    }

    private func size(_ item: TGPendingMedia) -> CGSize {
        if item.kind == "round" { return CGSize(width: side * 0.75, height: side * 0.75) }
        let ratio = item.ratio
        return ratio >= 1 ? CGSize(width: side, height: side / ratio) : CGSize(width: side * ratio, height: side)
    }

    private func tile(_ item: TGPendingMedia) -> some View {
        TGCachedPicture(url: store.client.resource("staged", ["key": item.key])) { image in
            ZStack {
                fill
                if let image {
                    Image(uiImage: image).resizable().scaledToFill()
                } else if item.kind != "photo" {
                    Image(systemName: "video.fill").font(.title2).foregroundStyle(.white.opacity(0.8))
                }
            }
        }
    }

    /// The upload's ring with ✕ in it while it goes; «!» when it failed (the bubble's menu sends it again).
    @ViewBuilder private var ring: some View {
        if pending.failed {
            Image(systemName: "exclamationmark")
                .font(.system(size: 18, weight: .bold)).foregroundStyle(.white)
                .frame(width: 44, height: 44).background(.black.opacity(0.5), in: Circle())
        } else if !pending.settled {
            Button {
                Task { await conversation.removePending(pending.key) }
            } label: {
                ZStack {
                    Circle().fill(.black.opacity(0.5))
                    Circle().trim(from: 0, to: CGFloat(max(0.03, Double(max(0, pending.progress)) / 100)))
                        .stroke(.white, style: StrokeStyle(lineWidth: 2.5, lineCap: .round))
                        .rotationEffect(.degrees(-90))
                        .padding(4)
                        .animation(theme.reduceMotion ? nil : .linear(duration: 0.2), value: pending.progress)
                    Image(systemName: "xmark").font(.system(size: 15, weight: .bold)).foregroundStyle(.white)
                }
                .frame(width: 44, height: 44)
            }
            .buttonStyle(.plain)
            .accessibilityLabel(store.t("Cancelar"))
        }
    }
}

/// 5.1: Clásico's ticks («✓», «✓✓»), or «◷» and «⚠» on a message on its way, in a slot as wide as «✓✓» and against
/// its end: the second tick, the clock turning into ticks, never moves the time or resizes the bubble.
@available(iOS 17.0, *)
struct TGClassicTicks: View {
    let mark: String

    var body: some View {
        ZStack(alignment: .trailing) {
            Text(verbatim: "✓✓").hidden()
            Text(verbatim: mark)
        }
    }
}

extension TGPending {
    /// «12:30 · No enviado: why» or «12:30 · Pendiente de envio» (app.js drawOutbox).
    @available(iOS 17.0, *)
    @MainActor
    func note(_ store: TGStore) -> String {
        let clock = created.map { seconds -> String in
            TGClock.time(store).string(from: Date(timeIntervalSince1970: seconds)) + " · "
        } ?? ""
        return clock + (failed ? store.t("No enviado") + (error.isEmpty ? "" : ": " + error) : store.t("Pendiente de envio"))
    }

    /// 5.1: when it was written, as a message's time («12:30»); nil when the core did not say.
    @available(iOS 17.0, *)
    @MainActor
    func time(_ store: TGStore) -> String? {
        created.map { TGClock.time(store).string(from: Date(timeIntervalSince1970: $0)) }
    }

}

/// 5.1: the times and days the chat shows, in the app's language. One formatter per language and kind: a new one
/// for each row and each drawing was most of the row's cost.
@available(iOS 17.0, *)
@MainActor
@available(iOS 17.0, *)
enum TGClock {
    private static var formatters: [String: DateFormatter] = [:]

    private static func formatter(_ language: String, _ kind: String, _ make: (DateFormatter) -> Void) -> DateFormatter {
        let key = kind + ":" + language
        if let known = formatters[key] { return known }
        let formatter = DateFormatter()
        formatter.locale = TGJoined.locale(language)
        make(formatter)
        formatters[key] = formatter
        return formatter
    }

    static func time(_ store: TGStore) -> DateFormatter {
        let seconds = store.settings["show_seconds"]?.bool == true
        return formatter(store.language, seconds ? "time-seconds" : "time") {
            $0.dateStyle = .none
            $0.timeStyle = seconds ? .medium : .short
        }
    }

    /// «Hoy», «Ayer», «14 de marzo» this year, «14 de marzo de 2025» before.
    static func day(_ seconds: Double, _ store: TGStore) -> String {
        let date = Date(timeIntervalSince1970: seconds)
        let calendar = Calendar.current
        if calendar.isDateInToday(date) { return store.t("Hoy") }
        if calendar.isDateInYesterday(date) { return store.t("Ayer") }
        let thisYear = calendar.isDate(date, equalTo: Date(), toGranularity: .year)
        return formatter(store.language, thisYear ? "day" : "year") {
            $0.setLocalizedDateFormatFromTemplate(thisYear ? "dMMMM" : "dMMMMy")
        }.string(from: date)
    }
}

extension TGMessage {
    /// 5.1: its time in the app's language and the phone's clock («12:30», «12:30 PM»), from when it was sent; the
    /// core's text only when it gave no date.
    @available(iOS 17.0, *)
    @MainActor
    func clock(_ store: TGStore) -> String {
        date.map { TGClock.time(store).string(from: Date(timeIntervalSince1970: $0)) } ?? time
    }
}

@available(iOS 17.0, *)
extension TGMessage {
    /// 5.1: whether its words end the bubble, as a plain paragraph: its time and ticks then go at the end of the last
    /// line when they fit. Not after a quote or code block, a preview, buttons, reactions or a translation.
    func endsInWords(translated: Bool) -> Bool {
        let shown = albumCarrier
        guard !translated, !round, !service, poll == nil, webpage == nil, keyboard.isEmpty, comments == nil,
              kind != "article", kind != "conference", albumReactor.reactions.isEmpty, !shown.body.isEmpty,
              transcript == nil else { return false }
        let length = shown.body.utf16.count
        return !shown.formats.contains { ["quote", "collapsed_quote", "pre"].contains($0.style) && $0.end >= length - 1 }
    }

    /// 5.1: a channel post's views, short («10,4 K») and read out in full («10432 views»).
    @available(iOS 17.0, *)
    @MainActor
    func viewCount(_ store: TGStore) -> (shown: String, spoken: String)? {
        guard let views else { return nil }
        let shown = views.formatted(.number.notation(.compactName).locale(TGJoined.locale(store.language)))
        return (shown, store.t("{count} views").replacingOccurrences(of: "{count}", with: "\(views)"))
    }

    /// 5.1: «reenviado · Python News», or «reenviado» when Telegram hid who it came from.
    @available(iOS 17.0, *)
    @MainActor
    func forwardLine(_ store: TGStore) -> String {
        store.t("reenviado") + (forwardFrom.map { " · " + $0 } ?? "")
    }
}

/// 5.1: in place of the composer where one cannot write: a channel one only reads offers «Silenciar» / «Activar
/// sonido» as Telegram does; a group says why (the composer was there and every message failed).
@available(iOS 17.0, *)
struct TGReadOnlyBar: View {
    let store: TGStore
    @ObservedObject var chats: TGChatList
    let chat: TGChat
    let reason: String
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let live = chats.chat(chat.id) ?? chat
        Group {
            if chat.kind == "channel" {
                let title = store.t(live.muted ? "Activar sonido" : "Silenciar")
                if modern {
                    Button { Task { await chats.mute(live, !live.muted) } } label: {
                        Label(title, systemImage: live.muted ? "bell" : "bell.slash")
                            .font(theme.font(.headline)).frame(maxWidth: .infinity, minHeight: 44)
                    }
                    .buttonStyle(.plain).foregroundStyle(theme.accentFill(theme.strong))
                    .padding(.horizontal, 12).padding(.vertical, 4)
                    .background(theme.translucent ? AnyShapeStyle(.bar) : theme.barStyle)
                } else {
                    TGButton(title) { Task { await chats.mute(live, !live.muted) } }
                        .frame(maxWidth: .infinity)
                        .padding(theme.emLength(0.6))
                        .background(theme.barStyle)
                        .tgSeparator(theme, style: "solid", color: theme.line)
                }
            } else {
                let text = store.t(reason.isEmpty ? "You cannot send messages to this chat." : reason)
                if modern {
                    Label(text, systemImage: "lock")
                        .font(theme.font(.subheadline)).foregroundStyle(theme.secondaryStyle).multilineTextAlignment(.center)
                        .frame(maxWidth: .infinity).padding(14)
                        .background(theme.translucent ? AnyShapeStyle(.bar) : theme.barStyle)
                } else {
                    Text(text).font(theme.ems(0.9)).foregroundStyle(theme.muted).multilineTextAlignment(.center)
                        .frame(maxWidth: .infinity).padding(theme.emLength(0.8))
                        .background(theme.barStyle)
                        .tgSeparator(theme, style: "solid", color: theme.line)
                }
            }
        }
        .transition(.opacity)
    }
}

/// 5.1 (A17): a bot's reply keyboard, under the composer where the system keyboard goes, as Telegram draws it: its
/// rows of keys; a key sends its words to the bot (or does what it does: a link, a copy…).
@available(iOS 17.0, *)
struct TGReplyKeyboardPanel: View {
    let store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.openURL) private var openURL
    @Environment(\.tgNavigate) private var navigate
    @State private var busy = false

    var body: some View {
        if conversation.botKeysShown, conversation.editing == nil, let found = conversation.botKeyboard {
            let rows = found.keyboard.rows
            let grid = VStack(spacing: 6) {
                ForEach(Array(rows.enumerated()), id: \.offset) { _, row in
                    HStack(spacing: 6) {
                        ForEach(row) { key in
                            Button { press(found.message, key) } label: {
                                Text(key.text).lineLimit(2).multilineTextAlignment(.center)
                                    .frame(maxWidth: .infinity, minHeight: 40)
                                    .padding(.horizontal, 6)
                                    .background(theme.fill(theme.panel),
                                                in: modern ? AnyShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                                                    : AnyShape(theme.buttonShape))
                                    .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .disabled(!key.supported || busy)
                            .opacity(key.supported ? 1 : 0.45)
                        }
                    }
                }
            }
            .font(modern ? theme.font(.subheadline) : theme.ems(0.9))
            .foregroundStyle(theme.textStyle)
            Group {
                // More than four rows scroll inside the keyboard's height instead of pushing the chat away.
                if rows.count > 4 { ScrollView { grid }.frame(maxHeight: 220) } else { grid }
            }
            .accessibilityElement(children: .contain)
            .accessibilityLabel(store.t("Bot keyboard"))
            .transition(.move(edge: .bottom).combined(with: .opacity))
        }
    }

    private func press(_ message: TGMessage, _ key: TGBotKey) {
        guard !busy else { return }
        busy = true
        Task {
            let answer = await conversation.pressReplyKey(message, key)
            busy = false
            guard let answer else { return }
            if let notice = answer.notice {
                if answer.alert {
                    conversation.tool = .result(title: message.sender.isEmpty ? key.text : message.sender, text: store.t(notice))
                } else {
                    store.toast = store.t(notice)
                }
            }
            if let copy = answer.copy {
                UIPasteboard.general.string = copy
                store.toast = store.t("Copiado.")
            }
            if let link = answer.url, let url = URL(string: link), ["http", "https", "tg"].contains(url.scheme?.lowercased() ?? "") {
                if !store.openMiniApp(url, peer: conversation.peer) { openURL(url) }
            }
            if let id = answer.profile { navigate(.profile(TGChat(id: id, name: ""))) }
        }
    }
}

/// 5.1 (A17): «⌨» beside the field while a bot offers its keys: the bot's keys or the system keyboard.
@available(iOS 17.0, *)
struct TGReplyKeyboardToggle: View {
    let store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    @Binding var focused: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if conversation.editing == nil, let found = conversation.botKeyboard {
            let shown = conversation.botKeysShown
            Button {
                withAnimation(theme.reduceMotion ? nil : theme.spring) { conversation.botKeysShown.toggle() }
                if !shown, !found.keyboard.persistent { focused = false }
                if shown { focused = true }
            } label: {
                if modern {
                    Image(systemName: shown ? "keyboard.chevron.compact.down" : "keyboard")
                        .font(.system(size: 18)).foregroundStyle(theme.muted)
                        .frame(width: 40, height: 44).contentShape(Rectangle())
                } else {
                    TGControlFace(text: "⌨", color: theme.control, symbol: "⌨").padding(.horizontal, theme.emLength(0.35))
                }
            }
            .buttonStyle(.plain)
            .accessibilityLabel(store.t("Bot keyboard"))
            .accessibilityAddTraits(shown ? .isSelected : [])
        }
    }
}

/// 5.1: the composer's side of a bot's keys: what the field says while they show, a non-persistent keyboard put away
/// when the field is focused, and the answer a bot asks for (`force_reply`) set as the reply.
@available(iOS 17.0, *)
struct TGReplyKeyboardFollow: ViewModifier {
    @ObservedObject var conversation: TGConversation
    @Binding var focused: Bool

    func body(content: Content) -> some View {
        content
            .onChange(of: focused) { _, now in
                if now, conversation.botKeysShown, let found = conversation.botKeyboard, !found.keyboard.persistent {
                    conversation.botKeysShown = false
                }
            }
            .onChange(of: conversation.forceReplyTo, initial: true) { _, id in
                if let id, conversation.replyTo == nil, conversation.editing == nil { conversation.reply(id) }
            }
    }
}

@available(iOS 17.0, *)
extension TGConversation {
    /// 5.1: the field's words while a bot's keys show: the bot's own hint when it gave one.
    func composerPrompt(_ fallback: String) -> String {
        guard editing == nil, botKeysShown, let hint = botKeyboard?.keyboard.placeholder else { return fallback }
        return hint
    }
}

/// 5.1: slow mode: the time left before the next message, in place of «Send», counting down (the core refused the
/// message and said so after it was written).
@available(iOS 17.0, *)
struct TGSlowWait<Content: View>: View {
    let store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    @ViewBuilder let content: Content
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if conversation.editing == nil, conversation.slowLeft() > 0 {
            TimelineView(.periodic(from: .now, by: 1)) { context in
                let left = conversation.slowLeft(at: context.date)
                let clock = String(format: "%d:%02d", left / 60, left % 60)
                content
                    .opacity(left > 0 ? 0 : 1)
                    .allowsHitTesting(left == 0)
                    .overlay {
                        if left > 0 {
                            Text(verbatim: clock)
                                .font(modern ? theme.font(.subheadline, bold: true) : theme.ems(0.9, bold: true))
                                .monospacedDigit()
                                .foregroundStyle(theme.muted)
                                .accessibilityLabel(store.t("Slow mode") + ", " + clock)
                        }
                    }
            }
        } else {
            content
        }
    }
}

/// 5.1: iPadOS 26 windows: the room the window's controls and its resize grip take at the corners beyond the safe
/// area. The composer keeps clear of the grip (it covered the send button); elsewhere this is zero.
private final class TGCornerProbeView: UIView {
    var report: ((CGFloat, CGFloat) -> Void)?
    private var last: (CGFloat, CGFloat) = (0, 0)

    override func layoutSubviews() {
        super.layoutSubviews()
        measure()
    }

    override func safeAreaInsetsDidChange() {
        super.safeAreaInsetsDidChange()
        measure()
    }

    private func measure() {
        guard #available(iOS 26.0, *) else { return }
        let adapted = layoutGuide(for: .safeArea(cornerAdaptation: .horizontal)).layoutFrame
        let plain = safeAreaLayoutGuide.layoutFrame
        let room = (max(0, adapted.minX - plain.minX).rounded(), max(0, plain.maxX - adapted.maxX).rounded())
        guard room != last else { return }
        last = room
        let report = report
        DispatchQueue.main.async { report?(room.0, room.1) }
    }
}

private struct TGCornerProbe: UIViewRepresentable {
    let report: (CGFloat, CGFloat) -> Void

    func makeUIView(context: Context) -> TGCornerProbeView {
        let view = TGCornerProbeView()
        view.isUserInteractionEnabled = false
        view.report = report
        return view
    }

    func updateUIView(_ view: TGCornerProbeView, context: Context) { view.report = report }
}

@available(iOS 17.0, *)
struct TGCornerRoom: ViewModifier {
    @State private var left: CGFloat = 0
    @State private var right: CGFloat = 0
    @Environment(\.layoutDirection) private var direction

    func body(content: Content) -> some View {
        let rtl = direction == .rightToLeft
        content
            .padding(.leading, rtl ? right : left)
            .padding(.trailing, rtl ? left : right)
            .background { TGCornerProbe { left = $0; right = $1 }.allowsHitTesting(false) }
    }
}

/// 5.1: what starts the next page at the bottom of an old stretch again.
struct TGNewerKey: Hashable {
    let armed: Bool
    let last: Int64?
    let loading: Bool
    let failures: Int
}

/// 5.1: the rows in view, kept where SwiftUI does not look (each row coming and going would redraw the list); only
/// the day of the top one is published.
@MainActor final class TGVisibleRows {
    var ids = Set<Int64>()
}

/// 5.1: a row tells the list when it comes into view and leaves it (iOS 18 measures it; iOS 17 has no such thing).
@available(iOS 17.0, *)
private struct TGRowVisibility: ViewModifier {
    let seen: (Bool) -> Void
    let legacy: (Bool) -> Void

    func body(content: Content) -> some View {
        if #available(iOS 18.0, *) {
            content.onScrollVisibilityChange(threshold: 0.3, seen)
        } else {
            content.onAppear { legacy(true) }.onDisappear { legacy(false) }
        }
    }
}

/// Keep the disclosure control visible even on narrow split screens.
@available(iOS 17.0, *)
struct TGQuickReactions: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let message: TGMessage
    let modern: Bool
    let expand: Bool
    let choose: (String) -> Void
    let more: () -> Void
    /// 5.1: starts from what the chat answered last time (TGConversation keeps it), so the row is right when it rises.
    @State private var allowed: [String]?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        GeometryReader { proxy in
            let count = max(1, Int(proxy.size.width / 38) - (expand ? 1 : 0))
            let values = Array((allowed ?? (expand ? conversation.knownQuickReactions() : nil) ?? conversation.reactionChoices)
                .prefix(min(7, count)))
            HStack(spacing: 0) {
                ForEach(values, id: \.self) { value in
                    let chosen = message.reactions.contains { $0.value == value && $0.chosen }
                    Button { choose(value) } label: {
                        TGReactionEmoji(store: store, value: value, font: .system(size: 26), side: 29)
                            .frame(maxWidth: .infinity, minHeight: 44)
                            .background(chosen ? theme.strong.opacity(0.22) : .clear, in: Circle())
                            .contentShape(Rectangle())
                    }
                    .accessibilityAddTraits(chosen ? .isSelected : [])
                }
                if expand {
                    Button(action: more) {
                        Image(systemName: "chevron.down").font(.body.bold())
                            .frame(width: 32, height: 32).background(.primary.opacity(0.13), in: Circle())
                            .frame(maxWidth: .infinity, minHeight: 44).contentShape(Rectangle())
                    }
                    .accessibilityLabel(store.t("Reactions"))
                }
            }
            .buttonStyle(.plain)
            // 5.1: a fade, and only when the chat's answer differs from what is shown.
            .animation(theme.reduceMotion ? nil : .easeInOut(duration: 0.2), value: values)
        }
        .frame(height: 44)
        .padding(4)
        .task(id: message.id) {
            guard expand else { return }
            let shown = allowed ?? conversation.knownQuickReactions() ?? conversation.reactionChoices
            if let fresh = await conversation.quickReactions(message), fresh != shown { allowed = fresh }
        }
        .modifier(TGReactionsBackground(modern: modern, panel: theme.panel))
    }
}

/// 4.3 (point 29): Moderno's reactions bar is the system's own Liquid Glass from iOS 26 (a material before it);
/// Clásico keeps the theme's panel.
@available(iOS 17.0, *)
private struct TGReactionsBackground: ViewModifier {
    let modern: Bool
    let panel: Color

    func body(content: Content) -> some View {
        if modern, #available(iOS 26.0, *) {
            content.glassEffect(.regular.interactive(), in: Capsule())
        } else {
            content.background(modern ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(panel), in: Capsule())
        }
    }
}

/// The composer (`.composer`): what it answers or edits, then the field and «>».
@available(iOS 17.0, *)
struct TGChatComposer: View {
    @ObservedObject var store: TGStore
    let chat: TGChat
    @ObservedObject var conversation: TGConversation
    let menu: TGMessageMenuHost
    /// 5.1: the keyboard's height the screen keeps while the sticker panel stands in for it (TGKeyboardHold).
    @Binding var hold: CGFloat
    @State private var keyboardLift: CGFloat = 0
    @State private var stickerHeight: CGFloat?
    @Environment(\.verticalSizeClass) private var stickerVertical
    @Environment(\.tgTheme) private var theme
    @State private var text = ""
    @State private var focused = false
    private func toggleStickers() {
        if stickerHeight != nil {
            stickerHeight = nil
            focused = true
        } else if let size = TGStickerDock.preferredHeight(lift: keyboardLift, compact: stickerVertical == .compact,
                                                           accessible: typeSize.isAccessibilitySize, window: tgWindowHeight()) {
            conversation.botKeysShown = false
            focused = false
            stickerHeight = size
        } else {
            if focused { hold = keyboardLift }
            conversation.tool = .stickers(custom: true, reactTo: nil)
            if !theme.closePicker { focused = false }
        }
    }

    /// Phase 3d: the picker «Adjuntar» raised.
    @State private var attaching: TGAttachKind?
    /// Phase 3f: holding «>» (app.js sendButton: without sound, for later, the messages for later).
    @State private var sending: TGSendSheet?
    @State private var held = false
    /// Phase 3i: the chosen words (iOS 18) and where the format bar puts the cursor.
    @State private var choice: TGComposerChoice?
    @State private var showWriter = false
    @State private var caret: Int?
    @State private var anonymousSession: UUID?

    private var formatting: TGComposerFormatting {
        TGComposerFormatting(store: store, conversation: conversation) { caret = $0 }
    }

    private var formatBar: some View {
        TGFormatBar(store: store, formatting: formatting, choice: choice,
                    modern: false, focused: focused, hasText: !text.isEmpty)
    }
    @Environment(\.dynamicTypeSize) private var typeSize

    /// «+» and «☺» (not while editing).
    @ViewBuilder private var tools: some View {
        if conversation.composesAttachments {
            // 5.1: the kinds drop from «[+]» itself, as in Moderno, and the chosen picker rises at once. A sheet of
            // them had to finish going before the picker could come (two presentations cannot rise together).
            Menu {
                ForEach(TGAttachKind.offered(store, chat)) { kind in
                    Button(kind.label(store)) { attaching = kind }
                }
            } label: {
                TGControlFace(text: "+", color: theme.control, symbol: "+")
                    .padding(.horizontal, theme.emLength(0.35))
            }
            .menuStyle(.button)
            .menuIndicator(.hidden)
            .buttonStyle(TGPressStyle())
            .accessibilityLabel(store.t("Adjuntar"))
                .disabled(conversation.attachmentRoom == 0)
                .modifier(TGAIWriterAccess(store: store, conversation: conversation, chat: chat, modern: false, visible: showWriter))
        }
        if conversation.composesAttachments || conversation.editsSent {
            TGSymbolButton(stickerHeight == nil ? "☺" : "⌨", label: store.t("Custom emoji") + " / " + store.t("Stickers")) {
                toggleStickers()
            }
        }
    }

    /// 5.1.1: Return on a Mac sends what the send button would (TGComposerField); waiting for slow mode, it does nothing.
    private func returnSends() {
        guard conversation.canSubmit, conversation.editing != nil || conversation.slowLeft() <= 0 else { return }
        Task { await conversation.submit() }
    }

    /// The field, up to six lines.
    private var field: some View {
        HStack(alignment: .bottom, spacing: 0) {
            TGComposerSender(store: store, chat: chat, conversation: conversation, anonymousSession: $anonymousSession)
            TGComposerField(text: menu.draft($text), choice: $choice, caret: $caret,
                            prompt: TGPrompt(conversation.composerPrompt(store.t(anonymousSession == conversation.readingSession ? "Send anonymously" : "Escribe un mensaje")), theme),
                            focus: $focused, formatting: formatting, emoji: conversation.visibleEmoji(in: text), send: returnSends)
                .modifier(TGComposerLineLimit())
                .modifier(TGAIWriterMeasure(visible: $showWriter))
                .textInputAutocapitalization(.sentences)
                .autocorrectionDisabled(false)
                .font(theme.ems(1))
                .foregroundStyle(theme.textStyle)
                .tint(theme.text)
                .padding(.horizontal, theme.emLength(0.6))
                .padding(.vertical, theme.emLength(0.45))
                .accessibilityLabel(store.t("Escribe un mensaje"))
        }
            .frame(minHeight: theme.presentation.buttonHeight)
            .background(theme.fill(theme.panel), in: theme.buttonShape)
            .overlay(theme.buttonShape.stroke(focused ? theme.text : theme.line, lineWidth: 1)
                .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.18), value: focused))
    }

    /// «>»: a tap sends, a hold offers the other ways (without sound, for later).
    /// 5.1: the microphone and «>» take turns in one box as wide as the wider of the two, so the field no longer
    /// changes width (and reflows its text) with the first letter typed or the last one erased; with the bracket
    /// controls the microphone is framed as «[🎙]», as the buttons beside it.
    private var send: some View {
        let audio = conversation.editing == nil && conversation.attachments.isEmpty
            && text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        return ZStack {
            Group {
                TGButton(">", primary: true, label: store.t("Enviar")) {}
                micFrame { Color.clear.frame(width: 28, height: 44) }
            }
            .hidden()
            .accessibilityHidden(true)
            if audio {
                micFrame {
                    TGNoteControl(store: store, modern: false, secret: chat.kind == "secret") { attaching = .voice }
                        // Its own 44-point frame, drawn 28 wide between the brackets (the touch stays 44 wide).
                        .padding(.horizontal, -8)
                }
                .disabled(conversation.uploading > 0)
            } else {
                submitButton
            }
        }
    }

    /// The microphone between «[» and «]» with the bracket controls, bare with the others.
    @ViewBuilder private func micFrame<Content: View>(@ViewBuilder _ content: () -> Content) -> some View {
        if theme.presentation.controls == "brackets" {
            HStack(spacing: 0) {
                Text(verbatim: "[").accessibilityHidden(true)
                content()
                Text(verbatim: "]").accessibilityHidden(true)
            }
            .font(theme.ems(1, px: 17 * theme.barFontScale))
            .foregroundStyle(theme.muted)
        } else {
            content().padding(.horizontal, 8)
        }
    }

    private var submitButton: some View {
        TGButton(conversation.editing == nil ? ">" : "✓", primary: true, label: store.t(conversation.editing == nil ? "Enviar" : "Save")) {
            // The hold already opened its choices: letting go does not send as well.
            if held { held = false } else { Task { await conversation.submit() } }
        }
        .opacity(conversation.canSubmit ? 1 : 0.45)
        // 5.1: ⌘↩ sends from a hardware keyboard (Return adds a line).
        .background { TGSendKey { if conversation.canSubmit { Task { await conversation.submit() } } } }
        .simultaneousGesture(LongPressGesture(minimumDuration: theme.presentation.gestures.hold(0.55)).onEnded { _ in
            guard !conversation.sendChoices(chat).isEmpty else { return }
            held = true
            TGHaptics.tap()
            sending = .options
        })
        // 5.1: a hold whose finger slid off the button never reaches its action, which kept `held` and swallowed
        // the next tap on «>»: it ends with the choices it opened.
        .onChange(of: sending) { _, shown in if shown == nil { held = false } }
        .accessibilityActions {
            if !conversation.sendChoices(chat).isEmpty {
                Button(store.t("More options")) { sending = .options }
            }
        }
    }

    var body: some View {
        let target = conversation.replyTarget(store)
        VStack(spacing: theme.emLength(0.3)) {
            if conversation.composesAttachments { TGAttachmentsBar(store: store, conversation: conversation) }
            TGComposerPreview(store: store, conversation: conversation, modern: false)
            TGStickerSuggestions(store: store, conversation: conversation, focused: focused,
                                 text: text, choice: choice, caret: $caret)
            if conversation.editing == nil, conversation.discussion == nil, !conversation.preview {
                TGCloudDraftBar(store: store, chat: chat, conversation: conversation, text: text)
                TGCloudComposer(store: store, chat: chat, text: text)
            }
            if chat.kind == "bot", conversation.editing == nil { TGMiniAppMenu(store: store, chat: chat) }
            if let target {
                HStack {
                    TGReplyTarget(store: store, chat: chat, target: target, editing: conversation.editing != nil, modern: false)
                    TGSymbolButton("×", label: store.t("Cancelar")) {
                        if conversation.editing != nil { conversation.cancelEditing() } else { conversation.reply(nil) }
                    }
                }
                // Only this line fades: animating the whole composer fought the keyboard rising with it.
                .transition(.opacity.animation(theme.spring))
            }
            if theme.presentation.formatPosition == "above" { formatBar }
            // Phase 4b: with the accessibility text sizes the field takes the whole width and its buttons go under it,
            // as large as a bar's at most («Es…» and a «[ > ]» in two lines left no room to write).
            if typeSize.isAccessibilitySize {
                VStack(alignment: .leading, spacing: theme.emLength(0.3)) {
                    field
                    HStack(alignment: .bottom, spacing: theme.emLength(0.3)) {
                        tools
                        if chat.isSelf && text.isEmpty && conversation.editing == nil {
                            Button { conversation.showScheduled(chat) } label: {
                                Image(systemName: "clock.arrow.circlepath").font(.system(size: 19))
                                    .frame(width: 36, height: 44).foregroundStyle(theme.muted)
                            }.accessibilityLabel(store.t("Reminders"))
                        }
                        TGReplyKeyboardToggle(store: store, conversation: conversation, modern: false, focused: $focused)
                        Spacer(minLength: 0)
                        TGSlowWait(store: store, conversation: conversation, modern: false) { send }
                    }
                    .dynamicTypeSize(...DynamicTypeSize.accessibility1)
                }
            } else {
                HStack(alignment: .bottom, spacing: theme.emLength(0.3)) {
                    tools
                    if chat.isSelf && text.isEmpty && conversation.editing == nil {
                        Button { conversation.showScheduled(chat) } label: {
                            Image(systemName: "clock.arrow.circlepath").font(.system(size: 19))
                                .frame(width: 36, height: 44).foregroundStyle(theme.muted)
                        }.accessibilityLabel(store.t("Reminders"))
                    }
                    TGReplyKeyboardToggle(store: store, conversation: conversation, modern: false, focused: $focused)
                    field
                    TGSlowWait(store: store, conversation: conversation, modern: false) { send }
                }
            }
            if theme.presentation.formatPosition == "below" { formatBar }
            TGReplyKeyboardPanel(store: store, conversation: conversation, modern: false)
        }
        .modifier(TGReplyKeyboardFollow(conversation: conversation, focused: $focused))
        // 5.1 (C3-26): while choosing messages nothing is typed or sent, and the keyboard leaves the rows free.
        .disabled(conversation.selection != nil)
        .opacity(conversation.selection != nil ? 0.45 : 1)
        .onChange(of: conversation.selection != nil) { _, choosing in if choosing { focused = false } }
        .padding(theme.emLength(0.4))
        .tgTopLine(theme.line)
        .modifier(TGComposerText(conversation: conversation, text: $text, focus: $focused))
        .modifier(TGKeyboardDismiss(store: store, focused: $focused, peer: chat.id, modern: false))
        .modifier(TGKeyboardHold(toolOpen: conversation.tool != nil, lift: $keyboardLift, hold: $hold))
        .modifier(TGStickerDock(store: store, conversation: conversation, modern: false,
                                height: $stickerHeight, focused: $focused, lift: keyboardLift))
        .tgAttachPickers(store, conversation, kind: $attaching, modern: false)
        .background { Color.clear.tgSendSheets(store, conversation, chat: chat, modern: false, sheet: $sending) }
    }
}

/// A file, song or voice message in the chat (app.js fileNode): its name and size (or the song, or
/// «Voice message · 0:08») and «[Open] [Save] [Share]», which fetch it once through the downloads.
@available(iOS 17.0, *)
struct TGFileBox: View {
    /// 5.1: not observed (TGRowLook).
    let store: TGStore
    let peer: Int64
    let message: TGMessage
    var ink: Color?
    var look = TGRowLook()
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.3)) {
            if message.kind == "audio" {
                TGChatAudioControls(store: store, peer: peer, message: message, ink: ink ?? theme.text, modern: false)
            }
            Text(message.fileLabel(store)).font(theme.ems(0.9)).foregroundStyle(ink ?? theme.text).lineLimit(2)
            HStack(spacing: theme.emLength(0.3)) {
                TGButton(store.t("Open")) { fetch("file") }
                TGButton(store.t("Save")) { fetch("save") }
                TGButton(store.t("Share")) { fetch("share") }
            }
        }
        .padding(theme.emLength(0.4))
        .overlay(Rectangle().stroke(theme.line, style: StrokeStyle(lineWidth: 1, dash: [4, 3])))
        .padding(.vertical, theme.emLength(0.2))
    }

    private func fetch(_ action: String) {
        TGHaptics.tap()
        Task { await store.downloads.start(peer: peer, message: message, action: action) }
    }
}

@available(iOS 17.0, *)
extension TGMessage {
    /// A file or a song drawn as a box with its actions (not a picture, not a service line).
    var fileBox: Bool { !visual && !service && ["file", "audio"].contains(kind ?? "") }

    /// It carries buttons of its own (a poll's answers, «Read article», a bot's buttons, «Comments»):
    /// for VoiceOver they stay apart from the message.
    var ownButtons: Bool { round || webpage != nil || poll != nil || kind == "article" || kind == "conference" || !keyboard.isEmpty || comments != nil }

    /// What the box says: «Voice message · 0:08», «Performer – Title», or «name · 1,2 MB».
    @MainActor func fileLabel(_ store: TGStore) -> String {
        if voice {
            return store.t("Voice message") + (duration.map { String(format: " · %d:%02d", $0 / 60, $0 % 60) } ?? "")
        }
        if kind == "audio", title != nil || performer != nil {
            return [performer, title].compactMap { $0 }.joined(separator: " – ")
        }
        return (filename ?? store.t("File")) + (size.map { " · " + ByteCountFormatter.string(fromByteCount: $0, countStyle: .file) } ?? "")
    }
}

/// Playback belongs to the conversation so recycling a message row does not stop it.
@available(iOS 17.0, *)
@MainActor @Observable
final class TGChatAudio {
    struct Track: Equatable {
        let peer: Int64
        let message: Int64
    }

    private(set) var track: Track?
    private(set) var generation: UUID?
    private(set) var playing = false
    private(set) var waiting = false
    private(set) var failed = false
    private(set) var elapsed: Double = 0
    private(set) var duration: Double = 0
    private(set) var player: AVPlayer?
    private(set) var round = false
    private(set) var song: String?
    private(set) var canAddSong = false
    /// 5.1: the speed chosen stays for the next voice message and the next launch, as in Telegram (it went back to
    /// 1× after each one).
    var rate: Float { song == nil ? voiceRate : 1 }
    private var voiceRate: Float = TGChatAudio.savedRate {
        didSet { UserDefaults.standard.set(voiceRate, forKey: "voice_rate") }
    }

    private static var savedRate: Float {
        let saved = UserDefaults.standard.float(forKey: "voice_rate")
        return [0.5, 1, 1.5, 2].contains(saved) ? saved : 1
    }

    /// 5.1: what plays after a voice or round message ends: the next one in the chat, as Telegram does.
    struct Next {
        let track: Track
        let url: URL
        let duration: Int?
        let round: Bool
    }

    @ObservationIgnored var following: ((Track) -> Next?)?

    /// 5.1: the session (TGAudioRoute) follows whether something plays: spoken audio with the ring switch on silent
    /// too, and the reader's music or podcast back once it stops.
    private func route() { TGAudioRoute.chat(playing: playing, round: round) }

    func nextSpeed() {
        guard song == nil else { return }
        voiceRate = rate == 1 ? 1.5 : rate == 1.5 ? 2 : rate == 2 ? 0.5 : 1
        if playing { player?.rate = rate }
    }

    func toggle(_ track: Track, url: URL, duration: Int?, round: Bool = false,
                song: String? = nil, canAddSong: Bool = false) {
        if self.track != track || failed {
            stop()
            self.duration = Double(duration ?? 0)
            self.song = song
            self.canAddSong = song != nil && canAddSong
            self.track = track
            if round != self.round { self.round = round }
            player = AVPlayer(url: url)
            generation = UUID()
        }
        pauseOrResume()
    }

    func pauseOrResume() {
        guard let player else { return }
        playing.toggle()
        if playing {
            if durationAtEnd { seek(0) }
            waiting = player.currentItem?.status != .readyToPlay
            route()
            player.playImmediately(atRate: rate)
        } else {
            waiting = false
            player.pause()
            route()
        }
    }

    private var durationAtEnd: Bool { duration > 0 && elapsed >= duration }

    func seek(_ seconds: Double) {
        elapsed = seconds
        player?.seek(to: CMTime(seconds: seconds, preferredTimescale: 1000))
    }

    func observe(onStarted: (Track) -> Void) async {
        var reported: Track?
        while !Task.isCancelled, let player, let item = player.currentItem {
            if item.status == .failed || player.status == .failed {
                failed = true
                playing = false
                waiting = false
                self.player = nil
                route()
                return
            }
            // 5.1: written only when they change, and checked once a second while paused. Every write redrew
            // the voice rows five times a second even with nothing playing.
            if playing, song == nil, let track, track != reported, player.timeControlStatus == .playing {
                reported = track
                onStarted(track)
            }
            let length = item.duration.seconds
            if length.isFinite && length > 0 && length != duration { duration = length }
            let time = player.currentTime().seconds
            if time.isFinite {
                let now = min(max(0, time), duration > 0 ? duration : time)
                if abs(now - elapsed) > 0.05 { elapsed = now }
            }
            if durationAtEnd && player.timeControlStatus == .paused && playing {
                playing = false
                route()
            }
            // 5.1: paused from outside (the lock screen, a call, headphones taken off): the button no longer says
            // «Pause» over silence.
            if playing && !durationAtEnd && player.timeControlStatus == .paused && player.rate == 0 {
                playing = false
                waiting = false
                route()
            }
            let stalled = playing && player.timeControlStatus == .waitingToPlayAtSpecifiedRate
            if stalled != waiting { waiting = stalled }
            let idle = !playing && player.timeControlStatus == .paused
            do { try await Task.sleep(for: .milliseconds(idle ? 1000 : 200)) }
            catch { return }
        }
    }

    func finish(_ item: AVPlayerItem?) {
        guard let item, player?.currentItem === item else { return }
        playing = false
        waiting = false
        elapsed = duration
        if let track, let next = following?(track) {
            toggle(next.track, url: next.url, duration: next.duration, round: next.round)
        } else {
            route()
        }
    }

    func stop() {
        let sounded = playing
        player?.pause()
        player = nil
        track = nil
        song = nil
        canAddSong = false
        if round { round = false }
        generation = nil
        playing = false
        if sounded { route() }
        waiting = false
        failed = false
        elapsed = 0
        duration = 0
    }
}

@available(iOS 17.0, *)
struct TGChatAudioScope: ViewModifier {
    let store: TGStore
    @State private var video = TGNoteSession()
    let revision: Int
    let active: Bool
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var audio = TGChatAudio()

    func body(content: Content) -> some View {
        content
            .accessibilityHidden(video.active)
            .safeAreaInset(edge: .top, spacing: 0) {
                VStack(spacing: 0) {
                    if audio.round || audio.song != nil {
                        TGNotePlaybackBar(store: store, audio: audio).transition(.move(edge: .top).combined(with: .opacity))
                    }
                }
                .clipped()
                // 5.1: the round note's bar slides in and out, and the list under it with it (it jumped).
                .animation(reduceMotion ? nil : .spring(response: 0.35, dampingFraction: 0.9), value: audio.round || audio.song != nil)
            }
            .overlay { if video.active { TGNoteOverlay(store: store, note: video) } }
            .environment(video)
            .onChange(of: video.active) { if video.active { audio.stop() } }
            .onChange(of: active) { if !active { video.cancel() } }
            .onChange(of: revision) { video.cancel() }
            .onDisappear { video.cancel() }
            .environment(audio)
            .task(id: audio.generation) {
                await audio.observe { track in
                    guard !store.locked, store.revision == revision else { return }
                    store.conversation.played((track.peer, track.message))
                }
            }
            .onReceive(NotificationCenter.default.publisher(for: .AVPlayerItemDidPlayToEndTime).receive(on: RunLoop.main)) {
                audio.finish($0.object as? AVPlayerItem)
            }
            .onChange(of: revision) { audio.stop() }
            .onChange(of: active) { if !active { audio.stop() } }
            // 5.1: a voice message keeps playing with the phone locked (the lock screen controls it); a round note,
            // a video, stops.
            // 5.1.1: watched apart, so a Mac window's focus does not make the chat's content again.
            .tgOnScenePhase { phase in
                guard phase == .background else { return }
                video.cancel()
                if audio.round { audio.stop() }
            }
            .onAppear { audio.following = { [store] in Self.next(after: $0, store) } }
            .onDisappear { audio.stop() }
    }

    /// 5.1: the voice or round message right after the one that ended, in the open chat.
    private static func next(after track: TGChatAudio.Track, _ store: TGStore) -> TGChatAudio.Next? {
        let conversation = store.conversation
        guard conversation.peer == track.peer, let account = store.account,
              let index = conversation.messages.firstIndex(where: { $0.id == track.message }),
              conversation.messages[index].voice || conversation.messages[index].round,
              let next = conversation.messages[(index + 1)...].first(where: { !$0.service }),
              next.voice || next.round else { return nil }
        let peer = String(track.peer), id = String(next.id)
        let url = next.round
            ? store.client.resource("/media", ["peer": peer, "id": id, "thumb": "0", "stream": UUID().uuidString,
                                               "window_account": account])
            : store.client.resource("/media", ["peer": peer, "id": id, "thumb": "0", "window_account": account, "play": "caf"])
        return TGChatAudio.Next(track: TGChatAudio.Track(peer: track.peer, message: next.id), url: url,
                                duration: next.duration, round: next.round)
    }
}

/// 5.1 (B16): a voice message's waveform as Telegram draws it: one rounded bar per level, the played part in full ink
/// and the rest faint. The levels are resampled to the bars that fit, so its height and width never change.
@available(iOS 17.0, *)
struct TGVoiceLevels: View {
    let levels: [UInt8]
    let progress: Double
    let ink: Color
    let active: Bool
    let moved: (Double) -> Void
    let done: (Double) -> Void
    @State private var width: CGFloat = 1

    var body: some View {
        Canvas { context, size in
            let bar: CGFloat = 2.5, gap: CGFloat = 1.5
            let count = max(1, Int((size.width + gap) / (bar + gap)))
            let played = CGFloat(progress) * size.width
            for index in 0..<count {
                let level: CGFloat
                if levels.isEmpty {
                    level = 0
                } else {
                    let from = index * levels.count / count, to = max(from + 1, (index + 1) * levels.count / count)
                    let slice = levels[from..<min(to, levels.count)]
                    level = CGFloat(slice.max() ?? 0) / 31
                }
                let height = max(2, level * size.height)
                let x = CGFloat(index) * (bar + gap)
                let rect = CGRect(x: x, y: (size.height - height) / 2, width: bar, height: height)
                context.fill(Path(roundedRect: rect, cornerRadius: bar / 2),
                             with: .color(x + bar / 2 <= played ? ink : ink.opacity(0.35)))
            }
        }
        .frame(height: 22)
        .onGeometryChange(for: CGFloat.self, of: { $0.size.width }) { width = max(1, $0) }
        .contentShape(Rectangle())
        .gesture(DragGesture(minimumDistance: 0).onChanged { drag in
            moved(fraction(drag.location.x))
        }.onEnded { drag in
            done(fraction(drag.location.x))
        }, including: active ? .all : .subviews)
    }

    private func fraction(_ x: CGFloat) -> Double { Double(min(1, max(0, x / width))) }
}

/// 4.3: the transcription of a voice or round video message, under its player (Telegram's «→A»).
@available(iOS 17.0, *)
struct TGTranscript: View {
    let store: TGStore
    let message: TGMessage
    let ink: Color
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let text = message.transcript ?? ""
        HStack(alignment: .firstTextBaseline, spacing: 6) {
            if text.isEmpty {
                ProgressView().controlSize(.small).tint(ink)
            } else {
                Text(text + (message.transcriptPending ? " …" : ""))
                    .textSelection(.enabled)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .font(modern ? theme.font(.subheadline) : theme.ems(0.95))
        .foregroundStyle(ink)
        .padding(.top, 2)
        .accessibilityElement(children: .combine)
        .accessibilityLabel(text.isEmpty ? store.t("Cargando...") : text)
        .transition(.opacity)
    }
}

@available(iOS 17.0, *)
struct TGChatAudioControls: View {
    let store: TGStore
    let peer: Int64
    let message: TGMessage
    let ink: Color
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(TGChatAudio.self) private var audio
    @Environment(\.dynamicTypeSize) private var typeSize
    @State private var seeking: Double?

    var body: some View {
        // 5.1: at the accessibility text sizes the time goes under the button and the bar, whole (it was cut to «0:…»).
        let row = typeSize.isAccessibilitySize ? AnyLayout(VStackLayout(alignment: .leading, spacing: 4))
            : AnyLayout(HStackLayout(spacing: 6))
        let track = TGChatAudio.Track(peer: peer, message: message.id)
        let active = audio.track == track
        let playing = active && audio.playing
        let failed = active && audio.failed
        let duration = active ? audio.duration : Double(message.duration ?? 0)
        let elapsed = active ? (seeking ?? audio.elapsed) : 0
        VStack(alignment: .leading, spacing: 4) {
        row {
          HStack(spacing: 6) {
            Button {
                guard let account = store.account else { return }
                let url = store.client.resource("/media", [
                    "peer": String(peer), "id": String(message.id), "thumb": "0",
                    "window_account": account, "play": "caf",
                ])
                let music = message.kind == "audio" && !message.voice
                let title = [message.performer, message.title].compactMap { $0 }.filter { !$0.isEmpty }.joined(separator: " – ")
                audio.toggle(track, url: url, duration: message.duration,
                             song: music ? (title.isEmpty ? message.filename ?? store.t("Music") : title) : nil,
                             canAddSong: music && !message.protected && !message.service
                                && store.chats.chat(peer)?.kind != "secret")
            } label: {
                Image(systemName: playing ? "pause.fill" : "play.fill")
                    .frame(minWidth: 44, minHeight: 44)
                    .background(ink.opacity(0.12), in: modern ? AnyShape(Circle()) : AnyShape(theme.buttonShape))
                    .accessibilityLabel(store.t(playing ? "Pausar" : "Play"))
            }
            .buttonStyle(.plain)
            if active && audio.waiting {
                ProgressView().accessibilityLabel(store.t("Cargando..."))
            } else if message.voice && !failed && duration > 0 {
                // 5.1 (B16): a voice message shows its waveform, filled as it plays; dragging on it seeks.
                TGVoiceLevels(levels: message.waveform, progress: duration > 0 ? min(1, elapsed / duration) : 0,
                              ink: ink, active: active) { fraction in
                    if active { seeking = fraction * duration } else { seeking = nil }
                } done: { fraction in
                    guard active else { return }
                    audio.seek(fraction * duration)
                    seeking = nil
                }
                .frame(maxWidth: .infinity)
                .accessibilityLabel(store.t("Audio"))
                .accessibilityValue(Self.time(elapsed) + " / " + Self.time(duration))
                .accessibilityAdjustableAction { direction in
                    guard active else { return }
                    let step = max(1, duration / 10)
                    audio.seek(min(duration, max(0, elapsed + (direction == .increment ? step : -step))))
                }
            } else if active && !failed && duration > 0 {
                Slider(value: Binding(get: { min(elapsed, duration) }, set: { seeking = $0 }),
                       in: 0...duration) { editing in
                    if !editing, let seeking { audio.seek(seeking); self.seeking = nil }
                }
                .tint(ink)
                .accessibilityLabel(store.t("Audio"))
            } else if !failed && duration > 0 {
                // 5.1: the bar's room is kept before it plays: pressing play no longer widens the bubble.
                Capsule().fill(ink.opacity(0.25)).frame(height: 4).frame(maxWidth: .infinity)
                    .accessibilityHidden(true)
            }
          }
            if failed {
                Text(store.t("Media unavailable."))
            } else {
                HStack(spacing: 4) {
                    Text(Self.time(elapsed) + (duration > 0 ? " / " + Self.time(duration) : ""))
                        .monospacedDigit().lineLimit(1).fixedSize()
                    // 5.1 (B16): Telegram's dot: not played yet (on one's own message: by the other person).
                    if message.mediaUnread && !active {
                        Circle().fill(ink).frame(width: 5, height: 5).accessibilityHidden(true)
                    }
                }
            }
            if message.voice || message.round {
                Spacer(minLength: 0)
                transcribeButton
            }
        }
        .font(modern ? theme.font(.caption) : theme.ems(0.85))
        .foregroundStyle(ink)
        .onChange(of: active) { seeking = nil }
        if message.transcriptOpen {
            TGTranscript(store: store, message: message, ink: ink, modern: modern)
        }
        }
        .animation(.easeOut(duration: 0.2), value: message.transcriptOpen)
    }

    /// 4.3: Telegram's «→A»: the transcription opens under the player, and a second tap closes it.
    private var transcribeButton: some View {
        Button {
            let conversation = store.conversation
            Task { await conversation.transcribe(message) }
        } label: {
            Text("→A")
                .font(.system(size: 13, weight: .bold, design: .rounded))
                .frame(minWidth: 44, minHeight: 32)
                .background(ink.opacity(message.transcriptOpen ? 0.24 : 0.12),
                            in: modern ? AnyShape(Capsule()) : AnyShape(theme.buttonShape))
                .frame(minHeight: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(store.t("Transcribe audio"))
        .accessibilityAddTraits(message.transcriptOpen ? .isSelected : [])
    }

    private static func time(_ seconds: Double) -> String {
        let total = Int(max(0, seconds))
        return String(format: "%d:%02d", total / 60, total % 60)
    }
}

/// 5.1: the chat's own theme (its palette over the interface's), kept until either changes. The screens rebuilt it
/// (colours parsed from hex, contrasts measured) every time they read it, some forty times per drawing.
@available(iOS 17.0, *)
@MainActor final class TGChatThemeMemo {
    private var base: TGTheme?
    private var palette: TGChatPalette?
    private var source: TGIncomingSource?
    private var made: TGTheme?

    func theme(_ base: TGTheme, _ palette: TGChatPalette?, source: TGIncomingSource?) -> TGTheme {
        if let made, source == self.source, palette == self.palette, base == self.base { return made }
        let next = base.conversation(palette, source: source)
        self.source = source
        self.base = base
        self.palette = palette
        made = next
        return next
    }
}

/// 5.1: the sticker and emoji panel stands in for the keyboard: the keyboard goes down behind it and comes back after.
/// The screen keeps the keyboard's height meanwhile (`hold`, applied with `tgKeyboardHeld`), so the composer and the
/// list stay where they were instead of dropping and rising again. The hold ends when the keyboard is fully back (the
/// two places are then the same), or, if it does not come back, with a spring once the panel has gone.
@available(iOS 17.0, *)
struct TGKeyboardHold: ViewModifier {
    let toolOpen: Bool
    /// The keyboard's height above the bottom safe area, as last seen (0 while it is down).
    @Binding var lift: CGFloat
    @Binding var hold: CGFloat
    @Environment(\.tgTheme) private var theme
    @State private var ending: Task<Void, Never>?

    @State private var host = TGKeyboardHost()

    func body(content: Content) -> some View {
        content
            .background { TGKeyboardAnchor(host: host) }
            .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillChangeFrameNotification)) { note in
                let next: CGFloat
                if let (frame, window) = host.frame(note) {
                    next = TGKeyboardFootprint.lift(frame, in: window.bounds, safeBottom: window.safeAreaInsets.bottom)
                } else { next = 0 }
                if next != lift { lift = next }
            }
            .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillShowNotification)) { note in
                guard let (frame, window) = host.frame(note), TGKeyboardFootprint.docked(frame, in: window.bounds) else { return }
                // The keyboard is on its way back: the hold ends when it is up (keyboardDidShow), not by the timer.
                ending?.cancel()
            }
            .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardDidHideNotification)) { _ in
                if lift != 0 { lift = 0 }
                // The keyboard went down with no panel standing in for it (it had stayed beside one): the composer
                // follows it down. Read once it is down, when whether a panel is up is surely known.
                guard hold > 0, !toolOpen else { return }
                ending?.cancel()
                withAnimation(theme.spring) { hold = 0 }
            }
            .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardDidShowNotification)) { _ in
                guard hold > 0 else { return }
                ending?.cancel()
                var still = Transaction()
                still.disablesAnimations = true
                withTransaction(still) { hold = 0 }
            }
            .onChange(of: toolOpen) { _, open in
                guard !open, hold > 0 else { return }
                ending?.cancel()
                // The field was let go when the panel opened («close_picker» off): the keyboard will not come back,
                // so the composer goes down with the panel, not after it.
                guard theme.closePicker else {
                    withAnimation(theme.spring) { hold = 0 }
                    return
                }
                // Otherwise the keyboard comes back as the panel goes; if it does not (the field was let go some
                // other way), the composer goes down a moment later.
                ending = Task { @MainActor in
                    try? await Task.sleep(for: .milliseconds(500))
                    guard !Task.isCancelled, hold > 0 else { return }
                    if lift > 0 {
                        // The keyboard stayed up (a panel beside it, as on an iPad): both places are the same.
                        var still = Transaction()
                        still.disablesAnimations = true
                        withTransaction(still) { hold = 0 }
                    } else {
                        withAnimation(theme.spring) { hold = 0 }
                    }
                }
            }
            // 5.1 (C3-K16): a composer that goes while holding (choosing messages, a chat that can no longer be
            // written to) leaves no gap under the screen.
            .onDisappear {
                ending?.cancel()
                if hold > 0 { hold = 0 }
            }
    }
}

@available(iOS 17.0, *)
extension View {
    /// 5.1: the screen's side of TGKeyboardHold: while `hold` is set it ignores the keyboard and keeps its height.
    func tgKeyboardHeld(_ hold: Binding<CGFloat>) -> some View {
        modifier(TGKeyboardHeld(hold: hold))
    }
}

/// 5.1 (C3-K16): a held keyboard height belongs to the window it was measured in: turning the phone or resizing the
/// window lets it go (a portrait keyboard's height stayed under a landscape chat), and it never takes more than half
/// the screen.
@available(iOS 17.0, *)
struct TGKeyboardHeld: ViewModifier {
    @Binding var hold: CGFloat
    @Environment(\.tgTheme) private var theme
    @State private var size = CGSize.zero

    func body(content: Content) -> some View {
        content
            .safeAreaPadding(.bottom, size.height > 0 ? min(hold, size.height / 2) : hold)
            .ignoresSafeArea(.keyboard, edges: hold > 0 ? .bottom : [])
            .onGeometryChange(for: CGSize.self, of: { $0.size }) { now in
                // Only the width: the height follows the keyboard while nothing is held.
                if hold > 0, size.width > 0, abs(now.width - size.width) > 1 {
                    withAnimation(theme.reduceMotion ? nil : theme.spring) { hold = 0 }
                }
                size = now
            }
    }
}

/// Only defer transient overlays, never the request, content, retry or error.
/// A warm opening should have no spinner flashing through its navigation animation.
@available(iOS 17.0, *)
struct TGDelayedLoading<Indicator: View>: View {
    @ViewBuilder let indicator: () -> Indicator
    @State private var waiting = true

    var body: some View {
        ZStack {
            if !waiting { indicator() }
        }
        .task {
            do { try await Task.sleep(for: .milliseconds(160)) } catch { return }
            if !Task.isCancelled { waiting = false }
        }
        .onDisappear { waiting = true }
        .transition(.identity)
    }
}

/// 5.1: a chat whose conversation is not open yet (or still another chat's, while a back swipe is undecided): the list's
/// place, empty, with the loading row where the list draws it, so nothing moves when the messages come.
@available(iOS 17.0, *)
struct TGOpeningList: View {
    let store: TGStore

    var body: some View {
        Color.clear
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .overlay(alignment: .top) {
                TGDelayedLoading {
                    TGHistoryEdge(text: store.t("Cargando..."), busy: true).padding(8).allowsHitTesting(false)
                }
            }
    }
}

/// 5.1: the composer's place while the chat is not open yet: a field that cannot be used, as tall as the real one,
/// so the screen does not grow a bar a moment after it came (the real composer would show another chat's draft).
@available(iOS 17.0, *)
struct TGComposerShell: View {
    let store: TGStore
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if modern {
            Text(store.t("Escribe un mensaje")).font(theme.font(.body)).foregroundStyle(theme.muted).lineLimit(1)
                .padding(.leading, 16).padding(.vertical, 8)
                .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                .tgIsland(theme, fill: theme.fill(theme.panel), in: RoundedRectangle(cornerRadius: 22, style: .continuous))
                .padding(.horizontal, 8 + 44 + 6).padding(.vertical, 6)
                .background(theme.glassBars ? AnyShapeStyle(Color.clear) : theme.barFill)
                .accessibilityHidden(true)
        } else {
            Text(store.t("Escribe un mensaje")).font(theme.ems(1)).foregroundStyle(theme.muted).lineLimit(1)
                .padding(.horizontal, theme.emLength(0.6))
                .padding(.vertical, theme.emLength(0.45))
                .frame(maxWidth: .infinity, minHeight: theme.presentation.buttonHeight, alignment: .leading)
                .background(theme.fill(theme.panel), in: theme.buttonShape)
                .overlay(theme.buttonShape.stroke(theme.line, lineWidth: 1))
                .padding(theme.emLength(0.4))
                .tgTopLine(theme.line)
                .accessibilityHidden(true)
        }
    }
}

/// 5.0.1: the label at the top of a chat: older messages on their way, or the beginning of the conversation.
@available(iOS 17.0, *)
struct TGHistoryEdge: View {
    let text: String
    let busy: Bool
    /// 5.1: what a tap does, under the text in the control's colour («Reintentar» after the earlier page failed).
    var action: String?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        HStack(spacing: 8) {
            // 5.1: Moderno turns the system's spinner (the drawn one looked foreign there and its glyphs jittered).
            if busy {
                if theme.modern { ProgressView().controlSize(.small).tint(theme.muted) }
                else { TGSpinner(color: theme.muted, size: 0.85) }
            }
            if !busy, action != nil {
                Group {
                    if theme.modern { Image(systemName: "exclamationmark.triangle") } else { Text(verbatim: "⚠") }
                }
                .font(theme.ems(0.85)).foregroundStyle(theme.muted).accessibilityHidden(true)
            }
            VStack(spacing: 2) {
                Text(text).font(theme.ems(0.85)).foregroundStyle(theme.muted).lineLimit(2).multilineTextAlignment(.center)
                if let action {
                    Text(action).font(theme.ems(0.85, bold: true)).foregroundStyle(theme.controlStrongStyle).lineLimit(1)
                }
            }
        }
        .padding(.horizontal, 12).padding(.vertical, 6)
        .background {
            if theme.modern { Capsule().fill(theme.bar.opacity(0.92)) }
            else { Rectangle().fill(theme.bar.opacity(0.92)).overlay(Rectangle().stroke(theme.line)) }
        }
        .accessibilityElement(children: .combine)
    }
}
