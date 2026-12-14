import SwiftUI
import UIKit

@available(iOS 17.0, *)
struct TGPhotoEditor: View {
    private enum Panel: String {
        case photo = "Preview and edit", crop = "Crop", draw = "Draw", adjust = "Adjust"
    }
    private enum Adjustment: String, CaseIterable {
        case controls = "Adjust", tint = "Tint", blur = "Blur", curves = "Curves"
    }

    @ObservedObject private var store: TGStore
    let source: URL
    private let apply: ((URL) async -> Bool)?
    private let sticker: TGStickerRequest?
    private let staged: TGAttachment?
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @State private var data: Data?
    @State private var base: UIImage?
    @State private var preview: UIImage?
    @State private var redraw: AsyncStream<Void>.Continuation?
    @State private var busy = false
    @State private var failed = false
    @State private var caption = ""
    @State private var quality = "sd"
    @State private var document = TGPhotoDocument()
    private struct Snapshot {
        var document: TGPhotoDocument
        var layer: TGStickerLayer
    }
    @State private var layer = TGStickerLayer()
    @State private var brush = TGStickerBrush.move
    @State private var brushWidth: CGFloat = 0.075
    @State private var result: TGStickerPreview?
    @State private var delivered = false
    @State private var history: [Snapshot] = []
    @State private var panel = Panel.photo
    @State private var saved: Snapshot?
    @State private var savedHistory: [Snapshot] = []
    @State private var crop = TGPhotoCrop()
    @State private var axis = 0
    @State private var aspect: CGFloat?
    @State private var tool = TGPhotoPen.pencil
    @State private var ink: Color = .white
    @State private var thickness: Double = 1.5
    @State private var selected: UUID?
    @State private var objectMenu = false
    @State private var stickerSheet = false
    @State private var textSheet = false
    @State private var editing: TGPhotoDecal?
    @State private var adjustment = Adjustment.controls
    @State private var knob = TGPhotoKnob.enhance
    @State private var tintSlot = 0
    @State private var channel = 0
    @State private var movingFocus = false
    @FocusState private var writing: Bool

    init(store: TGStore, photo: TGAttachment) {
        self.store = store
        staged = photo
        sticker = nil
        source = store.client.resource("staged", ["key": photo.key])
        apply = { await store.conversation.replacePhoto(photo, file: $0) }
        // 4.3: a photo of an album that is not the first has its own text; the first carries the composer's.
        let own = store.conversation.ownsCaption(photo.key)
        _caption = State(initialValue: own ? store.conversation.photoCaptions[photo.key] ?? "" : store.conversation.composerText)
        _quality = State(initialValue: store.conversation.photoQuality)
    }

    /// The viewer decides whether the edit replaces the original or is staged as a new message.
    init(store: TGStore, source: URL, apply: @escaping (URL) async -> Bool) {
        self.store = store
        self.source = source
        self.apply = apply
        staged = nil
        sticker = nil
    }

    init(store: TGStore, sticker: TGStickerRequest) {
        self.store = store
        self.sticker = sticker
        source = sticker.source
        apply = nil
        staged = nil
    }

    private var accent: Color { theme.modern ? Color(red: 0.18, green: 0.64, blue: 1) : theme.controlStrong }
    private var sendInk: Color { TGTheme.gradientInk([String(format: "#%06X", TGPhotoColors.rgb(accent))]) }
    private var chosen: TGPhotoDecal? { document.marks.decals.first { $0.id == selected } }

    private func checkpoint() {
        if history.count == 32 { history.removeFirst() }
        history.append(Snapshot(document: document, layer: layer))
    }

    private func undo() {
        guard let last = history.popLast() else { return }
        objectMenu = false
        document = last.document
        layer = last.layer
        selected = nil
    }

    private func open(_ next: Panel) {
        objectMenu = false
        writing = false
        saved = Snapshot(document: document, layer: layer)
        brush = .move
        savedHistory = history
        history = []
        panel = next
        if next == .crop {
            crop = TGPhotoCrop()
            aspect = nil
            axis = 0
        }
    }

    private func finish(_ accept: Bool) {
        objectMenu = false
        if panel == .photo { dismiss(); return }
        if accept {
            if panel == .crop, crop != TGPhotoCrop() {
                checkpoint()
                document.crop(crop)
            }
            history = Array((savedHistory + history).suffix(32))
        } else if let saved {
            document = saved.document
            layer = saved.layer
            history = savedHistory
        }
        saved = nil
        savedHistory = []
        selected = nil
        panel = .photo
    }

