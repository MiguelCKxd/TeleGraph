// Folder paging is scoped to the chat list. System navigation, menus and
// vertical scrolling keep their own recognizers and existing actions.
import SwiftUI
import UIKit

enum TGFolderSwipeMode: String, Sendable {
    case actions, folders, mixed

    func accepts(_ x: CGFloat, width: CGFloat) -> Bool {
        guard width > 0 else { return false }
        let edge = min(80, max(22, width / 6))
        switch self {
        case .actions: return false
        case .mixed: return x >= edge && x <= width - edge
        case .folders: return true
        }
    }

    /// The native gesture settles according to velocity. A pause before
    /// release uses distance instead, and a flick back cancels the turn.
    static func settles(distance: CGFloat, velocity: CGFloat, width: CGFloat, scale: CGFloat) -> Bool {
        guard width > 0, distance != 0 else { return false }
        if abs(velocity) > 10 * scale { return velocity.sign == distance.sign }
        return abs(distance) > min(width * 0.9, width * scale / 2)
    }

    static func offset(_ delta: CGFloat, hasPage: Bool, width: CGFloat) -> CGFloat {
        if hasPage { return min(width, max(-width, delta)) }
        let elastic = (1 - 1 / (abs(delta) * 0.4 / 600 + 1)) * 600
        return delta < 0 ? -elastic : elastic
    }

    /// Keep a short tail after a flick. A page already at its destination
    /// should not lock out the next gesture for another full animation.
    static func duration(remaining: CGFloat, width: CGFloat, velocity: CGFloat) -> TimeInterval {
        guard width > 0 else { return 0 }
        let fraction = min(1, max(0, remaining / width))
        let speed = min(1, abs(velocity) / (width * 4))
        return 0.12 + Double(fraction) * (0.20 - 0.08 * Double(speed))
    }

    /// Only the x position and width follow a swipe on the chat list.
    /// Both frames are in physical scroll content coordinates, including in RTL.
    static func flatIndicator(from a: CGRect, to b: CGRect, progress: CGFloat) -> CGRect {
        let t = min(1, max(0, progress))
        return CGRect(x: a.minX + (b.minX - a.minX) * t, y: a.minY,
                      width: a.width + (b.width - a.width) * t, height: a.height)
    }

    static func stripOffset(start: CGFloat, center: CGFloat, viewport: CGFloat, content: CGFloat,
                            left: CGFloat, right: CGFloat, progress: CGFloat) -> CGFloat {
        let end = max(-left, min(center - viewport / 2, content - viewport + right))
        return start + (end - start) * min(1, max(0, progress))
    }

    static func next<ID: Equatable>(_ ids: [ID], current: ID, distance: CGFloat, rtl: Bool) -> ID? {
        guard distance != 0, let index = ids.firstIndex(of: current) else { return nil }
        let target = index + ((distance < 0) != rtl ? 1 : -1)
        return ids.indices.contains(target) ? ids[target] : nil
    }

    /// Crossing between sections is more deliberate than moving within the strip.
    static func crosses(distance: CGFloat, velocity: CGFloat, width: CGFloat, scale: CGFloat) -> Bool {
        guard width > 0, abs(distance) >= min(width * 0.4, 24 * scale) else { return false }
        if abs(velocity) > 250 * scale { return velocity.sign == distance.sign }
        return abs(distance) >= min(width * 0.6, min(155, width * 0.28) * scale)
    }
}

