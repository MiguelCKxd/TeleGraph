// 4.3. A sticker shares the photo editor's filters and editable marks, but has
// its own square, alpha mask and destination. Nothing is staged as a photo.
import SwiftUI
import Vision

@available(iOS 17.0, *)
struct TGStickerRequest: Identifiable {
    let id: Int64
    let peer: Int64
    let account: String
    let thread: Int64?
    let topic: Int64?
    let source: URL?
    let localPhoto: Data?

    /// The keyboard's Create button hands the editor only the selected image, in memory.
    /// No message or staged attachment is created until the user finishes the editor.
    @MainActor init?(store: TGStore, photo: Data) {
        guard !store.locked, let account = store.account, account == store.conversation.account,
              let peer = store.conversation.peer, store.conversation.composesAttachments else { return nil }
        self.id = 0
        self.peer = peer
        self.account = account
        self.thread = store.conversation.threadRoot
        self.topic = store.conversation.topic?.id
        source = nil
        localPhoto = photo
    }

    @MainActor init?(store: TGStore, chat: TGChat, message: TGMessage) {
        let photo = message.albumItems.isEmpty ? message : message.albumItems.first { $0.id == TGAlbumTile.pressed }
        guard let photo, photo.kind == "image", chat.forwards([photo]), !store.locked,
              let account = store.account, account == store.conversation.account,
              chat.id == store.conversation.peer else { return nil }
        localPhoto = nil
        self.id = photo.id
        self.peer = chat.id
        self.account = account
        self.thread = store.conversation.threadRoot
        self.topic = store.conversation.topic?.id
        var query = ["peer": String(chat.id), "id": String(photo.id), "thumb": "0"]
        if let edited = photo.editedAt { query["v"] = String(Int64(edited)) }
        source = store.client.bound(to: account).resource("/media", query)
    }

    @MainActor func current(_ store: TGStore) -> Bool {
        !store.locked && account == store.account && account == store.conversation.account
            && peer == store.conversation.peer && thread == store.conversation.threadRoot
            && topic == store.conversation.topic?.id
    }
}

/// All positions in the editor are fractions of the square. A mask stroke is
/// stored in source pixels, so moving the photo afterwards also moves its mask.
struct TGStickerPlacement: Equatable, Sendable {
    var center = CGPoint(x: 0.5, y: 0.5)
    var scale: CGFloat = 0.90
    var angle: CGFloat = 0

    func changed(by translation: CGSize, side: CGFloat, zoom: CGFloat, turn: CGFloat) -> Self {
        var next = self
        next.center.x = min(1, max(0, center.x + translation.width / max(side, 1)))
        next.center.y = min(1, max(0, center.y + translation.height / max(side, 1)))
        next.angle += turn
        next.scale = min(6, max(0.1, scale * zoom))
        return next
    }

    func factor(_ size: CGSize, side: CGFloat) -> CGFloat {
        max(1, side) * scale / max(1, size.width, size.height)
    }

    func destination(_ size: CGSize, side: CGFloat) -> CGAffineTransform {
        let ratio = factor(size, side: side)
        return CGAffineTransform(translationX: center.x * side, y: center.y * side)
            .rotated(by: angle).scaledBy(x: ratio, y: ratio)
            .translatedBy(x: -size.width / 2, y: -size.height / 2)
    }
}

struct TGStickerStroke: Sendable {
    var points: [CGPoint]
    let width: CGFloat
    let erase: Bool

    func draw(_ ctx: CGContext) {
        guard let first = points.first else { return }
        ctx.setBlendMode(erase ? .clear : .normal)
        ctx.setStrokeColor(UIColor.white.cgColor)
        ctx.setLineWidth(width)
        ctx.setLineCap(.round)
        ctx.setLineJoin(.round)
        ctx.addLines(between: points)
        if points.count == 1 { ctx.addLine(to: CGPoint(x: first.x + 0.01, y: first.y)) }
        ctx.strokePath()
    }
}