    private func load() async {
        guard let (bytes, response) = try? await URLSession.shared.data(from: source),
              (response as? HTTPURLResponse).map({ (200..<300).contains($0.statusCode) }) ?? true,
              let image = await Task.detached(operation: { TGPhotoRender.decode(bytes, limit: 1280) }).value else {
            if !Task.isCancelled { failed = true }
            return
        }
        guard !Task.isCancelled else { return }
        failed = false
        data = bytes
        base = image
        preview = image
    }

    private var previewKey: TGPhotoDocument.PreviewKey {
        document.previewKey(cropping: panel == .crop ? crop : nil)
    }

    /// Render continuously while scrubbing. A slow filter keeps one pending update, with
    /// the newest settings, instead of starving until the user lets go of the slider.
    private func previews() async {
        let (stream, continuation) = AsyncStream<Void>.makeStream(bufferingPolicy: .bufferingNewest(1))
        redraw = continuation
        defer { continuation.finish() }
        if base == nil {
            await load()
        } else {
            // A previous view task may have been cancelled with the last edit still pending.
            continuation.yield(())
        }
        guard let base else { return }
        for await _ in stream {
            let next = ContinuousClock.now.advanced(by: .milliseconds(16))
            var copy = document
            let transform = previewKey.crop
            if let transform { copy.crop(transform) }
            let mask = layer.mask
            var rendered = await TGPhotoRender.shared.render(base, copy, export: transform != nil)
            if let adjusted = rendered, sticker != nil {
                rendered = await TGStickerRender.shared.masked(adjusted, mask: mask)
            }
            guard !Task.isCancelled else { return }
            if let rendered { preview = rendered } else { failed = true }
            do { try await Task.sleep(until: next, clock: .continuous) } catch { return }
        }
    }

    var body: some View {
        VStack(spacing: 6) {
            header
            if failed { Text(store.t("Error")).foregroundStyle(.red) }
            if let preview, let base, sticker != nil { stickerCanvas(preview, original: base.size) }
            else if let preview { canvas(preview) }
            else { Spacer(); if !failed { ProgressView() }; Spacer() }
            controls.disabled(preview == nil)
        }
        .padding(.horizontal, 12)
        .foregroundStyle(.white).tint(accent).buttonStyle(.plain)
        .background(Color.black.ignoresSafeArea())
        .preferredColorScheme(.dark)
        .disabled(busy).overlay { if busy { ProgressView().padding(20).background(.ultraThinMaterial, in: Circle()) } }
        .interactiveDismissDisabled(busy)
        .task { await previews() }
        .onChange(of: previewKey) { redraw?.yield(()) }
        .onChange(of: layer.version) { redraw?.yield(()) }
        .onChange(of: store.conversation.peer) { if let sticker, !sticker.current(store) { dismiss() } }
        .onChange(of: store.conversation.threadRoot) { if let sticker, !sticker.current(store) { dismiss() } }
        .sheet(item: $result, onDismiss: { if delivered { dismiss() } }) { preview in
            if let sticker {
                TGStickerFinish(store: store, request: sticker, preview: preview) {
                    delivered = true
                    result = nil
                }
            }
        }
        .onChange(of: store.locked) { if store.locked { dismiss() } }
        .onChange(of: store.account) { dismiss() }
        .sheet(isPresented: $stickerSheet) {
            TGPhotoStickers(store: store) { _, image in add(TGPhotoDecal(image: image)) }
        }
        .sheet(isPresented: $textSheet) {
            TGPhotoTextSheet(store: store, photo: preview, caption: editing?.caption ?? TGPhotoText(color: UIColor(ink))) { text in
                let image = text.image()
                var item = editing ?? TGPhotoDecal(image: image)
                item.image = image
                item.caption = text
                add(item)
            }
        }
    }

    @ViewBuilder private var controls: some View {
        switch panel {
        case .photo:
            if sticker != nil { stickerBar } else { sendBar }
        case .draw: drawBar
        case .crop: cropBar
        case .adjust: adjustmentsBar
        }
    }