/// A horizontal drag wins only after its direction is clear. A touch
/// without movement remains available to the system context menu.
@available(iOS 17.0, *)
@MainActor final class TGFolderPan: UIGestureRecognizer {
    var threshold: CGFloat = 2
    private(set) var origin = CGPoint.zero
    private(set) var delta: CGFloat = 0
    private(set) var speed: CGFloat = 0
    private var samples: [(TimeInterval, CGFloat)] = []
    private var initial: UITouch?
    var down: ((CGPoint) -> Void)?
    var released: (() -> Void)?

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent) {
        guard touches.count == 1, initial == nil, let touch = touches.first, let view else {
            state = state == .possible ? .failed : .cancelled
            return
        }
        initial = touch
        origin = touch.location(in: view)
        samples = [(touch.timestamp, 0)]
        down?(origin)
    }

    private func sample(_ touch: UITouch) -> CGFloat {
        let point = touch.location(in: view)
        delta = point.x - origin.x
        let now = touch.timestamp
        samples.removeAll { now - $0.0 > 0.10 }
        if let (then, start) = samples.first, now > then {
            speed = (delta - start) / CGFloat(now - then)
        } else { speed = 0 }
        samples.append((now, delta))
        return point.y - origin.y
    }

    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent) {
        guard initial != nil, let touch = touches.first else { return }
        let dy = abs(sample(touch))
        guard state == .possible else {
            if state == .began || state == .changed { state = .changed }
            return
        }
        let dx = abs(delta)
        if dy > 2 && dy > dx * 2 || hypot(dx, dy) > 10 && dy > dx { state = .failed }
        else if dx >= threshold && (dx > dy * 2 || hypot(dx, dy) > 10) { state = .began }
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent) {
        guard initial != nil, let touch = touches.first else { return }
        _ = sample(touch)
        state = state == .possible ? .failed : .ended
    }

    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent) {
        state = state == .possible ? .failed : .cancelled
    }

    override func reset() {
        if initial != nil { released?() }
        samples.removeAll(keepingCapacity: true)
        initial = nil
        speed = 0
        delta = 0
        super.reset()
    }
}

/// Uses the very same visible order and router as a tap on the bar. No
/// neighbouring section is mounted (or allowed to read data) during a drag.
@available(iOS 17.0, *)
@MainActor struct TGSectionTurn {
    let store: TGStore
    let router: TGHomeRouter
    let source: TGTab
    let order: [TGTab]
    let mode: TGFolderSwipeMode
    let rtl: Bool
    let gestures: TGGesturePreferences

    var active: Bool {
        !store.locked && store.stage == .ready && router.atRoot && router.tab == source
            && order == router.tabs && order.contains(source) && order.count > 1 && mode != .actions
    }

    func finish(_ pan: TGFolderPan, width: CGFloat) {
        guard active, pan.state == .ended,
              TGFolderSwipeMode.crosses(distance: pan.delta, velocity: pan.speed, width: width,
                                        scale: gestures.swipe(1)),
              let neighbour = TGFolderSwipeMode.next(order, current: source, distance: pan.delta, rtl: rtl) else { return }
        TGHaptics.tap()
        if store.theme.reduceMotion { router.choose(neighbour) }
        else { withAnimation(.easeOut(duration: 0.2)) { router.choose(neighbour) } }
    }
}

@available(iOS 17.0, *)
extension EnvironmentValues {
    @Entry var tgSectionTurn: TGSectionTurn? = nil
}

/// Outside Chats (or without a strip) the recognizer is scoped to the
/// currently visible root column, leaving horizontal controls to UIKit.
@available(iOS 17.0, *)
struct TGSectionPaging: UIViewRepresentable {
    let turn: TGSectionTurn

    final class Marker: UIView, UIGestureRecognizerDelegate {
        var turn: TGSectionTurn?
        private var pan: TGFolderPan?
        private var owner: String?
        private var revision = 0
        private var startSize: CGSize = .zero
        private var startOrder: [TGTab] = []
        private var startTab: TGTab?

        override func didMoveToWindow() {
            super.didMoveToWindow()
            stop()
            guard let window else { return }
            let pan = TGFolderPan(target: self, action: #selector(page(_:)))
            pan.delegate = self
            pan.delaysTouchesBegan = false
            pan.cancelsTouchesInView = true
            pan.threshold = turn?.gestures.drag(10) ?? 10
            window.addGestureRecognizer(pan)
            self.pan = pan
        }

        func update(_ value: TGSectionTurn) {
            turn = value
            pan?.threshold = value.gestures.drag(10)
        }

        func stop() {
            pan?.delegate = nil
            if let pan { pan.view?.removeGestureRecognizer(pan) }
            pan = nil
        }

        private func canPage(_ turn: TGSectionTurn) -> Bool {
            guard turn.active, !UIAccessibility.isVoiceOverRunning, window?.isKeyWindow == true else { return false }
            if turn.source != .chats { return true }
            let chats = turn.store.chats
            return chats.folders.isEmpty && chats.selection.isEmpty && !chats.reorderingFolders
        }

        func gestureRecognizer(_ recognizer: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
            let point = touch.location(in: self)
            guard let turn, canPage(turn), let account = turn.store.account, bounds.contains(point),
                  turn.mode.accepts(point.x, width: bounds.width),
                  window?.rootViewController?.presentedViewController == nil else { return false }
            var parent = touch.view
            while let view = parent {
                if view is UISlider || view is UISwitch || view is UISegmentedControl || view is UIPageControl ||
                    view is UITextField || view is UITextView || view is UITabBar || view is UINavigationBar { return false }
                if let scroll = view as? UIScrollView, scroll.isScrollEnabled,
                   scroll.isDragging || scroll.isDecelerating || scroll.alwaysBounceHorizontal ||
                    scroll.contentSize.width > scroll.bounds.width + 2 { return false }
                parent = view.superview
            }
            owner = account
            revision = turn.store.revision
            startSize = bounds.size
            startOrder = turn.order
            startTab = turn.source
            return true
        }

        func gestureRecognizer(_ recognizer: UIGestureRecognizer,
                               shouldBeRequiredToFailBy other: UIGestureRecognizer) -> Bool {
            // A horizontal turn must cancel a simultaneous tap on a settings row.
            other is UITapGestureRecognizer
        }

        @objc private func page(_ pan: TGFolderPan) {
            guard pan.state == .ended, let turn, canPage(turn), bounds.size == startSize,
                  turn.store.account == owner, turn.store.revision == revision,
                  turn.order == startOrder, turn.source == startTab else { return }
            turn.finish(pan, width: bounds.width)
        }
    }