struct TGStickerMask: Sendable {
    var foreground: UIImage?
    var strokes: [TGStickerStroke] = []
    var outline = false
}

struct TGStickerLayer: Sendable {
    var placement = TGStickerPlacement()
    var mask = TGStickerMask() { didSet { version = UUID() } }
    // Only the mask invalidates the processed image. Pan, pinch and rotation
    // are cheap transforms applied to that image by the view.
    private(set) var version = UUID()
}

struct TGStickerPreview: Identifiable, Sendable {
    let id = UUID()
    let image: UIImage
    let png: String
}

@available(iOS 17.0, *)
actor TGStickerRender {
    static let shared = TGStickerRender()
    private let context = CIContext(options: [.cacheIntermediates: false])

    private func foreground(_ source: CGImage) throws -> UIImage? {
        let handler = VNImageRequestHandler(cgImage: source)
        let request = VNGenerateForegroundInstanceMaskRequest()
        try handler.perform([request])
        guard let found = request.results?.first, !found.allInstances.isEmpty else { return nil }
        let pixels = try found.generateMaskedImage(ofInstances: found.allInstances, from: handler,
                                                   croppedToInstancesExtent: false)
        let result = CIImage(cvPixelBuffer: pixels)
        guard let image = context.createCGImage(result, from: result.extent) else { return nil }
        return UIImage(cgImage: image)
    }

    /// The local core can still isolate a subject when Vision is unavailable
    /// on the device or finds no instances. Neither operation uploads the photo.
    func cutout(_ source: UIImage, api: TGClient) async -> UIImage? {
        if let cg = source.cgImage, let image = try? foreground(cg) { return image }
        guard !Task.isCancelled, let bytes = source.pngData(),
              let result = try? await api.stickerCutout(png: .string(bytes.base64EncodedString())),
              let encoded = result["png"]?.string, let data = Data(base64Encoded: encoded),
              let image = UIImage(data: data), image.size == source.size else { return nil }
        return image
    }

    /// Preserve the source's RGB values under the mask. A restore stroke
    /// reopens the original pixels even after automatic background removal.
    func masked(_ photo: UIImage, mask: TGStickerMask) -> UIImage? {
        let size = photo.size
        let box = CGRect(origin: .zero, size: size)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        var image = photo
        if mask.foreground != nil || !mask.strokes.isEmpty {
            let renderer = UIGraphicsImageRenderer(size: size, format: format)
            let matte = renderer.image { canvas in
                if let foreground = mask.foreground { foreground.draw(in: box) }
                else { UIColor.white.setFill(); canvas.fill(box) }
                for stroke in mask.strokes { stroke.draw(canvas.cgContext) }
            }
            image = renderer.image { _ in
                photo.draw(in: box)
                matte.draw(in: box, blendMode: .destinationIn, alpha: 1)
            }
        }
        guard mask.outline, let input = CIImage(image: image) else { return image }
        let border = ceil(max(size.width, size.height) * 0.015)
        let frame = input.extent.insetBy(dx: -border, dy: -border)
        let alpha = CIVector(x: 0, y: 0, z: 0, w: 1)
        let white = input.applyingFilter("CIColorMatrix", parameters: [
            "inputRVector": alpha, "inputGVector": alpha, "inputBVector": alpha
        ]).applyingFilter("CIMorphologyMaximum", parameters: ["inputRadius": border])
        guard let result = context.createCGImage(input.composited(over: white), from: frame) else { return nil }
        return UIImage(cgImage: result)
    }

    func export(_ base: UIImage, document: TGPhotoDocument, layer: TGStickerLayer) async -> TGStickerPreview? {
        guard let adjusted = await TGPhotoRender.shared.render(base, document, export: false),
              let photo = masked(adjusted, mask: layer.mask) else { return nil }
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        let square = UIGraphicsImageRenderer(size: CGSize(width: 512, height: 512), format: format).image { canvas in
            canvas.cgContext.concatenate(layer.placement.destination(base.size, side: 512))
            // The outline extends equally past all four edges.
            photo.draw(at: CGPoint(x: (base.size.width - photo.size.width) / 2, y: (base.size.height - photo.size.height) / 2))
        }
        let result = document.marks.draw(on: square)
        guard let data = result.pngData() else { return nil }
        return TGStickerPreview(image: result, png: data.base64EncodedString())
    }
}

