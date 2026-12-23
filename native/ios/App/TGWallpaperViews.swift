// 4.0 phase 3l: each chat's background behind its messages (wallpapers.js paintChatWallpaper), «Fondo del
// chat» with its editor (openWallpaperMenu, editWallpaper) and a message's words while its chat is translated
// automatically (app.js messageText: «Traducción · Mostrar original»), in «Clásico» and «Moderno».
// TGWallpapers.swift and TGConversation.swift do the work.
import CoreMotion
import ImageIO
import PhotosUI
import SwiftUI

// MARK: a message's words while the chat is translated

/// What `message` says, with its formatting: translated when its chat is (app.js messageText), then a line that
/// turns it back to its own words («Traducción · Mostrar original») and again («Traducción»).
/// The row hands it its translation and whether the original shows: observing the whole conversation here
/// redrew every visible message on each change of the chat (a key typed, a tick, a page).
@available(iOS 17.0, *)
struct TGMessageBody: View {
    /// 5.1: not observed (TGRowLook).
    let store: TGStore
    let conversation: TGConversation
    let message: TGMessage
    /// `conversation.translation(message)` and whether «Mostrar original» is on for it.
    let translation: TGTranslation?
    let original: Bool
    let font: Font
    let ink: Color
    var linkColor: Color?
    let quiet: Color
    let modern: Bool
    let quoteStyle: TGPeerStyle
    var look = TGRowLook()
    @Environment(\.tgTheme) private var theme
    /// 5.1: the room for the time at the end of the last line, as the formatted text keeps it (TGRichTextView): plain
    /// words left none, and the time was drawn over the end of the message.
    @Environment(\.tgTrailingRoom) private var room

    var body: some View {
        if let translation {
            VStack(alignment: .leading, spacing: modern ? 3 : 2) {
                TGRichTextView(store: store, conversation: conversation, text: original ? message.body : translation.text,
                               formats: original ? message.formats : translation.formats, font: font, ink: ink, linkColor: linkColor,
                               emoji: original ? message.emoji : [], quoteStyle: quoteStyle, messageID: message.id, outgoing: message.out)
                Button { conversation.toggleOriginal(message.id) } label: {
                    Text(original ? store.t("Translation") : store.t("Translation") + " · " + store.t("Show original"))
                        .font(modern ? theme.font(.footnote) : theme.ems(0.78)).foregroundStyle(quiet)
                }
                .buttonStyle(.plain)
            }
        } else if (store.asciiText || (message.formats.isEmpty && message.emoji.isEmpty)),
                  !store.textLinks || !TGTextLink.mayContainLink(message.body) {
            if let room {
                (Text(message.body) + room.text).font(font).foregroundStyle(theme.messageStyle(out: message.out, ink: ink)).tgMessageText(theme)
                    .tgTextAlignment(theme, .message, width: nil)
                    .accessibilityLabel(message.body)
            } else {
                Text(message.body).font(font).foregroundStyle(theme.messageStyle(out: message.out, ink: ink)).tgMessageText(theme)
                    .tgTextAlignment(theme, .message, width: nil)
            }
        } else {
            TGRichTextView(store: store, conversation: conversation, text: message.body, formats: message.formats, font: font, ink: ink,
                           linkColor: linkColor, emoji: message.emoji, quoteStyle: quoteStyle, messageID: message.id, outgoing: message.out)
        }
    }
}

// MARK: the background behind a chat's messages

/// Use the actual image already displayed by this conversation. The upper
/// edge shares its bitmap and parallax source, with no second download,
/// decoding pass, wallpaper refresh or motion subscription.
@available(iOS 17.0, *)
struct TGChatHeaderArt: PreferenceKey {
    struct Sample {
        let image: UIImage
        let dim: Color
        let pattern: Bool
        let tilt: TGTilt?
        let bounds: Anchor<CGRect>
    }
    struct Bubble {
        let bounds: Anchor<CGRect>
        let shape: AnyShape
    }
    struct Value {
        var art: Sample?
        var bubbles: [Bubble] = []
    }
    static var defaultValue: Value { Value() }
    static func reduce(value: inout Value, nextValue: () -> Value) {
        let next = nextValue()
        if let art = next.art { value.art = art }
        value.bubbles.append(contentsOf: next.bubbles)
    }
}

@available(iOS 17.0, *)
extension EnvironmentValues {
    @Entry var tgShareChatArt = false
}

@available(iOS 17.0, *)
struct TGHeaderArtLayer: View {
    let sample: TGChatHeaderArt.Sample
    let size: CGSize

    private var photo: some View {
        Image(uiImage: sample.image).resizable().scaledToFill()
            .frame(width: size.width, height: size.height)
            .overlay(sample.dim)
    }
    var body: some View {
        if let tilt = sample.tilt {
            TGTiltLayer(tilt: tilt, size: size, moving: true) { photo }
        } else {
            photo
        }
    }
}

/// The picture or pattern files already read, by address (the last few).
@available(iOS 17.0, *)
@MainActor
private enum TGWallpaperCache {
    static let pictures: NSCache<NSString, UIImage> = {
        let cache = NSCache<NSString, UIImage>()
        cache.countLimit = 6
        cache.totalCostLimit = 32 * 1024 * 1024
        return cache
    }()
    static let patterns: NSCache<NSString, TGPatternBox> = {
        let cache = NSCache<NSString, TGPatternBox>()
        cache.countLimit = 8
        return cache
    }()
    /// 5.1: patterns already drawn, by address and size in pixels (the chat's and the editor's).
    static let drawn: NSCache<NSString, UIImage> = {
        let cache = NSCache<NSString, UIImage>()
        cache.countLimit = 4
        cache.totalCostLimit = 64 * 1024 * 1024
        return cache
    }()

    enum Result: Sendable {
        case photo(UIImage), pattern(TGPattern), retry, invalid
    }

    // Only the decoded cache may survive a change of local token or port.
    // In-flight requests must belong to the exact same account and transport.
    private static var loading: [URL: Task<Result, Never>] = [:]

    static func fetch(_ url: URL, vector: Bool, pixels: Int) async -> Result {
        let key = asset(url)
        if vector, let known = patterns.object(forKey: key) { return .pattern(known.pattern) }
        if !vector, let known = pictures.object(forKey: key) { return .photo(known) }
        if let pending = loading[url] { return await pending.value }
        let task = Task.detached(priority: .userInitiated) { () -> Result in
            var request = URLRequest(url: url)
            request.timeoutInterval = 5
            guard let (data, response) = try? await URLSession.shared.data(for: request),
                  let http = response as? HTTPURLResponse, http.statusCode < 500 else { return .retry }
            guard http.statusCode == 200 else { return .invalid }
            if vector {
                guard data.count <= TGPattern.limit, let read = TGPattern.parse(data) else { return .invalid }
                return .pattern(read)
            }
            guard let source = CGImageSourceCreateWithData(data as CFData, nil) else { return .invalid }
            let options: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true,
                kCGImageSourceCreateThumbnailWithTransform: true, kCGImageSourceShouldCacheImmediately: true,
                kCGImageSourceThumbnailMaxPixelSize: pixels]
            guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else { return .invalid }
            return .photo(UIImage(cgImage: image))
        }
        loading[url] = task
        let result = await task.value
        loading[url] = nil
        switch result {
        case .photo(let image):
            pictures.setObject(image, forKey: key, cost: image.cgImage.map { $0.height * $0.bytesPerRow } ?? 0)
        case .pattern(let value): patterns.setObject(TGPatternBox(value), forKey: key)
        case .retry, .invalid: break
        }
        return result
    }

    // The local server can reopen on a different port with a new token after suspension.
    // Keep the account, window, file and preview flag in the key, never the temporary transport.
    @MainActor static func asset(_ url: URL) -> NSString { TGPictureCache.key(url, side: 0) }

    @MainActor static func drawnKey(_ url: URL, _ size: CGSize, _ scale: CGFloat) -> NSString {
        "\(asset(url))|\(Int((size.width * scale).rounded()))x\(Int((size.height * scale).rounded()))" as NSString
    }
}

