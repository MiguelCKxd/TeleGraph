// 4.0: the bridge Python calls (rubicon-objc) to put the SwiftUI interface in the app's window and
// to take it away again. app.py keeps the web interface underneath as the fallback.
import SwiftUI
import UIKit

@available(iOS 17.0, *)
@MainActor
private final class TGSystemChatController: UIHostingController<TGSystemChatScene> {
    let store: TGStore

    init(store: TGStore, peer: Int64, account: String) {
        self.store = store
        super.init(rootView: TGSystemChatScene(store: store, peer: peer, account: account))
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
        let controller = UIHostingController(rootView: TGRootView(store: model))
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
