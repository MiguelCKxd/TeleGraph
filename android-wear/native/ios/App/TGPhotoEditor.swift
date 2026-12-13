import SwiftUI
import ImageIO

/// Normalized gestures are replayed on export. Undo keeps commands, never copies of the bitmap.
private enum TGPhotoEdit: Sendable {
    case crop(CGRect), rotate, line([CGPoint], Int), label(CGPoint, String, Int)

    static let colors: [UIColor] = [.systemRed, .systemBlue, .systemGreen, .white, .black]

    static func decode(_ data: Data, limit: Int) -> UIImage? {
        guard let source = CGImageSourceCreateWithData(data as CFData, nil),
              let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
                kCGImageSourceCreateThumbnailFromImageAlways: true,
                kCGImageSourceCreateThumbnailWithTransform: true,
                kCGImageSourceThumbnailMaxPixelSize: limit
              ] as CFDictionary) else { return nil }
        return UIImage(cgImage: image)
    }

    static func render(_ source: UIImage, _ edits: [Self]) -> UIImage {
        var size = source.size
        var transform = CGAffineTransform.identity
        var marks: [(Self, CGSize)] = []
        for edit in edits {
            switch edit {
            case .rotate:
                let turn = CGAffineTransform(translationX: size.height, y: 0).rotated(by: .pi / 2)
                transform = transform.concatenating(turn)
                size = CGSize(width: size.height, height: size.width)
            case .crop(let box):
                transform = transform.concatenating(CGAffineTransform(translationX: -box.minX * size.width, y: -box.minY * size.height))
                size = CGSize(width: max(1, round(box.width * size.width)), height: max(1, round(box.height * size.height)))
            default: break
            }
            marks.append((edit, size))
        }
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        return UIGraphicsImageRenderer(size: size, format: format).image { renderer in
            let ctx = renderer.cgContext
            ctx.concatenate(transform)
            source.draw(at: .zero)
            var current = source.size
            for (edit, next) in marks {
                func point(_ p: CGPoint) -> CGPoint { CGPoint(x: p.x * current.width, y: p.y * current.height) }
                let unit = min(current.width, current.height)
                switch edit {
                case .rotate:
                    ctx.rotate(by: -.pi / 2)
                    ctx.translateBy(x: -current.height, y: 0)
                case .crop(let box):
                    ctx.translateBy(x: box.minX * current.width, y: box.minY * current.height)
                case .line(let points, let color):
                    let path = UIBezierPath()
                    path.lineWidth = max(1, unit / 85)
                    path.lineCapStyle = .round
                    path.lineJoinStyle = .round
                    path.move(to: point(points[0]))
                    for p in points { path.addLine(to: point(p)) }
                    colors[color].setStroke()
                    path.stroke()
                case .label(let p, let text, let color):
                    let label = text as NSString
                    let font = UIFont.boldSystemFont(ofSize: unit * 0.09)
                    let ratio = min(1, current.width * 0.96 / max(1, label.size(withAttributes: [.font: font]).width))
                    let attributes: [NSAttributedString.Key: Any] = [
                        .font: font.withSize(font.pointSize * ratio), .foregroundColor: colors[color],
                        .strokeWidth: -2, .strokeColor: color == 4 ? UIColor.white : UIColor.black
                    ]
                    let bounds = label.size(withAttributes: attributes)
                    label.draw(at: CGPoint(x: min(max(0, point(p).x - bounds.width / 2), current.width - bounds.width),
                                           y: min(max(0, point(p).y - bounds.height / 2), current.height - bounds.height)),
                               withAttributes: attributes)
                }
                current = next
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGPhotoEditor: View {
    let store: TGStore
    /// The picture to edit: a staged attachment, or (4.0.2) the original of a photo already in a chat.
    let source: URL
    /// Takes the edited PNG; true when it was used (the editor then closes).
    let apply: (URL) async -> Bool
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @State private var data: Data?
    @State private var base: UIImage?
    @State private var preview: UIImage?
    @State private var edits: [TGPhotoEdit] = []
    @State private var points: [CGPoint] = []
    @State private var tool = "Pencil"
    @State private var color = 0
    @State private var text = ""
    @State private var busy = false
    @State private var failed = false
    @FocusState private var writing: Bool

    /// A photo staged over the composer: the edit replaces it in its place.
    init(store: TGStore, photo: TGAttachment) {
        self.store = store
        source = store.client.resource("staged", ["key": photo.key])
        apply = { await store.conversation.replacePhoto(photo, file: $0) }
    }

    /// 4.0.2: any picture (a photo already sent, opened in the viewer); `apply` decides where the edit goes.
    init(store: TGStore, source: URL, apply: @escaping (URL) async -> Bool) {
        self.store = store
        self.source = source
        self.apply = apply
    }

    var body: some View {
        VStack(spacing: 10) {
            HStack {
                Button(store.t("Cancelar")) { dismiss() }
                Spacer()
                Button { commit(nil) } label: { Image(systemName: "arrow.uturn.backward").frame(width: 44, height: 44) }
                    .accessibilityLabel(store.t("Undo")).disabled(edits.isEmpty)
                Spacer()
                Button(store.t("Save")) { save() }.bold().disabled(edits.isEmpty)
            }
            if failed { Text(store.t("Error")).foregroundStyle(theme.danger) }
            if let preview { canvas(preview) }
            else { Spacer(); if !failed { ProgressView() }; Spacer() }
            if tool == "Text" {
                TextField(store.t("Text"), text: $text).textFieldStyle(.roundedBorder)
                    .focused($writing).onSubmit { writing = false }
                Text(store.t("Choose Text, then click the image to place it. Undo removes the last edit."))
                    .font(.caption).foregroundStyle(theme.secondary)
            }
            if tool != "Free crop" && !writing {
                HStack {
                    ForEach(0..<5, id: \.self) { index in
                        Button { color = index } label: {
                            Circle().fill(Color(uiColor: TGPhotoEdit.colors[index])).frame(width: 26, height: 26)
                                .overlay(Circle().stroke(theme.muted))
                                .padding(4).overlay(Circle().stroke(index == color ? theme.strong : .clear, lineWidth: 2))
                                .frame(width: 44, height: 44)
                        }
                        .accessibilityLabel(index < 3 ? store.t(["Red", "Blue", "Green"][index]) : (index == 3 ? "⚪" : "⚫"))
                        .accessibilityAddTraits(index == color ? .isSelected : [])
                    }
                }
            }
            HStack(spacing: 0) {
                ForEach([("Free crop", "crop"), ("Rotate", "rotate.right"), ("Pencil", "pencil"), ("Text", "textformat")], id: \.0) { name, icon in
                    Button {
                        writing = name == "Text"
                        if name == "Rotate" { commit(.rotate) } else { tool = name }
                    } label: {
                        VStack { Image(systemName: icon); Text(store.t(name)).font(.caption) }
                            .frame(maxWidth: .infinity, minHeight: 52)
                            .background(name == tool ? theme.selected : Color.clear, in: RoundedRectangle(cornerRadius: 12))
                    }
                    .accessibilityAddTraits(name == tool ? .isSelected : [])
                }
            }
        }
        .padding(.horizontal, 14).tint(theme.controlStrong)
        .background(theme.background.ignoresSafeArea())
        .preferredColorScheme(theme.dark ? .dark : .light)
        .disabled(busy).overlay { if busy { ProgressView() } }
        .interactiveDismissDisabled(busy)
        .task {
            guard let (bytes, response) = try? await URLSession.shared.data(from: source),
                  (response as? HTTPURLResponse).map({ (200..<300).contains($0.statusCode) }) ?? true,
                  let image = await Task.detached(operation: { TGPhotoEdit.decode(bytes, limit: 1280) }).value else {
                failed = true
                return
            }
            data = bytes
            base = image
            preview = image
        }
    }

    private func canvas(_ image: UIImage) -> some View {
        Image(uiImage: image).resizable().scaledToFit()
            .overlay {
                GeometryReader { proxy in
                    let size = proxy.size
                    Canvas { ctx, _ in
                        let path = points.map { CGPoint(x: $0.x * size.width, y: $0.y * size.height) }
                        guard let first = path.first, let last = path.last else { return }
                        if tool == "Free crop" {
                            let box = CGRect(x: first.x, y: first.y, width: last.x - first.x, height: last.y - first.y).standardized
                            ctx.fill(Path(box), with: .color(.white.opacity(0.25)))
                            ctx.stroke(Path(box), with: .color(.white), lineWidth: 2)
                        } else if tool == "Pencil" {
                            var stroke = Path()
                            stroke.addLines(path)
                            ctx.stroke(stroke, with: .color(Color(uiColor: TGPhotoEdit.colors[color])), lineWidth: min(size.width, size.height) / 85)
                        }
                    }
                    .contentShape(Rectangle())
                    .gesture(DragGesture(minimumDistance: 0).onChanged { drag in
                        guard size.width > 0, size.height > 0 else { return }
                        points.append(CGPoint(x: min(1, max(0, drag.location.x / size.width)),
                                              y: min(1, max(0, drag.location.y / size.height))))
                    }.onEnded { _ in
                        defer { points = [] }
                        guard let first = points.first, let last = points.last else { return }
                        if tool == "Free crop" {
                            let box = CGRect(x: first.x, y: first.y, width: last.x - first.x, height: last.y - first.y).standardized
                            if box.width * image.size.width >= 8 && box.height * image.size.height >= 8 { commit(.crop(box)) }
                        } else if tool == "Text" {
                            writing = false
                            if !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty { commit(.label(last, text, color)); text = "" }
                        } else { commit(.line(points, color)) }
                    })
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    private func commit(_ edit: TGPhotoEdit?) {
        guard let base else { return }
        if let edit { edits.append(edit) } else { _ = edits.popLast() }
        preview = TGPhotoEdit.render(base, edits)
    }

    private func save() {
        guard let data, !busy else { return }
        busy = true
        let edits = edits
        Task {
            defer { busy = false }
            let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".png")
            defer { try? FileManager.default.removeItem(at: url) }
            let written = await Task.detached {
                guard let image = TGPhotoEdit.decode(data, limit: 4096),
                      let bytes = TGPhotoEdit.render(image, edits).pngData() else { return false }
                return (try? bytes.write(to: url)) != nil
            }.value
            if written, await apply(url) { dismiss() }
            else { failed = true }
        }
    }
}