    func makeUIView(context: Context) -> Marker {
        let marker = Marker()
        marker.isUserInteractionEnabled = false
        marker.update(turn)
        return marker
    }
    func updateUIView(_ uiView: Marker, context: Context) { uiView.update(turn) }
    static func dismantleUIView(_ uiView: Marker, coordinator: ()) { uiView.stop() }
}

/// A non-interactive first screen of the neighbouring folder. No .task for
/// loading its history or sharing a folder, and no active conversation.
@available(iOS 17.0, *)
private struct TGNextFolder: View {
    let store: TGStore
    let chats: TGChatList
    let theme: TGTheme
    let folder: Int64?
    let rows: [TGChat]
    let modern: Bool
    let openChat: Int64?
    let storyDeck: TGListStoryDeck

    var body: some View {
        VStack(spacing: 0) {
            if folder == nil, chats.archiveSummary.shown, theme.presentation.archiveRow {
                Group {
                    if modern {
                        TGArchiveRow(store: store, summary: chats.archiveSummary, modern: true)
                            .tgChatSeparator(theme, inset: inset)
                            .padding(.leading, 16).padding(.trailing, 14)
                    } else {
                        TGArchiveRow(store: store, summary: chats.archiveSummary, modern: false)
                    }
                }
                    .background(store.listOptions.pinnedBackground ? theme.pinnedFill : .clear)
            }
            if rows.isEmpty {
                Text(store.t("No hay chats.")).foregroundStyle(theme.secondaryStyle)
                    .frame(maxWidth: .infinity, minHeight: 120)
            }
            ForEach(rows) { chat in
                let base = store.listOptions.pinnedBackground && chat.pinned ? theme.pinnedFill : Color.clear
                let color = chat.id == openChat ? theme.selected : base
                let tags = theme.folderTags ? chats.tags(chat.id, excluding: folder) : []
                Group {
                    if modern {
                        TGModernChatRow(store: store, looks: store.rowLooks, chat: chat, typing: chats.isTyping(chat.id),
                                        doing: chats.activity(chat.id, store.t), tags: tags, ring: color)
                    } else {
                        TGChatRow(store: store, looks: store.rowLooks, chat: chat, typing: chats.isTyping(chat.id),
                                  doing: chats.activity(chat.id, store.t), tags: tags, ring: color)
                    }
                }
                // Keep the text column and overlays in exactly the same place
                // as the real row that replaces this inert page at completion.
                .padding(.trailing, chat.botHasMainApp ? 80 : 0)
                .overlay(alignment: .leading) {
                    if theme.presentation.listAvatars {
                        TGListStoryRing(deck: storyDeck, chat: chat, modern: modern)
                    }
                }
                .overlay(alignment: .trailing) {
                    if chat.botHasMainApp { TGOpenBotApp(store: store, peer: chat.id, name: chat.name) }
                }
                .modifier(TGFolderInsets(theme: theme, inset: inset, modern: modern))
                .background(color)
            }
            Spacer(minLength: 0)
        }
        .environment(\.tgTheme, theme.listRowTheme)
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }

    private var inset: CGFloat {
        let look = theme.presentation
        if look.separatorInset > 0 || !look.listAvatars { return look.separatorInset }
        return theme.listAvatar(modern: true) + (TGTheme.telegramAvatarGap * look.listScale).rounded()
    }
}

@available(iOS 17.0, *)
private struct TGFolderInsets: ViewModifier {
    let theme: TGTheme
    let inset: CGFloat
    let modern: Bool

    @ViewBuilder func body(content: Content) -> some View {
        if modern {
            let room = theme.listPadding(modern: true)
            content.tgChatSeparator(theme, inset: inset, bottom: room)
                .padding(.vertical, room)
                .padding(.leading, 16).padding(.trailing, 14)
        } else {
            content
        }
    }
}

@available(iOS 17.0, *)
struct TGFolderPaging: UIViewRepresentable {
    let store: TGStore
    let chats: TGChatList
    let theme: TGTheme
    let modern: Bool
    let openChat: Int64?
    let storyDeck: TGListStoryDeck
    let mode: TGFolderSwipeMode
    let rtl: Bool
    let enabled: Bool
    var lens: TGFolderLens? = nil
    @Environment(\.tgSectionTurn) private var sectionTurn

    final class Marker: UIView, UIGestureRecognizerDelegate {
        private weak var list: UIScrollView?
        private var configuration: TGFolderPaging?
        private var gesture: TGFolderPan?
        private var canvas: UIView?
        private var previous: UIView?
        private var incoming: UIView?
        private var page: Int64?
        private var home: Int64 = 0
        private var revision = 0
        private var owner: String?
        private var ids: [Int64] = []
        private var size = CGSize.zero
        private var incomingSign: CGFloat = 1
        private var searchInset: CGFloat = 0
        private var settling = false

        override func didMoveToWindow() {
            super.didMoveToWindow()
            stop()
            if window != nil { install() }
        }

        func update(_ next: TGFolderPaging) {
            configuration = next
            if !next.enabled || next.mode == .actions {
                stop()
            } else {
                if canvas != nil && (!valid || (!settling && home != (next.chats.folder ?? 0))) { clear() }
                install()
                gesture?.threshold = next.theme.presentation.gestures.drag(2)
            }
        }

