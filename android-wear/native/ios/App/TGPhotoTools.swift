import SwiftUI

@available(iOS 17.0, *)
struct TGPhotoColors: View {
    let store: TGStore
    @Binding var color: Color
    static let colors = [0xffffff, 0x121212, 0xff4040, 0xff9f0a, 0xffde33, 0x35cc65, 0x2698ff, 0xad69ff]
    static func color(_ rgb: Int) -> Color {
        Color(red: Double(rgb >> 16 & 255) / 255, green: Double(rgb >> 8 & 255) / 255, blue: Double(rgb & 255) / 255)
    }
    static func rgb(_ color: Color) -> Int {
        let c = color.resolve(in: EnvironmentValues())
        func byte(_ value: Float) -> Int { Int((min(1, max(0, value)) * 255).rounded()) }
        return byte(c.red) << 16 | byte(c.green) << 8 | byte(c.blue)
    }

    var body: some View {
        let chosen = Self.rgb(color)
        HStack(spacing: 0) {
            ForEach(Self.colors, id: \.self) { rgb in
                Button { color = Self.color(rgb) } label: {
                    Circle().fill(Self.color(rgb)).frame(width: 23, height: 23)
                        .overlay(Circle().stroke(.white.opacity(0.35), lineWidth: 1))
                        .padding(3).overlay(Circle().stroke(chosen == rgb ? .white : .clear, lineWidth: 2))
                        .frame(maxWidth: .infinity, minHeight: 40).contentShape(Rectangle())
                }
                .accessibilityLabel(String(format: "#%06X", rgb))
                .accessibilityAddTraits(chosen == rgb ? .isSelected : [])
            }
            ColorPicker(store.t("Color"), selection: $color, supportsOpacity: false).labelsHidden()
                .frame(maxWidth: .infinity, minHeight: 40)
        }
    }
}

@available(iOS 17.0, *)
struct TGPhotoRuler: View {
    let title: String
    @Binding var degrees: Double
    let range: ClosedRange<Double>
    @State private var anchor: Double?

    var body: some View {
        VStack(spacing: 2) {
            Text(String(format: "%+.1f°", degrees)).monospacedDigit().font(.footnote.weight(.medium))
            Canvas { context, size in
                for index in Int(range.lowerBound)...Int(range.upperBound) {
                    let x = size.width / 2 + (CGFloat(index) - degrees) * 7
                    guard x > 0, x < size.width else { continue }
                    let height: CGFloat = index % 5 == 0 ? 17 : 9
                    let tick = CGRect(x: x, y: (size.height - height) / 2, width: 1, height: height)
                    context.fill(Path(tick), with: .color(index == 0 ? .yellow : .white.opacity(0.6)))
                }
                context.fill(Path(CGRect(x: size.width / 2 - 1, y: 1, width: 2, height: size.height - 2)), with: .color(.yellow))
            }
            .frame(height: 32).contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 1).onChanged { value in
                let original = anchor ?? degrees
                anchor = original
                degrees = range.clamping(original - value.translation.width / 7)
            }.onEnded { _ in
                degrees = (degrees * 10).rounded() / 10
                anchor = nil
            })
        }
        .accessibilityElement(children: .ignore).accessibilityLabel(title)
        .accessibilityValue(String(format: "%+.1f°", degrees))
        .accessibilityAdjustableAction { step in degrees = range.clamping(degrees + (step == .increment ? 1 : -1)) }
    }
}

private extension ClosedRange where Bound == Double {
    func clamping(_ value: Double) -> Double { Swift.min(upperBound, Swift.max(lowerBound, value)) }
}

@available(iOS 17.0, *)
struct TGPhotoCropOverlay: View {
    @Binding var rect: CGRect
    let aspect: CGFloat?
    @State private var before: CGRect?

    private func region(in size: CGSize) -> CGRect {
        CGRect(x: rect.minX * size.width, y: rect.minY * size.height,
               width: rect.width * size.width, height: rect.height * size.height)
    }