private final class TGPatternBox {
    let pattern: TGPattern
    init(_ pattern: TGPattern) { self.pattern = pattern }
}

@available(iOS 17.0, *)
extension TGStore {
    func wallpaperURL(_ file: String, preview: Bool = false) -> URL {
        client.resource("/chat-wallpaper", ["account": account ?? "", "name": file, "preview": preview ? "1" : "0"])
    }
}

/// The field is shared by the transcript, including the long-press preview. The
/// image is prepared by the local core, never fetched by an individual row.
@available(iOS 17.0, *)
private struct TGIncomingField: Sendable {
    let image: UIImage?
    let dim: Color
    let vector: Bool
    let tilt: TGTilt?
    let space: Namespace.ID
    let viewport: CGRect
}

@available(iOS 17.0, *)
private extension EnvironmentValues {
    @Entry var tgIncomingField: TGIncomingField?
    @Entry var tgSharedTilt: TGTilt?
}

@available(iOS 17.0, *)
private struct TGIncomingSurface: ViewModifier {
    @ObservedObject var wallpapers: TGWallpapers
    let peer: Int64
    let visible: Bool
    let extend: Bool
    var sample: String?
    var sampleEnabled: Bool?
    @Environment(\.tgTheme) private var theme
    @Namespace private var space
    @State private var tilt = TGTilt()
    @State private var viewport: CGRect = .zero
    @State private var loaded: (key: NSString, image: UIImage)?

    private var store: TGStore { wallpapers.store }

    func body(content: Content) -> some View {
        let active = visible && !store.locked && store.account != nil && theme.bubbles
            && (sampleEnabled ?? wallpapers.look.adapts(peer, dark: theme.dark))
        let backdrop = sample.map { TGChatBackdrop.wallpaper(file: $0, motion: false) } ?? wallpapers.backdrop(peer)
        let url = active ? resource(backdrop) : nil
        let coordinate = space
        let moving = !theme.reduceMotion && backdrop.moves
        content
            .environment(\.tgSharedTilt, moving ? tilt : nil)
            .environment(\.tgIncomingField, active ? field(url, backdrop, moving: moving) : nil)
            .background {
                if active, url != nil {
                    Color.clear
                        .onGeometryChange(for: CGRect.self) { $0.frame(in: .named(coordinate)) } action: { viewport = $0 }
                        .ignoresSafeArea(edges: extend ? .all : [])
                        .allowsHitTesting(false)
                }
            }
            .coordinateSpace(name: space)
            .task(id: url) {
                guard let url else { loaded = nil; return }
                let key = TGWallpaperCache.asset(url)
                if loaded?.key == key { return }
                loaded = nil
                for attempt in 0..<3 {
                    if attempt > 0 { try? await Task.sleep(for: .milliseconds(350 * attempt)) }
                    guard !Task.isCancelled else { return }
                    let result = await TGWallpaperCache.fetch(url, vector: false, pixels: 200)
                    guard !Task.isCancelled else { return }
                    switch result {
                    case .photo(let image): loaded = (key, image); return
                    case .retry: continue
                    default: return
                    }
                }
            }
    }

    private func resource(_ backdrop: TGChatBackdrop) -> URL? {
        let name: String
        switch backdrop {
        case .wallpaper(let file, _):
            return store.wallpaperURL(file, preview: sample != nil).appending(queryItems: [.init(name: "bubble", value: "1")])
        case .interface: name = theme.picture
        case .picture(let picture): name = picture
        }
        guard !name.isEmpty else { return nil }
        return store.client.resource("/background", ["name": name, "account": store.account ?? "", "bubble": "1"])
    }

    private func field(_ url: URL?, _ backdrop: TGChatBackdrop, moving: Bool) -> TGIncomingField {
        let image: UIImage? = url.flatMap {
            let key = TGWallpaperCache.asset($0)
            return loaded?.key == key ? loaded?.image : TGWallpaperCache.pictures.object(forKey: key)
        }
        let dim: Color
        let vector: Bool
        if case .wallpaper(let file, _) = backdrop {
            dim = .clear
            vector = file.hasSuffix(".svg")
        } else {
            dim = theme.background.opacity(Double(theme.dim) / 100)
            vector = false
        }
        return TGIncomingField(image: image, dim: dim, vector: vector, tilt: moving ? tilt : nil,
                               space: space, viewport: viewport)
    }
}

private extension TGChatBackdrop {
    var moves: Bool { if case .wallpaper(_, let motion) = self { return motion }; return false }
}

@available(iOS 17.0, *)
extension View {
    func tgIncomingSurface(_ wallpapers: TGWallpapers, peer: Int64, visible: Bool = true, extend: Bool = true) -> some View {
        modifier(TGIncomingSurface(wallpapers: wallpapers, peer: peer, visible: visible, extend: extend))
    }

    func tgSampleSurface(_ wallpapers: TGWallpapers, file: String?, enabled: Bool) -> some View {
        modifier(TGIncomingSurface(wallpapers: wallpapers, peer: 0, visible: file != nil, extend: false,
                                   sample: file, sampleEnabled: enabled))
    }
}

@available(iOS 17.0, *)
struct TGIncomingFill: View {
    let theme: TGTheme
    let fill: Color
    @Environment(\.tgIncomingField) private var field

    @ViewBuilder private var paint: some View {
        if let gradient = theme.incomingPaint { Rectangle().fill(gradient.fill) }
        else { fill }
    }

    var body: some View {
        if let field {
            theme.backdrop.overlay(alignment: .topLeading) {
                if let image = field.image, field.viewport.width > 0, field.viewport.height > 0 {
                    let rect = field.viewport
                    let space = field.space
                    // Like Telegram's contentsRect, sample the same position in the
                    // stationary wallpaper on every scroll, without state writes.
                    layer(field, image, rect.size)
                        .visualEffect { view, geometry in
                            let origin = geometry.frame(in: .named(space)).origin
                            return view.offset(x: rect.minX - origin.x, y: rect.minY - origin.y)
                        }
                }
            }
            .overlay { paint.opacity(0.9) }
        } else { paint }
    }

    @ViewBuilder private func layer(_ field: TGIncomingField, _ image: UIImage, _ size: CGSize) -> some View {
        let result = Image(uiImage: image).resizable()
            .aspectRatio(field.vector ? size.width / size.height : nil, contentMode: .fill)
            .frame(width: size.width, height: size.height)
            .overlay(field.dim)
        if let tilt = field.tilt {
            TGTiltLayer(tilt: tilt, size: size, moving: true) { result }
        } else { result }
    }
}