        private func install() {
            guard let configuration, configuration.enabled, configuration.mode != .actions,
                  window != nil, gesture == nil else { return }
            var parent = superview
            while let view = parent {
                if let scroll = view as? UIScrollView {
                    list = scroll
                    let pan = TGFolderPan(target: self, action: #selector(turnFolder(_:)))
                    pan.delegate = self
                    pan.delaysTouchesBegan = false
                    pan.cancelsTouchesInView = true
                    pan.threshold = configuration.theme.presentation.gestures.drag(2)
                    pan.allowedTouchTypes = [NSNumber(value: UITouch.TouchType.direct.rawValue)]
                    gesture = pan
                    scroll.addGestureRecognizer(pan)
                    NotificationCenter.default.addObserver(self, selector: #selector(stopTracking),
                        name: UIApplication.willResignActiveNotification, object: nil)
                    return
                }
                parent = view.superview
            }
        }

        @objc private func stopTracking() { clear() }
        func stop() {
            clear()
            if let gesture {
                gesture.delegate = nil
                list?.removeGestureRecognizer(gesture)
                NotificationCenter.default.removeObserver(self, name: UIApplication.willResignActiveNotification, object: nil)
                self.gesture = nil
            }
            list = nil
        }

        private var valid: Bool {
            guard let config = configuration, let list else { return false }
            return config.enabled && !config.store.locked && config.store.stage == .ready
                && config.store.account == owner && config.store.revision == revision
                && !config.chats.reorderingFolders && config.chats.selection.isEmpty
                && size.width > 0 && size.height > 0
                && list.bounds.size == size && config.chats.folderTabIDs == ids
        }

        func gestureRecognizer(_ recognizer: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
            guard let config = configuration, config.enabled, let list,
                  let account = config.store.account, !config.store.locked, !settling,
                  !UIAccessibility.isVoiceOverRunning, !list.isDragging, !list.isDecelerating,
                  list.contentOffset.y >= -list.adjustedContentInset.top - 1,
                  (list as? UICollectionView)?.isEditing != true,
                  (list as? UITableView)?.isEditing != true else { return false }
            let point = touch.location(in: list)
            guard point.y > convert(bounds, to: list).maxY,
                  config.mode.accepts(point.x - list.bounds.minX, width: list.bounds.width) else { return false }
            owner = account
            revision = config.store.revision
            size = list.bounds.size
            ids = config.chats.folderTabIDs
            home = config.chats.folder ?? 0
            return ids.count > 1 && ids.contains(home) && valid
        }

        func gestureRecognizer(_ recognizer: UIGestureRecognizer,
                               shouldBeRequiredToFailBy other: UIGestureRecognizer) -> Bool {
            // The SwiftUI row can begin handling a press on touch-down, before
            // UIKit's pan recognizers start. Let the axis detector make its
            // decision first. A stationary hold or screen-edge gesture is
            // always free to start the menu or navigate back.
            !(other is UIScreenEdgePanGestureRecognizer) && !(other is UILongPressGestureRecognizer)
        }

        private func begin(_ pan: TGFolderPan) {
            guard let config = configuration, let list, let parent = list.superview,
                  let snapshot = list.snapshotView(afterScreenUpdates: false) else { return }
            let scale = max(1, list.traitCollection.displayScale)
            let top = max(list.bounds.minY, ceil(convert(bounds, to: list).maxY * scale) / scale)
            let area = CGRect(x: list.bounds.minX, y: top, width: size.width, height: list.bounds.maxY - top)
            guard area.height > 0 else { return }
            // The first section is the search field. Preserve its visible
            // portion, never the offset of the old folder's conversations.
            searchInset = 0
            if config.modern, let table = list as? UICollectionView, table.numberOfSections > 1,
               table.numberOfItems(inSection: 0) == 1,
               let search = table.layoutAttributesForItem(at: IndexPath(item: 0, section: 0)) {
                searchInset = max(0, min(search.frame.height, list.contentOffset.y + list.adjustedContentInset.top))
            }
            let panel = UIView(frame: list.convert(area, to: parent))
            panel.clipsToBounds = true
            panel.accessibilityElementsHidden = true
            let backdrop = UIHostingConfiguration {
                ZStack { config.theme.backdrop; TGBackdrop(store: config.store) }
                    .environment(\.tgTheme, config.theme)
            }.margins(.all, 0).makeContentView()
            backdrop.frame = panel.bounds
            panel.addSubview(backdrop)
            snapshot.frame = CGRect(x: 0, y: list.bounds.minY - top, width: size.width, height: size.height)
            panel.addSubview(snapshot)
            parent.insertSubview(panel, aboveSubview: list)
            canvas = panel
            previous = snapshot
            position(pan.delta)
        }

        private func position(_ distance: CGFloat) {
            guard let canvas, let config = configuration else { return }
            let next = TGFolderSwipeMode.next(ids, current: home, distance: distance, rtl: config.rtl)
            if page != next {
                incoming?.removeFromSuperview()
                incoming = nil
                page = next
                if let next {
                    let folder = next == 0 ? nil : next
                    let limit = Int(ceil(canvas.bounds.height / max(1, config.theme.listRowHeight(modern: config.modern)))) + 2
                    let rows = config.chats.previewRows(in: folder, limit: limit)
                    let view = UIHostingConfiguration {
                        TGNextFolder(store: config.store, chats: config.chats, theme: config.theme, folder: folder,
                                     rows: rows, modern: config.modern, openChat: config.openChat,
                                     storyDeck: config.storyDeck)
                            .environment(\.layoutDirection, config.rtl ? .rightToLeft : .leftToRight)
                            .fixedSize(horizontal: false, vertical: true)
                            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
                    }.margins(.all, 0).makeContentView()
                    view.frame = CGRect(origin: .zero, size: CGSize(width: size.width, height: canvas.bounds.height))
                    view.isUserInteractionEnabled = false
                    canvas.addSubview(view)
                    incoming = view
                }
            }
            let raw = TGFolderSwipeMode.offset(distance, hasPage: next != nil, width: size.width)
            let scale = max(1, canvas.traitCollection.displayScale)
            let x = (raw * scale).rounded() / scale
            let sign: CGFloat = distance < 0 ? 1 : -1
            incomingSign = sign
            if !config.theme.reduceMotion {
                config.lens?.followPage?(home, next ?? home, abs(x) / size.width)
            }
            if config.theme.reduceMotion {
                previous?.alpha = 1 - abs(x) / size.width
                incoming?.alpha = abs(x) / size.width
            } else {
                previous?.transform = CGAffineTransform(translationX: x, y: 0)
                incoming?.transform = CGAffineTransform(translationX: x + sign * size.width, y: 0)
            }
        }

        @objc private func turnFolder(_ pan: TGFolderPan) {
            guard let config = configuration, valid, !settling, (config.chats.folder ?? 0) == home else { clear(); return }
            switch pan.state {
            case .began: begin(pan)
            case .changed: position(pan.delta)
            case .ended, .cancelled:
                let destination = TGFolderSwipeMode.next(ids, current: home, distance: pan.delta, rtl: config.rtl)
                if destination == nil, let turn = config.sectionTurn,
                   TGFolderSwipeMode.next(turn.order, current: turn.source, distance: pan.delta, rtl: turn.rtl) != nil,
                   pan.state == .ended, turn.active, TGFolderSwipeMode.crosses(distance: pan.delta,
                       velocity: pan.speed, width: size.width, scale: turn.gestures.swipe(1)) {
                    clear()
                    turn.finish(pan, width: size.width)
                    return
                }
                guard let canvas else { return }
                let change = pan.state == .ended && page != nil && page == destination &&
                    TGFolderSwipeMode.settles(distance: pan.delta, velocity: pan.speed, width: size.width,
                                              scale: config.theme.presentation.gestures.swipe(1))
                // A last touch sample can cross zero without another .changed.
                // Return the preview to the side where we actually drew it.
                let sign = incomingSign
                settling = true
                let remaining = max(1, change ? size.width - abs(pan.delta) : abs(pan.delta))
                let speed = min(3, abs(pan.speed) / remaining)
                let duration = config.theme.reduceMotion ? 0.10 : TGFolderSwipeMode.duration(
                    remaining: remaining, width: size.width, velocity: pan.speed)
                config.lens?.settlePage?(change ? (page ?? home) : home, duration, speed)
                UIView.animate(withDuration: duration, delay: 0,
                               usingSpringWithDamping: 1, initialSpringVelocity: speed,
                               options: [.allowUserInteraction, .beginFromCurrentState]) {
                    if config.theme.reduceMotion {
                        self.previous?.alpha = change ? 0 : 1
                        self.incoming?.alpha = change ? 1 : 0
                    } else {
                        self.previous?.transform = CGAffineTransform(translationX: change ? -sign * self.size.width : 0, y: 0)
                        self.incoming?.transform = CGAffineTransform(translationX: change ? 0 : sign * self.size.width, y: 0)
                    }
                } completion: { [weak self, weak canvas] _ in
                    guard let self, let canvas, self.canvas === canvas else { return }
                    guard change, self.valid, let id = self.page, (config.chats.folder ?? 0) == self.home else {
                        self.clear()
                        return
                    }
                    TGHaptics.tap()
                    // The slide has already finished. Do not animate every row a
                    // second time or flash the outgoing list before the new layout.
                    config.lens?.searchInset = self.searchInset
                    config.chats.folder = id == 0 ? nil : id
                    DispatchQueue.main.async { [weak self, weak canvas] in
                        guard let self, let canvas, self.canvas === canvas else { return }
                        // The header can receive its SwiftUI scroll request one
                        // layout later. Align the real rows before uncovering
                        // them, without showing the old folder's scroll depth.
                        if let list = self.list, config.modern, self.valid, (config.chats.folder ?? 0) == id {
                            let y = self.searchInset - list.adjustedContentInset.top
                            if abs(list.contentOffset.y - y) > 0.5 {
                                list.setContentOffset(CGPoint(x: list.contentOffset.x, y: y), animated: false)
                                list.layoutIfNeeded()
                            }
                        }
                        self.clear()
                    }
                }
            default: clear()
            }
        }

        private func clear() {
            if canvas != nil, !settling { configuration?.lens?.settlePage?(home, 0.16, 0) }
            canvas?.removeFromSuperview()
            canvas = nil
            previous = nil
            incoming = nil
            page = nil
            settling = false
        }
    }

