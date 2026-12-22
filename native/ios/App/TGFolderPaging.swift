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

    var body: some View {
        VStack(spacing: 0) {
            if folder == nil, chats.archiveSummary.shown, theme.presentation.archiveRow {
                TGArchiveRow(store: store, summary: chats.archiveSummary, modern: modern)
                    .padding(.horizontal, modern ? 16 : 0)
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
                            .tgChatSeparator(theme, inset: inset, bottom: theme.listPadding(modern: true))
                            .padding(.vertical, theme.listPadding(modern: true))
                            .padding(.leading, 16).padding(.trailing, 14)
                    } else {
                        TGChatRow(store: store, looks: store.rowLooks, chat: chat, typing: chats.isTyping(chat.id),
                                  doing: chats.activity(chat.id, store.t), tags: tags, ring: color)
                    }
                }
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
struct TGFolderPaging: UIViewRepresentable {
    let store: TGStore
    let chats: TGChatList
    let theme: TGTheme
    let modern: Bool
    let openChat: Int64?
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
                                     rows: rows, modern: config.modern, openChat: config.openChat)
                            .environment(\.layoutDirection, config.rtl ? .rightToLeft : .leftToRight)
                            .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
                    }.margins(.all, 0).makeContentView()
                    view.frame = CGRect(origin: .zero, size: CGSize(width: size.width, height: canvas.bounds.height + 400))
                    view.isUserInteractionEnabled = false
                    canvas.addSubview(view)
                    incoming = view
                }
            }
            let x = TGFolderSwipeMode.offset(distance, hasPage: next != nil, width: size.width)
            let sign: CGFloat = distance < 0 ? 1 : -1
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
                let sign: CGFloat = pan.delta < 0 ? 1 : -1
                settling = true
                let remaining = max(1, change ? size.width - abs(pan.delta) : abs(pan.delta))
                let speed = min(3, abs(pan.speed) / remaining)
                config.lens?.settlePage?(change ? (page ?? home) : home)
                UIView.animate(withDuration: config.theme.reduceMotion ? 0.10 : 0.45, delay: 0,
                               usingSpringWithDamping: 0.92, initialSpringVelocity: speed,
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
                    config.chats.folder = id == 0 ? nil : id
                    DispatchQueue.main.async { [weak self, weak canvas] in
                        guard let self, let canvas, self.canvas === canvas else { return }
                        self.clear()
                    }
                }
            default: clear()
            }
        }

        private func clear() {
            if canvas != nil, !settling { configuration?.lens?.settlePage?(home) }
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

/// Register live tab geometry without publishing every scroll offset back to SwiftUI.
/// The selected tab alone lifts. The rest of the strip remains a normal ScrollView.
@available(iOS 17.0, *)
@MainActor final class TGFolderLens: ObservableObject {
    @Published fileprivate(set) var raised = false
    fileprivate var followPage: ((Int64, Int64, CGFloat) -> Void)?
    fileprivate var settlePage: ((Int64) -> Void)?
    fileprivate let slots = NSHashTable<TGFolderSlot.Marker>.weakObjects()
}

@available(iOS 17.0, *)
struct TGFolderSlot: UIViewRepresentable {
    let lens: TGFolderLens
    let id: Int64

    final class Marker: UIView {
        var key: Int64 = 0
        weak var lens: TGFolderLens?
        weak var strip: UIScrollView?
        override func didMoveToWindow() {
            super.didMoveToWindow()
            strip = nil
            guard window != nil else { return }
            var parent = superview
            while let view = parent {
                if let scroll = view as? UIScrollView {
                    strip = scroll
                    break
                }
                parent = view.superview
            }
        }
    }

    func makeUIView(context: Context) -> Marker {
        let marker = Marker()
        marker.isUserInteractionEnabled = false
        return marker
    }

    func updateUIView(_ marker: Marker, context: Context) {
        marker.key = id
        if marker.lens !== lens {
            marker.lens?.slots.remove(marker)
            marker.lens = lens
            lens.slots.add(marker)
        }
    }

    static func dismantleUIView(_ marker: Marker, coordinator: ()) {
        marker.lens?.slots.remove(marker)
    }
}

/// Place the lifted glass outside the clipped capsule. Its label, counts, menu
/// and accessibility element stay in the original button in the folder strip.
@available(iOS 26.0, *)
struct TGFolderGlass: UIViewRepresentable {
    let lens: TGFolderLens
    let chats: TGChatList
    let selected: Int64
    let threshold: CGFloat
    let spring: Animation?
    let enabled: Bool

    final class Host: UIView, UIGestureRecognizerDelegate {
        private var configuration: TGFolderGlass?
        private weak var strip: UIScrollView?
        private var ticket = 0
        private var dragging = false
        private var paging = false
        private var origin: CGRect = .zero
        private var landing: Int64?
        private let bubble: UIVisualEffectView = {
            let effect = UIGlassEffect(style: .clear)
            effect.isInteractive = true
            let view = UIVisualEffectView(effect: effect)
            view.cornerConfiguration = .capsule()
            view.isUserInteractionEnabled = false
            view.isHidden = true
            return view
        }()
        private lazy var pan: TGFolderPan = {
            let pan = TGFolderPan(target: self, action: #selector(trackFolder(_:)))
            pan.delegate = self
            pan.delaysTouchesBegan = false
            pan.down = { [weak self] _ in self?.lift() }
            pan.released = { [weak self] in self?.release() }
            return pan
        }()

        private var slots: [TGFolderSlot.Marker] {
            guard let configuration, window != nil else { return [] }
            return configuration.lens.slots.allObjects.filter { $0.window === window && !$0.bounds.isEmpty }
        }

        private func frame(for key: Int64) -> CGRect? {
            guard let slot = slots.first(where: { $0.key == key }) else { return nil }
            return slot.convert(slot.bounds, to: self)
        }

        override func didMoveToWindow() {
            super.didMoveToWindow()
            if window == nil { uninstall() }
            else { setNeedsLayout() }
        }

        override func layoutSubviews() {
            super.layoutSubviews()
            guard let configuration, configuration.enabled, let slot = slots.first(where: { $0.key == configuration.selected }),
                  let scroll = slot.strip, scroll !== strip else { return }
            strip?.removeGestureRecognizer(pan)
            strip = scroll
            scroll.addGestureRecognizer(pan)
        }

        func uninstall() {
            ticket &+= 1
            dragging = false
            paging = false
            landing = nil
            strip?.removeGestureRecognizer(pan)
            strip = nil
            bubble.isHidden = true
            if let lens = configuration?.lens, lens.raised {
                DispatchQueue.main.async { lens.raised = false }
            }
        }

        func update(_ next: TGFolderGlass) {
            let before = configuration?.selected
            configuration = next
            guard next.enabled else { uninstall(); return }
            // Keep the glass on the stationary strip while both lists move.
            // Only the two endpoint changes publish state to SwiftUI.
            next.lens.followPage = { [weak self] from, to, progress in
                guard let self, self.window != nil, !self.dragging, self.configuration?.enabled == true,
                      let a = self.frame(for: from), let b = self.frame(for: to) else { return }
                if !self.paging {
                    guard from != to else { return }
                    self.paging = true
                    self.bubble.layer.removeAllAnimations()
                    self.show(a)
                }
                let t = min(1, max(0, progress))
                let width = min(self.bounds.width, a.width + (b.width - a.width) * t)
                let x = min(max(0, a.midX + (b.midX - a.midX) * t - width / 2), self.bounds.width - width)
                self.bubble.frame = CGRect(x: x, y: a.minY, width: width, height: a.height)
            }
            next.lens.settlePage = { [weak self] key in
                guard let self, self.paging else { return }
                self.paging = false
                guard let target = self.frame(for: key) else { self.rest(); return }
                self.landing = key
                let current = self.ticket
                self.animate(to: target, duration: 0.32)
                DispatchQueue.main.asyncAfter(deadline: .now() + 0.48) { [weak self] in
                    guard let self, self.ticket == current else { return }
                    self.rest()
                }
            }
            if bubble.superview == nil { addSubview(bubble) }
            pan.threshold = next.threshold
            setNeedsLayout()
            guard let before, before != next.selected, !dragging else { return }
            // Motion generated by a swipe, a tap or an external folder change.
            // Wait for this SwiftUI update before measuring the selected title.
            guard landing != next.selected else { return }
            let start = frame(for: before)
            let current = ticket
            DispatchQueue.main.async { [weak self] in
                guard let self, self.ticket == current, let start, self.configuration?.selected == next.selected,
                      self.window != nil, self.frame(for: next.selected) != nil else { return }
                self.show(start)
                self.snap(to: next.selected)
            }
        }

        func gestureRecognizer(_ recognizer: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
            guard let config = configuration, config.enabled, !paging, !config.chats.reorderingFolders,
                  !UIAccessibility.isVoiceOverRunning, strip?.isDecelerating == false,
                  let rect = frame(for: config.selected) else { return false }
            return rect.contains(touch.location(in: self))
        }

        func gestureRecognizer(_ recognizer: UIGestureRecognizer,
                               shouldBeRequiredToFailBy other: UIGestureRecognizer) -> Bool {
            other === strip?.panGestureRecognizer
        }

        private func show(_ rect: CGRect) {
            ticket &+= 1
            landing = nil
            configuration?.lens.raised = true
            if bubble.isHidden {
                bubble.frame = rect
                bubble.isHidden = false
            }
        }

        private func animate(to rect: CGRect, duration: TimeInterval) {
            UIView.animate(withDuration: duration, delay: 0, usingSpringWithDamping: 0.79,
                           initialSpringVelocity: 0, options: [.allowUserInteraction, .beginFromCurrentState]) {
                self.bubble.frame = rect
            }
        }

        private func lift() {
            guard let config = configuration, let rect = frame(for: config.selected) else { return }
            dragging = true
            origin = rect
            show(rect)
            animate(to: rect.insetBy(dx: -4, dy: -6), duration: 0.22)
        }

        private func release() {
            guard dragging, let config = configuration else { return }
            dragging = false
            snap(to: config.selected)
        }

        private func snap(to key: Int64) {
            guard let target = frame(for: key) else { rest(); return }
            landing = key
            let current = ticket
            animate(to: target.insetBy(dx: -4, dy: -6), duration: 0.28)
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.18) { [weak self] in
                guard let self, self.ticket == current else { return }
                self.animate(to: self.frame(for: key) ?? target, duration: 0.18)
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) { [weak self] in
                guard let self, self.ticket == current else { return }
                self.rest()
            }
        }

        private func rest() {
            bubble.isHidden = true
            landing = nil
            configuration?.lens.raised = false
        }

        @objc private func trackFolder(_ gesture: TGFolderPan) {
            guard let config = configuration, config.enabled, dragging, !config.chats.reorderingFolders else { return }
            let x = min(bounds.maxX, max(0, origin.midX + gesture.delta))
            let positions = slots.map { ($0.key, $0.convert($0.bounds, to: self)) }
            guard let nearest = positions.min(by: { abs($0.1.midX - x) < abs($1.1.midX - x) }) else { return }
            switch gesture.state {
            case .began, .changed:
                let rect = nearest.1.insetBy(dx: -4, dy: -6)
                let center = min(bounds.width - rect.width / 2, max(rect.width / 2, x))
                bubble.layer.removeAllAnimations()
                bubble.frame = CGRect(x: center - rect.width / 2, y: rect.minY, width: rect.width, height: rect.height)
            case .ended:
                guard config.chats.folderTabIDs.contains(nearest.0) else { release(); return }
                dragging = false
                snap(to: nearest.0)
                guard nearest.0 != config.selected else { return }
                TGHaptics.tap()
                withAnimation(config.spring) { config.chats.folder = nearest.0 == 0 ? nil : nearest.0 }
            default: release()
            }
        }
    }

    func makeUIView(context: Context) -> Host {
        let host = Host()
        host.isUserInteractionEnabled = false
        host.accessibilityElementsHidden = true
        return host
    }
    func updateUIView(_ host: Host, context: Context) { host.update(self) }
    static func dismantleUIView(_ host: Host, coordinator: ()) { host.uninstall() }
}
