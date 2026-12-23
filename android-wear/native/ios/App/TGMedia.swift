import Combine
import ImageIO
import SwiftUI

/// A preview, message, reply and viewer can request the same image simultaneously.
/// A disappearing row releases only its own interest. Cancel the transfer as soon
/// as the last consumer leaves, including a fast fling past many thumbnails.
@MainActor
final class TGImageRequests<Key: Hashable & Sendable, Value: Sendable> {
    private struct Transfer {
        let task: Task<Value?, Never>
        var readers: Set<UUID>
    }
    private var running: [Key: Transfer] = [:]

    func value(for key: Key, load: @escaping @Sendable () async -> Value?) async -> Value? {
        guard !Task.isCancelled else { return nil }
        let reader = UUID()
        let task: Task<Value?, Never>
        if let existing = running[key]?.task {
            running[key]?.readers.insert(reader)
            task = existing
        } else {
            task = Task.detached(priority: .userInitiated, operation: load)
            running[key] = Transfer(task: task, readers: [reader])
        }
        defer { release(reader, for: key) }
        return await withTaskCancellationHandler {
            let value = await task.value
            return Task.isCancelled ? nil : value
        } onCancel: {
            Task { @MainActor in self.release(reader, for: key) }
        }
    }

    private func release(_ reader: UUID, for key: Key) {
        // A cancelled reader can finish after a replacement request started.
        guard running[key]?.readers.remove(reader) != nil,
              running[key]?.readers.isEmpty == true else { return }
        running.removeValue(forKey: key)?.task.cancel()
    }
}

/// The previews already read (/media?thumb=1 and the like), the last few by address: a row that comes back into
/// view, a chat opened again or a lifted message draws its picture at once instead of loading it and fading in.
@MainActor
enum TGThumbnails {
    private static let previews = TGImageRequests<URL, UIImage>()
    private struct DetailKey: Hashable, Sendable {
        let url: URL
        let pixels: Int
    }
    private final class Detail {
        let image: UIImage
        let pixels: Int
        init(_ image: UIImage, pixels: Int) { self.image = image; self.pixels = pixels }
    }
    private static let details = TGImageRequests<DetailKey, UIImage>()

    private static let cache: NSCache<NSURL, UIImage> = {
        let images = NSCache<NSURL, UIImage>()
        images.countLimit = 150
        images.totalCostLimit = 48 * 1024 * 1024
        return images
    }()

    /// 5.1: the sharp copies of the photos drawn large (TGMediaPreview), apart so they do not push the small
    /// previews out. Both are emptied when the system runs short of memory: nothing let them go before.
    private static let sharp: NSCache<NSURL, Detail> = {
        let images = NSCache<NSURL, Detail>()
        images.countLimit = 40
        images.totalCostLimit = 64 * 1024 * 1024
        NotificationCenter.default.addObserver(forName: UIApplication.didReceiveMemoryWarningNotification,
                                               object: nil, queue: .main) { _ in
            MainActor.assumeIsolated {
                TGThumbnails.sharp.removeAllObjects()
                TGThumbnails.cache.removeAllObjects()
            }
        }
        return images
    }()

    private static func cost(_ image: UIImage) -> Int { image.cgImage.map { $0.bytesPerRow * $0.height } ?? 0 }

    static func sharpCached(_ url: URL, pixels: Int = 0) -> UIImage? {
        guard let entry = sharp.object(forKey: url as NSURL), entry.pixels >= pixels else { return nil }
        return entry.image
    }

    /// Keep a single best rendition per URL. Remember the requested limit even
    /// for small originals. A slower 1x decode must never replace a 2x result.
    static func sharp(_ url: URL, pixels: Int) async -> UIImage? {
        guard !Task.isCancelled else { return nil }
        if let known = sharpCached(url, pixels: pixels) { return known }
        let key = DetailKey(url: url, pixels: pixels)
        guard let image = await details.value(for: key, load: { await fetch(url, pixels: pixels) }),
              !Task.isCancelled else { return nil }
        if let better = sharpCached(url, pixels: pixels) { return better }
        sharp.setObject(Detail(image, pixels: pixels), forKey: url as NSURL, cost: cost(image))
        return image
    }