    private func symbol(_ image: String, _ key: String, selected: Bool = false, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: image).font(.system(size: 21, weight: .medium))
                .foregroundStyle(selected ? .yellow : .white)
                .frame(minWidth: 42, minHeight: 44).contentShape(Rectangle())
        }
        .accessibilityLabel(store.t(key)).accessibilityAddTraits(selected ? .isSelected : [])
    }

    private var header: some View {
        HStack(spacing: 10) {
            if panel == .photo {
                symbol("chevron.backward", "Cancelar") { dismiss() }
            } else {
                Button(store.t("Cancelar")) { finish(false) }.frame(minHeight: 44)
            }
            Spacer()
            if panel != .crop {
                symbol("arrow.uturn.backward", "Undo", action: undo).disabled(history.isEmpty)
                    .opacity(history.isEmpty ? 0.4 : 1)
            }
            if panel == .draw {
                Button(store.t("Clear all")) {
                    checkpoint()
                    document.clearMarks()
                    selected = nil
                }.disabled(!document.hasMarks).opacity(document.hasMarks ? 1 : 0.4)
            }
            if panel == .adjust {
                Button(store.t("Reset")) { checkpoint(); document.adjustments = TGPhotoAdjustments() }
            }
            if panel == .crop {
                Button(store.t("Reset")) { crop = TGPhotoCrop(); aspect = nil }
            }
            Spacer()
            Button(store.t(panel == .photo && sticker == nil ? "Save" : "Done")) {
                if panel != .photo { finish(true) }
                else if sticker != nil { finishSticker() }
                else { save(send: false) }
            }
            .fontWeight(.bold).foregroundStyle(accent).frame(minHeight: 44).contentShape(Rectangle())
            .disabled(preview == nil)
        }
        .font(.subheadline).lineLimit(1).minimumScaleFactor(0.7)
    }

    private var qualityMenu: some View {
        Menu {
            ForEach(TGAttachment.qualities, id: \.0) { value, name in
                Button { quality = value } label: {
                    if quality == value { Label(store.t(name), systemImage: "checkmark") }
                    else { Text(store.t(name)) }
                }
            }
        } label: {
            Text("HD").font(.headline.weight(.heavy))
                .foregroundStyle(quality == "sd" ? .white : .yellow)
                .padding(.horizontal, 5).padding(.vertical, 1)
                .overlay(RoundedRectangle(cornerRadius: 5).stroke(lineWidth: 2)).frame(height: 44)
        }
        .accessibilityLabel(store.t("Photo quality"))
        .accessibilityValue(store.t(TGAttachment.qualities.first { $0.0 == quality }?.1 ?? ""))
    }

    private var sendBar: some View {
        VStack(spacing: 6) {
            if staged != nil {
                TextField(store.t("Add a caption"), text: $caption, axis: .vertical)
                    .focused($writing).lineLimit(1...4).padding(.horizontal, 16).padding(.vertical, 10)
                    .background(.white.opacity(0.13), in: RoundedRectangle(cornerRadius: 20))
            }
            HStack {
                symbol("crop", "Crop") { open(.crop) }
                Spacer()
                symbol("paintbrush", "Draw") { open(.draw) }
                Spacer()
                symbol("slider.horizontal.3", "Adjust") { open(.adjust) }
                if let staged {
                    Spacer()
                    qualityMenu
                    Spacer()
                    Button { save(send: true) } label: {
                        Image(systemName: "arrow.up").font(.title2.bold()).frame(width: 44, height: 44)
                            .foregroundStyle(sendInk)
                            .background(accent, in: Circle())
                            .overlay(alignment: .topTrailing) {
                                if store.conversation.attachments.count > 1 {
                                    Text(String(store.conversation.attachments.count)).font(.caption2.bold())
                                        .padding(4).background(.gray, in: Circle())
                                }
                            }
                    }
                    .accessibilityLabel(store.t("Enviar")).disabled(!store.conversation.attachments.contains(staged))
                }
            }
        }.padding(.bottom, 5)
    }

    /// Saving an untouched photo keeps the original bytes. Sending goes through the normal composer
    /// so replies, topics, formatting, quality and recovery on upload failure remain identical.
    private func save(send: Bool) {
        guard let data, let apply, !busy else { return }
        let conversation = store.conversation
        let peer = conversation.peer, account = store.account, attachment = staged
        let index = conversation.attachments.firstIndex { $0.key == attachment?.key }
        let original = conversation.attachments
        let changes = !history.isEmpty
        let snapshot = document
        busy = true
        failed = false
        writing = false
        Task {
            defer { busy = false }
            let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".png")
            defer { try? FileManager.default.removeItem(at: url) }
            let written = !changes && attachment != nil ? true : await TGPhotoRender.shared.write(data, snapshot, to: url)
            guard !store.locked, account == store.account, peer == conversation.peer else { return }
            if attachment == nil {
                if written, await apply(url) { dismiss() }
                else { failed = true }
                return
            }
            guard written, let index, conversation.composesAttachments, conversation.uploading == 0,
                  conversation.attachments == original else { failed = true; return }
            if changes, !(await apply(url)) { failed = true; return }
            guard !store.locked, account == store.account, peer == conversation.peer, conversation.composesAttachments,
                  original.count == conversation.attachments.count, original.indices.allSatisfy({
                      $0 == index || conversation.attachments[$0] == original[$0]
                  }) else { failed = true; return }
            let key = conversation.attachments[index].key
            if conversation.ownsCaption(key) {
                conversation.setOwnCaption(caption, for: key)
            } else {
                conversation.setPhotoCaption(caption)
            }
            conversation.setPhotoQuality(quality)
            if send { await conversation.submit() }
            dismiss()
        }
    }
}