    var body: some View {
        GeometryReader { proxy in
            let size = proxy.size, box = region(in: size)
            Canvas { ctx, size in
                var shade = Path(CGRect(origin: .zero, size: size))
                shade.addRect(box)
                ctx.fill(shade, with: .color(.black.opacity(0.6)), style: .init(eoFill: true))
                ctx.stroke(Path(box), with: .color(.white), lineWidth: 2)
                var grid = Path()
                for third in [1.0/3, 2.0/3] {
                    let x = box.minX + box.width * third, y = box.minY + box.height * third
                    grid.move(to: CGPoint(x: x, y: box.minY))
                    grid.addLine(to: CGPoint(x: x, y: box.maxY))
                    grid.move(to: CGPoint(x: box.minX, y: y))
                    grid.addLine(to: CGPoint(x: box.maxX, y: y))
                }
                ctx.stroke(grid, with: .color(.white.opacity(0.55)), lineWidth: 0.6)
                for x in [box.minX, box.maxX] {
                    for y in [box.minY, box.maxY] {
                        var handle = Path()
                        handle.move(to: CGPoint(x: x, y: y + (y == box.minY ? 16 : -16)))
                        handle.addLine(to: CGPoint(x: x, y: y))
                        handle.addLine(to: CGPoint(x: x + (x == box.minX ? 16 : -16), y: y))
                        ctx.stroke(handle, with: .color(.white), lineWidth: 5)
                    }
                }
            }
            .contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 2).onChanged { drag in
                guard size.width > 0, size.height > 0 else { return }
                let base = before ?? rect
                before = base
                let dx = drag.translation.width / size.width, dy = drag.translation.height / size.height
                let x = drag.startLocation.x / size.width, y = drag.startLocation.y / size.height
                let left = abs(x - base.minX) < 28 / size.width, right = abs(x - base.maxX) < 28 / size.width
                let top = abs(y - base.minY) < 28 / size.height, bottom = abs(y - base.maxY) < 28 / size.height
                if !left && !right && !top && !bottom {
                    rect.origin = CGPoint(x: min(1 - base.width, max(0, base.minX + dx)),
                                          y: min(1 - base.height, max(0, base.minY + dy)))
                    return
                }
                let x0 = left ? min(base.maxX - 0.08, max(0, base.minX + dx)) : base.minX
                let x1 = right ? max(base.minX + 0.08, min(1, base.maxX + dx)) : base.maxX
                let y0 = top ? min(base.maxY - 0.08, max(0, base.minY + dy)) : base.minY
                let y1 = bottom ? max(base.minY + 0.08, min(1, base.maxY + dy)) : base.maxY
                var next = CGRect(x: x0, y: y0, width: x1 - x0, height: y1 - y0)
                if let aspect {
                    let ratio = aspect * size.height / size.width
                    let width = left || right ? next.width : next.height * ratio
                    next.size.width = min(1, ratio, width)
                    next.size.height = next.width / ratio
                    next.origin.x = left ? base.maxX - next.width : right ? base.minX : base.midX - next.width / 2
                    next.origin.y = top ? base.maxY - next.height : bottom ? base.minY : base.midY - next.height / 2
                    next.origin.x = min(1 - next.width, max(0, next.origin.x))
                    next.origin.y = min(1 - next.height, max(0, next.origin.y))
                }
                if next.width * size.width >= 18, next.height * size.height >= 18 { rect = next }
            }.onEnded { _ in before = nil })
        }
    }
}

@available(iOS 17.0, *)
struct TGPhotoCurves: View {
    let store: TGStore
    @Binding var points: [Double]
    let channel: Int
    let before: () -> Void
    @State private var handle: Int?