    nonisolated static func fetch(_ url: URL, pixels: Int) async -> UIImage? {
        guard let (data, response) = try? await URLSession.shared.data(from: url),
              (response as? HTTPURLResponse)?.statusCode == 200, !Task.isCancelled,
              let source = CGImageSourceCreateWithData(data as CFData, nil) else { return nil }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceShouldCacheImmediately: true,
            kCGImageSourceThumbnailMaxPixelSize: max(64, pixels),
        ]
        guard let picture = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else { return nil }
        return UIImage(cgImage: picture)
    }

    /// The proportions of the pictures read, kept after the pictures themselves have gone from the cache: a
    /// placeholder takes the picture's box before it comes again.
    private static var ratios: [URL: CGFloat] = [:]

    static func cached(_ url: URL) -> UIImage? { cache.object(forKey: url as NSURL) }

    static func ratio(_ url: URL) -> CGFloat? { ratios[url] }

    static func keep(_ image: UIImage, for url: URL) {
        cache.setObject(image, forKey: url as NSURL, cost: cost(image))
        if image.size.width > 0, image.size.height > 0 {
            if ratios.count > 2000 { ratios.removeAll(keepingCapacity: true) }
            ratios[url] = image.size.width / image.size.height
        }
    }

    /// The picture at `url`, from the cache or the local server (then kept).
    static func load(_ url: URL) async -> UIImage? {
        if let known = cached(url) { return known }
        guard let image = await previews.value(for: url, load: { await fetch(url) }) else { return nil }
        keep(image, for: url)
        return image
    }

    nonisolated static func fetch(_ url: URL) async -> UIImage? {
        guard let (data, response) = try? await URLSession.shared.data(from: url),
              (response as? HTTPURLResponse)?.statusCode == 200, !Task.isCancelled,
              let image = UIImage(data: data) else { return nil }
        return await image.byPreparingForDisplay() ?? image
    }
}

/// A picture from the local server: drawn in the first frame when it was read before (TGThumbnails), else
/// once it comes, without a fade (as the AsyncImage it replaces).
struct TGCachedPicture<Content: View>: View {
    let url: URL
    @ViewBuilder let content: (UIImage?) -> Content
    @State private var loaded: (url: URL, image: UIImage)?

    var body: some View {
        content(loaded?.url == url ? loaded?.image : TGThumbnails.cached(url))
            .task(id: url) {
                guard loaded?.url != url, let image = await TGThumbnails.load(url), !Task.isCancelled else { return }
                loaded = (url, image)
            }
    }
}

@available(iOS 17.0, *)
extension TGMessage {
    var photoFitsAlone: Bool {
        body.isEmpty && replyTo == nil && forwarded == nil && keyboard.isEmpty && reactions.isEmpty
            && comments == nil && albumItems.isEmpty && viaBot == nil && postAuthor == nil
    }
}

/// A message's photo, video or sticker preview (/media?thumb=1), as the web's mediaNode(): it takes
/// its final size before it arrives (the core sends the proportions, clamped to 1:4…4:1, app.css
/// `img.sized`), a video shows «▶» over it, and a picture that cannot load says «[name]».
/// With «Show media in the chat» or «Photo previews» off it is the web's placeholder, «▣ Foto».
@available(iOS 17.0, *)
struct TGMediaPreview: View {
    /// 5.1: not observed (TGRowLook): a toast, the busy mark or the connection redrew every picture in the chat.
    let store: TGStore
    let peer: Int64
    let message: TGMessage
    /// The longest side: 22em for photos and videos, 9em for stickers (app.css .msg .media).
    var side: CGFloat
    var shape: AnyShape = AnyShape(Rectangle())
    var border: Color?
    var fill: Color
    var ink: Color
    var modern = false
    /// 4.3: a tile of an album, cropped to the size its grid gives it instead of keeping the picture's proportions.
    var tiled = false
    /// A preview of exactly this size (a reply's small square), cropped.
    var tile: CGSize?
    var look = TGRowLook()
    @Environment(\.tgTheme) private var theme
    @Environment(\.displayScale) private var scale
    @Environment(\.tgViewerZoom) private var zoom
    @Environment(\.tgMenuPreview) private var menuPreview
    @State private var loaded: (url: URL, image: UIImage?)?
    private struct DetailAttempt: Equatable {
        let url: URL
        let pixels: Int
        let attempt: Int
    }
    @State private var sharp: (url: URL, pixels: Int, image: UIImage)?
    /// 5.1: a failed preview is asked for again by a tap (and when the connection comes back).
    @State private var attempt = 0
    // Reuse a visible thumbnail when its message is lifted. A weak value keeps neither
    // old media nor a second copy of a large album after the row has gone away.
    private static let visible = NSMapTable<NSURL, UIImage>.strongToWeakObjects()

