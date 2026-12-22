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
        pending = editing.map { ($0.1, $0.2, ProcessInfo.processInfo.systemUptime) }
        editing = nil
    }

    func consume(_ revision: Int, _ peer: Int64) -> Bool {
        guard let pending else { return false }
        self.pending = nil
        return pending.0 == revision && pending.1 == peer && ProcessInfo.processInfo.systemUptime - pending.2 < 1
    }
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
            } else if let end = notice.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? CGRect,
                      (notice.userInfo?[UIResponder.keyboardIsLocalUserInfoKey] as? Bool) != false {
                keyboardFrame = end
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
                    let keyboard = end.maxY >= window.bounds.maxY - 1 && end.width >= window.bounds.width - 1
                        && end.minY > 0 && end.minY < window.bounds.maxY ? end : guide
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