/// What `peer`'s screen shows behind its messages (wallpapers.js paintChatWallpaper): its background, or the
/// interface's picture. Telegram's background is asked for when the chat follows Telegram's.
@available(iOS 17.0, *)
struct TGChatBackdropView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var wallpapers: TGWallpapers
    let peer: Int64

    var body: some View {
        // The interface backdrop is an empty view when the user has no global image.
        // Keep a real host for the refresh task even before a synced background exists.
        Color.clear.overlay {
            switch wallpapers.backdrop(peer) {
            case .interface:
                TGBackdrop(store: store)
            case .picture(let name):
                TGBackdrop(store: store, name: name)
            case .wallpaper(let file, let motion):
                TGWallpaperPicture(url: store.wallpaperURL(file), vector: file.hasSuffix(".svg"), motion: motion)
                    .ignoresSafeArea()
            }
        }
        .allowsHitTesting(false)
        .task(id: "\(peer)/\(store.connection)/\(store.account ?? "")/\(wallpapers.refreshRevision)") { wallpapers.refresh(peer) }
    }
}

/// A chat background: a picture filling the place, or Telegram's drawing of a pattern (the SVG the core makes
/// of it, drawn here: TGPattern). `motion` moves it a little as the phone tilts (wallpapers.js: 115 %).
@available(iOS 17.0, *)
struct TGWallpaperPicture: View {
    let url: URL
    let vector: Bool
    let motion: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.displayScale) private var scale
    @State private var picture: UIImage?
    @State private var pattern: TGPattern?
    @State private var loadedAsset: NSString?
    /// The pattern drawn once at the size it is shown (5.1: the canvas drew every path again on each frame of a
    /// rotation, a divider's drag or a window's resize, and on every move of the tilt).
    @State private var drawn: UIImage?
    @State private var drawnKey: NSString?
    /// 5.1: kept, not observed: only the tilt's own layer follows the sensor, not the whole picture 30 times a second.
    @State private var ownTilt = TGTilt()
    @Environment(\.tgSharedTilt) private var sharedTilt
    private var tilt: TGTilt { sharedTilt ?? ownTilt }
    @Environment(\.tgShareChatArt) private var shareHeader

    private var moving: Bool { motion && !theme.reduceMotion }

    var body: some View {
        GeometryReader { box in
            let size = box.size
            TGTiltLayer(tilt: tilt, size: size, moving: moving) {
                content(size)
            }
            .frame(width: size.width, height: size.height)
            .clipped()
            .anchorPreference(key: TGChatHeaderArt.self, value: .bounds) { bounds in
                guard shareHeader, let image = bitmap(size) else { return .init() }
                return .init(art: .init(image: image, dim: .clear, pattern: vector, tilt: moving ? tilt : nil, bounds: bounds))
            }
            .task(id: vector ? "\(TGWallpaperCache.drawnKey(url, size, scale))|\(loadedAsset == TGWallpaperCache.asset(url))" : "") { await draw(size) }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
        .onChange(of: moving, initial: true) { _, on in if on { tilt.start() } else { tilt.stop() } }
        // 5.1: only the background stops the sensor. Pulling down Control Center or the notifications (inactive) set
        // the picture back to the middle at once, and it jumped back when they went.
        .tgOnScenePhase { now in
            if now == .background { tilt.pause() } else if moving { tilt.start() }
        }
        .onDisappear { tilt.stop() }
        .task(id: url) { await load() }
    }

    /// 5.1: what is already in the cache shows in the first frame (read in the task, the screen's own colour showed
    /// for a frame on every chat opened, then the background).
    private func bitmap(_ size: CGSize) -> UIImage? {
        let asset = TGWallpaperCache.asset(url)
        if vector {
            let key = TGWallpaperCache.drawnKey(url, size, scale)
            return TGWallpaperCache.drawn.object(forKey: key) ?? (drawnKey?.hasPrefix((asset as String) + "|") == true ? drawn : nil)
        }
        return (loadedAsset == asset ? picture : nil) ?? TGWallpaperCache.pictures.object(forKey: asset)
    }

    @ViewBuilder
    private func content(_ size: CGSize) -> some View {
        if let image = bitmap(size) {
            Image(uiImage: image).resizable().scaledToFill().frame(width: size.width, height: size.height)
        } else if vector {
            let asset = TGWallpaperCache.asset(url)
            if let pattern = (loadedAsset == asset ? pattern : nil) ?? TGWallpaperCache.patterns.object(forKey: asset)?.pattern {
                TGPatternCanvas(pattern: pattern)
            }
        }
    }

    /// Draws the pattern at `size` off the main thread, a moment after the size stops changing.
    private func draw(_ size: CGSize) async {
        guard vector, size.width >= 1, size.height >= 1 else { return }
        let key = TGWallpaperCache.drawnKey(url, size, scale)
        if let known = TGWallpaperCache.drawn.object(forKey: key) {
            drawn = known
            drawnKey = key
            return
        }
        // During a resize or a divider's drag the size changes every frame: only the last one is drawn.
        if drawn != nil { try? await Task.sleep(for: .milliseconds(150)) }
        guard !Task.isCancelled, loadedAsset == TGWallpaperCache.asset(url), let pattern else { return }
        let scale = scale
        let image = await Task.detached(priority: .userInitiated) { pattern.image(size: size, scale: scale) }.value
        guard let image, !Task.isCancelled else { return }
        let bytes = image.cgImage.map { $0.height * $0.bytesPerRow } ?? 0
        TGWallpaperCache.drawn.setObject(image, forKey: key, cost: bytes)
        drawn = image
        drawnKey = key
    }

    /// Only a live consumer schedules retries. A transient rebuild of the
    /// navigation stack can reuse a request even when its first view is gone.
    private func load() async {
        let key = TGWallpaperCache.asset(url)
        if loadedAsset == key && (vector ? pattern != nil : picture != nil) { return }
        let side = max(UIScreen.main.bounds.width, UIScreen.main.bounds.height)
        let pixels = min(3072, max(1440, Int(side * scale * 1.15)))
        for delay in [0, 250, 950] {
            if delay > 0 { try? await Task.sleep(for: .milliseconds(delay)) }
            guard !Task.isCancelled else { return }
            let result = await TGWallpaperCache.fetch(url, vector: vector, pixels: pixels)
            guard !Task.isCancelled else { return }
            switch result {
            case .retry: continue
            case .invalid: return
            case .photo(let image): picture = image
            case .pattern(let value): pattern = value
            }
            loadedAsset = key
            return
        }
    }
}

/// The background moved by the tilt: the only view that follows the sensor.
@available(iOS 17.0, *)
private struct TGTiltLayer<Content: View>: View {
    @ObservedObject var tilt: TGTilt
    let size: CGSize
    let moving: Bool
    @ViewBuilder let content: () -> Content

    var body: some View {
        content()
            .frame(width: size.width, height: size.height)
            .scaleEffect(moving ? 1.15 : 1)
            .offset(x: moving ? tilt.x * size.width * 0.07 : 0, y: moving ? tilt.y * size.height * 0.07 : 0)
    }
}

/// 5.1: one sensor for the whole app, as Apple advises (each chat made its own `CMMotionManager`): it runs while
/// some background follows the tilt.
@MainActor
private final class TGMotionSource {
    static let shared = TGMotionSource()
    private let manager = CMMotionManager()
    private var listeners: [ObjectIdentifier: (CMAcceleration) -> Void] = [:]

    func add(_ owner: AnyObject, _ listener: @escaping (CMAcceleration) -> Void) {
        listeners[ObjectIdentifier(owner)] = listener
        guard manager.isDeviceMotionAvailable, !manager.isDeviceMotionActive else { return }
        manager.deviceMotionUpdateInterval = 1.0 / 30
        manager.startDeviceMotionUpdates(to: .main) { [weak self] data, _ in
            guard let gravity = data?.gravity else { return }
            MainActor.assumeIsolated {
                guard let self else { return }
                for listener in self.listeners.values { listener(gravity) }
            }
        }
    }

