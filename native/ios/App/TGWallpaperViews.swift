// 4.0 phase 3l: each chat's background behind its messages (wallpapers.js paintChatWallpaper), «Fondo del
// chat» with its editor (openWallpaperMenu, editWallpaper) and a message's words while its chat is translated
// automatically (app.js messageText: «Traducción · Mostrar original»), in «Clásico» and «Moderno».
// TGWallpapers.swift and TGConversation.swift do the work.
import CoreMotion
import PhotosUI
import SwiftUI

// MARK: a message's words while the chat is translated

/// What `message` says, with its formatting: translated when its chat is (app.js messageText), then a line that
/// turns it back to its own words («Traducción · Mostrar original») and again («Traducción»).
@available(iOS 17.0, *)
struct TGMessageBody: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let message: TGMessage
    let font: Font
    let ink: Color
    var linkColor: Color?
    let quiet: Color
    let modern: Bool
    let quoteStyle: TGPeerStyle
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if let translation = conversation.translation(message) {
            let original = conversation.originals.contains(message.id)
            VStack(alignment: .leading, spacing: modern ? 3 : 2) {
                TGRichTextView(store: store, conversation: conversation, text: original ? message.body : translation.text,
                               formats: original ? message.formats : translation.formats, font: font, ink: ink, linkColor: linkColor,
                               emoji: original ? message.emoji : [], quoteStyle: quoteStyle)
                Button { conversation.toggleOriginal(message.id) } label: {
                    Text(original ? store.t("Translation") : store.t("Translation") + " · " + store.t("Show original"))
                        .font(modern ? theme.font(.footnote) : theme.ems(0.78)).foregroundStyle(quiet)
                }
                .buttonStyle(.plain)
            }
        } else if (store.asciiText || (message.formats.isEmpty && message.emoji.isEmpty)),
                  !store.textLinks || !TGTextLink.mayContainLink(message.body) {
            Text(message.body).font(font).foregroundStyle(ink).tgMessageText(theme)
        } else {
            TGRichTextView(store: store, conversation: conversation, text: message.body, formats: message.formats, font: font, ink: ink,
                           linkColor: linkColor, emoji: message.emoji, quoteStyle: quoteStyle)
        }
    }
}

// MARK: the background behind a chat's messages

/// The picture or pattern files already read, by address (the last few).
@MainActor
private enum TGWallpaperCache {
    static let pictures: NSCache<NSURL, UIImage> = {
        let cache = NSCache<NSURL, UIImage>()
        cache.countLimit = 6
        cache.totalCostLimit = 32 * 1024 * 1024
        return cache
    }()
    static let patterns: NSCache<NSURL, TGPatternBox> = {
        let cache = NSCache<NSURL, TGPatternBox>()
        cache.countLimit = 8
        return cache
    }()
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

/// What `peer`'s screen shows behind its messages (wallpapers.js paintChatWallpaper): its background, or the
/// interface's picture. Telegram's background is asked for when the chat follows Telegram's.
@available(iOS 17.0, *)
struct TGChatBackdropView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var wallpapers: TGWallpapers
    let peer: Int64

