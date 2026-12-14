import SwiftUI

/// The previews already read (/media?thumb=1 and the like), the last few by address: a row that comes back into
/// view, a chat opened again or a lifted message draws its picture at once instead of loading it and fading in.
@MainActor
enum TGThumbnails {
    private static let cache: NSCache<NSURL, UIImage> = {
        let images = NSCache<NSURL, UIImage>()
        images.countLimit = 150
        images.totalCostLimit = 48 * 1024 * 1024
        return images
    }()

    /// The proportions of the pictures read, kept after the pictures themselves have gone from the cache: a
    /// placeholder takes the picture's box before it comes again.
    private static var ratios: [URL: CGFloat] = [:]

    static func cached(_ url: URL) -> UIImage? { cache.object(forKey: url as NSURL) }

    static func ratio(_ url: URL) -> CGFloat? { ratios[url] }

    static func keep(_ image: UIImage, for url: URL) {
        cache.setObject(image, forKey: url as NSURL, cost: image.cgImage.map { $0.bytesPerRow * $0.height } ?? 0)
        if image.size.width > 0, image.size.height > 0 {
            if ratios.count > 2000 { ratios.removeAll(keepingCapacity: true) }
            ratios[url] = image.size.width / image.size.height
        }
    }

    /// The picture at `url`, from the cache or the local server (then kept).
    static func load(_ url: URL) async -> UIImage? {
        if let known = cached(url) { return known }
        guard let image = await fetch(url) else { return nil }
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

/// A message's photo, video or sticker preview (/media?thumb=1), as the web's mediaNode(): it takes
/// its final size before it arrives (the core sends the proportions, clamped to 1:4…4:1, app.css
/// `img.sized`), a video shows «▶» over it, and a picture that cannot load says «[name]».
/// With «Show media in the chat» or «Photo previews» off it is the web's placeholder, «▣ Foto».
@available(iOS 17.0, *)
struct TGMediaPreview: View {
    @ObservedObject var store: TGStore
    let peer: Int64
    let message: TGMessage
    /// The longest side: 22em for photos and videos, 9em for stickers (app.css .msg .media).
    var side: CGFloat
    var shape: AnyShape = AnyShape(Rectangle())
    var border: Color?
    var fill: Color
    var ink: Color
    var modern = false
    /// 4.3: a tile of an album, cropped to this size instead of keeping the picture's proportions.
    var tile: CGSize?
    @Environment(\.tgTheme) private var theme
    @State private var loaded: (url: URL, image: UIImage?)?
    // Reuse a visible thumbnail when its message is lifted. A weak value keeps neither
    // old media nor a second copy of a large album after the row has gone away.
    private static let visible = NSMapTable<NSURL, UIImage>.strongToWeakObjects()

    private var sticker: Bool { message.kind == "sticker" }
    private var video: Bool { message.kind == "video" || message.kind == "round" }
    private var ratio: CGFloat {
        guard message.width > 0, message.height > 0 else { return sticker ? 1 : 4 / 3 }
        return min(4, max(0.25, CGFloat(message.width) / CGFloat(message.height)))
    }

    var body: some View {
        if !store.inlineMedia && !sticker, let label = message.mediaLabel {
            placeholder(label)
        } else {
            // 4.0.2: an edited message may carry another photo (replaced in place): its address changes with the edit.
            var query = ["peer": String(peer), "id": String(message.id), "thumb": "1"]
            let _ = message.editedAt.map { query["v"] = String(Int64($0)) }
            let client = store.account.map { store.client.bound(to: $0) } ?? store.client
            let url = client.resource("/media", query)
            let thumbnail = loaded?.url == url ? loaded?.image
                : TGThumbnails.cached(url) ?? Self.visible.object(forKey: url as NSURL)
            let failed = loaded?.url == url && loaded?.image == nil
            // The placeholder owns the layout in every state, even on a failed
            // download. A replacement gets a new task and can recover in place.
            (sticker ? Color.clear : fill)
                .modifier(TGMediaFrame(ratio: ratio, side: side, tile: tile))
                .overlay {
                    if sticker, let id = message.stickerID {
                        TGStickerFrames(url: store.animationURL(id: id), size: 192) { frame in
                            if let image = frame ?? thumbnail {
                                Image(uiImage: image).resizable().scaledToFit()
                            } else if failed {
                                Text(store.t("Media unavailable.")).foregroundStyle(ink)
                            }
                        }
                    } else if failed {
                        Text("[" + (message.filename ?? message.kind ?? "") + "]")
                            .font(theme.ems(0.85)).foregroundStyle(ink).lineLimit(3)
                    } else if let image = thumbnail {
                        Image(uiImage: image).resizable().scaledToFill()
                    }
                }
            .clipShape(sticker ? AnyShape(Rectangle()) : shape)
            .overlay { if let border, !sticker { shape.stroke(border, lineWidth: 1) } }
            .overlay {
                if video && !failed {
                    if modern {
                        Image(systemName: "play.fill").font(.title2).foregroundStyle(.white)
                            .frame(width: 48, height: 48).background(.black.opacity(0.45), in: Circle())
                    } else {
                        Text("▶").font(theme.ems(2)).foregroundStyle(.white).shadow(radius: 3)
                    }
                }
            }
            .accessibilityLabel(store.t(sticker ? "Stickers" : (message.mediaLabel ?? "Foto")))
            .task(id: url) {
                guard loaded?.url != url || loaded?.image == nil else { return }
                // Already read: drawn as it is, without the fade of a picture that has just arrived.
                if let thumbnail { loaded = (url, thumbnail); return }
                let image = await TGThumbnails.fetch(url)
                guard !Task.isCancelled else { return }
                if let image {
                    Self.visible.setObject(image, forKey: url as NSURL)
                    TGThumbnails.keep(image, for: url)
                }
                withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.15)) { loaded = (url, image) }
            }
        }
    }

    @ViewBuilder private func placeholder(_ label: String) -> some View {
        if modern {
            Label(store.t(label), systemImage: label == "Vídeo" ? "play.rectangle" : "photo")
                .font(theme.font(.footnote)).foregroundStyle(ink)
        } else {
            Text((label == "Vídeo" ? "▶ " : "▣ ") + store.t(label)).font(theme.ems(0.85)).foregroundStyle(ink)
        }
    }
}


/// The preview's size: its own proportions up to `side`, or exactly an album tile's.
private struct TGMediaFrame: ViewModifier {
    let ratio: CGFloat
    let side: CGFloat
    let tile: CGSize?

    func body(content: Content) -> some View {
        if let tile {
            content.frame(width: tile.width, height: tile.height).clipped()
        } else {
            content.aspectRatio(ratio, contentMode: .fit).frame(maxWidth: side * min(1, ratio))
        }
    }
}