    func remove(_ owner: AnyObject) {
        guard listeners.removeValue(forKey: ObjectIdentifier(owner)) != nil, listeners.isEmpty else { return }
        manager.stopDeviceMotionUpdates()
    }
}

/// How far the phone leans from where it was when the chat opened, -1 to 1 on each side.
@MainActor
final class TGTilt: ObservableObject {
    @Published private var offset = CGPoint.zero
    var x: CGFloat { offset.x }
    var y: CGFloat { offset.y }
    private var running = false
    private var origin: (CGFloat, CGFloat)?

    /// Follows the sensor; after a pause it goes on from where it was, easing towards the phone's new lean.
    func start() {
        guard !running else { return }
        running = true
        TGMotionSource.shared.add(self) { [weak self] gravity in self?.follow(gravity) }
    }

    /// The app went to the background: the sensor stops, the picture stays where it was.
    func pause() {
        guard running else { return }
        running = false
        TGMotionSource.shared.remove(self)
    }

    /// The chat closed, or motion was turned off: back to the middle.
    func stop() {
        pause()
        origin = nil
        if offset != .zero { offset = .zero }
    }

    private func follow(_ gravity: CMAcceleration) {
        let now = (CGFloat(gravity.x), CGFloat(gravity.y))
        let base = origin ?? now
        if origin == nil { origin = now }
        // Slowly, as the web follows the pointer.
        let dx = (min(1, max(-1, -(now.0 - base.0) * 2.5)) - x) * 0.15
        let dy = (min(1, max(-1, (now.1 - base.1) * 2.5)) - y) * 0.15
        if abs(dx) > 0.003 || abs(dy) > 0.003 {
            offset = CGPoint(x: x + dx, y: y + dy)
        }
    }
}

/// Live resizing and cached rendering use exactly the same masks and blend modes.
@available(iOS 17.0, *)
struct TGPatternCanvas: View {
    let pattern: TGPattern

    var body: some View {
        Canvas { context, size in
            context.withCGContext { pattern.draw($0, size: size) }
        }
    }
}

extension TGPattern {
    nonisolated func image(size: CGSize, scale: CGFloat) -> UIImage? {
        let width = Int((size.width * scale).rounded()), height = Int((size.height * scale).rounded())
        guard width > 0, height > 0, width * height <= 40_000_000, let space = CGColorSpace(name: CGColorSpace.sRGB),
              let context = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: 0, space: space,
                                      bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)
        else { return nil }
        // Points, from the top left, as SwiftUI draws.
        context.translateBy(x: 0, y: CGFloat(height))
        context.scaleBy(x: scale, y: -scale)
        draw(context, size: size)
        return context.makeImage().map { UIImage(cgImage: $0, scale: scale, orientation: .up) }
    }

    nonisolated func draw(_ context: CGContext, size: CGSize) {
        guard let space = CGColorSpace(name: CGColorSpace.sRGB) else { return }
        context.saveGState()
        defer { context.restoreGState() }
        let box = viewBox
        let fit = max(size.width / box.width, size.height / box.height)
        context.translateBy(x: (size.width - box.width * fit) / 2, y: (size.height - box.height * fit) / 2)
        context.scaleBy(x: fit, y: fit)
        context.translateBy(x: -box.minX, y: -box.minY)

        func paint(_ colors: [UInt32], _ field: CGImage?, inverted: Bool) {
            context.saveGState()
            context.concatenate(CGAffineTransform(a: box.width, b: 0, c: 0, d: box.height, tx: box.minX, ty: box.minY))
            let turn = CGAffineTransform(translationX: -0.5, y: -0.5)
                .concatenating(CGAffineTransform(rotationAngle: rotation * .pi / 180))
                .concatenating(CGAffineTransform(translationX: 0.5, y: 0.5))
            let tones = colors.map { value in
                CGColor(srgbRed: CGFloat((value >> 16) & 0xff) / 255, green: CGFloat((value >> 8) & 0xff) / 255,
                        blue: CGFloat(value & 0xff) / 255, alpha: 1)
            }
            let stops = tones.count == 1 ? [tones[0], tones[0]] : tones
            let places = stops.indices.map { CGFloat($0) / CGFloat(max(1, stops.count - 1)) }
            context.clip(to: CGRect(x: 0, y: 0, width: 1, height: 1))
            if inverted {
                context.setFillColor(CGColor(gray: 0, alpha: 1))
                context.fill(CGRect(x: 0, y: 0, width: 1, height: 1))
                context.setAlpha(opacity)
            }
            if let field {
                context.translateBy(x: 0, y: 1)
                context.scaleBy(x: 1, y: -1)
                context.interpolationQuality = .high
                context.draw(field, in: CGRect(x: 0, y: 0, width: 1, height: 1))
            } else if let gradient = CGGradient(colorsSpace: space, colors: stops as CFArray, locations: places) {
                context.drawLinearGradient(gradient, start: CGPoint(x: 0.5, y: 0).applying(turn), end: CGPoint(x: 0.5, y: 1).applying(turn),
                                           options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
            }
            context.restoreGState()
        }
        paint(colors, field, inverted: white)

        // The whole drawing at the pattern's intensity (where paths cross it is not darker).
        let brightness = Self.brightness(colors)
        let ink = CGColor(gray: brightness > 0.30 ? 0 : 1, alpha: 1)
        if !white {
            context.setAlpha(opacity)
            // The editor asks for a full-contrast neutral mask once, then recolors it locally.
            if patternColors.isEmpty && brightness > 0.01 && !(colors == [0xffffff] && opacity == 1) { context.setBlendMode(.softLight) }
        }
        context.beginTransparencyLayer(auxiliaryInfo: nil)
        if white {
            context.setFillColor(CGColor(gray: 0, alpha: 1))
            context.fill(box)
            context.setBlendMode(.destinationOut)
        }
        context.setFillColor(ink)
        context.setStrokeColor(ink)
        for shape in shapes {
            if shape.fill {
                var transform = shape.transform
                if let path = shape.path.copy(using: &transform) {
                    context.addPath(path)
                    context.fillPath(using: shape.evenOdd ? .evenOdd : .winding)
                }
            }
            if shape.stroke {
                // The width is the path's own: it grows with its transform.
                context.saveGState()
                context.concatenate(shape.transform)
                context.addPath(shape.path)
                context.setLineWidth(shape.strokeWidth)
                context.setLineCap(shape.cap)
                context.setLineJoin(shape.join)
                context.setMiterLimit(shape.miter)
                context.strokePath()
                context.restoreGState()
            }
        }
        if !patternColors.isEmpty {
            // Complete the alpha mask before painting. Overlapping paths must not darken twice.
            context.setBlendMode(.sourceIn)
            paint(patternColors, patternField, inverted: false)
        }
        context.endTransparencyLayer()
    }
}

// MARK: «Fondo del chat»

/// «Aplicar a»'s words for one choice.
@available(iOS 17.0, *)
@MainActor
private func tgSyncLabel(_ store: TGStore, _ choice: String, _ chat: TGChat) -> String {
    switch choice {
    case "devices": chat.isAll ? store.t("Save to my Telegram backgrounds") : store.t("On all my devices (Telegram)")
    case "both": store.t("Also for {name}").replacingOccurrences(of: "{name}", with: chat.name) + " · Telegram Premium"
    default: store.t("Only on this device")
    }
}