enum TGStickerBrush { case move, erase, restore }

@available(iOS 17.0, *)
struct TGStickerSurface: View {
    let image: UIImage
    let original: CGSize
    let side: CGFloat
    let mode: TGStickerBrush
    let thickness: CGFloat
    @Binding var layer: TGStickerLayer
    let checkpoint: () -> Void
    @GestureState private var offset = CGSize.zero
    @GestureState private var zoom: CGFloat = 1
    @GestureState private var turn = Angle.zero
    @GestureState private var pointer: CGPoint?

    private var transform: some Gesture {
        let drag = DragGesture(minimumDistance: 1).updating($offset) { drag, value, _ in value = drag.translation }
        let pinch = MagnifyGesture().updating($zoom) { pinch, value, _ in value = pinch.magnification }
        let rotate = RotateGesture().updating($turn) { rotate, value, _ in value = rotate.rotation }
        return drag.simultaneously(with: pinch.simultaneously(with: rotate)).onEnded { change in
            let next = layer.placement.changed(by: change.first?.translation ?? .zero, side: side,
                                               zoom: change.second?.first?.magnification ?? 1,
                                               turn: change.second?.second?.rotation.radians ?? 0)
            if next != layer.placement { checkpoint(); layer.placement = next }
        }
    }

    /// 5.1: the stroke being drawn, in this view's points. Each touch sample used to change the layer's mask, and
    /// every change rendered the whole preview again (filters and mask), so erasing and restoring lagged behind the
    /// finger. It is drawn over the picture here and goes into the mask once, when the finger lifts; it stays
    /// drawn (`pending`) until the picture with it rendered in arrives, so nothing flickers back meanwhile.
    @State private var live: [CGPoint] = []
    @State private var pending: [Mark] = []

    struct Mark {
        let points: [CGPoint]
        let width: CGFloat
        let erase: Bool

        var path: Path {
            Path { path in
                guard let first = points.first else { return }
                path.move(to: first)
                if points.count == 1 { path.addLine(to: CGPoint(x: first.x + 0.01, y: first.y)) }
                for point in points.dropFirst() { path.addLine(to: point) }
            }
        }

        var style: StrokeStyle { StrokeStyle(lineWidth: width, lineCap: .round, lineJoin: .round) }
    }

    private var brush: some Gesture {
        DragGesture(minimumDistance: 0)
            .updating($pointer) { value, state, _ in state = value.location }
            .onChanged { value in
                if live.last != value.location { live.append(value.location) }
            }
            .onEnded { _ in commit() }
    }

    /// What is drawn over the picture: the strokes waiting for their render, then the one under the finger.
    private var shownMarks: [Mark] {
        live.isEmpty ? pending : pending + [Mark(points: live, width: thickness * side, erase: mode == .erase)]
    }

    /// The stroke into the mask, in the photo's pixels (moving the photo later moves its mask too).
    private func commit() {
        guard !live.isEmpty else { return }
        let placement = layer.placement
        let inverse = placement.destination(original, side: side).inverted()
        let width = thickness * side / placement.factor(original, side: side)
        pending.append(Mark(points: live, width: thickness * side, erase: mode == .erase))
        checkpoint()
        layer.mask.strokes.append(TGStickerStroke(points: live.map { $0.applying(inverse) }, width: width, erase: mode == .erase))
        live = []
    }