    func makeUIView(context: Context) -> Marker {
        let marker = Marker()
        marker.isUserInteractionEnabled = false
        return marker
    }
    func updateUIView(_ uiView: Marker, context: Context) { uiView.update(self) }
    static func dismantleUIView(_ uiView: Marker, coordinator: ()) { uiView.stop() }
}

@available(iOS 17.0, *)
extension View {
    func tgFolderRowState(_ reordering: Bool) -> some View {
        disabled(reordering).allowsHitTesting(!reordering).opacity(reordering ? 0.35 : 1)
    }
}

/// The labels stay in SwiftUI. The segmented control tracks a finger on
/// the strip, while list pagination only moves a flat selection underneath.
@available(iOS 17.0, *)
@MainActor final class TGFolderLens: ObservableObject {
    var searchInset: CGFloat = 0
    // A native swipe already centred the destination. A second spring from the
    // SwiftUI reader after switching pages causes a visible sideways kick.
    fileprivate var centred: Int64?
    func consumeCentre(_ id: Int64) -> Bool {
        defer { centred = nil }
        return centred == id
    }
    fileprivate var followPage: ((Int64, Int64, CGFloat) -> Void)?
    fileprivate var settlePage: ((Int64, TimeInterval, CGFloat) -> Void)?
}

@available(iOS 17.0, *)
struct TGFolderSlot: PreferenceKey {
    static var defaultValue: [Int64: Anchor<CGRect>] { [:] }
    static func reduce(value: inout [Int64: Anchor<CGRect>], nextValue: () -> [Int64: Anchor<CGRect>]) {
        value.merge(nextValue(), uniquingKeysWith: { _, latest in latest })
    }
}

/// SwiftUI menus, custom emoji, counters and the reordering handles keep
/// their original measurements. UIKit owns tracking and the glass physics.
@available(iOS 26.0, *)
struct TGFolderGlass: UIViewRepresentable {
    let lens: TGFolderLens
    let chats: TGChatList
    let ids: [Int64]
    let frames: [Int64: CGRect]
    let selected: Int64
    let threshold: CGFloat
    let spring: Animation?
    let color: UIColor
    let rtl: Bool