    /// 5.1: the address of a message's preview as the chat reads it (bound to the account, with the edit's version).
    /// The viewer asks for the same one, so it opens on the picture the chat already holds instead of on black.
    @MainActor static func thumbnail(_ store: TGStore, peer: Int64, message: TGMessage) -> URL {
        // 4.0.2: an edited message may carry another photo (replaced in place): its address changes with the edit.
        var query = ["peer": String(peer), "id": String(message.id), "thumb": "1"]
        if let edited = message.editedAt { query["v"] = String(Int64(edited)) }
        let client = store.account.map { store.client.bound(to: $0) } ?? store.client
        return client.resource("/media", query)
    }

    /// A preview the chat has drawn, from memory: nil when it was never read or has been let go.
    @MainActor static func remembered(_ url: URL) -> UIImage? {
        TGThumbnails.cached(url) ?? visible.object(forKey: url as NSURL)
    }

    /// «0:07», «12:40» or «1:02:03».
    static func clock(_ seconds: Int) -> String {
        let value = max(0, seconds)
        return value >= 3600 ? String(format: "%d:%02d:%02d", value / 3600, value / 60 % 60, value % 60)
            : String(format: "%d:%02d", value / 60, value % 60)
    }

    /// 5.1: the address of a photo's display copy (1280 pixels or more, the one the viewer opens with).
    @MainActor static func display(_ store: TGStore, peer: Int64, message: TGMessage) -> URL {
        var query = ["peer": String(peer), "id": String(message.id), "thumb": "0", "quality": "display"]
        if let edited = message.editedAt { query["v"] = String(Int64(edited)) }
        let client = store.account.map { store.client.bound(to: $0) } ?? store.client
        return client.resource("/media", query)
    }

    @Environment(\.horizontalSizeClass) private var widthClass
    @State private var replay = 0
    private var sticker: Bool { message.kind == "sticker" }
    private var video: Bool { message.kind == "video" || message.kind == "round" }
    private var gif: Bool { message.kind == "gif" }

    /// 5.1: a picture of unknown size takes the proportions it had when it was last read (TGThumbnails keeps them)
    /// instead of staying cropped to 4:3.
    private func ratio(_ url: URL) -> CGFloat {
        if message.width > 0, message.height > 0 {
            return min(4, max(0.25, CGFloat(message.width) / CGFloat(message.height)))
        }
        if !sticker, let known = TGThumbnails.ratio(url) { return min(4, max(0.25, known)) }
        return sticker ? 1 : 4 / 3
    }

    /// 5.1: a sticker is decoded for its box at this screen's scale (192 px was blurry in a 150-point box).
    private var stickerPixels: Int { side * scale > 192 ? 256 : 192 }

    /// 5.1: how many pixels a photo is drawn at, when its 320-pixel preview would be blurry there (a 280-point photo
    /// is 840 pixels on a 3× screen): nil for the small ones (a reply's square, a small album tile).
    private func sharpPixels(_ url: URL) -> Int? {
        // 5.1: the core calls a photo «image» (media_kind): with «photo» only, no photo ever asked for its sharp copy.
        guard !menuPreview, message.kind == "image" || message.kind == "photo", tile == nil else { return nil }
        let r = ratio(url)
        let longest = tiled ? side : max(widthClass == .regular ? 440 : 380, side * min(1, r) / r)
        let pixels = Int((longest * scale).rounded(.up))
        return pixels > 420 ? min(2048, (pixels + 127) / 128 * 128) : nil
    }

    /// What the preview is, for the placeholder and VoiceOver: a GIF is not a «Foto».
    private var kindLabel: String? { gif ? "GIF" : message.mediaLabel }

    /// 5.1: a sticker is read as its emoji (it was «Stickers» for every one).
    private var stickerLabel: String {
        message.text.first { $0.unicodeScalars.contains { $0.properties.isEmojiPresentation } }.map(String.init)
            ?? store.t("Stickers")
    }

    /// A video's length or «GIF» in the corner, as Telegram: a GIF looked like a still photo and a video gave no length.
    private var badge: String? {
        guard side >= 100 || tiled else { return nil }
        if gif { return "GIF" }
        guard video, let seconds = message.duration, seconds > 0 else { return nil }
        return Self.clock(seconds)
    }

