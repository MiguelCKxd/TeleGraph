import SwiftUI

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
    @Environment(\.tgTheme) private var theme
    @State private var failed = false

    private var sticker: Bool { message.kind == "sticker" }
    private var video: Bool { message.kind == "video" || message.kind == "round" }
    private var ratio: CGFloat {
        guard message.width > 0, message.height > 0 else { return sticker ? 1 : 4 / 3 }
        return min(4, max(0.25, CGFloat(message.width) / CGFloat(message.height)))
    }

    var body: some View {
        if !store.inlineMedia && !sticker, let label = message.mediaLabel {
            placeholder(label)
        } else if failed {
            Text("[" + (message.filename ?? message.kind ?? "") + "]").font(theme.ems(0.85)).foregroundStyle(ink)
        } else {
            // 4.0.2: an edited message may carry another photo (replaced in place): its address changes with the edit.
            var query = ["peer": String(peer), "id": String(message.id), "thumb": "1"]
            let _ = message.editedAt.map { query["v"] = String(Int64($0)) }
            let url = store.client.resource("/media", query)
            AsyncImage(url: url, transaction: Transaction(animation: theme.reduceMotion ? nil : .easeOut(duration: 0.15))) { phase in
                switch phase {
                case .success(let image): image.resizable().scaledToFill()
                case .failure: Color.clear.onAppear { failed = true }
                default: sticker ? Color.clear : fill
                }
            }
            .aspectRatio(ratio, contentMode: .fit)
            .frame(maxWidth: side * min(1, ratio))
            .clipShape(sticker ? AnyShape(Rectangle()) : shape)
            .overlay { if let border, !sticker { shape.stroke(border, lineWidth: 1) } }
            .overlay {
                if video {
                    if modern {
                        Image(systemName: "play.fill").font(.title2).foregroundStyle(.white)
                            .frame(width: 48, height: 48).background(.black.opacity(0.45), in: Circle())
                    } else {
                        Text("▶").font(theme.ems(2)).foregroundStyle(.white).shadow(radius: 3)
                    }
                }
            }
            .accessibilityLabel(store.t(message.mediaLabel ?? "Foto"))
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