/// «#rrggbb» as a colour, and back.
private func tgHexColor(_ text: String) -> Color {
    let value = UInt32(text.dropFirst(), radix: 16) ?? 0x808080
    return Color(red: Double((value >> 16) & 0xff) / 255, green: Double((value >> 8) & 0xff) / 255, blue: Double(value & 0xff) / 255)
}

private func tgHex(_ color: Color) -> String {
    var red: CGFloat = 0, green: CGFloat = 0, blue: CGFloat = 0, alpha: CGFloat = 0
    UIColor(color).getRed(&red, green: &green, blue: &blue, alpha: &alpha)
    func part(_ value: CGFloat) -> Int { Int((min(1, max(0, value)) * 255).rounded()) }
    return String(format: "#%02x%02x%02x", part(red), part(green), part(blue))
}

@available(iOS 17.0, *)
extension View {
    /// «Fondo del chat»'s sheets over any screen: its choices, «Fondos de Telegram», where to restore, the
    /// editor, and the system's photo picker for «Imagen».
    func tgWallpaperSheets(_ store: TGStore, modern: Bool) -> some View {
        modifier(TGWallpaperSheets(store: store, wallpapers: store.wallpapers, modern: modern))
    }
}

@available(iOS 17.0, *)
private struct TGWallpaperSheets: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var wallpapers: TGWallpapers
    let modern: Bool
    @State private var photo: PhotosPickerItem?

    private func choices(_ sheet: TGWallpaperSheet) -> TGSystemChoices? {
        let wallpapers = self.wallpapers
        switch sheet {
        case .menu(let chat):
            return TGSystemChoices(title: chat.name, items: wallpapers.actions(chat).map { action in
                TGSettingItem(text: store.t(action.rawValue)) { await wallpapers.choose(chat, action) }
            })
        case .restore(let chat):
            let sync = wallpapers.look.choices[String(chat.id)]?.sync ?? ""
            let scopes = [(store.t("Only on this device"), ""), (store.t("Also in Telegram"), sync)]
            return TGSystemChoices(title: store.t("Restore default"), items: scopes.map { label, scope in
                TGSettingItem(text: label) { await wallpapers.apply(chat, source: "reset", sync: scope) }
            })
        case .themes, .gallery, .editor:
            return nil
        }
    }

    func body(content: Content) -> some View {
        content
            .tgChoiceSheet(store, item: $wallpapers.sheet, modern: modern, onDismiss: wallpapers.sheetGone) { sheet in
                switch sheet {
                case .menu, .restore:
                    if let menu = choices(sheet) {
                        TGWallpaperChoices(store: store, wallpapers: wallpapers, title: menu.title, modern: modern, items: menu.items, source: sheet)
                    }
                case .themes(let chat):
                    TGChatThemeViews(store: store, wallpapers: wallpapers, chat: chat, modern: modern)
                case .gallery(let chat, let records):
                    TGWallpaperGallery(store: store, wallpapers: wallpapers, chat: chat, records: records, modern: modern)
                case .editor:
                    TGWallpaperEditorSheet(store: store, wallpapers: wallpapers, modern: modern)
                }
            }
            .photosPicker(isPresented: Binding(get: { wallpapers.picking != nil }, set: { if !$0 { wallpapers.picking = nil } }),
                          selection: $photo, matching: .images, preferredItemEncoding: .compatible)
            .onChange(of: photo) { _, chosen in
                guard let chosen, let chat = wallpapers.picking ?? lastPicking else { return }
                photo = nil
                Task {
                    guard let picked = try? await chosen.loadTransferable(type: TGPickedFile.self) else {
                        store.toast = store.t("Error")
                        return
                    }
                    await wallpapers.picked(chat, file: picked.url)
                    try? FileManager.default.removeItem(at: picked.url.deletingLastPathComponent())
                }
            }
            .onChange(of: wallpapers.picking) { _, chat in if let chat { lastPicking = chat } }
    }

    /// The chat «Imagen» was for (the picker clears `picking` as it closes, before the photo arrives).
    @State private var lastPicking: TGChat?
}

/// 4.1: «Fondos de Telegram» as Telegram shows them: a grid of small pictures, the light ones and the dark ones.
@available(iOS 17.0, *)
private struct TGWallpaperGallery: View {
    @ObservedObject var store: TGStore
    @ObservedObject var wallpapers: TGWallpapers
    let chat: TGChat
    let records: [TGGalleryWallpaper]
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    /// 5.1: nil until chosen: it opens on the theme's own (the light ones showed first in a dark theme, then a
    /// tap later the grid changed under the finger).
    @State private var chosenDark: Bool?
    @State private var filter = 0
    @State private var search = ""
    private var hasLight: Bool { records.contains { !$0.dark } }
    private var dark: Bool { chosenDark ?? (!hasLight || (theme.dark && hasDark)) }

    private var shown: [TGGalleryWallpaper] {
        let term = search.trimmingCharacters(in: .whitespacesAndNewlines)
        return records.filter { record in
            record.dark == dark && (filter == 0 || filter == (record.pattern ? 1 : record.hasFile ? 2 : 3))
                && (term.isEmpty || record.name.localizedStandardContains(term))
        }
    }
    private var hasDark: Bool { records.contains(where: \.dark) }

    private var grid: some View {
        ScrollView {
            TextField(store.t("Buscar"), text: $search)
                .textFieldStyle(.roundedBorder).padding(.horizontal, 16)
            Picker(store.t("Background"), selection: $filter) {
                Text(store.panelText("All")).tag(0)
                Text(store.t("Pattern")).tag(1)
                Text(store.t("Image")).tag(2)
                Text(store.t("Color")).tag(3)
            }
            .pickerStyle(.segmented).padding(.horizontal, 16)
            if hasDark && hasLight {
                Picker("", selection: Binding(get: { dark }, set: { chosenDark = $0 })) {
                    Text(store.t("Light")).tag(false)
                    Text(store.t("Dark")).tag(true)
                }
                .pickerStyle(.segmented)
                .padding(.horizontal, 16)
                .padding(.bottom, 8)
            }
            if shown.isEmpty { Text(store.t("No backgrounds available")).foregroundStyle(theme.secondaryStyle) }
            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 10), count: 3), spacing: 10) {
                ForEach(shown) { record in
                    Button { wallpapers.then { wallpapers.pick(chat, record) } } label: {
                        TGGalleryTile(wallpapers: wallpapers, record: record, modern: modern)
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(record.name)
                }
            }
            .padding(.horizontal, 16)
            .padding(.bottom, 24)
        }
    }

    var body: some View {
        if modern {
            NavigationStack {
                grid
                    .background(theme.fill(theme.background))
                    .navigationTitle(store.t("Telegram backgrounds"))
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(store.t("Cancelar")) { wallpapers.sheet = nil }.foregroundStyle(theme.controlStrongStyle)
                        }
                    }
            }
            .presentationDetents([.large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: store.t("Telegram backgrounds")) {
                grid.frame(maxHeight: tgWindowHeight() * 0.62)
                TGSheetItem(store.t("Cancelar")) { wallpapers.sheet = nil }
            }
        }
    }
}

