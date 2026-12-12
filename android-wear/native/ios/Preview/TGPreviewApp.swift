// The bare simulator app talks to native_preview.py. Optional positional arguments after port and token
// open a secondary scene with the same account-bound UIKit controller the shipping iPad app uses.
import SwiftUI

private struct PreviewChat: Codable, Hashable {
    let peer: Int64
    let account: String
}

private enum Endpoint {
    static let args = ProcessInfo.processInfo.arguments
    static let port = args.count > 1 ? Int(args[1]) ?? 8765 : 8765
    static let token = args.count > 2 ? args[2] : "preview"
    static var chat: PreviewChat? {
        guard args.count > 3, let peer = Int64(args[3]), peer != 0 else { return nil }
        let account = args.count > 4 ? args[4] : "account"
        return account.isEmpty ? nil : PreviewChat(peer: peer, account: account)
    }
}

/// Phase 4b: `SIMCTL_CHILD_TG_PREVIEW_TYPE=accessibility5 xcrun simctl launch …` gives SwiftUI that Dynamic
/// Type size (xSmall … xxxLarge, accessibility1 … accessibility5) without the simulator's settings: the text
/// styles and the layout's choices (one column or two) follow it. The theme's own sizes (TGTheme.em, through
/// UIFontMetrics) follow only the simulator's «Text Size».
private enum PreviewType {
    static let sizes: [String: DynamicTypeSize] = [
        "xSmall": .xSmall, "small": .small, "medium": .medium, "large": .large, "xLarge": .xLarge,
        "xxLarge": .xxLarge, "xxxLarge": .xxxLarge, "accessibility1": .accessibility1,
        "accessibility2": .accessibility2, "accessibility3": .accessibility3, "accessibility4": .accessibility4,
        "accessibility5": .accessibility5,
    ]
    static let forced = ProcessInfo.processInfo.environment["TG_PREVIEW_TYPE"].flatMap { sizes[$0] }
}

/// Phase 4c: with `SIMCTL_CHILD_TG_PREVIEW_PERF=1` (tools/native_perf.py), the preview prints on stdout the
/// milliseconds since its process started when its code begins (`TGPERF main`), at its first frame
/// (`TGPERF first_frame`) and at the first frame with the chats (`TGPERF chats_shown`), and each second how
/// the main thread kept up with the screen:
/// `TGPERF second frames=… missed=… hitch_ms=… worst_ms=… hz=…`.
@MainActor
private final class PreviewPerf: NSObject {
    static let shared: PreviewPerf? = ProcessInfo.processInfo.environment["TG_PREVIEW_PERF"] == "1" ? PreviewPerf() : nil
    private var link: CADisplayLink?
    private var pending: [String] = []
    private var done = Set<String>()
    private var last: CFTimeInterval = 0
    private var second: CFTimeInterval = 0
    private var frames = 0, missed = 0
    private var hitch: CFTimeInterval = 0, worst: CFTimeInterval = 0

    func start() {
        guard link == nil else { return }
        let link = CADisplayLink(target: self, selector: #selector(tick(_:)))
        link.preferredFrameRateRange = CAFrameRateRange(minimum: 60, maximum: 120, preferred: 120)
        link.add(to: .main, forMode: .common)
        self.link = link
    }

    /// Printed at the next frame, once.
    func mark(_ name: String) { if done.insert(name).inserted { pending.append(name) } }

    /// Printed now (`main`: what the system took to load the app before its code ran).
    func now(_ name: String) { emit("\(name) \(Int(Self.age()))") }

    @objc private func tick(_ link: CADisplayLink) {
        for name in pending { emit("\(name) \(Int(Self.age()))") }
        pending.removeAll()
        let now = link.timestamp, budget = max(link.targetTimestamp - link.timestamp, 1.0 / 120)
        if last > 0 {
            let interval = now - last
            frames += 1
            worst = max(worst, interval)
            if interval > budget * 1.5 {
                missed += max(1, Int((interval / budget).rounded()) - 1)
                hitch += interval - budget
            }
        }
        last = now
        if second == 0 { second = now }
        if now - second >= 1 {
            emit("second frames=\(frames) missed=\(missed) hitch_ms=\(Int(hitch * 1000)) worst_ms=\(Int(worst * 1000)) "
                 + "hz=\(Int((1 / budget).rounded()))")
            second = now; frames = 0; missed = 0; hitch = 0; worst = 0
        }
    }

    private func emit(_ line: String) { print("TGPERF " + line); fflush(stdout) }

    /// Milliseconds since this process started (the kernel's start time of the process).
    static func age() -> Double {
        var info = kinfo_proc(), size = MemoryLayout<kinfo_proc>.stride
        var name: [Int32] = [CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid()]
        guard sysctl(&name, 4, &info, &size, nil, 0) == 0 else { return -1 }
        var now = timeval()
        gettimeofday(&now, nil)
        let start = info.kp_proc.p_starttime
        return Double(now.tv_sec - start.tv_sec) * 1000 + Double(now.tv_usec - start.tv_usec) / 1000
    }
}

private extension View {
    @ViewBuilder func previewType() -> some View {
        if let size = PreviewType.forced { dynamicTypeSize(size) } else { self }
    }
}

private struct PreviewMain: View {
    @StateObject private var store = TGStore(client: TGClient(port: Endpoint.port, token: Endpoint.token))
    @Environment(\.openWindow) private var openWindow
    @Environment(\.supportsMultipleWindows) private var multiple
    @State private var requested = false

    var body: some View {
        TGRootView(store: store)
            .previewType()
            .onAppear { PreviewPerf.shared?.start(); PreviewPerf.shared?.mark("first_frame") }
            .onReceive(store.chats.$loaded) { if $0 { PreviewPerf.shared?.mark("chats_shown") } }
            .task {
                if multiple, !requested, let chat = Endpoint.chat {
                    requested = true
                    openWindow(value: chat)
                }
            }
    }
}

private struct PreviewSystemChat: UIViewControllerRepresentable {
    let chat: PreviewChat
    func makeUIViewController(context: Context) -> UIViewController {
        TGNativeRoot.chatController(port: Endpoint.port, token: Endpoint.token, peer: chat.peer, account: chat.account)!
    }
    func updateUIViewController(_ controller: UIViewController, context: Context) {}
    static func dismantleUIViewController(_ controller: UIViewController, coordinator: ()) {
        TGNativeRoot.finishChat(controller) {}
    }
}

@main
struct TGPreviewApp: App {
    init() { PreviewPerf.shared?.now("main") }

    var body: some Scene {
        WindowGroup { PreviewMain() }
        WindowGroup(for: PreviewChat.self) { target in
            if let chat = target.wrappedValue { PreviewSystemChat(chat: chat) }
        }
    }
}