    var body: some View {
        if !store.inlineMedia && !sticker, let label = kindLabel {
            placeholder(label)
        } else {
            let url = Self.thumbnail(store, peer: peer, message: message)
            let thumbnail = loaded?.url == url ? loaded?.image : Self.remembered(url)
            let failed = loaded?.url == url && loaded?.image == nil
            let detail = sharpPixels(url).map {
                DetailAttempt(url: Self.display(store, peer: peer, message: message), pixels: $0, attempt: attempt)
            }
            let detailed = detail.flatMap { target in
                sharp?.url == target.url ? sharp?.image : TGThumbnails.sharpCached(target.url)
            }
            // The placeholder owns the layout in every state, even on a failed
            // download. A replacement gets a new task and can recover in place.
            let box = (sticker ? Color.clear : fill)
                .overlay {
                    if sticker, let id = message.stickerID {
                        TGStickerFrames(url: store.animationURL(id: id), size: stickerPixels, replay: message.stickerEffect ? replay : nil) { frame in
                            if let image = frame ?? thumbnail {
                                Image(uiImage: image).resizable().scaledToFit()
                            } else if failed {
                                Text(store.t("Media unavailable.")).foregroundStyle(ink)
                            }
                        }
                    } else if failed {
                        // 5.1: a picture that did not come can be asked for again (it only came back with its row).
                        Button { attempt += 1 } label: {
                            VStack(spacing: 4) {
                                Image(systemName: "arrow.clockwise").font(.title3.weight(.semibold))
                                Text("[" + (message.filename ?? message.kind ?? "") + "]")
                                    .font(theme.ems(0.85)).lineLimit(2)
                            }
                            .foregroundStyle(ink).frame(maxWidth: .infinity, maxHeight: .infinity).contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel(store.t("Retry"))
                    } else if let image = thumbnail {
                        if tiled || tile != nil {
                            Image(uiImage: detailed ?? image).resizable().scaledToFill()
                        } else {
                            fitted(image, detailed: detailed, ratio: ratio(url))
                        }
                    } else {
                        // 5.1: while it comes, a spinner instead of an empty box.
                        ProgressView().tint(ink).opacity(0.7)
                    }
                }
            Group {
                // 5.1: exactly the picture's box, never wider than the bubble offers (a fixed width ran off small
                // screens); an album's tile fills the size its grid gives it.
                if let tile { box.frame(width: tile.width, height: tile.height) }
                else if tiled { box }
                else {
                    let r = ratio(url)
                    let limit: CGFloat = video ? (r >= 1 ? 250 : 360) : widthClass == .regular ? 440 : 380
                    TGMediaBox(ratio: r, side: sticker ? side : widthClass == .regular ? 440 : 300,
                               tallest: sticker ? Self.tallest : limit, sticker: sticker,
                               shrink: message.photoFitsAlone) { box }
                }
            }
            .clipShape(sticker ? AnyShape(Rectangle()) : shape)
            .overlay {
                if message.stickerEffect, let id = message.stickerID {
                    TGMessageEffect(store: store, sticker: id, out: message.out, replay: replay)
                }
            }
            .simultaneousGesture(TapGesture().onEnded { replay &+= 1 }, including: message.stickerEffect ? .all : .subviews)
            // 5.1: the viewer grows out of this picture and goes back into it (not a reply's square, a sticker or the
            // copy the message menu lifts, which would be a second tile for the same message).
            .tgViewerZoomSource(message.id, tile == nil && !sticker && !menuPreview ? zoom : nil)
            // 5.1: a cropped picture spilt past its frame for touches: a tap just beside the photo opened the viewer.
            .contentShape(sticker ? AnyShape(Rectangle()) : shape)
            .overlay { if let border, !sticker { shape.stroke(border, lineWidth: 1) } }
            .overlay {
                if (video || gif) && !failed && !(gif && badge != nil) {
                    if modern {
                        Image(systemName: "play.fill").font(.title2).foregroundStyle(.white)
                            .frame(width: 48, height: 48).background(.black.opacity(0.45), in: Circle())
                    } else {
                        Text("▶").font(theme.ems(2)).foregroundStyle(.white).shadow(radius: 3)
                    }
                }
            }
            .overlay(alignment: .topLeading) {
                if let badge, !failed {
                    Text(badge)
                        .font(modern ? .caption2.weight(.semibold) : theme.ems(0.72, bold: true)).monospacedDigit()
                        .foregroundStyle(.white).lineLimit(1).fixedSize()
                        .padding(.horizontal, 6).padding(.vertical, 2)
                        .background(.black.opacity(0.5), in: modern ? AnyShape(Capsule()) : AnyShape(Rectangle()))
                        .padding(6)
                        .allowsHitTesting(false)
                        .accessibilityHidden(true)
                }
            }
            .accessibilityLabel(sticker ? stickerLabel : store.t(kindLabel ?? "Foto") + (badge.map { gif ? "" : ", " + $0 } ?? ""))
            .task(id: Attempt(url: url, attempt: attempt)) {
                guard loaded?.url != url || loaded?.image == nil else { return }
                // Already read: drawn as it is, without the fade of a picture that has just arrived.
                if let thumbnail { loaded = (url, thumbnail); return }
                let image = await TGThumbnails.load(url)
                guard !Task.isCancelled else { return }
                if let image { Self.visible.setObject(image, forKey: url as NSURL) }
                withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.15)) { loaded = (url, image) }
            }
            .task(id: detail) {
                guard let detail, !Task.isCancelled else { return }
                let large = detail.url, pixels = detail.pixels
                if let sharp, sharp.url == large, sharp.pixels >= pixels { return }
                if let image = TGThumbnails.sharpCached(large, pixels: pixels) {
                    sharp = (large, pixels, image)
                    return
                }
                do { try await Task.sleep(for: .milliseconds(150)) } catch { return }
                guard let image = await TGThumbnails.sharp(large, pixels: pixels), !Task.isCancelled else { return }
                withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { sharp = (large, pixels, image) }
            }
            .onReceive(store.$connection.removeDuplicates().dropFirst()) { now in
                guard now == "online" else { return }
                if failed || detail.map({ sharp?.url != $0.url || (sharp?.pixels ?? 0) < $0.pixels }) == true {
                    attempt &+= 1
                }
            }
        }
    }

    /// Fit a single image within the final bubble width. Fill only a small rounding
    /// difference. A tall screenshot keeps every line with a blurred extension on both sides.
    private func fitted(_ image: UIImage, detailed: UIImage?, ratio: CGFloat) -> some View {
        GeometryReader { area in
            let size = area.size
            let over = max(size.width / ratio - size.height, size.height * ratio - size.width)
            let mode: ContentMode = over > 4 ? .fit : .fill
            ZStack {
                if over > 4 {
                    Image(uiImage: image).resizable().scaledToFill()
                        .frame(width: size.width, height: size.height).clipped()
                        .blur(radius: 13, opaque: true)
                }
                Image(uiImage: image).resizable().aspectRatio(contentMode: mode)
                    .frame(width: size.width, height: size.height)
                if let detailed {
                    Image(uiImage: detailed).resizable().aspectRatio(contentMode: mode)
                        .frame(width: size.width, height: size.height).transition(.opacity)
                }
            }.clipped()
        }
    }

    private struct Attempt: Equatable { let url: URL; let attempt: Int }

    /// 5.1: 60% of the screen's height, the most a picture takes.
    @MainActor private static var tallest: CGFloat {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        let scene = scenes.first { $0.activationState == .foregroundActive } ?? scenes.first
        return (scene?.screen.bounds.height ?? 1000) * 0.6
    }

    @ViewBuilder private func placeholder(_ label: String) -> some View {
        let moving = label == "Vídeo" || label == "GIF"
        if modern {
            Label(store.t(label), systemImage: moving ? "play.rectangle" : "photo")
                .font(theme.font(.footnote)).foregroundStyle(ink)
        } else {
            Text((moving ? "▶ " : "▣ ") + store.t(label)).font(theme.ems(0.85)).foregroundStyle(ink)
        }
    }
}