/// One background of the gallery: its colours at once, then the picture the core drew of it.
@available(iOS 17.0, *)
struct TGGalleryTile: View {
    @ObservedObject var wallpapers: TGWallpapers
    let record: TGGalleryWallpaper
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.displayScale) private var scale
    @State private var picture: UIImage?
    /// 5.1: where each background's picture is, once the core has said: a tile scrolled back into view asked the core
    /// again, downloaded the picture again and decoded it at full size on the main thread (the grid stuttered).
    private struct Key: Hashable {
        let owner: String?
        let record: TGGalleryWallpaper
    }
    private var key: Key { Key(owner: wallpapers.store.account, record: record) }
    private struct Request: Equatable {
        let key: Key
        let scale: CGFloat
        let endpoint: URL
    }
    @State private var loadedKey: Key?
    @State private var loadedScale: CGFloat = 0
    // A cached address contains an expiring local port and token. Keep only
    // the file name and build a fresh account-bound URL on every retry.
    @MainActor private static var places: [Key: String] = [:]
    private static let side: CGFloat = 180

    private var fill: some View {
        let colors = record.colors.map { Color(hex: $0) }
        return Group {
            if colors.count > 1 {
                LinearGradient(colors: colors, startPoint: .topLeading, endPoint: .bottomTrailing)
            } else {
                (colors.first ?? theme.panel)
            }
        }
    }

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: modern ? 10 : 2, style: .continuous)
        let request = Request(key: key, scale: scale, endpoint: wallpapers.store.wallpaperURL("", preview: true))
        let known = Self.places[key].map { wallpapers.store.wallpaperURL($0, preview: true) }
        Color.clear
            .aspectRatio(9.0 / 16.0, contentMode: .fit)
            .overlay {
                if let shown = (loadedKey == key ? picture : nil) ?? known.flatMap({ TGPictureCache.cached($0, side: Self.side, scale: scale) }) {
                    Image(uiImage: shown).resizable().scaledToFill()
                } else {
                    fill
                }
            }
            .clipShape(shape)
            .overlay(shape.stroke(theme.text.opacity(0.12), lineWidth: 1))
            .contentShape(shape)
            .task(id: request) {
                let key = request.key
                guard loadedKey != key || picture == nil || loadedScale != scale else { return }
                if Self.places.count > 768 { Self.places.removeAll(keepingCapacity: true) }
                let url: URL
                if let known {
                    url = known
                } else {
                    guard let found = await wallpapers.preview(record) else { return }
                    guard !Task.isCancelled, key == self.key else { return }
                    if let file = URLComponents(url: found, resolvingAgainstBaseURL: false)?
                        .queryItems?.first(where: { $0.name == "name" })?.value {
                        Self.places[key] = file
                    }
                    url = found
                }
                if let image = await TGPictureCache.load(url, side: Self.side, scale: scale), !Task.isCancelled {
                    loadedKey = key
                    loadedScale = scale
                    picture = image
                } else if !Task.isCancelled {
                    Self.places.removeValue(forKey: key)
                }
            }
    }
}

/// Keep all three choices visible when the translated segments fit.
@available(iOS 17.0, *)
struct TGIncomingChoice: View {
    let store: TGStore
    let dark: Bool
    @Binding var value: Bool?

    @Environment(\.dynamicTypeSize) private var typeSize

    // UIKit gives each segment the same width, even when one translation is much longer.
    private var minimumWidth: CGFloat {
        let font = UIFont.systemFont(ofSize: 13, weight: .semibold)
        let widest = ["Default", "Always", "Never"].map {
            (store.t($0) as NSString).size(withAttributes: [.font: font]).width
        }.max() ?? 0
        return 3 * (ceil(widest) + 10)
    }

    private func picker(_ label: String) -> some View {
        Picker(label, selection: $value) {
            Text(store.t("Default")).tag(Bool?.none)
            Text(store.t("Always")).tag(Bool?.some(true))
            Text(store.t("Never")).tag(Bool?.some(false))
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            let label = store.t("Adapt incoming bubbles to wallpaper")
            Text(label).font(.subheadline).fixedSize(horizontal: false, vertical: true)
            ViewThatFits(in: .horizontal) {
                if !typeSize.isAccessibilitySize {
                    picker(label).pickerStyle(.segmented).frame(minWidth: minimumWidth)
                }
                picker(label).pickerStyle(.menu).labelsHidden().accessibilityLabel(label)
            }
            Text(store.t(dark ? "Only on this device" : "Light themes keep incoming bubbles opaque."))
                .font(.footnote).foregroundStyle(.secondary).fixedSize(horizontal: false, vertical: true)
        }
    }
}

@available(iOS 17.0, *)
struct TGIncomingSourcePicker: View {
    let store: TGStore
    let inherited: TGIncomingSource?
    @Binding var selection: TGIncomingSource?

    var body: some View {
        let title = store.t("Incoming bubble color source")
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.subheadline).fixedSize(horizontal: false, vertical: true)
            Picker(title, selection: $selection) {
                if let inherited {
                    Text(store.t("Default") + " · " + inherited.label(store)).tag(TGIncomingSource?.none)
                }
                ForEach(TGIncomingSource.allCases, id: \.self) { source in
                    Text(source.label(store)).tag(TGIncomingSource?.some(source))
                }
            }
            .pickerStyle(.menu).labelsHidden().accessibilityLabel(title)
        }
    }
}

@available(iOS 17.0, *)
struct TGIncomingPreference: View {
    @ObservedObject var wallpapers: TGWallpapers
    let chat: TGChat
    var themeID: String?
    var night: Bool?
    @Environment(\.tgTheme) private var theme
    @State private var changing = false
    @State private var error: String?

    private var store: TGStore { wallpapers.store }
    private var peer: String? { themeID == nil && !chat.isAll ? chat.target : nil }
    private var selected: Bool? {
        if let themeID { return wallpapers.look.adaptiveThemes[themeID] }
        if let peer { return wallpapers.look.adaptiveChats[peer] }
        return wallpapers.look.adaptiveIncoming
    }

    private var inherited: TGIncomingSource? {
        let look = wallpapers.look
        if themeID != nil { return look.incomingSource }
        if peer != nil {
            if let key = look.palette(chat.id, dark: true)?.id, let value = look.sourceThemes[key] { return value }
            return look.incomingSource
        }
        return nil
    }

    private var selectedSource: TGIncomingSource? {
        if let themeID { return wallpapers.look.sourceThemes[themeID] }
        if let peer { return wallpapers.look.sourceChats[peer] }
        return wallpapers.look.incomingSource
    }

    private func change(_ value: Bool?, source: TGIncomingSource? = nil, changeSource: Bool = false) {
        guard !changing, changeSource ? selectedSource != source : selected != value else { return }
        changing = true
        error = nil
        let key = themeID, target = peer
        Task {
            defer { changing = false }
            do {
                try await wallpapers.adapt(value, peer: target, theme: key, changeToggle: !changeSource,
                                           source: source, changeSource: changeSource)
            }
            catch { self.error = store.failureText(error) }
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            if peer == nil && themeID == nil {
                Toggle(store.t("Adapt incoming bubbles to wallpaper"),
                       isOn: Binding(get: { selected == true }, set: { change($0) }))
                if !(night ?? theme.dark) {
                    Text(store.t("Light themes keep incoming bubbles opaque.")).font(.footnote).foregroundStyle(.secondary)
                }
            } else {
                TGIncomingChoice(store: store, dark: night ?? theme.dark,
                                 value: Binding(get: { selected }, set: { change($0) }))
            }
            if selected != false {
                TGIncomingSourcePicker(store: store, inherited: inherited, selection: Binding(
                    get: { selectedSource }, set: { change(selected, source: $0, changeSource: true) }))
            }
            if let error { Text(error).font(.footnote).foregroundStyle(theme.danger) }
        }
        .foregroundStyle(theme.textStyle)
        .tint(theme.controlStrong)
        .disabled(changing)
    }
}

