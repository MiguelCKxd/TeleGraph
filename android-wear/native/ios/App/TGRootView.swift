// 4.0: the native interface's root and its first screens: start, sign-in, lock and account choice
// (phase 1), then the chat list (phase 2a, TGChatListView.swift). The rest: native/PANTALLAS-4.0.md.
// 4.0 «Diseños»: «Clásico» draws TeleGraph's own pieces (TGTerminal.swift), «Moderno» the system's
// (TGModern.swift); the root shows the screens of the design in `theme.design`.
import Combine
import SwiftUI
import UIKit

@available(iOS 17.0, *)
public struct TGRootView: View {
    @ObservedObject var store: TGStore
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    @Environment(\.scenePhase) private var homePhase

    public init(store: TGStore) { self.store = store }

    private enum Screen: Hashable { case starting, lock, chooser, login, ready }

    private var screen: Screen {
        if !store.started { return .starting }
        if store.locked { return .lock }
        switch store.stage {
        case .chooseAccount: return .chooser
        case .ready: return .ready
        // 5.1: an account just chosen keeps the chooser (its row spinning) until its chats can show.
        case .loading: return store.cachedStart ? .ready : store.chosen != nil && !store.accounts.isEmpty ? .chooser : .starting
        default: return .login
        }
    }

    public var body: some View {
        // 5.1: the home comes in whole on its first frame (`.identity`): it faded in from nothing, and the list, the
        // bars and the tabs took a moment to build, so the screen stayed blank between the chooser or «Conectando...»
        // and the chats.
        ZStack {
            store.theme.backdrop.ignoresSafeArea()
            if store.theme.modern {
                switch screen {
                case .starting: TGModernStartingView(store: store).transition(.opacity)
                case .lock: TGModernLockView(store: store).transition(.opacity.combined(with: .scale(scale: 1.04)))
                case .chooser: TGModernChooserView(store: store).transition(.opacity)
                case .login: TGModernLoginView(store: store).transition(.opacity)
                case .ready: TGModernHomeView(store: store).transition(.identity)
                }
            } else {
                switch screen {
                case .starting: TGStartingView(store: store).transition(.opacity)
                case .lock: TGLockView(store: store).transition(.opacity.combined(with: .scale(scale: 1.04)))
                case .chooser: TGChooserView(store: store).transition(.opacity)
                case .login: TGLoginView(store: store).transition(.opacity)
                case .ready: TGHomeView(store: store).transition(.identity)
                }
            }
        }
        // 5.1: the system's Reduce Motion counts here too, as it does on every other screen.
        .animation(reduceMotion ? nil : store.theme.spring, value: screen)
        .environment(\.tgTheme, store.theme)
        .environment(\.tgListPreviewOwner, store.listPreviewOwner)
        .modifier(TGColorStopClock(enabled: store.theme.animateColorStops && !store.locked && store.stage == .ready))
        .environment(\.layoutDirection, store.rtl ? .rightToLeft : .leftToRight)
        .preferredColorScheme(store.theme.dark ? .dark : .light)
        .tint(store.theme.strong)
        // 5.1: the notices in a window of their own, above any sheet or full screen (5.0.1: they slide in and out).
        .background { TGToastHost(store: store).frame(width: 0, height: 0).accessibilityHidden(true) }
        // Phase 3w: a new message while the app is open, over every screen of the app in use.
        .overlay(alignment: .top) {
            if screen == .ready {
                if store.theme.modern { TGModernNoticeBanner(store: store, notices: store.notices) }
                else { TGNoticeBanner(store: store, notices: store.notices) }
            }
        }
        // Phase 3w: a link that leaves for another app does not lock TeleGraph meanwhile.
        .environment(\.openURL, OpenURLAction { url in
            if tgIsFolderLink(url) { store.folderLink = url.absoluteString; return .handled }
            if store.openMiniApp(url) { return .handled }
            store.expectExternal()
            return .systemAction(url)
        })
        // 4.2: a chat folder link, from a message, a profile or another app.
        .sheet(isPresented: Binding(get: { store.folderLink != nil }, set: { if !$0 { store.folderLink = nil } })) {
            if let link = store.folderLink {
                TGFolderJoinSheet(store: store, url: link, modern: store.theme.modern).environment(\.tgTheme, store.theme)
            }
        }
        // 5.1: only over the signed-in screens (it opened over the lock and over sign-in).
        .onOpenURL { url in if tgIsFolderLink(url), store.home { store.folderLink = url.absoluteString } }
        .modifier(TGMiniAppPresenter(store: store))
        .onAppear { store.start() }
        .onChange(of: homePhase, initial: true) { _, phase in
            if phase == .active { store.followHomeIcon() }
        }
        .onChange(of: store.revision) { _, _ in
            if homePhase == .active { store.followHomeIcon() }
        }
        .onChange(of: store.started && !store.locked && !store.accounts.isEmpty) { _, ready in
            if ready, homePhase == .active { store.followHomeIcon() }
        }
        .onReceive(store.status.$busy.removeDuplicates()) { busy in
            if !busy, homePhase == .active, TGHomeIconLibrary.shared.hasPending {
                // Published sends before mutation. Let perform() finish releasing the busy state.
                Task { @MainActor in store.followHomeIcon() }
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: TGHomeIconLibrary.activated)) { _ in
            if homePhase == .active { store.followHomeIcon() }
        }
    }
}