// MARK: Artwork and interaction

/// Keep the in-flight stroke in this view. The photo editor and its controls only
/// observe a new brush stroke on release, not every input sample.
@available(iOS 17.0, *)
private struct TGPhotoDrawing: View {
    let lines: [TGPhotoStroke]
    let tool: TGPhotoPen
    let ink: UIColor
    let thickness: Double
    let begin: () -> Void
    let commit: (TGPhotoStroke) -> Void
    let size: CGSize
    @State private var points: [CGPoint] = []

    private var stroke: TGPhotoStroke {
        TGPhotoStroke(points: points, pen: tool, color: ink, thickness: thickness)
    }

    var body: some View {
        let active = stroke
        Canvas { renderer, frame in
            renderer.withCGContext { context in
                for line in lines { line.draw(context, in: frame) }
                active.draw(context, in: frame)
            }
        }
        .contentShape(Rectangle())
        .gesture(DragGesture(minimumDistance: 0).onChanged { drag in
            if points.isEmpty { begin() }
            let point = TGPhotoEditor.point(drag.location, size)
            if points.last != point { points.append(point) }
        }.onEnded { _ in
            guard !points.isEmpty else { return }
            commit(stroke)
            points = []
        })
    }
}

@available(iOS 17.0, *)
private extension TGPhotoEditor {
    func add(_ decal: TGPhotoDecal) {
        objectMenu = false
        checkpoint()
        document.marks.decals.removeAll { $0.id == decal.id }
        document.marks.decals.append(decal)
        selected = decal.id
    }

    func removeObject(_ item: TGPhotoDecal) {
        objectMenu = false
        checkpoint()
        document.marks.decals.removeAll { $0.id == item.id }
        selected = nil
    }

    func selectObject(_ item: TGPhotoDecal) {
        let show = panel == .draw && selected == item.id
        if panel == .photo { open(.draw) }
        selected = item.id
        objectMenu = show && item.caption != nil
    }

    func editObject(_ item: TGPhotoDecal) {
        objectMenu = false
        selected = item.id
        editing = item; textSheet = true
    }

    static func point(_ location: CGPoint, _ size: CGSize) -> CGPoint {
        CGPoint(x: min(1, max(0, location.x / max(1, size.width))),
                y: min(1, max(0, location.y / max(1, size.height))))
    }

    func marks(_ size: CGSize) -> some View {
        ZStack {
            TGPhotoDrawing(lines: document.marks.ink, tool: tool, ink: UIColor(ink), thickness: thickness,
                           begin: { selected = nil }, commit: { stroke in
                               checkpoint()
                               document.marks.ink.append(stroke)
                           }, size: size)
                .allowsHitTesting(panel == .draw)
            ForEach(document.marks.decals) { item in
                TGPhotoObject(decal: item, size: size, selected: panel == .draw && item.id == selected,
                              select: { selectObject(item) }, update: add, edit: { editObject(item) })
                    .allowsHitTesting(panel == .draw || (panel == .photo && item.caption != nil && brush == .move))
                    .accessibilityAction(named: store.t("Duplicate")) { add(item.duplicate()) }
                    .accessibilityAction(named: store.t("Delete")) { removeObject(item) }
            }
        }
        .coordinateSpace(name: "photo")
        .clipped()
        .overlay {
            if objectMenu, panel == .draw, let chosen, chosen.caption != nil {
                if theme.systemMenus {
                    TGPhotoTextMenu(store: store, item: chosen, size: size, dismiss: { objectMenu = false },
                                    remove: { removeObject(chosen) }, edit: { editObject(chosen) },
                                    duplicate: { add(chosen.duplicate()) })
                        .frame(width: size.width, height: size.height)
                        .id(chosen.id)
                } else {
                    TGPhotoObjectMenu(store: store, item: chosen, size: size, dismiss: { objectMenu = false },
                                      remove: { removeObject(chosen) }, edit: { editObject(chosen) },
                                      duplicate: { add(chosen.duplicate()) })
                }
            }
        }
    }