    final class Host: UISegmentedControl, UIGestureRecognizerDelegate {
        private var configuration: TGFolderGlass?
        private weak var strip: UIScrollView?
        private let flat = UIView()
        private var initialOffset: CGFloat = 0
        private var initialTab: Int64?
        private var landing: Int64?
        private var serial = 0
        // This recognizer arbitrates with the strip scroll view. It never
        // changes the visual state or forwards a synthetic touch.
        private lazy var pan: TGFolderPan = {
            let pan = TGFolderPan(target: nil, action: nil)
            pan.delegate = self
            pan.cancelsTouchesInView = false
            pan.delaysTouchesBegan = false
            return pan
        }()

        func install() {
            accessibilityElementsHidden = true
            addTarget(self, action: #selector(changed), for: .valueChanged)
            flat.isUserInteractionEnabled = false
            flat.isHidden = true
            addSubview(flat)
            addGestureRecognizer(pan)
        }

        override func didMoveToWindow() {
            super.didMoveToWindow()
            strip = nil
            guard window != nil else { finish(); return }
            var parent = superview
            while let view = parent {
                if let scroll = view as? UIScrollView { strip = scroll; return }
                parent = view.superview
            }
        }

        // A drag that starts on the selected item belongs to UIKit's selector.
        // On unselected labels the scroll view still gets to scroll the strip.
        func gestureRecognizer(_ recognizer: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
            guard let config = configuration, initialTab == nil, !UIAccessibility.isVoiceOverRunning,
                  strip?.isDecelerating == false, let frame = config.frames[config.selected] else { return false }
            return frame.contains(touch.location(in: self))
        }

        func gestureRecognizer(_ recognizer: UIGestureRecognizer,
                               shouldBeRequiredToFailBy other: UIGestureRecognizer) -> Bool {
            other === strip?.panGestureRecognizer
        }

        func gestureRecognizer(_ recognizer: UIGestureRecognizer,
                               shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool {
            other.view === self || other.view?.isDescendant(of: self) == true
        }

        @objc private func changed() {
            guard let config = configuration, window != nil, !config.chats.reorderingFolders, initialTab == nil,
                  config.ids == config.chats.folderTabIDs, config.ids.indices.contains(selectedSegmentIndex) else { return }
            let key = config.ids[selectedSegmentIndex]
            guard key != config.selected else { return }
            TGHaptics.tap()
            withAnimation(config.spring) { config.chats.folder = key == 0 ? nil : key }
        }

        func update(_ next: TGFolderGlass) {
            let previous = configuration
            configuration = next
            pan.threshold = next.threshold
            guard !next.ids.isEmpty, let index = next.ids.firstIndex(of: next.selected) else { return }
            let relayout = next.ids != previous?.ids || next.frames != previous?.frames || next.rtl != previous?.rtl
            if relayout || previous?.color != next.color {
                if initialTab != nil { finish() }
                UIView.performWithoutAnimation {
                    self.semanticContentAttribute = next.rtl ? .forceRightToLeft : .forceLeftToRight
                    if self.numberOfSegments != next.ids.count {
                        self.removeAllSegments()
                        for i in next.ids.indices { self.insertSegment(withTitle: " ", at: i, animated: false) }
                    }
                    for (i, id) in next.ids.enumerated() {
                        if let frame = next.frames[id] {
                            let extra: CGFloat = i == 0 || i == next.ids.count - 1 ? 3 : 0
                            self.setWidth(frame.width + extra, forSegmentAt: i)
                        }
                    }
                    self.selectedSegmentTintColor = next.color
                    self.flat.backgroundColor = next.color
                }
            }
            if landing == next.selected { finish() }
            if initialTab == nil, !isTracking, selectedSegmentIndex != index {
                UIView.performWithoutAnimation { self.selectedSegmentIndex = index; self.layoutIfNeeded() }
            }
            next.lens.followPage = { [weak self] from, to, progress in self?.follow(from, to, progress) }
            next.lens.settlePage = { [weak self] key, duration, speed in self?.settle(key, duration, speed) }
        }

        private func scroll(to id: Int64, frame: CGRect, progress: CGFloat) {
            guard let strip else { return }
            let offset = id == initialTab ? initialOffset : TGFolderSwipeMode.stripOffset(
                start: initialOffset, center: frame.midX, viewport: strip.bounds.width, content: strip.contentSize.width,
                left: strip.adjustedContentInset.left, right: strip.adjustedContentInset.right, progress: progress)
            if abs(strip.contentOffset.x - offset) > 0.01 { strip.contentOffset.x = offset }
        }

        private func follow(_ from: Int64, _ to: Int64, _ progress: CGFloat) {
            guard let config = configuration, window != nil, !isTracking, config.selected == from,
                  let a = config.frames[from], let b = config.frames[to] else { return }
            if initialTab == nil || landing != nil {
                guard from != to else { return }
                serial &+= 1
                initialTab = from
                landing = nil
                initialOffset = strip?.contentOffset.x ?? 0
                flat.layer.removeAllAnimations()
                flat.layer.cornerRadius = a.height / 2
                bringSubviewToFront(flat)
                UIView.performWithoutAnimation {
                    self.selectedSegmentIndex = UISegmentedControl.noSegment
                    self.layoutIfNeeded()
                    self.flat.isHidden = false
                    self.isUserInteractionEnabled = false
                }
            }
            let t = min(1, max(0, progress))
            scroll(to: to, frame: b, progress: t)
            flat.frame = TGFolderSwipeMode.flatIndicator(from: a, to: b, progress: t)
        }

        private func settle(_ key: Int64, _ duration: TimeInterval, _ speed: CGFloat) {
            guard initialTab != nil, let frame = configuration?.frames[key] else { return }
            landing = key
            configuration?.lens.centred = key == initialTab ? nil : key
            let current = serial
            UIView.animate(withDuration: duration, delay: 0, usingSpringWithDamping: 1, initialSpringVelocity: speed,
                           options: [.allowUserInteraction, .beginFromCurrentState]) {
                self.scroll(to: key, frame: frame, progress: 1)
                self.flat.frame = frame
            }
            // The chat list commits selection on completion. Also restore the
            // native control after a cancelled swipe (no state change).
            DispatchQueue.main.asyncAfter(deadline: .now() + duration + 0.06) { [weak self] in
                guard let self, self.serial == current else { return }
                self.finish()
            }
        }

        private func finish() {
            serial &+= 1
            if configuration?.selected != landing { configuration?.lens.centred = nil }
            initialTab = nil
            landing = nil
            flat.layer.removeAllAnimations()
            flat.isHidden = true
            isUserInteractionEnabled = true
            guard let config = configuration, let index = config.ids.firstIndex(of: config.selected),
                  index < numberOfSegments else { return }
            UIView.performWithoutAnimation { self.selectedSegmentIndex = index; self.layoutIfNeeded() }
        }
    }

    func makeUIView(context: Context) -> Host {
        let control = Host(frame: .zero)
        control.install()
        return control
    }

    func sizeThatFits(_ proposal: ProposedViewSize, uiView: Host, context: Context) -> CGSize? {
        proposal.replacingUnspecifiedDimensions()
    }

    func updateUIView(_ host: Host, context: Context) { host.update(self) }
}