/// The launch screen: the app's logo over «Conectando...» and the spinner, as the web's start.
@available(iOS 17.0, *)
struct TGStartingView: View {
    @ObservedObject var store: TGStore
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(spacing: theme.emLength(1.2)) {
            TGLogo(store: store)
            HStack(spacing: theme.emLength(0.4)) {
                Text(store.t("Conectando...")).font(theme.ems(1)).foregroundStyle(theme.muted)
                TGSpinner(color: theme.muted)
            }
        }
    }
}

/// «TeleGraph» (or the name the person gave the app) in the app's typeface.
@available(iOS 17.0, *)
struct TGWordmark: View {
    @Environment(\.tgTheme) private var theme

    var body: some View {
        Text(theme.name)
            .font(theme.ems(2, bold: true))
            .foregroundStyle(theme.accentFill(theme.strong))
            .accessibilityAddTraits(.isHeader)
    }
}

/// Short messages from the core (`toast` events): near the bottom, on the panel colour inside a line
/// of the text colour (`.toast`); they rise in and leave alone.
@available(iOS 17.0, *)
struct TGToast: View {
    let store: TGStore
    /// 5.1: its distance from the bottom, when the keyboard is up (otherwise clear of the tab bar).
    var bottom: CGFloat?
    @ObservedObject private var notices: TGStoreStatus
    @Environment(\.tgTheme) private var theme

    init(store: TGStore, bottom: CGFloat? = nil) {
        self.store = store
        self.bottom = bottom
        notices = store.status
    }

    var body: some View {
        // 5.0.1: it observes the notices only, and animates its own arrival and departure.
        ZStack { line }.animation(theme.spring, value: notices.toast)
    }

    @ViewBuilder private var line: some View {
        if let text = notices.toast, notices.held == 0 {
            Text(text)
                .font(theme.ems(1))
                .foregroundStyle(theme.textStyle)
                .multilineTextAlignment(.center)
                .padding(.horizontal, theme.emLength(0.9)).padding(.vertical, theme.emLength(0.6))
                .frame(maxWidth: .infinity)
                .background(theme.panel, in: theme.menuShape)
                .overlay(theme.menuShape.stroke(theme.text, lineWidth: 1))
                .padding(.horizontal, theme.emLength(0.8))
                .padding(.bottom, bottom ?? theme.emLength(5.5))
                .transition(.move(edge: .bottom).combined(with: .opacity))
                .onTapGesture { notices.toast = nil }
                .task(id: text) {
                    // 5.1: VoiceOver reads it, and it stays long enough to be heard.
                    AccessibilityNotification.Announcement(text).post()
                    try? await Task.sleep(nanoseconds: UIAccessibility.isVoiceOverRunning ? 6_000_000_000 : 3_000_000_000)
                    if notices.toast == text { withAnimation(theme.spring) { notices.toast = nil } }
                }
                .accessibilityAddTraits(.isStaticText)
        }
    }
}

// MARK: notices above every screen

/// 5.1: the window that carries the app's short notices above everything the app presents. Drawn under the root, a
/// notice set while a sheet, the viewer or a full-screen cover was open played behind it: errors of every form went
/// unseen («Guardar» seemed to do nothing). Only the notice itself takes touches; the rest of the window lets them
/// through to the app.
@available(iOS 17.0, *)
@MainActor
final class TGToastWindow: UIWindow {
    /// Where the notice is, in this window's coordinates (null while there is none).
    var toastFrame: CGRect = .null

    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        guard !toastFrame.isNull, toastFrame.insetBy(dx: -4, dy: -4).contains(point) else { return nil }
        return super.hitTest(point, with: event)
    }
}

/// The notice window's controller: the status bar stays as the app's top screen wants it (the viewer hides it).
@available(iOS 17.0, *)
@MainActor
private final class TGToastController: UIHostingController<TGToastLayer> {
    weak var below: UIWindow?

    private var top: UIViewController? {
        var controller = below?.rootViewController
        while let next = controller?.presentedViewController, !next.isBeingDismissed { controller = next }
        return controller
    }

    override var childForStatusBarStyle: UIViewController? { top }
    override var childForStatusBarHidden: UIViewController? { top }
}

/// How much of the notice window the keyboard covers (its own window does not avoid the keyboard by itself).
@available(iOS 17.0, *)
@MainActor
final class TGToastPlacement: ObservableObject {
    @Published var keyboard: CGFloat = 0
}

