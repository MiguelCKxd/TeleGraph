// 4.0: the bridge Python calls (rubicon-objc) to put the SwiftUI interface in the app's window and
// to take it away again. app.py keeps the web interface underneath as the fallback.
import SwiftUI
import UIKit

@available(iOS 17.0, *)
@MainActor
private final class TGSystemChatController: UIHostingController<TGHostedScene<TGSystemChatScene>> {
    let store: TGStore

    init(store: TGStore, peer: Int64, account: String) {
        self.store = store
        super.init(rootView: TGHostedScene(content: TGSystemChatScene(store: store, peer: peer, account: account)))
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) { fatalError("Use init(store:peer:account:)") }
}

@objc(TGNativeRoot)
public final class TGNativeRoot: NSObject {
    @MainActor private static var host: UIViewController?
    @MainActor private static var previous: UIViewController?
    @MainActor private static var store: AnyObject?
    /// 5.0: a store replaced (new port, other design) stays alive a while after `stop()`. Its screens' models hold
    /// it `unowned`, and a request already on its way could come back and read it once it was gone, which ends the
    /// app. Three minutes outlast any request and its retries; then it is let go.
    @MainActor private static var retired: [(store: AnyObject, until: Date)] = []

    @MainActor private static func retire(_ old: AnyObject?) {
        let now = Date()
        retired.removeAll { $0.until < now }
        if let old { retired.append((old, now.addingTimeInterval(180))) }
    }

    /// Whether this device can show the native interface (SwiftUI of iOS 17).
    @objc public static var supported: Bool {
        if #available(iOS 17.0, *) { return true }
        return false
    }

    /// Shows the native interface in `window`, talking to the core at 127.0.0.1:`port` with `token`.
    /// Going back to the web interface goes through the core (`native_interface`), whose app.py hook
    /// calls `detachFromWindow:`.
    @MainActor
    @objc(attachToWindow:port:token:)
    public static func attach(to window: UIWindow, port: Int, token: String) -> Bool {
        guard #available(iOS 17.0, *) else { return false }
        detach(from: window)
        let model = TGStore(client: TGClient(port: port, token: token))
        let controller = UIHostingController(rootView: TGHostedScene(content: TGRootView(store: model)))
        controller.view.backgroundColor = .clear
        previous = window.rootViewController
        host = controller
        store = model
        window.rootViewController = controller
        if !UIAccessibility.isReduceMotionEnabled {
            UIView.transition(with: window, duration: 0.25, options: .transitionCrossDissolve, animations: nil)
        }
        return true
    }

    /// One secondary scene owns this controller and its store. The main window keeps its controller.
    @MainActor
    @objc(chatControllerWithPort:token:peer:account:)
    public static func chatController(port: Int, token: String, peer: Int64, account: String) -> UIViewController? {
        guard #available(iOS 17.0, *), !account.isEmpty else { return nil }
        let client = TGClient(port: port, token: token, windowAccount: account)
        let model = TGStore(client: client)
        return TGSystemChatController(store: model, peer: peer, account: account)
    }

    /// Replacing the Web/SwiftUI host must not close a freshly opened lease for the same peer.
    @MainActor
    @objc(finishChatController:completion:)
    public static func finishChat(_ controller: UIViewController, completion: @escaping @MainActor () -> Void) {
        guard #available(iOS 17.0, *), let chat = controller as? TGSystemChatController else { completion(); return }
        chat.store.stop()
        retire(chat.store)
        Task { await chat.store.windows.closeScene(); completion() }
    }

    /// The local server came back on another port (iOS closes it in the background): the interface on screen
    /// follows it. 5.0: it used to be replaced by a new one, which started again from «Conectando…» with the
    /// default look, an empty list and the first tab, every time the app was opened after a long while.
    @MainActor
    @objc(setPort:token:)
    public static func set(port: Int, token: String) {
        guard #available(iOS 17.0, *), host != nil, let current = store as? TGStore else { return }
        current.move(port: port, token: token)
    }

    /// Puts back the window's previous content (the web interface).
    @MainActor
    @objc(detachFromWindow:)
    public static func detach(from window: UIWindow) {
        guard host != nil else { return }
        if #available(iOS 17.0, *) { (store as? TGStore)?.stop() }
        retire(store)
        if let previous { window.rootViewController = previous }
        host = nil
        previous = nil
        store = nil
    }

    @MainActor @objc public static var attached: Bool { host != nil }
}

/// UIKit can leave the SwiftUI environment at its default background phase when the
/// hosting controller is installed after launch. Each controller follows only its own
/// window scene. No global «active window», polling or debounce across iPad/Mac windows.
@available(iOS 17.0, *)
private struct TGHostedScene<Content: View>: View {
    let content: Content
    @State private var phase: ScenePhase = .background

    var body: some View {
        content.environment(\.scenePhase, phase)
            .background {
                TGSceneProbe(phase: $phase)
                    .frame(width: 0, height: 0)
                    .accessibilityHidden(true)
                    .allowsHitTesting(false)
            }
    }
}

@available(iOS 17.0, *)
private struct TGSceneProbe: UIViewRepresentable {
    @Binding var phase: ScenePhase

    final class Probe: UIView {
        var changed: ((ScenePhase) -> Void)?

        override func didMoveToWindow() {
            super.didMoveToWindow()
            let center = NotificationCenter.default
            center.removeObserver(self)
            if let scene = window?.windowScene {
                let names = [UIScene.didActivateNotification, UIScene.willDeactivateNotification,
                             UIScene.willEnterForegroundNotification, UIScene.didEnterBackgroundNotification,
                             UIScene.didDisconnectNotification]
                for name in names {
                    center.addObserver(self, selector: #selector(update(_:)), name: name, object: scene)
                }
            } else if window != nil {
                // Older application-delegate hosts without a UIScene.
                let names = [UIApplication.didBecomeActiveNotification, UIApplication.willResignActiveNotification,
                             UIApplication.willEnterForegroundNotification, UIApplication.didEnterBackgroundNotification]
                for name in names {
                    center.addObserver(self, selector: #selector(update(_:)), name: name, object: UIApplication.shared)
                }
            }
            // Only initial attachment is deferred out of SwiftUI's update pass. Every subsequent
            // lifecycle notification is applied immediately, including the background transition.
            Task { @MainActor [weak self] in
                guard let self else { return }
                self.changed?(self.current)
            }
        }

        private var current: ScenePhase {
            guard let window else { return .background }
            if let scene = window.windowScene {
                switch scene.activationState {
                case .foregroundActive: return .active
                case .foregroundInactive: return .inactive
                default: return .background
                }
            }
            switch UIApplication.shared.applicationState {
            case .active: return .active
            case .inactive: return .inactive
            default: return .background
            }
        }

        @objc private func update(_ note: Notification) {
            switch note.name {
            case UIScene.didActivateNotification, UIApplication.didBecomeActiveNotification:
                changed?(.active)
            case UIScene.willDeactivateNotification, UIApplication.willResignActiveNotification,
                 UIScene.willEnterForegroundNotification, UIApplication.willEnterForegroundNotification:
                changed?(.inactive)
            default:
                changed?(.background)
            }
        }
    }

    func makeUIView(context: Context) -> Probe {
        let view = Probe()
        view.isUserInteractionEnabled = false
        return view
    }

    func updateUIView(_ uiView: Probe, context: Context) {
        uiView.changed = { value in if phase != value { phase = value } }
    }

    static func dismantleUIView(_ uiView: Probe, coordinator: ()) {
        NotificationCenter.default.removeObserver(uiView)
        uiView.changed = nil
    }
}