    var body: some View {
        let position = layer.placement.changed(by: offset, side: side, zoom: zoom, turn: turn.radians)
        let factor = position.factor(original, side: side)
        ZStack {
            Canvas { renderer, frame in
                let step = max(8, frame.width / 26)
                for row in 0...Int(frame.height / step) {
                    for col in 0...Int(frame.width / step) where (row + col).isMultiple(of: 2) {
                        let box = CGRect(x: CGFloat(col) * step, y: CGFloat(row) * step, width: step, height: step)
                        renderer.fill(Path(box), with: .color(.white.opacity(0.12)))
                    }
                }
            }
            .background(Color(white: 0.16))
            Image(uiImage: image).resizable()
                .frame(width: image.size.width * factor, height: image.size.height * factor)
                .rotationEffect(.radians(position.angle))
                .position(x: position.center.x * side, y: position.center.y * side)
                // An erase clears the picture under the finger at once.
                .mask {
                    let marks = shownMarks
                    if marks.contains(where: \.erase) {
                        Canvas { context, frame in
                            context.fill(Path(CGRect(origin: .zero, size: frame)), with: .color(.black))
                            for mark in marks {
                                context.blendMode = mark.erase ? .clear : .normal
                                context.stroke(mark.path, with: .color(.black), style: mark.style)
                            }
                        }
                    } else {
                        Color.black
                    }
                }
            let restoring = shownMarks.filter { !$0.erase }
            if !restoring.isEmpty {
                // A restore shows where the photo comes back; its pixels follow from the render.
                Canvas { context, _ in
                    for mark in restoring { context.stroke(mark.path, with: .color(.white.opacity(0.35)), style: mark.style) }
                }
                .allowsHitTesting(false)
            }
            if let pointer {
                Circle().stroke(.white, lineWidth: 1.5).shadow(radius: 2)
                    .frame(width: thickness * side, height: thickness * side).position(pointer)
            }
        }
        .frame(width: side, height: side)
        .contentShape(Rectangle())
        .gesture(transform, isEnabled: mode == .move)
        .gesture(brush, isEnabled: mode != .move)
        // A touch the system cancelled (no onEnded) still keeps what was drawn.
        .onChange(of: pointer == nil) { if pointer == nil { commit() } }
        // The picture with the strokes rendered in (or the photo moved): what was waiting is no longer drawn here.
        .onChange(of: ObjectIdentifier(image)) { pending = [] }
        .onChange(of: layer.placement) { pending = [] }
    }
}

enum TGStickerEmoji {
    /// Keep a ZWJ sequence, flag or key cap intact. A bare digit is not an emoji.
    static func clean(_ input: String) -> String {
        var result = ""
        for character in input {
            guard let first = character.unicodeScalars.first, first.properties.isEmoji,
                  first.properties.isEmojiPresentation || first.value > 127 ||
                  character.unicodeScalars.contains(where: { $0.value == 0x20E3 }) else { continue }
            if result.count == 5 || result.unicodeScalars.count + character.unicodeScalars.count > 64 { break }
            result.append(character)
        }
        return result
    }
}

@available(iOS 17.0, *)
struct TGStickerFinish: View {
    @ObservedObject var store: TGStore
    let request: TGStickerRequest
    let preview: TGStickerPreview
    let saved: () -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var emoji = ""
    @State private var title = ""
    @State private var choosing = false
    @State private var packs: [TGStickerPack]?
    @State private var loadingFailed = false
    @State private var sending = false
    @State private var error: String?
    @FocusState private var writing: Bool

    private var name: String { title.trimmingCharacters(in: .whitespacesAndNewlines) }