/// 5.1: the preview's box: its own proportions, `side` at most on its longest side and never wider than what its
/// bubble offers. The picture gets exactly this box (`.aspectRatio` with `.frame(maxWidth:)` could leave room
/// around it that still took touches, and a fixed width ran off the screen).
@available(iOS 17.0, *)
private struct TGMediaBox: Layout {
    let ratio: CGFloat
    let side: CGFloat
    var tallest: CGFloat = .infinity
    var sticker = false
    var shrink = false

    private func size(_ proposal: ProposedViewSize) -> CGSize {
        let proposed = proposal.width.flatMap { $0.isFinite ? max(0, $0) : nil }
        if !sticker {
            // Telegram's compact/regular image limits, in points, before the 2 pt bubble insets.
            let suggested = shrink ? min(side, max(170, tallest * ratio)) : side
            let width = min(proposed ?? suggested, suggested)
            let height = min(max(74, width / ratio), tallest)
            return CGSize(width: width, height: height)
        }
        var width = side * min(1, ratio)
        if let offered = proposal.width, offered.isFinite { width = min(width, max(0, offered)) }
        // 5.1: never taller than most of the screen (a tall photo in Clásico was taller than an iPhone SE in
        // landscape): the picture is cropped to fill the box, as Telegram does.
        return CGSize(width: width, height: min(width / ratio, max(160, tallest)))
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize { size(proposal) }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        for view in subviews { view.place(at: bounds.origin, proposal: ProposedViewSize(bounds.size)) }
    }
}