    var body: some View {
        let color = [Color.white, .red, .green, .blue][channel]
        Canvas { ctx, size in
            let width = size.width, height = size.height
            var line = Path(), grid = Path()
            for index in 0...4 {
                let x = CGFloat(index) * width / 4, y = CGFloat(index) * height / 4
                grid.move(to: CGPoint(x: x, y: 0))
                grid.addLine(to: CGPoint(x: x, y: height))
                grid.move(to: CGPoint(x: 0, y: y))
                grid.addLine(to: CGPoint(x: width, y: y))
                let point = CGPoint(x: x, y: height * (1 - points[index]))
                if index == 0 { line.move(to: point) } else { line.addLine(to: point) }
                ctx.fill(Path(ellipseIn: CGRect(x: point.x - 6, y: point.y - 6, width: 12, height: 12)), with: .color(color))
            }
            ctx.stroke(grid, with: .color(.white.opacity(0.32)), lineWidth: 0.7)
            ctx.stroke(line, with: .color(color), lineWidth: 2)
        }
        .overlay {
            GeometryReader { geo in
                Color.clear.contentShape(Rectangle()).gesture(DragGesture(minimumDistance: 0).onChanged { value in
                    guard geo.size.width > 0, geo.size.height > 0 else { return }
                    let index = handle ?? min(4, max(0, Int((value.startLocation.x * 4 / geo.size.width).rounded())))
                    if handle == nil { before(); handle = index }
                    points[index] = min(1, max(0, 1 - value.location.y / geo.size.height))
                }.onEnded { _ in handle = nil })
            }
        }
        .accessibilityLabel(store.t("Curves") + " · " + store.t(TGPhotoAdjustments.channels[channel]))
        .padding(10).background(.black.opacity(0.5), in: RoundedRectangle(cornerRadius: 12))
    }
}

/// A move, pinch and rotation are one undoable change. Translation uses the photo's axes.
@available(iOS 17.0, *)
struct TGPhotoObject: View {
    let decal: TGPhotoDecal
    let size: CGSize
    let selected: Bool
    let select: () -> Void
    let update: (TGPhotoDecal) -> Void
    @GestureState private var offset = CGSize.zero
    @GestureState private var zoom: CGFloat = 1
    @GestureState private var angle = Angle.zero

    private var transform: some Gesture {
        let move = DragGesture(minimumDistance: 2, coordinateSpace: .named("photo"))
            .updating($offset) { drag, state, _ in state = drag.translation }
        let pinch = MagnifyGesture().updating($zoom) { value, state, _ in state = value.magnification }
        let turn = RotateGesture().updating($angle) { value, state, _ in state = value.rotation }
        return move.simultaneously(with: pinch.simultaneously(with: turn)).onEnded { value in
            var result = decal
            let delta = value.first?.translation ?? .zero
            result.center.x = min(1, max(0, decal.center.x + delta.width / max(size.width, 1)))
            result.center.y = min(1, max(0, decal.center.y + delta.height / max(size.height, 1)))
            result.angle += value.second?.second?.rotation.radians ?? 0
            result.scale = min(5, max(0.15, decal.scale * (value.second?.first?.magnification ?? 1)))
            update(result)
        }
    }

    var body: some View {
        let extent = decal.size(in: size)
        Image(uiImage: decal.image).resizable()
            .frame(width: extent.width, height: extent.height)
            .overlay(Rectangle().stroke(.white, style: StrokeStyle(lineWidth: selected ? 1 : 0, dash: [4, 3])))
            .scaleEffect(min(5, max(0.15, decal.scale * zoom)) / decal.scale)
            .rotationEffect(.radians(decal.angle) + angle)
            .contentShape(Rectangle())
            .gesture(transform)
            .onTapGesture(perform: select)
            .position(x: decal.center.x * size.width + offset.width, y: decal.center.y * size.height + offset.height)
    }
}