    @ViewBuilder func blurGuide(_ size: CGSize) -> some View {
        let options = document.adjustments
        let radius = min(size.width, size.height) * options.radius / 100
        let centre = CGPoint(x: size.width * options.center.x, y: size.height * options.center.y)
        let guide = StrokeStyle(lineWidth: 1.2, dash: [5, 5])
        ZStack {
            Color.clear
            if options.focus == .radial {
                Circle().stroke(.white, style: guide).frame(width: radius * 2, height: radius * 2).position(centre)
            } else {
                Rectangle().stroke(.white, style: guide)
                    .frame(width: hypot(size.width, size.height) * 3, height: radius * 2)
                    .rotationEffect(.degrees(options.rotation)).position(centre)
            }
        }.clipped().contentShape(Rectangle())
        .gesture(DragGesture(minimumDistance: 0).onChanged { drag in
            if !movingFocus { checkpoint(); movingFocus = true }
            document.adjustments.center = Self.point(drag.location, size)
        }.onEnded { _ in movingFocus = false })
    }

    func canvas(_ image: UIImage) -> some View {
        Image(uiImage: image).resizable().scaledToFit()
            .overlay {
                GeometryReader { proxy in
                    if panel == .crop {
                        TGPhotoCropOverlay(rect: $crop.rect, aspect: aspect)
                    } else {
                        marks(proxy.size)
                        if panel == .adjust, adjustment == .blur, document.adjustments.focus != .off {
                            blurGuide(proxy.size)
                        }
                    }
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .overlay(alignment: .leading) { thicknessSlider }
            .simultaneousGesture(TapGesture().onEnded { writing = false })
    }

    @ViewBuilder var thicknessSlider: some View {
        if panel == .draw && selected == nil {
            GeometryReader { geo in
                let length = min(180, max(42, geo.size.height - 16))
                Slider(value: $thickness, in: 0.3...7)
                    .accessibilityLabel(store.t("Thickness"))
                    .frame(width: length).rotationEffect(.degrees(-90))
                    .position(x: 12, y: geo.size.height / 2)
            }
            .frame(width: 28)
        }
    }

    var drawBar: some View {
        VStack(spacing: 4) {
            if let chosen {
                HStack {
                    if chosen.caption != nil {
                        symbol("pencil", "Editar") { editObject(chosen) }
                        symbol("plus.square.on.square", "Duplicate") { add(chosen.duplicate()) }
                    }
                    symbol("rotate.right", "Rotate") {
                        var next = chosen
                        next.angle += .pi / 4
                        add(next)
                    }
                    Slider(value: Binding(get: { chosen.scale }, set: { value in
                        if let index = document.marks.decals.firstIndex(where: { $0.id == chosen.id }) {
                            document.marks.decals[index].scale = value
                        }
                    }), in: 0.15...5, onEditingChanged: { if $0 { checkpoint() } })
                    .accessibilityLabel(store.t("Size"))
                    symbol("trash", "Delete") { removeObject(chosen) }
                }
            } else {
                TGPhotoColors(store: store, color: $ink)
            }
            HStack(spacing: 0) {
                ForEach(TGPhotoPen.allCases, id: \.self) { pen in
                    symbol(pen.icon, pen.rawValue, selected: selected == nil && tool == pen) { tool = pen; selected = nil }
                        .frame(maxWidth: .infinity)
                }
            }
            HStack {
                Button { selected = nil } label: { Label(store.t("Draw"), systemImage: "pencil") }
                Spacer()
                Button { stickerSheet = true } label: { Label(store.t("Stickers"), systemImage: "face.smiling") }
                Spacer()
                Button { editing = nil; textSheet = true } label: { Label(store.t("Text"), systemImage: "textformat") }
            }
            .lineLimit(1).minimumScaleFactor(0.6).font(.subheadline.weight(.medium)).frame(minHeight: 40)
        }
    }
}

/// A second tap shows Apple's editing commands next to the selected caption.
/// The object keeps its own drag, resize and long-press recognizers.
@available(iOS 17.0, *)
private struct TGPhotoTextMenu: UIViewRepresentable {
    let store: TGStore
    let item: TGPhotoDecal
    let size: CGSize
    let dismiss: () -> Void
    let remove: () -> Void
    let edit: () -> Void
    let duplicate: () -> Void

    /// The unrotated menu points at the visible part of the rotated selection.
    static func target(in size: CGSize, center: CGPoint, extent: CGSize, angle: CGFloat) -> CGRect {
        let w = max(76, extent.width + 20), h = max(40, extent.height + 12)
        let c = abs(cos(angle)), s = abs(sin(angle))
        let width = w * c + h * s, height = h * c + w * s
        let rect = CGRect(x: center.x * size.width - width / 2, y: center.y * size.height - height / 2,
                          width: width, height: height)
        return rect.intersection(CGRect(origin: .zero, size: size))
    }

    func makeUIView(context: Context) -> Host { Host(frame: .zero) }

    func updateUIView(_ view: Host, context: Context) {
        view.menu = self
        view.setNeedsLayout()
    }

    static func dismantleUIView(_ view: Host, coordinator: ()) {
        view.menu = nil
        view.interaction.dismissMenu()
    }

    final class Host: UIView, @MainActor UIEditMenuInteractionDelegate {
        var menu: TGPhotoTextMenu?
        lazy var interaction = UIEditMenuInteraction(delegate: self)
        private var anchor = CGRect.zero

        override func didMoveToWindow() {
            super.didMoveToWindow()
            if window != nil { setNeedsLayout() }
        }

        override func layoutSubviews() {
            super.layoutSubviews()
            guard window != nil, !bounds.isEmpty, let menu else { return }
            let item = menu.item
            let next = TGPhotoTextMenu.target(in: menu.size, center: item.center, extent: item.size(in: menu.size), angle: item.angle)
            guard !next.isEmpty, next != anchor else { return }
            anchor = next
            if interaction.view == nil {
                addInteraction(interaction)
                addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(close)))
                Task { @MainActor [weak self] in
                    guard let self, window != nil, let menu = self.menu else { return }
                    let point = CGPoint(x: anchor.midX, y: anchor.midY)
                    interaction.presentEditMenu(with: UIEditMenuConfiguration(identifier: menu.item.id as NSUUID, sourcePoint: point))
                }
            } else {
                interaction.updateVisibleMenuPosition(animated: false)
            }
        }

        @objc private func close() { menu?.dismiss() }

        override func accessibilityPerformEscape() -> Bool {
            close()
            return true
        }

        func editMenuInteraction(_ interaction: UIEditMenuInteraction, targetRectFor configuration: UIEditMenuConfiguration) -> CGRect {
            anchor
        }

        func editMenuInteraction(_ interaction: UIEditMenuInteraction, menuFor configuration: UIEditMenuConfiguration,
                                 suggestedActions: [UIMenuElement]) -> UIMenu? {
            guard let menu else { return nil }
            return UIMenu(children: [
                UIAction(title: menu.store.t("Delete"), image: UIImage(systemName: "trash"), attributes: .destructive) { _ in menu.remove() },
                UIAction(title: menu.store.t("Editar"), image: UIImage(systemName: "pencil")) { _ in menu.edit() },
                UIAction(title: menu.store.t("Duplicate"), image: UIImage(systemName: "plus.square.on.square")) { _ in menu.duplicate() }
            ])
        }

        func editMenuInteraction(_ interaction: UIEditMenuInteraction, willDismissMenuFor configuration: UIEditMenuConfiguration,
                                 animator: UIEditMenuInteractionAnimating) {
            animator.addCompletion { [weak self] in self?.close() }
        }
    }
}

