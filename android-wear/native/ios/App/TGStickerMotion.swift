import SwiftUI
import WebKit

/// One local decoder, never a browser per row. The loopback server supplies the same
/// Lottie player as the web interface. Only the resulting native frames reach a view.
@available(iOS 17.0, *)
@MainActor
enum TGStickerMotion {
    final class Loop: Sendable {
        let images: [UIImage]
        let duration: Double

        nonisolated init?(_ encoded: String, size: Int) {
            let parts = encoded.split(separator: ",", maxSplits: 2)
            guard parts.count == 3, let count = Int(parts[0]), (2...72).contains(count),
                  let ms = Int(parts[1]), (1...10000).contains(ms),
                  let data = Data(base64Encoded: String(parts[2])), let png = UIImage(data: data)?.cgImage,
                  png.width == size * 6, png.height == (count + 5) / 6 * size,
                  let sheet = Self.decoded(png) else { return nil }
            let frames = (0..<count).compactMap { index -> UIImage? in
                let rect = CGRect(x: index % 6 * size, y: index / 6 * size, width: size, height: size)
                return sheet.cropping(to: rect).map { UIImage(cgImage: $0) }
            }
            guard frames.count == count else { return nil }
            images = frames
            duration = Double(ms) / 1000
        }

        /// 5.0.1: the sheet decoded once, here, off the main thread. Cropped straight from the PNG, every frame
        /// shown could decode the whole sheet again while drawing, on the main thread.
        private nonisolated static func decoded(_ png: CGImage) -> CGImage? {
            guard let context = CGContext(data: nil, width: png.width, height: png.height, bitsPerComponent: 8,
                                          bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!,
                                          bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue
                                              | CGBitmapInfo.byteOrder32Little.rawValue) else { return nil }
            context.draw(png, in: CGRect(x: 0, y: 0, width: png.width, height: png.height))
            return context.makeImage()
        }

        func frame(at time: TimeInterval) -> UIImage {
            images[Int(time.truncatingRemainder(dividingBy: duration) * Double(images.count) / duration) % images.count]
        }
    }

    private static let cache: NSCache<NSString, Loop> = {
        let cache = NSCache<NSString, Loop>()
        cache.countLimit = 160
        // 5.0.1: loops now hold 24 frames a second (up to 72), the cost of smooth playback.
        cache.totalCostLimit = 96 * 1024 * 1024
        return cache
    }()
    private static let still: NSCache<NSURL, NSNumber> = {
        let cache = NSCache<NSURL, NSNumber>()
        cache.countLimit = 800
        return cache
    }()
    private static var page: WKWebView?
    private static var origin: URL?
    private struct Request {
        let task: Task<Loop?, Never>
        var readers: Set<UUID> = []
    }
    private static var pending: [String: Request] = [:]
    private static func release(_ key: String, reader: UUID) {
        guard pending[key]?.readers.remove(reader) != nil, pending[key]?.readers.isEmpty == true else { return }
        pending.removeValue(forKey: key)?.task.cancel()
    }
    private static var active = 0

    /// A loop already decoded, at once: a view coming back into sight draws it in its first frame.
    static func cached(_ url: URL, size: Int) -> Loop? {
        cache.object(forKey: "\(url.absoluteString)@\(size)" as NSString)
    }

    /// Known to have no animation (a still sticker or emoji): its fallback is what stays.
    static func isStill(_ url: URL) -> Bool { still.object(forKey: url as NSURL) != nil }

    static func load(_ url: URL, size: Int) async -> Loop? {
        let key = "\(url.absoluteString)@\(size)"
        if let result = cache.object(forKey: key as NSString) { return result }
        guard still.object(forKey: url as NSURL) == nil else { return nil }
        // Fast scrolling shouldn't start a decode for every row passed.
        do { try await Task.sleep(for: .milliseconds(100)) } catch { return nil }
        while active >= 3 && pending[key] == nil {
            do { try await Task.sleep(for: .milliseconds(45)) } catch { return nil }
        }
        guard !Task.isCancelled, still.object(forKey: url as NSURL) == nil else { return nil }
        if let result = cache.object(forKey: key as NSString) { return result }
        if pending[key] == nil {
            active += 1
            pending[key] = Request(task: Task {
                defer { active -= 1 }
                guard !Task.isCancelled, let loop = await render(url, size: size), !Task.isCancelled else { return nil }
                cache.setObject(loop, forKey: key as NSString, cost: size * size * 4 * loop.images.count)
                return loop
            })
        }
        let reader = UUID()
        pending[key]?.readers.insert(reader)
        guard let task = pending[key]?.task else { return nil }
        defer { release(key, reader: reader) }
        return await withTaskCancellationHandler {
            let loop = await task.value
            return Task.isCancelled ? nil : loop
        } onCancel: {
            Task { @MainActor in release(key, reader: reader) }
        }
    }