@available(iOS 17.0, *)
private struct TGWallpaperChoices: View {
    @ObservedObject var store: TGStore
    @ObservedObject var wallpapers: TGWallpapers
    let title: String
    let modern: Bool
    let items: [TGSettingItem]
    let source: TGWallpaperSheet

    @ViewBuilder private var adaptation: some View {
        if case .menu(let chat) = source {
            TGIncomingPreference(wallpapers: wallpapers, chat: chat)
        }
    }
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if modern {
            NavigationStack {
                List {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                        Button(item.text) { wallpapers.then(item.work) }.foregroundStyle(theme.textStyle)
                    }
                    .listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                    adaptation.listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                }
                .scrollContentBackground(.hidden)
                .background(theme.fill(theme.background))
                .navigationTitle(title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(store.t("Cancelar")) { wallpapers.sheet = nil }.foregroundStyle(theme.controlStrongStyle)
                    }
                }
            }
            .presentationDetents([.medium, .large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: title) {
                TGSheetScroll(maxHeight: tgWindowHeight() * 0.55) {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                        TGSheetItem(item.text) { wallpapers.then(item.work) }
                    }
                    adaptation.padding(.vertical, 8)
                }
                TGSheetItem(store.t("Cancelar")) { wallpapers.sheet = nil }
            }
        }
    }
}