// MARK: Geometry, adjustments and channel curves

@available(iOS 17.0, *)
private extension TGPhotoEditor {
    var angles: [String] { ["Straighten", "Horizontal perspective", "Vertical perspective"] }
    var degrees: Binding<Double> {
        switch axis {
        case 0: $crop.angle
        case 1: $crop.horizontal
        default: $crop.vertical
        }
    }

    var cropBar: some View {
        VStack(spacing: 4) {
            HStack {
                symbol("rotate.right", "Rotate") {
                    crop.turns = (crop.turns + 1) % 4
                    crop.rect = TGPhotoCrop.full
                    aspect = nil
                }
                symbol("arrow.left.and.right.righttriangle.left.righttriangle.right", "Mirror", selected: crop.mirror) {
                    crop.mirror.toggle()
                }
                Spacer()
                let size = preview?.size ?? CGSize(width: 1, height: 1)
                let choices: [(String, CGFloat?)] = [
                    ("Free crop", nil), ("Original", size.width / size.height), ("Square", 1),
                    ("3:2", 3/2), ("4:3", 4/3), ("16:9", 16/9), ("2:3", 2/3), ("3:4", 3/4), ("9:16", 9/16)
                ]
                Menu {
                    ForEach(choices, id: \.0) { choice in
                        Button(store.t(choice.0)) {
                            aspect = choice.1
                            crop.rect = TGPhotoCrop.fit(aspect, in: TGPhotoCrop.full, image: size)
                        }
                    }
                } label: { Label(store.t("Crop"), systemImage: "aspectratio").frame(minHeight: 44) }
            }
            Picker(store.t("Crop"), selection: $axis) {
                ForEach(angles.indices, id: \.self) { i in
                    Image(systemName: ["dial.medium", "arrow.left.and.right", "arrow.up.and.down"][i])
                        .tag(i).accessibilityLabel(store.t(angles[i]))
                }
            }.pickerStyle(.segmented)
            Text(store.t(angles[axis])).font(.footnote.weight(.medium))
            TGPhotoRuler(title: store.t(angles[axis]), degrees: degrees, range: axis == 0 ? -45...45 : -30...30)
        }
    }