    var body: some View {
        NavigationStack {
            List {
                Section {
                    VStack(spacing: 10) {
                        Image(uiImage: preview.image).resizable().scaledToFit().frame(height: 154)
                        Text(store.t("Choose emoji for your sticker")).font(.headline).multilineTextAlignment(.center)
                        TextField(store.t("Emoji"), text: Binding(get: { emoji }, set: { emoji = TGStickerEmoji.clean($0) }))
                            .focused($writing).multilineTextAlignment(.center).font(.title2)
                            .textFieldStyle(.roundedBorder)
                        ScrollView(.horizontal, showsIndicators: false) {
                            HStack(spacing: 0) {
                                ForEach(["😂", "❤️", "👍", "🔥", "🥰", "😎", "😭", "🤔", "👏", "🥳", "🤩", "😡"], id: \.self) { item in
                                    Button { emoji = TGStickerEmoji.clean(emoji + item) } label: {
                                        TGReactionEmoji(store: store, value: item, font: .title2, side: 24)
                                            .frame(width: 44, height: 44)
                                    }.accessibilityLabel(item)
                                }
                            }.buttonStyle(.borderless)
                        }
                    }
                    .frame(maxWidth: .infinity)
                }
                Section {
                    Button { submit("send") } label: { Label(store.t("Send sticker"), systemImage: "paperplane") }
                        .disabled(!store.conversation.canWrite)
                    Button { submit("favorite") } label: { Label(store.t("Add to Favorites"), systemImage: "star") }
                    Button { writing = false; choosing.toggle() } label: {
                        Label(store.t("Add to pack"), systemImage: "square.stack")
                    }
                }
                .disabled(emoji.isEmpty)
                if choosing { packOptions }
            }
            .disabled(sending)
            .overlay { if sending { ProgressView().padding(24).background(.regularMaterial, in: Circle()) } }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle(store.t("Create sticker")).navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar")) { dismiss() }.disabled(sending)
                }
            }
            .alert(store.t("Error"), isPresented: Binding(get: { error != nil }, set: { if !$0 { error = nil } })) {
                Button(store.t("Done")) { error = nil }
            } message: { Text(error ?? "") }
        }
        .interactiveDismissDisabled(sending)
    }

    @ViewBuilder private var packOptions: some View {
        Section(store.t("New pack")) {
            TextField(store.t("Pack name"), text: $title)
            Button { submit("create") } label: { Label(store.t("New pack"), systemImage: "plus") }
                .disabled(emoji.isEmpty || name.isEmpty || name.unicodeScalars.count > 64)
        }
        Section(store.t("Add to pack")) {
            if loadingFailed {
                Button(store.t("Reintentar")) { Task { await owned() } }
            } else if let packs {
                ForEach(packs, id: \.id) { pack in
                    Button { submit("add", pack: pack.id) } label: { Label(pack.title, systemImage: "sticker") }
                        .disabled(emoji.isEmpty)
                }
            } else {
                ProgressView()
            }
        }
        .task { if packs == nil { await owned() } }
    }

    private func owned() async {
        guard request.current(store) else { return }
        loadingFailed = false
        do {
            let response = try await store.client.bound(to: request.account).stickerOwned()
            guard request.current(store), !Task.isCancelled else { return }
            packs = TGStickerPack.list(response)
        } catch {
            if !Task.isCancelled { loadingFailed = true }
        }
    }

    private func submit(_ action: String, pack: String? = nil) {
        guard !sending, !emoji.isEmpty, request.current(store) else { return }
        writing = false
        sending = true
        let label = emoji, name = name
        let reply = action == "send" ? store.conversation.replyTo : nil
        Task {
            defer { sending = false }
            guard request.current(store) else { return }
            do {
                let response = try await store.client.bound(to: request.account).stickerCreate(
                    peer: .number(Double(request.peer)), png: .string(preview.png), emoji: .string(label),
                    action: .string(action), pack: pack.map(JSONValue.string), title: action == "create" ? .string(name) : nil,
                    account: .string(request.account), threadRoot: request.thread.map { .number(Double($0)) },
                    topicId: request.topic.map { .number(Double($0)) },
                    replyTo: reply.map { .number(Double($0)) })
                guard request.current(store) else { return }
                guard response["ok"]?.bool == true else { error = store.t("Error"); return }
                if let reply, store.conversation.replyTo == reply { store.conversation.reply(nil) }
                TGHaptics.success()
                if action != "send" { store.toast = store.t("Done") }
                saved()
            } catch {
                if request.current(store) { self.error = store.failureText(error) ?? store.t("Error") }
            }
        }
    }
}