    private static func render(_ url: URL, size: Int) async -> Loop? {
        guard url.host == "127.0.0.1", url.scheme == "http", url.path == "/sticker",
              let local = URL(string: "/sticker_frames.html", relativeTo: url)?.absoluteURL else { return nil }
        if page == nil || origin != local {
            let configuration = WKWebViewConfiguration()
            configuration.websiteDataStore = .nonPersistent()
            configuration.allowsInlineMediaPlayback = true
            let decoder = WKWebView(frame: CGRect(x: 0, y: 0, width: 192, height: 192), configuration: configuration)
            decoder.isUserInteractionEnabled = false
            decoder.alpha = 0.01
            decoder.load(URLRequest(url: local))
            page?.removeFromSuperview()
            page = decoder
            origin = local
        }
        guard let decoder = page else { return nil }
        // 5.0.1: on a device a web view in no window is a hidden page, and iOS suspends its process: the first
        // decodes never answered, held the three slots, and no sticker or emoji in the app moved again. It sits
        // behind the app's own view, in the window, where it counts as shown.
        if decoder.window == nil, let window = Self.window {
            window.insertSubview(decoder, at: 0)
        }
        do {
            for _ in 0..<120 where decoder.isLoading { try await Task.sleep(for: .milliseconds(50)) }
            guard decoder.url == local, !decoder.isLoading else { page = nil; return nil }
            try Task.checkCancellation()
            let id = UUID().uuidString
            let result: String? = try await withTaskCancellationHandler {
                try await withCheckedThrowingContinuation { continuation in
                    // A decode that never answers (the page suspended or gone) gives up after 12 s and the page
                    // is made again, instead of holding its slot for good.
                    let once = TGOnce()
                    decoder.callAsyncJavaScript(
                        "return await window.stickerFrames(url, size, key)",
                        arguments: ["url": url.absoluteString, "size": size, "key": id],
                        in: nil, in: .page) { answer in
                        if once.claim() { continuation.resume(with: answer.map { $0 as? String }) }
                    }
                    Task { @MainActor in
                        try? await Task.sleep(for: .seconds(12))
                        guard once.claim() else { return }
                        if decoder === page { page?.removeFromSuperview(); page = nil }
                        continuation.resume(throwing: CancellationError())
                    }
                }
            } onCancel: {
                Task { @MainActor in
                    page?.evaluateJavaScript("window.cancelSticker?.('\(id)')", completionHandler: nil)
                }
            }
            guard !Task.isCancelled, let text = result, !text.isEmpty else { return nil }
            if text == "still" { still.setObject(true, forKey: url as NSURL); return nil }
            return await Task.detached(priority: .utility) { Loop(text, size: size) }.value
        } catch {
            if !Task.isCancelled, decoder === page { page?.removeFromSuperview(); page = nil }
            return nil
        }
    }

    private static var window: UIWindow? {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        let windows = scenes.flatMap(\.windows)
        return windows.first { $0.isKeyWindow } ?? windows.first
    }
}

/// Resumes a continuation once, whichever of the answer and the time limit comes first.
private final class TGOnce: @unchecked Sendable {
    private let lock = NSLock()
    private var done = false
    func claim() -> Bool {
        lock.lock()
        defer { lock.unlock() }
        if done { return false }
        done = true
        return true
    }
}

@available(iOS 17.0, *)
extension TGStore {
    func animationURL(id: String? = nil, emoji: String = "", client api: TGClient? = nil) -> URL? {
        guard !locked, settings["animated_emoji"]?.bool != false else { return nil }
        let source = api ?? account.map { client.bound(to: $0) } ?? client
        return source.resource("/sticker", id.map { ["id": $0] } ?? ["emoji": emoji])
    }
}

extension String {
    var tgSingleEmoji: Bool {
        utf16.count <= 24 && count == 1 && unicodeScalars.contains {
            ($0.properties.isEmoji && $0.value > 127) || $0.value == 0x20e3
        }
    }
}

/// The parent owns layout, tap targets and the static fallback. Only this subtree
/// ticks, and only while active and allowed by the system and app motion settings.
@available(iOS 17.0, *)
struct TGStickerFrames<Content: View>: View {
    let url: URL?
    var size = 64
    @ViewBuilder var content: (UIImage?) -> Content
    @Environment(\.tgTheme) private var theme
    @Environment(\.scenePhase) private var phase
    private struct Source: Equatable {
        let url: URL
        let size: Int
    }
    @State private var loaded: (Source, TGStickerMotion.Loop)?

    var body: some View {
        let source = phase == .active && !theme.reduceMotion ? url.map { Source(url: $0, size: size) } : nil
        // A loop decoded before is drawn in the first frame (scrolled back into view, the chat opened again),
        // never its fallback first: that one is often another size, and the row jumped twice.
        let current = loaded.flatMap { $0.0 == source ? $0.1 : nil }
            ?? source.flatMap { TGStickerMotion.cached($0.url, size: $0.size) }
        Group {
            if let loop = current {
                // .animation follows the display, also while a list is being scrolled (.periodic waited for it).
                TimelineView(.animation(minimumInterval: max(0.032, loop.duration / Double(loop.images.count)))) { clock in
                    content(loop.frame(at: clock.date.timeIntervalSinceReferenceDate))
                }
            } else {
                content(nil)
            }
        }
        .task(id: source) {
            guard let source else { loaded = nil; return }
            if loaded?.0 == source { return }
            if let known = TGStickerMotion.cached(source.url, size: source.size) {
                loaded = (source, known)
                return
            }
            guard let loop = await TGStickerMotion.load(source.url, size: source.size), !Task.isCancelled else { return }
            loaded = (source, loop)
        }
        // Out of sight it lets the cache decide what stays (a long chat of stickers would hold every loop it
        // passed); back in sight the cache gives it at once.
        .onDisappear { loaded = nil }
    }
}