    func slider(_ label: String, _ value: Binding<Double>, in range: ClosedRange<Double>) -> some View {
        HStack {
            Text(store.t(label)).font(.caption).lineLimit(1).minimumScaleFactor(0.65)
            Slider(value: value, in: range, step: 1, onEditingChanged: { if $0 { checkpoint() } })
                .accessibilityLabel(store.t(label))
            Text(String(Int(value.wrappedValue))).font(.caption.monospacedDigit()).frame(minWidth: 29)
        }
    }

    var effects: some View {
        VStack(spacing: 6) {
            let value = Binding(get: { document.adjustments[knob] }, set: { document.adjustments[knob] = $0 })
            slider(knob.rawValue, value, in: knob.range)
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(TGPhotoKnob.allCases, id: \.self) { choice in
                        Button { knob = choice } label: {
                            VStack(spacing: 3) {
                                Text(String(Int(document.adjustments[choice]))).font(.footnote.weight(.bold)).monospacedDigit()
                                Text(store.t(choice.rawValue)).font(.caption)
                            }.padding(.horizontal, 12).frame(minHeight: 52)
                            .foregroundStyle(knob == choice ? .yellow : .white)
                            .background(.white.opacity(knob == choice ? 0.19 : 0.09), in: RoundedRectangle(cornerRadius: 12))
                        }
                    }
                }
            }
        }
    }

    var tintControls: some View {
        VStack(spacing: 5) {
            Picker(store.t("Tint"), selection: $tintSlot) {
                Text(store.t("Shadows")).tag(0)
                Text(store.t("Highlights")).tag(1)
            }.pickerStyle(.segmented)
            TGPhotoColors(store: store, color: Binding(get: {
                TGPhotoColors.color(document.adjustments.tints[tintSlot])
            }, set: { color in
                checkpoint()
                document.adjustments.tints[tintSlot] = TGPhotoColors.rgb(color)
                if document.adjustments.strengths[tintSlot] == 0 { document.adjustments.strengths[tintSlot] = 45 }
            }))
            slider("Intensity", $document.adjustments.strengths[tintSlot], in: 0...100)
        }
    }

    var focusControls: some View {
        VStack(spacing: 3) {
            let focus = Binding(get: { document.adjustments.focus }, set: { value in
                checkpoint()
                document.adjustments.focus = value
            })
            Picker(store.t("Blur"), selection: focus) {
                ForEach(TGPhotoAdjustments.Focus.allCases, id: \.self) { mode in Text(store.t(mode.rawValue)).tag(mode) }
            }.pickerStyle(.segmented)
            if document.adjustments.focus != .off {
                slider("Intensity", $document.adjustments.blur, in: 0...100)
                slider("Size", $document.adjustments.radius, in: 1...100)
                if document.adjustments.focus == .linear {
                    slider("Rotation", $document.adjustments.rotation, in: -90...90)
                }
            }
        }
    }

    var curves: some View {
        VStack {
            Picker(store.t("Curves"), selection: $channel) {
                ForEach(TGPhotoAdjustments.channels.indices, id: \.self) { index in
                    Text(store.t(TGPhotoAdjustments.channels[index])).tag(index)
                }
            }.pickerStyle(.segmented)
            TGPhotoCurves(store: store, points: $document.adjustments.curves[channel], channel: channel, before: checkpoint)
                .frame(minHeight: 86, idealHeight: 134, maxHeight: 174)
        }
    }

    var adjustmentsBar: some View {
        VStack(spacing: 8) {
            switch adjustment {
            case .controls: effects
            case .tint: tintControls
            case .blur: focusControls
            case .curves: curves
            }
            Picker(store.t("Adjust"), selection: $adjustment) {
                ForEach(Adjustment.allCases, id: \.self) { tab in Text(store.t(tab.rawValue)).tag(tab) }
            }.pickerStyle(.segmented)
        }
    }
}

