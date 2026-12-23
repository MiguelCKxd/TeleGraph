import SwiftUI
import UIKit

/// Hand focus to the same conversation only when a width change moves it between
/// navigation stacks. Never keep a request alive across an ordinary pop or a lock.
@MainActor final class TGComposerFocus {
    private(set) var layoutRevision = 0
    var editing: (UUID, Int, Int64)?
    private var pending: (Int, Int64, TimeInterval)?

    /// During a section change a disappearing holder can still get an appearance callback.
    var allowsTarget: ((String) -> Bool)?

    func abandon() {
        pending = nil
        editing = nil
    }

    func transfer() {
        layoutRevision &+= 1
        // Resizing may cross the breakpoint twice before SwiftUI mounts a
        // destination. Preserve the original deadline, never extend it.
        if let editing { pending = (editing.1, editing.2, ProcessInfo.processInfo.systemUptime) }
        editing = nil
    }

    func consume(_ revision: Int, _ peer: Int64) -> Bool {
        guard let pending else { return false }
        guard pending.0 == revision, ProcessInfo.processInfo.systemUptime - pending.2 < 1 else {
            self.pending = nil
            return false
        }
        guard pending.1 == peer else { return false }
        self.pending = nil
        return true
    }
}

/// A split navigation stack uses the covered area in this window. A floating keyboard in another
/// column may be wider than a Slide Over window without touching it.
enum TGKeyboardFootprint {
    static func docked(_ frame: CGRect, in bounds: CGRect) -> Bool {
        guard !bounds.isEmpty, !frame.isEmpty, frame.minY > bounds.minY else { return false }
        let overlap = frame.intersection(bounds)
        return !overlap.isEmpty && overlap.width >= bounds.width - 1 && overlap.maxY >= bounds.maxY - 1
    }

    static func lift(_ frame: CGRect, in bounds: CGRect, safeBottom: CGFloat) -> CGFloat {
        docked(frame, in: bounds) ? max(0, bounds.maxY - frame.minY - safeBottom) : 0
    }
}

/// A weak link to the hosting window. Two iPad scenes can each have a key window.
@MainActor final class TGKeyboardHost {
    weak var view: UIView?

    func frame(_ notice: Notification) -> (CGRect, UIWindow)? {
        guard let window = view?.window, window.isKeyWindow,
              (notice.userInfo?[UIResponder.keyboardIsLocalUserInfoKey] as? Bool) != false,
              let end = notice.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? CGRect else { return nil }
        let sender = notice.object as? UIScreen
        if let screen = window.windowScene?.screen {
            guard sender == nil || sender === screen else { return nil }
            return (screen.coordinateSpace.convert(end, to: window), window)
        }
        // Older app-delegate hosts may not have a scene.
        let frame = sender?.coordinateSpace.convert(end, to: window) ?? window.convert(end, from: nil as UIWindow?)
        return (frame, window)
    }
}

struct TGKeyboardAnchor: UIViewRepresentable {
    let host: TGKeyboardHost
    func makeUIView(context: Context) -> UIView {
        let view = UIView()
        view.isUserInteractionEnabled = false
        return view
    }
    func updateUIView(_ view: UIView, context: Context) { host.view = view }
}

/// A split navigation stack can retain its pre-rotation bottom inset. Compare the
/// actual bottom of the inset (including our padding) to UIKit's docked keyboard.
/// Most layouts already avoid the keyboard and have zero residual overlap.
@available(iOS 17.0, *)
struct TGKeyboardBoundary: UIViewRepresentable {
    @Binding var extra: CGFloat

    final class Probe: UIView {
        var report: ((CGFloat) -> Void)?
        private var keyboardFrame: CGRect?
        private var pending: Task<Void, Never>?

        override func didMoveToWindow() {
            super.didMoveToWindow()
            let center = NotificationCenter.default
            center.removeObserver(self)
            pending?.cancel()
            keyboardFrame = nil
            guard let window else { return }
            _ = window.rootViewController?.view.keyboardLayoutGuide
            for event in [UIResponder.keyboardDidChangeFrameNotification, UIResponder.keyboardDidShowNotification,
                          UIResponder.keyboardDidHideNotification, UIDevice.orientationDidChangeNotification] {
                center.addObserver(self, selector: #selector(receive(_:)), name: event, object: nil)
            }
            schedule()
        }

        override func layoutSubviews() {
            super.layoutSubviews()
            schedule()
        }

        @objc private func receive(_ notice: Notification) {
            if notice.name == UIResponder.keyboardDidHideNotification {
                keyboardFrame = nil
            } else if notice.name != UIDevice.orientationDidChangeNotification {
                let local = (notice.userInfo?[UIResponder.keyboardIsLocalUserInfoKey] as? Bool) != false
                let screen = notice.object as? UIScreen
                let here = screen == nil || screen === window?.windowScene?.screen
                keyboardFrame = local && here && window?.isKeyWindow == true
                    ? notice.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? CGRect : nil
            }
            schedule()
        }

        private func schedule() {
            pending?.cancel()
            pending = Task { [weak self] in
                for ms in [0, 100, 320] {
                    try? await Task.sleep(for: .milliseconds(ms))
                    guard !Task.isCancelled, let self, let window = self.window else { return }
                    guard let root = window.rootViewController?.view, let screen = window.windowScene?.screen else { return }
                    let guide = root.convert(root.keyboardLayoutGuide.layoutFrame, to: window)
                    // The view controller can lag one rotation behind UIKit's final keyboard notification.
                    let end = self.keyboardFrame.map { screen.coordinateSpace.convert($0, to: window) } ?? .zero
                    let keyboard = window.isKeyWindow && TGKeyboardFootprint.docked(end, in: window.bounds) ? end : guide
                    let bottom = self.convert(self.bounds, to: window).maxY
                    let delta = keyboard.height > window.safeAreaInsets.bottom + 1
                        && keyboard.maxY >= window.bounds.maxY - 1 ? bottom - keyboard.minY : 0
                    self.report?(delta > 1 ? ceil(delta) : 0)
                }
            }
        }
    }

    func makeUIView(context: Context) -> Probe { Probe() }
    func updateUIView(_ probe: Probe, context: Context) {
        probe.report = { value in if extra != value { extra = value } }
    }
}