@available(iOS 17.0, *)
struct TGPhotoTextSheet: View {
    let store: TGStore
    @State var caption: TGPhotoText
    let accept: (TGPhotoText) -> Void
    @Environment(\.dismiss) private var dismiss
    @FocusState private var typing: Bool
    private var ink: Binding<Color> {
        Binding(get: { Color(uiColor: caption.color) }, set: { caption.color = UIColor($0) })
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(spacing: 14) {
                    if !caption.string.isEmpty {
                        Image(uiImage: caption.image()).resizable().scaledToFit().frame(height: 96)
                    }
                    TextField(store.t("Text"), text: $caption.string, axis: .vertical)
                        .focused($typing).lineLimit(1...5).textFieldStyle(.roundedBorder)
                    TGPhotoColors(store: store, color: ink)
                    Picker(store.t("Text"), selection: $caption.style) {
                        ForEach(TGPhotoText.styles.indices, id: \.self) { i in Text(store.t(TGPhotoText.styles[i])).tag(i) }
                    }.pickerStyle(.segmented)
                    HStack {
                        Picker(store.t("Font"), selection: $caption.font) {
                            ForEach(TGPhotoText.fonts.indices, id: \.self) { i in Text(TGPhotoText.fonts[i]).tag(i) }
                        }.pickerStyle(.menu)
                        Picker(store.t("Alignment"), selection: $caption.alignment) {
                            ForEach(0..<3, id: \.self) { i in
                                Image(systemName: ["text.alignleft", "text.aligncenter", "text.alignright"][i]).tag(i)
                            }
                        }.pickerStyle(.segmented)
                    }
                }.padding()
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle(store.t("Text")).navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t("Done")) { accept(caption); dismiss() }
                        .disabled(caption.string.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
            }
            .onAppear { typing = true }
        }
    }
}

@available(iOS 17.0, *)
struct TGPhotoStickers: View {
    let store: TGStore
    let accept: (UIImage) -> Void
    @StateObject private var picker: TGStickerPicker
    @Environment(\.dismiss) private var dismiss
    @State private var loading = false
    @State private var failed = false

    init(store: TGStore, accept: @escaping (UIImage) -> Void) {
        self.store = store
        self.accept = accept
        _picker = StateObject(wrappedValue: TGStickerPicker(store: store, custom: false))
    }

    private func choose(_ doc: TGStickerDoc) {
        if doc.standard || doc.docID == nil {
            accept(TGPhotoText(string: doc.emoji).image())
            dismiss()
        } else if let id = doc.docID {
            loading = true
            Task {
                let image = await TGEmojiArt.source(store.client.resource("/sticker", ["id": id]))
                guard loading else { return }
                loading = false
                if let image { accept(image); dismiss() } else { failed = true }
            }
        }
    }

    private var grid: some View {
        let side: CGFloat = picker.custom ? 46 : 70
        return ScrollView {
            LazyVGrid(columns: [GridItem(.adaptive(minimum: side))]) {
                ForEach(picker.documents.indices, id: \.self) { index in
                    let doc = picker.documents[index]
                    Button { choose(doc) } label: {
                        if !doc.standard, let id = doc.docID {
                            TGStickerImage(store: store, id: id, emoji: doc.emoji, side: side)
                        } else {
                            Text(doc.emoji).font(.system(size: side * 0.72)).frame(width: side, height: side)
                        }
                    }.buttonStyle(.plain).accessibilityLabel(doc.emoji)
                }
            }
            if picker.more { Button(store.t("More")) { Task { await picker.runSearch(page: true) } } }
        }.scrollDismissesKeyboard(.interactively)
    }

    var body: some View {
        NavigationStack {
            VStack {
                Picker("", selection: Binding(get: { picker.custom }, set: { value in Task { await picker.show(custom: value) } })) {
                    Text(store.t("Stickers")).tag(false)
                    Text(store.t("Emoji")).tag(true)
                }.pickerStyle(.segmented)
                HStack {
                    Menu {
                        ForEach(picker.choices.indices, id: \.self) { i in
                            Button(picker.choices[i].label(store)) { Task { await picker.choose(i) } }
                        }
                    } label: {
                        let name = picker.choices.indices.contains(picker.chosen) ? picker.choices[picker.chosen].label(store) : store.t("Recent")
                        Label(name, systemImage: "square.stack").lineLimit(1)
                    }
                    Spacer()
                    Text(failed ? store.t("Error") : picker.status).font(.caption).foregroundStyle(.secondary)
                }.frame(minHeight: 40)
                grid
            }
            .padding(.horizontal)
            .searchable(text: Binding(get: { picker.query }, set: { picker.search($0) }), placement: .navigationBarDrawer(displayMode: .always))
            .navigationTitle(store.t("Stickers")).navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { dismiss() } } }
            .disabled(loading).overlay { if loading { ProgressView() } }
        }
        .task { await picker.start() }
        .onDisappear { loading = false; picker.stop() }
    }
}