// MARK: Sticker editing

@available(iOS 17.0, *)
private extension TGPhotoEditor {
    func stickerCanvas(_ image: UIImage, original: CGSize) -> some View {
        GeometryReader { proxy in
            let side = min(proxy.size.width, proxy.size.height)
            let size = CGSize(width: side, height: side)
            ZStack {
                TGStickerSurface(image: image, original: original, side: side, mode: brush, thickness: brushWidth,
                                 layer: $layer, checkpoint: checkpoint)
                    .allowsHitTesting(panel == .photo)
                marks(size)
                if panel == .adjust, adjustment == .blur, document.adjustments.focus != .off {
                    blurGuide(size)
                }
            }
            .frame(width: side, height: side)
            .clipShape(RoundedRectangle(cornerRadius: side * 0.045))
            .position(x: proxy.size.width / 2, y: proxy.size.height / 2)
        }
        .overlay(alignment: .leading) { thicknessSlider }
    }

    func cutout() {
        guard let base, let sticker, !busy, sticker.current(store) else { return }
        busy = true
        failed = false
        Task {
            defer { busy = false }
            let api = store.client.bound(to: sticker.account)
            let foreground = await TGStickerRender.shared.cutout(base, api: api)
            guard sticker.current(store) else { return }
            guard let foreground else { failed = true; return }
            checkpoint()
            layer.mask = TGStickerMask(foreground: foreground, outline: layer.mask.outline)
            brush = .move
        }
    }

    func finishSticker() {
        guard let base, let sticker, !busy, sticker.current(store) else { return }
        busy = true
        failed = false
        Task {
            defer { busy = false }
            let rendered = await TGStickerRender.shared.export(base, document: document, layer: layer)
            guard sticker.current(store) else { return }
            if let rendered { result = rendered } else { failed = true }
        }
    }

    func stickerTool(_ key: String, _ icon: String, selected: Bool = false, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            VStack(spacing: 4) {
                Image(systemName: icon).font(.title3)
                Text(store.t(key)).font(.caption).lineLimit(2).minimumScaleFactor(0.7)
            }
            .foregroundStyle(selected ? .yellow : .white)
            .frame(maxWidth: .infinity, minHeight: 50).contentShape(Rectangle())
        }
        .accessibilityAddTraits(selected ? .isSelected : [])
    }

    var stickerBar: some View {
        VStack(spacing: 6) {
            if brush != .move {
                HStack {
                    Slider(value: $brushWidth, in: 0.01...0.28)
                        .accessibilityLabel(store.t("Thickness"))
                    Button(store.t("Done")) { brush = .move }.foregroundStyle(accent).frame(minHeight: 44)
                }
            }
            HStack(spacing: 4) {
                stickerTool("Cut out object", "person.crop.rectangle", action: cutout)
                stickerTool("Erase", "eraser", selected: brush == .erase) { brush = brush == .erase ? .move : .erase }
                stickerTool("Restore", "paintbrush.pointed", selected: brush == .restore) {
                    brush = brush == .restore ? .move : .restore
                }
                stickerTool("Add outline", "circle.dashed", selected: layer.mask.outline) {
                    checkpoint()
                    layer.mask.outline.toggle()
                }
            }
            .padding(.vertical, 4)
            .background(.white.opacity(0.1), in: RoundedRectangle(cornerRadius: 16))
            HStack(spacing: 4) {
                stickerTool("Draw", "pencil") { open(.draw) }
                stickerTool("Text", "textformat") { open(.draw); editing = nil; textSheet = true }
                stickerTool("Stickers", "face.smiling") { open(.draw); stickerSheet = true }
                stickerTool("Adjust", "slider.horizontal.3") { open(.adjust) }
            }
        }
    }
}