    var body: some View {
        Group {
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
    @State private var picture: UIImage?
    @State private var pattern: TGPattern?
    @StateObject private var tilt = TGTilt()
    @Environment(\.scenePhase) private var phase

    var body: some View {
        GeometryReader { box in
            let moving = motion && !theme.reduceMotion
            Group {
                if vector {
                    if let pattern { TGPatternCanvas(pattern: pattern) }
                } else if let picture {
                    Image(uiImage: picture).resizable().scaledToFill()
                        .frame(width: box.size.width, height: box.size.height)
                }
            }
            .frame(width: box.size.width, height: box.size.height)
            .scaleEffect(moving ? 1.15 : 1)
            .offset(x: moving ? tilt.x * box.size.width * 0.07 : 0, y: moving ? tilt.y * box.size.height * 0.07 : 0)
            .clipped()
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
        .onChange(of: motion && !theme.reduceMotion && phase == .active, initial: true) { _, active in
            if active { tilt.start() } else { tilt.stop() }
        }
        .onDisappear { tilt.stop() }
        .task(id: url) { await load() }
    }

    /// The file, from the cache or the core; the last one stays until the new one is ready.
    private func load() async {
        let key = url as NSURL
        if vector {
            if let known = TGWallpaperCache.patterns.object(forKey: key) {
                pattern = known.pattern
                return
            }
            guard let (data, response) = try? await URLSession.shared.data(from: url),
                  (response as? HTTPURLResponse)?.statusCode == 200, data.count <= TGPattern.limit else { return }
            let read = await Task.detached(priority: .userInitiated) { TGPattern.parse(data) }.value
            guard let read, !Task.isCancelled else { return }
            TGWallpaperCache.patterns.setObject(TGPatternBox(read), forKey: key)
            pattern = read
        } else {
            if let known = TGWallpaperCache.pictures.object(forKey: key) {
                picture = known
                return
            }
            guard let (data, response) = try? await URLSession.shared.data(from: url),
                  (response as? HTTPURLResponse)?.statusCode == 200, let image = UIImage(data: data), !Task.isCancelled else { return }
            let ready = await image.byPreparingForDisplay() ?? image
            guard !Task.isCancelled else { return }
            let bytes = ready.cgImage.map { $0.height * $0.bytesPerRow } ?? 0
            TGWallpaperCache.pictures.setObject(ready, forKey: key, cost: bytes)
            picture = ready
        }
    }
}

/// How far the phone leans from where it was when the chat opened, -1 to 1 on each side.
@MainActor
final class TGTilt: ObservableObject {
    @Published private var offset = CGPoint.zero
    var x: CGFloat { offset.x }
    var y: CGFloat { offset.y }
    private var sensor: CMMotionManager?
    private var origin: (CGFloat, CGFloat)?

    func start() {
        let motion = sensor ?? CMMotionManager()
        guard motion.isDeviceMotionAvailable, !motion.isDeviceMotionActive else { return }
        sensor = motion
        origin = nil
        motion.deviceMotionUpdateInterval = 1.0 / 30
        motion.startDeviceMotionUpdates(to: .main) { [weak self] data, _ in
            guard let self, self.sensor?.isDeviceMotionActive == true, let gravity = data?.gravity else { return }
            let now = (CGFloat(gravity.x), CGFloat(gravity.y))
            let base = self.origin ?? now
            if self.origin == nil { self.origin = now }
            // Slowly, as the web follows the pointer.
            let dx = (min(1, max(-1, -(now.0 - base.0) * 2.5)) - self.x) * 0.15
            let dy = (min(1, max(-1, (now.1 - base.1) * 2.5)) - self.y) * 0.15
            if abs(dx) > 0.003 || abs(dy) > 0.003 {
                self.offset = CGPoint(x: self.x + dx, y: self.y + dy)
            }
        }
    }

    func stop() {
        sensor?.stopDeviceMotionUpdates()
        sensor = nil
        if offset != .zero { offset = .zero }
    }
}

/// The pattern as the web draws its SVG: the colours' gradient, and over it the drawing in black or white,
/// covering the place (xMidYMid slice).
@available(iOS 17.0, *)
struct TGPatternCanvas: View {
    let pattern: TGPattern

    var body: some View {
        Canvas { context, size in
            let box = pattern.viewBox
            let scale = max(size.width / box.width, size.height / box.height)
            context.translateBy(x: (size.width - box.width * scale) / 2, y: (size.height - box.height * scale) / 2)
            context.scaleBy(x: scale, y: scale)
            context.translateBy(x: -box.minX, y: -box.minY)
            // The gradient in the box's own units (as SVG's objectBoundingBox), turned about its middle.
            var unit = context
            unit.concatenate(CGAffineTransform(a: box.width, b: 0, c: 0, d: box.height, tx: box.minX, ty: box.minY))
            let turn = CGAffineTransform(translationX: -0.5, y: -0.5)
                .concatenating(CGAffineTransform(rotationAngle: pattern.rotation * .pi / 180))
                .concatenating(CGAffineTransform(translationX: 0.5, y: 0.5))
            let colors = pattern.colors.map { value in
                Color(red: Double((value >> 16) & 0xff) / 255, green: Double((value >> 8) & 0xff) / 255, blue: Double(value & 0xff) / 255)
            }
            let stops = colors.count == 1 ? [colors[0], colors[0]] : colors
            unit.fill(Path(CGRect(x: 0, y: 0, width: 1, height: 1)),
                      with: .linearGradient(Gradient(colors: stops), startPoint: CGPoint.zero.applying(turn),
                                            endPoint: CGPoint(x: 0, y: 1).applying(turn)))
            // The whole drawing at the pattern's intensity (where paths cross it is not darker).
            let ink: Color = pattern.white ? .white : .black
            var group = context
            group.opacity = pattern.opacity
            group.drawLayer { layer in
                for shape in pattern.shapes {
                    let path = Path(shape.path).applying(shape.transform)
                    if shape.fill { layer.fill(path, with: .color(ink), style: FillStyle(eoFill: shape.evenOdd)) }
                    if shape.stroke {
                        // The width is the path's own: it grows with its transform.
                        var local = layer
                        local.concatenate(shape.transform)
                        local.stroke(Path(shape.path), with: .color(ink),
                                     style: StrokeStyle(lineWidth: shape.strokeWidth, lineCap: shape.cap, lineJoin: shape.join,
                                                        miterLimit: shape.miter))
                    }
                }
            }
        }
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
            .tgChoiceSheet(store, item: $wallpapers.sheet, modern: modern, onDismiss: wallpapers.sheetGone, choices: choices) { sheet in
                switch sheet {
                case .menu, .restore:
                    if let menu = choices(sheet) {
                        TGWallpaperChoices(store: store, wallpapers: wallpapers, title: menu.title, modern: modern, items: menu.items)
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

/// A list of choices in a sheet; a choice closes it, then starts its work.
@available(iOS 17.0, *)
/// 4.1: «Fondos de Telegram» as Telegram shows them: a grid of small pictures, the light ones and the dark ones.
@available(iOS 17.0, *)
private struct TGWallpaperGallery: View {
    @ObservedObject var store: TGStore
    @ObservedObject var wallpapers: TGWallpapers
    let chat: TGChat
    let records: [TGGalleryWallpaper]
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var dark = false

    private var shown: [TGGalleryWallpaper] { records.filter { $0.dark == dark } }
    private var hasDark: Bool { records.contains(where: \.dark) }

    private var grid: some View {
        ScrollView {
            if hasDark {
                Picker("", selection: $dark) {
                    Text(store.t("Light")).tag(false)
                    Text(store.t("Dark")).tag(true)
                }
                .pickerStyle(.segmented)
                .padding(.horizontal, 16)
                .padding(.bottom, 8)
            }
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
                            Button(store.t("Cancelar")) { wallpapers.sheet = nil }.foregroundStyle(theme.controlStrong)
                        }
                    }
            }
            .presentationDetents([.large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: store.t("Telegram backgrounds")) {
                grid.frame(maxHeight: UIScreen.main.bounds.height * 0.62)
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
    @State private var picture: UIImage?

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
        Color.clear
            .aspectRatio(9.0 / 16.0, contentMode: .fit)
            .overlay {
                if let picture {
                    Image(uiImage: picture).resizable().scaledToFill()
                } else {
                    fill
                }
            }
            .clipShape(shape)
            .overlay(shape.stroke(theme.text.opacity(0.12), lineWidth: 1))
            .contentShape(shape)
            .task(id: record.id) {
                guard picture == nil, let url = await wallpapers.preview(record),
                      let (data, _) = try? await URLSession.shared.data(from: url) else { return }
                picture = UIImage(data: data)
            }
    }
}

@available(iOS 17.0, *)
private struct TGWallpaperChoices: View {
    @ObservedObject var store: TGStore
    @ObservedObject var wallpapers: TGWallpapers
    let title: String
    let modern: Bool
    let items: [TGSettingItem]
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if modern {
            NavigationStack {
                List {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                        Button(item.text) { wallpapers.then(item.work) }.foregroundStyle(theme.text)
                    }
                    .listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                }
                .scrollContentBackground(.hidden)
                .background(theme.fill(theme.background))
                .navigationTitle(title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(store.t("Cancelar")) { wallpapers.sheet = nil }.foregroundStyle(theme.controlStrong)
                    }
                }
            }
            .presentationDetents([.medium, .large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: title) {
                TGSheetScroll(maxHeight: UIScreen.main.bounds.height * 0.55) {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                        TGSheetItem(item.text) { wallpapers.then(item.work) }
                    }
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
        .clipShape(RoundedRectangle(cornerRadius: corner))
        .overlay(RoundedRectangle(cornerRadius: corner).stroke(theme.line, lineWidth: 1))
        .frame(maxWidth: .infinity)
        .accessibilityElement()
        .accessibilityLabel(store.t("Preview"))
    }

    /// One colour, changed with the system's picker; «+» adds one (four at most) and «−» takes the last away;
    /// «Restablecer» gives the background's own colours back.
    private func colors(_ editor: TGWallpaperEditor) -> some View {
        VStack(alignment: .leading, spacing: 10) {
        HStack(spacing: 12) {
            ForEach(Array(editor.colors.enumerated()), id: \.offset) { index, value in
                ColorPicker(store.t("Color") + " \(index + 1)", selection: Binding(get: { tgHexColor(value) }, set: { color in
                    let hex = tgHex(color)
                    wallpapers.change { if index < $0.colors.count { $0.colors[index] = hex } }
                }), supportsOpacity: false)
                .labelsHidden()
                .accessibilityLabel(store.t("Color") + " \(index + 1)")
            }
            if editor.colors.count < 4 {
                button("+") { wallpapers.change { $0.colors.append("#79a9ba") } }
                    .accessibilityLabel("+")
            }
            if editor.colors.count > 1 {
                button("−") { wallpapers.change { $0.colors.removeLast() } }
                    .accessibilityLabel("−")
            }
            Spacer(minLength: 0)
        }
        if !editor.ownColorsShown {
            if modern {
                Button(store.t("Restablecer")) { wallpapers.change { $0.colors = $0.ownColors } }
                    .font(theme.font(.body)).foregroundStyle(theme.controlStrong).buttonStyle(.plain)
            } else {
                TGButton(store.t("Restablecer")) { wallpapers.change { $0.colors = $0.ownColors } }
            }
        }
        }
    }

    @ViewBuilder
    private func button(_ text: String, action: @escaping () -> Void) -> some View {
        if modern {
            Button(action: action) {
                Text(text).font(theme.font(.title3, bold: true)).foregroundStyle(theme.controlStrong)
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
                    Text(label).foregroundStyle(theme.text)
                    Spacer()
                    Text(shown).foregroundStyle(theme.secondary)
                }
                Slider(value: Binding(get: { Double(value) }, set: { set(Int(($0 / Double(step)).rounded()) * step) }),
                       in: Double(range.lowerBound)...Double(range.upperBound), step: Double(step))
                    .tint(theme.controlStrong)
                    .accessibilityLabel(label)
            }
        } else {
            HStack(spacing: theme.emLength(0.4)) {
                Text(label).font(theme.ems(0.9)).foregroundStyle(theme.text)
                Spacer(minLength: 0)
                TGButton("−", label: label + " −") { set(max(range.lowerBound, value - step)) }.disabled(value <= range.lowerBound)
                Text(shown).font(theme.ems(0.9)).foregroundStyle(theme.strong)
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
            TGSheetScroll(maxHeight: UIScreen.main.bounds.height * 0.7) {
                VStack(alignment: .leading, spacing: theme.emLength(0.6)) {
                    preview(editor)
                    if editor.editableColors {
                        Text(store.t("Color")).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                        colors(editor)
                        slider(store.t("Rotation"), shown: "\(editor.rotation)°", value: editor.rotation, range: 0...315, step: 45) { value in
                            wallpapers.change { $0.rotation = value }
                        }
                    }
                    if editor.pattern {
                        slider(store.t("Intensity"), shown: "\(editor.intensity)", value: editor.intensity, range: -100...100, step: 10) { value in
                            wallpapers.change { $0.intensity = value }
                        }
                    }
                    TGComposeToggle(label: store.t("Motion"), isOn: Binding(get: { editor.motion }, set: { on in wallpapers.change { $0.motion = on } }),
                                    modern: false)
                    if editor.blurs {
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
                TGButton(store.t("Apply"), primary: true, action: apply).disabled(editor.busy)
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
                }
                if editor.editableColors {
                    Section {
                        colors(editor)
                        slider(store.t("Rotation"), shown: "\(editor.rotation)°", value: editor.rotation, range: 0...315, step: 45) { value in
                            wallpapers.change { $0.rotation = value }
                        }
                    } header: {
                        Text(store.t("Color")).foregroundStyle(theme.secondary)
                    }
                    .listRowBackground(theme.text.opacity(0.06))
                }
                Section {
                    if editor.pattern {
                        slider(store.t("Intensity"), shown: "\(editor.intensity)", value: editor.intensity, range: -100...100, step: 10) { value in
                            wallpapers.change { $0.intensity = value }
                        }
                    }
                    TGComposeToggle(label: store.t("Motion"), isOn: Binding(get: { editor.motion }, set: { on in wallpapers.change { $0.motion = on } }),
                                    modern: true)
                    if editor.blurs {
                        TGComposeToggle(label: store.t("Blur"), isOn: Binding(get: { editor.blur }, set: { on in wallpapers.change { $0.blur = on } }),
                                        modern: true)
                    }
                }
                .listRowBackground(theme.text.opacity(0.06))
                Section {
                    if theme.systemMenus {
                        Picker(store.t("Apply to"), selection: Binding(get: { editor.sync }, set: { choice in
                            wallpapers.change { $0.sync = choice }
                        })) {
                            ForEach(editor.syncChoices, id: \.self) { choice in
                                Text(tgSyncLabel(store, choice, editor.chat)).tag(choice)
                            }
                        }
                        .pickerStyle(.menu)
                    } else {
                        ForEach(editor.syncChoices, id: \.self) { choice in
                            Button { wallpapers.change { $0.sync = choice } } label: {
                                HStack {
                                    Text(tgSyncLabel(store, choice, editor.chat)).foregroundStyle(theme.text)
                                    Spacer()
                                    if editor.sync == choice { Image(systemName: "checkmark").foregroundStyle(theme.controlStrong) }
                                }
                            }
                            .accessibilityAddTraits(editor.sync == choice ? .isSelected : [])
                        }
                    }
                } header: {
                    if !theme.systemMenus { Text(store.t("Apply to")).foregroundStyle(theme.secondary) }
                } footer: {
                    problem(editor)
                }
                .listRowBackground(theme.text.opacity(0.06))
            }
            .font(theme.font(.body))
            .scrollContentBackground(.hidden)
            .background(theme.background)
            .navigationTitle(store.t("Preview and edit"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar")) { wallpapers.closeEditor() }.foregroundStyle(theme.controlStrong).disabled(editor.busy)
                }
                ToolbarItem(placement: .confirmationAction) {
                    if editor.busy {
                        ProgressView().tint(theme.strong)
                    } else {
                        Button(store.t("Apply"), action: apply).bold().foregroundStyle(theme.controlStrong)
                    }
                }
            }
        }
        .presentationDetents([.large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.background)
    }
}