/// «Vista previa y edición» (wallpapers.js editWallpaper): the preview the core draws, the colours and their
/// angle, the pattern's intensity, motion, blur and «Aplicar a»; «Aplicar» sets it. The preview is drawn again
/// a moment after each change.
@available(iOS 17.0, *)
private struct TGWallpaperEditorSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var wallpapers: TGWallpapers
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    private func apply() { Task { await wallpapers.applyEditor() } }

    var body: some View {
        if let editor = wallpapers.editor {
            if modern { modernBody(editor) } else { classicBody(editor) }
        }
    }

    /// The preview, as tall as a quarter of the screen (wallpapers.js .wallpaper-preview).
    private func preview(_ editor: TGWallpaperEditor) -> some View {
        let corner: CGFloat = modern ? 12 : theme.buttonRadius
        return ZStack {
            if let file = editor.preview {
                TGWallpaperPicture(url: store.wallpaperURL(file, preview: true), vector: file.hasSuffix(".svg"), motion: false)
            } else if modern {
                ProgressView().tint(theme.strong)
            } else {
                TGSpinner(color: theme.strong)
            }
        }
        .frame(width: 150, height: 200)
        .overlay(alignment: .bottomLeading) {
            if editor.preview != nil, theme.bubbles {
                let palette = store.theme.conversation(wallpapers.look.palette(editor.chat.id, dark: theme.dark),
                                                       source: wallpapers.look.source(editor.chat.id, dark: theme.dark))
                let radius: CGFloat = modern ? 12 : theme.bubbleRadius
                let shape = TGChatBubbleOutline(base: RoundedRectangle(cornerRadius: radius), out: false,
                                                rtl: store.rtl, tail: theme.presentation.bubbleTails, radius: radius)
                Text(store.t("Preview")).font(.caption).lineLimit(2)
                    .foregroundStyle(palette.bubbleInk(out: false) ?? palette.text)
                    .padding(9)
                    .padding(shape.edge, shape.extra)
                    .tgChatBubble(palette, out: false, fill: palette.bubbleIn ?? palette.panel, shape: shape)
                    .padding(shape.edge, -shape.extra)
                    .padding(9)
            }
        }
        .tgSampleSurface(wallpapers, file: editor.preview, enabled: wallpapers.look.adapts(editor.chat.id, dark: theme.dark))
        .clipShape(RoundedRectangle(cornerRadius: corner))
        .overlay(RoundedRectangle(cornerRadius: corner).stroke(theme.line, lineWidth: 1))
        .frame(maxWidth: .infinity)
        .accessibilityElement()
        .accessibilityLabel(store.t("Preview"))
    }

    @State private var selection: Int?
    @State private var silhouetteSelection: Int?
    @State private var valid = true
    @State private var silhouetteValid = true

    private func colors(_ editor: TGWallpaperEditor, silhouettes: Bool = false) -> some View {
        let field: WritableKeyPath<TGWallpaperEditor, [String]> = silhouettes ? \.patternColors : \.colors
        let stops = editor[keyPath: field]
        let index = silhouettes ? $silhouetteSelection : $selection
        let okay = silhouettes ? $silhouetteValid : $valid
        return VStack(alignment: .leading, spacing: 10) {
            TGFlow(spacing: 8) {
                ForEach(Array(stops.enumerated()), id: \.offset) { i, value in
                    Button {
                        index.wrappedValue = i == index.wrappedValue ? nil : i
                        okay.wrappedValue = true
                    } label: {
                        Circle().fill(tgHexColor(value)).frame(width: 31, height: 31)
                            .padding(3).overlay(Circle().stroke(index.wrappedValue == i ? theme.strong : theme.line, lineWidth: 2))
                    }.buttonStyle(.plain)
                    .accessibilityLabel(store.t("Color") + " \(i + 1) " + value)
                }
                if stops.count < 4 {
                    button("+") {
                        wallpapers.change { $0[keyPath: field].append(["#79a9ba", "#f79a78", "#83caa2", "#9658d7"][stops.count]) }
                        index.wrappedValue = stops.count
                    }.accessibilityLabel(store.t("Add"))
                }
                if stops.count > 1 {
                    button("−") {
                        index.wrappedValue = nil
                        okay.wrappedValue = true
                        wallpapers.change { if $0[keyPath: field].count > 1 { $0[keyPath: field].removeLast() } }
                    }.accessibilityLabel(store.t("Remove"))
                }
            }
            if let i = index.wrappedValue, stops.indices.contains(i) {
                TGThemeColorField(store: store, hex: Binding(get: { stops[i] }, set: { value in
                    wallpapers.change { if $0[keyPath: field].indices.contains(i) { $0[keyPath: field][i] = value } }
                }), valid: okay).id(i)
            }
            if !silhouettes && !editor.ownColorsShown {
                Button(store.t("Restablecer")) {
                    selection = nil
                    valid = true
                    wallpapers.change { $0.colors = $0.ownColors }
                }.buttonStyle(.plain).foregroundStyle(theme.controlStrongStyle)
            }
        }
    }

    @ViewBuilder
    private func patternSettings(_ editor: TGWallpaperEditor) -> some View {
        let independent = !editor.patternColors.isEmpty
        if !independent {
            TGComposeToggle(label: store.t("Colored silhouettes"),
                            isOn: Binding(get: { editor.intensity < 0 }, set: { on in
                                wallpapers.change { $0.intensity = (on ? -1 : 1) * (editor.intensity == 0 ? 50 : abs(editor.intensity)) }
                            }), modern: modern)
        }
        TGComposeToggle(label: store.panelText("Independent silhouette colors"), isOn: Binding(get: { independent }, set: { on in
            silhouetteSelection = nil
            silhouetteValid = true
            wallpapers.change {
                $0.patternColors = on ? ["#4480ee", "#b864ec"] : []
                if on { $0.intensity = max(1, abs($0.intensity)) }
            }
        }), modern: modern)
        if independent {
            colors(editor, silhouettes: true)
            Text(store.panelText("Only on this device")).font(.footnote).foregroundStyle(theme.secondaryStyle)
        }
        slider(store.t("Intensity"), shown: "\(editor.intensity)%", value: editor.intensity,
               range: (independent ? 0 : -100)...100, step: modern ? 1 : 5) { value in
            wallpapers.change { $0.intensity = value }
        }
    }

    @ViewBuilder
    private func button(_ text: String, action: @escaping () -> Void) -> some View {
        if modern {
            Button(action: action) {
                Text(text).font(theme.font(.title3, bold: true)).foregroundStyle(theme.controlStrongStyle)
                    .frame(width: 34, height: 34).background(Circle().fill(theme.text.opacity(0.08)))
            }
            .buttonStyle(.plain)
        } else {
            TGButton(text, action: action)
        }
    }

    /// «Giro» and «Intensidad»: a slider in «Moderno»; in «Clásico», buttons a step down and up.
    @ViewBuilder
    private func slider(_ label: String, shown: String, value: Int, range: ClosedRange<Int>, step: Int,
                        set: @escaping (Int) -> Void) -> some View {
        if modern {
            VStack(alignment: .leading, spacing: 4) {
                HStack {
                    Text(label).foregroundStyle(theme.textStyle)
                    Spacer()
                    Text(shown).foregroundStyle(theme.secondaryStyle)
                }
                Slider(value: Binding(get: { Double(value) }, set: { set(Int(($0 / Double(step)).rounded()) * step) }),
                       in: Double(range.lowerBound)...Double(range.upperBound), step: Double(step))
                    .tint(theme.controlStrong)
                    .accessibilityLabel(label)
            }
        } else {
            HStack(spacing: theme.emLength(0.4)) {
                Text(label).font(theme.ems(0.9)).foregroundStyle(theme.textStyle)
                Spacer(minLength: 0)
                TGButton("−", label: label + " −") { set(max(range.lowerBound, value - step)) }.disabled(value <= range.lowerBound)
                Text(shown).font(theme.ems(0.9)).foregroundStyle(theme.accentFill(theme.strong))
                TGButton("+", label: label + " +") { set(min(range.upperBound, value + step)) }.disabled(value >= range.upperBound)
            }
        }
    }

    @ViewBuilder
    private func problem(_ editor: TGWallpaperEditor) -> some View {
        if let problem = editor.problem {
            Text(problem).font(modern ? theme.font(.footnote) : theme.ems(0.9)).foregroundStyle(theme.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    // MARK: Clásico

    private func classicBody(_ editor: TGWallpaperEditor) -> some View {
        TGSheet(title: store.t("Preview and edit")) {
            TGSheetScroll(maxHeight: tgWindowHeight() * 0.7) {
                VStack(alignment: .leading, spacing: theme.emLength(0.6)) {
                    preview(editor)
                    TGIncomingPreference(wallpapers: wallpapers, chat: editor.chat)
                    if editor.editableColors {
                        Text(store.t("Color")).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                        colors(editor)
                        slider(store.t("Rotation"), shown: "\(editor.rotation)°", value: editor.rotation, range: 0...315, step: 45) { value in
                            wallpapers.change { $0.rotation = value }
                        }
                    }
                    if editor.pattern { patternSettings(editor) }
                    TGComposeToggle(label: store.t("Motion"), isOn: Binding(get: { editor.motion }, set: { on in wallpapers.change { $0.motion = on } }),
                                    modern: false)
                    if editor.blurs {
                        slider(store.panelText("Dim image"), shown: "\(editor.dimming)%", value: editor.dimming,
                               range: 0...100, step: modern ? 1 : 5) { value in
                            wallpapers.change { $0.dimming = value }
                        }
                        TGComposeToggle(label: store.t("Blur"), isOn: Binding(get: { editor.blur }, set: { on in wallpapers.change { $0.blur = on } }),
                                        modern: false)
                    }
                    Text(store.t("Apply to")).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                    TGFlow(spacing: theme.emLength(0.3)) {
                        ForEach(editor.syncChoices, id: \.self) { choice in
                            TGButton(tgSyncLabel(store, choice, editor.chat), primary: editor.sync == choice) {
                                wallpapers.change { $0.sync = choice }
                            }
                            .accessibilityAddTraits(editor.sync == choice ? .isSelected : [])
                        }
                    }
                    problem(editor)
                }
                .padding(.horizontal, theme.emLength(0.4))
            }
            HStack(spacing: theme.emLength(0.4)) {
                Spacer(minLength: 0)
                if editor.busy { TGSpinner(color: theme.strong) }
                TGButton(store.t("Apply"), primary: true, action: apply).disabled(editor.busy || !valid || !silhouetteValid)
                TGButton(store.t("Cancelar")) { wallpapers.closeEditor() }.disabled(editor.busy)
                Spacer(minLength: 0)
            }
            .padding(.top, theme.emLength(0.4))
        }
    }

    // MARK: Moderno

    private func modernBody(_ editor: TGWallpaperEditor) -> some View {
        NavigationStack {
            Form {
                Section {
                    preview(editor)
                        .listRowBackground(Color.clear)
                    TGIncomingPreference(wallpapers: wallpapers, chat: editor.chat)
                        .listRowBackground(theme.text.opacity(0.06))
                }
                if editor.editableColors {
                    Section {
                        colors(editor)
                        slider(store.t("Rotation"), shown: "\(editor.rotation)°", value: editor.rotation, range: 0...315, step: 45) { value in
                            wallpapers.change { $0.rotation = value }
                        }
                    } header: {
                        Text(store.t("Color")).foregroundStyle(theme.secondaryStyle)
                    }
                    .listRowBackground(theme.text.opacity(0.06))
                }
                Section {
                    if editor.pattern { patternSettings(editor) }
                    TGComposeToggle(label: store.t("Motion"), isOn: Binding(get: { editor.motion }, set: { on in wallpapers.change { $0.motion = on } }),
                                    modern: true)
                    if editor.blurs {
                        slider(store.panelText("Dim image"), shown: "\(editor.dimming)%", value: editor.dimming,
                               range: 0...100, step: modern ? 1 : 5) { value in
                            wallpapers.change { $0.dimming = value }
                        }
                        TGComposeToggle(label: store.t("Blur"), isOn: Binding(get: { editor.blur }, set: { on in wallpapers.change { $0.blur = on } }),
                                        modern: true)
                    }
                }
                .listRowBackground(theme.text.opacity(0.06))
                Section {
                    ForEach(editor.syncChoices, id: \.self) { choice in
                        Button { wallpapers.change { $0.sync = choice } } label: {
                            HStack {
                                Text(tgSyncLabel(store, choice, editor.chat)).foregroundStyle(theme.textStyle)
                                Spacer()
                                if editor.sync == choice { Image(systemName: "checkmark").foregroundStyle(theme.controlStrongStyle) }
                            }
                        }
                        .accessibilityAddTraits(editor.sync == choice ? .isSelected : [])
                    }
                } header: {
                    Text(store.t("Apply to")).foregroundStyle(theme.secondaryStyle)
                } footer: {
                    problem(editor)
                }
                .listRowBackground(theme.text.opacity(0.06))
            }
            .font(theme.font(.body))
            .scrollContentBackground(.hidden)
            .background(theme.backgroundStyle)
            .navigationTitle(store.t("Preview and edit"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar")) { wallpapers.closeEditor() }.foregroundStyle(theme.controlStrongStyle).disabled(editor.busy)
                }
                ToolbarItem(placement: .confirmationAction) {
                    if editor.busy {
                        ProgressView().tint(theme.strong)
                    } else {
                        Button(store.t("Apply"), action: apply).bold().foregroundStyle(theme.controlStrongStyle).disabled(!valid || !silhouetteValid)
                    }
                }
            }
        }
        .presentationDetents([.large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.background)
    }
}