/// The notice in its window: Moderno's at the top (under a new-message banner when one shows), Clásico's at the bottom,
/// above the keyboard when it is up.
@available(iOS 17.0, *)
struct TGToastLayer: View {
    @ObservedObject var store: TGStore
    @ObservedObject var status: TGStoreStatus
    @ObservedObject var notices: TGNotices
    @ObservedObject var placement: TGToastPlacement
    let report: @MainActor (CGRect) -> Void

    var body: some View {
        let theme = store.theme
        ZStack(alignment: theme.modern ? .top : .bottom) {
            Color.clear
            Group {
                if theme.modern {
                    // A new-message banner holds the top: the notice goes below it instead of over it.
                    TGModernToast(store: store).padding(.top, notices.current != nil ? max(0, notices.bannerHeight) : 0)
                } else {
                    TGToast(store: store, bottom: placement.keyboard > 0 ? placement.keyboard + 8 : nil)
                }
            }
            .background {
                GeometryReader { space in
                    let frame = status.toast == nil ? CGRect.null : space.frame(in: .global)
                    Color.clear.onChange(of: frame, initial: true) { _, now in report(now) }
                }
            }
        }
        .ignoresSafeArea(.keyboard)
        .environment(\.tgTheme, theme)
        .environment(\.layoutDirection, store.rtl ? .rightToLeft : .leftToRight)
        .preferredColorScheme(theme.dark ? .dark : .light)
    }
}

/// Puts the notice window on the scene of the view it sits in, shown only while there is a notice.
@available(iOS 17.0, *)
struct TGToastHost: UIViewRepresentable {
    let store: TGStore

    func makeUIView(context: Context) -> TGToastAnchor { TGToastAnchor(store: store) }
    func updateUIView(_ view: TGToastAnchor, context: Context) {}
    static func dismantleUIView(_ view: TGToastAnchor, coordinator: ()) { view.tearDown() }
}

@available(iOS 17.0, *)
@MainActor
final class TGToastAnchor: UIView {
    private let store: TGStore
    private var overlay: TGToastWindow?
    private var watching: AnyCancellable?
    private var keyboard: AnyCancellable?
    private var hiding: Task<Void, Never>?
    private let placement = TGToastPlacement()

    init(store: TGStore) {
        self.store = store
        super.init(frame: .zero)
        isUserInteractionEnabled = false
        isHidden = true
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) { fatalError("Use init(store:)") }

    override func didMoveToWindow() {
        super.didMoveToWindow()
        guard let host = window, let scene = host.windowScene else { return }
        if let overlay, overlay.windowScene === scene { return }
        tearDown()
        let layer = TGToastWindow(windowScene: scene)
        layer.windowLevel = .normal + 1
        layer.backgroundColor = .clear
        let controller = TGToastController(rootView: TGToastLayer(store: store, status: store.status, notices: store.notices,
                                                                  placement: placement) {
            [weak layer] frame in layer?.toastFrame = frame
        })
        controller.below = host
        controller.view.backgroundColor = .clear
        layer.rootViewController = controller
        layer.isHidden = store.toast == nil
        overlay = layer
        watching = store.status.$toast.receive(on: RunLoop.main).sink { [weak self] text in
            MainActor.assumeIsolated { self?.follow(text) }
        }
        keyboard = NotificationCenter.default.publisher(for: UIResponder.keyboardWillChangeFrameNotification)
            .merge(with: NotificationCenter.default.publisher(for: UIResponder.keyboardWillHideNotification))
            .receive(on: RunLoop.main)
            .sink { [weak self] note in
                let end = (note.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? NSValue)?.cgRectValue ?? .null
                let hiding = note.name == UIResponder.keyboardWillHideNotification
                MainActor.assumeIsolated { self?.keyboardMoved(to: hiding ? .null : end) }
            }
    }

    /// The keyboard's height over the notice window, less the bottom safe area the notice already keeps clear of.
    private func keyboardMoved(to frame: CGRect) {
        guard let overlay else { return }
        var covered: CGFloat = 0
        if !frame.isNull, let screen = overlay.windowScene?.screen {
            let local = overlay.convert(frame, from: screen.coordinateSpace)
            covered = max(0, overlay.bounds.maxY - local.minY - overlay.safeAreaInsets.bottom)
        }
        if placement.keyboard != covered { placement.keyboard = covered }
    }

    private func follow(_ text: String?) {
        hiding?.cancel()
        guard let overlay else { return }
        if text != nil {
            overlay.isHidden = false
        } else {
            // After the notice's own exit animation.
            hiding = Task { [weak self] in
                try? await Task.sleep(nanoseconds: 700_000_000)
                guard !Task.isCancelled, let self, self.store.toast == nil else { return }
                self.overlay?.isHidden = true
                self.overlay?.toastFrame = .null
            }
        }
    }

    func tearDown() {
        hiding?.cancel()
        watching = nil
        keyboard = nil
        overlay?.isHidden = true
        overlay?.rootViewController = nil
        overlay = nil
    }
}
