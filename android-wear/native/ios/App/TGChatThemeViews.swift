// Telegram colour themes for native conversations. The app's own design, palette and effects stay intact.
import SwiftUI

/// Telegram's 33 pt cap has a 6 pt extension. Build the two immutable
/// masks once. The curved lip and the smaller-radius lip both meet the
/// same elliptical cutout. The body still uses this design's own radii.
@available(iOS 17.0, *)
private enum TGChatTail {
    static let curved = mask(curved: true)
    static let compact = mask(curved: false)

    private static func mask(curved: Bool) -> Path {
        let join = Path(CGRect(x: 16.5, y: 16, width: 16.5, height: 9))
        let cutout = Path(ellipseIn: CGRect(x: 33, y: 14, width: 23, height: 21))
        var lip = Path()
        if curved {
            lip.move(to: CGPoint(x: 24, y: 24.5))
            lip.addQuadCurve(to: CGPoint(x: 37.5, y: 33), control: CGPoint(x: 24, y: 33))
            lip.addQuadCurve(to: CGPoint(x: 51, y: 24.5), control: CGPoint(x: 51, y: 33))
            lip.closeSubpath()
        } else {
            lip.addRect(CGRect(x: 22, y: 24.5, width: 29, height: 8.5))
        }
        return lip.union(join).subtracting(cutout).intersection(Path(CGRect(x: 0, y: 0, width: 39, height: 33)))
    }
}

/// Keep the text, media and timestamps in their original boxes. Only the
/// painting and hit region extend into the outer padding. One path serves
/// the fill, outline and the hole in the chat's wallpaper blur.
@available(iOS 17.0, *)
struct TGChatBubbleOutline<Base: Shape>: Shape {
    var base: Base
    let out: Bool
    let rtl: Bool
    let tail: Bool
    let radius: CGFloat
    var edge: Edge.Set { out ? .trailing : .leading }
    var extra: CGFloat { tail ? 6 : 0 }
    var layoutDirectionBehavior: LayoutDirectionBehavior { tail ? .fixed : base.layoutDirectionBehavior }
    var animatableData: Base.AnimatableData {
        get { base.animatableData }
        set { base.animatableData = newValue }
    }

    func path(in rect: CGRect) -> Path {
        guard tail, rect.width > extra, rect.height > 0 else { return base.path(in: rect) }
        let right = out != rtl
        let box = CGRect(x: rect.minX + (right ? 0 : extra), y: rect.minY, width: rect.width - extra, height: rect.height)
        let scale = min(1, box.width / 33, box.height / 33)
        let end = right ? box.maxX : box.minX
        let xScale = right ? scale : -scale
        let transform = CGAffineTransform(a: xScale, b: 0, c: 0, d: scale, tx: end - 33 * xScale, ty: box.maxY - 33 * scale)
        let tip = radius >= 14 ? TGChatTail.curved : TGChatTail.compact
        return base.path(in: box).union(tip.applying(transform))
    }
}

@available(iOS 17.0, *)
extension EnvironmentValues {
    @Entry var tgBubbleViewport: CGSize = .zero
}

/// Keep the bubble's static view type small without erasing child identities or
/// introducing layout containers. A single nested tuple of all the possible
/// attachments, reply, text and reactions can exhaust the iPhone's main stack
/// as SwiftUI copies it through gesture and background modifiers on resume.
@available(iOS 17.0, *)
struct TGBubbleSection<Content: View>: View {
    private let content: @MainActor () -> Content

    init(@ViewBuilder content: @escaping @MainActor () -> Content) {
        self.content = content
    }

    var body: some View { content() }
}

@available(iOS 17.0, *)
extension View {
    /// Apply one modifier to the row. Only the paint branches, never the message subtree.
    func tgChatBubble<S: Shape>(_ theme: TGTheme, out: Bool, fill: Color, shape: S) -> some View {
        background {
            Group {
                if !out, theme.bubbles, fill != .clear {
                    TGIncomingFill(theme: theme, fill: fill).clipShape(shape)
                } else if out, theme.bubbles, fill != .clear, let paint = theme.outgoingPaint {
                    shape.fill(paint.fill)
                } else if out && theme.bubbles && theme.outgoingGradient.count > 1 {
                    Color.clear
                        .overlay { TGMessageGradient(colors: theme.outgoingGradient, animated: theme.animateGradient && !theme.reduceMotion) }
                        .clipShape(shape)
                } else {
                    shape.fill(fill)
                }
            }
            .accessibilityHidden(true)
            .allowsHitTesting(false)
        }
    }
}

/// Outgoing bubbles of a gradient theme. 5.1: as Telegram, one gradient as tall as the window, each bubble showing
/// the part of it where it is (they each drew a gradient of their own), placed while drawing (`visualEffect`): the
/// animated one read its place through a `GeometryReader`, which built every bubble again on each frame of a scroll.
@available(iOS 17.0, *)
private struct TGMessageGradient: View {
    let colors: [Color]
    let animated: Bool
    /// False for a preview that shows the whole gradient in its own bubble (the theme editor's sample).
    var screenWide = true
    @Environment(\.accessibilityReduceMotion) private var reduced
    @Environment(\.tgMenuPreview) private var menuPreview
    @Environment(\.tgBubbleViewport) private var viewport

    var body: some View {
        // The menu has its own moving coordinate space. A window-sized gradient
        // offset in global coordinates would leave half the outgoing bubble clear.
        if screenWide && !menuPreview && viewport.width > 0 && viewport.height > 0 {
            let window = viewport
            let sway = animated && !reduced
            // Animated, the gradient runs corner to corner over a window and a half and drifts sideways as the
            // bubble crosses the screen, so its colours move while scrolling; the drift depends only on the place
            // on the screen, so bubbles side by side still match.
            LinearGradient(colors: colors, startPoint: sway ? .topLeading : .top, endPoint: sway ? .bottomTrailing : .bottom)
                .frame(width: window.width * (sway ? 1.5 : 1), height: window.height)
                .visualEffect { content, proxy in
                    let frame = proxy.frame(in: .global)
                    let drift = sway ? (0.5 + 0.5 * sin(frame.midY / 155)) * window.width * 0.5 : 0
                    return content.offset(x: -frame.minX - drift, y: -frame.minY)
                }
        } else {
            LinearGradient(colors: colors, startPoint: .topLeading, endPoint: .bottomTrailing)
        }
    }
}

@available(iOS 17.0, *)
struct TGChatThemeViews: View {
    @ObservedObject var store: TGStore
    @ObservedObject var wallpapers: TGWallpapers
    let chat: TGChat
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var choices: [TGChatTheme] = []
    @State private var loaded = false
    @State private var selected = ""
    @State private var dark = false
    @State private var shownOnce = false
    @State private var loading = true
    @State private var downloading: String?
    @State private var saving = false
    @State private var problem: String?
    @State private var editing: TGThemeDraft?

    private var choice: TGChatTheme? { choices.first { $0.id == selected } }

    private func selection(_ night: Bool) -> String {
        wallpapers.look.themes[chat.target]?.variant(night)?.id ?? ""
    }

    private func select(_ entry: TGChatTheme?) {
        problem = nil
        if let entry, entry.document {
            downloading = entry.id
            return
        }
        if let entry, entry.variant(dark) == nil { dark.toggle() }
        selected = entry?.id ?? ""
    }

    private func resolveDocument() async {
        guard let id = downloading else { return }
        defer { if downloading == id { downloading = nil } }
        do {
            let rows = try await wallpapers.themes(chat, id: id)
            guard !Task.isCancelled, downloading == id else { return }
            guard let item = rows.first(where: { $0.id == id && !$0.document }),
                  let index = choices.firstIndex(where: { $0.id == id }) else {
                problem = store.t("Error")
                return
            }
            choices[index] = item
            select(item)
        } catch { if !Task.isCancelled { problem = store.failureText(error) } }
    }

    private func tilePaint(_ palette: TGChatPalette?, adaptive: Bool, source: TGIncomingSource) -> AnyShapeStyle {
        let fallback = palette.map { Color(hex: $0.incoming) } ?? theme.panel
        if adaptive {
            var base = store.theme
            base.dark = true
            base.bubbles = true
            let result = base.conversation(palette, source: source)
            if let paint = result.incomingPaint { return paint.fill }
            return AnyShapeStyle(result.bubbleIn ?? fallback)
        }
        return AnyShapeStyle(fallback)
    }

    private func tile(_ entry: TGChatTheme?) -> some View {
        let id = entry?.id ?? ""
        let chosen = selected == id
        let palette = entry?.variant(dark) ?? entry?.variant(!dark)
        let background = palette?.colors.map { Color(hex: $0) } ?? []
        let shape = RoundedRectangle(cornerRadius: modern ? 15 : theme.buttonRadius)
        let adaptive = dark && (wallpapers.look.adaptiveThemes[palette?.id ?? id] ?? wallpapers.look.adaptiveIncoming)
        let source = wallpapers.look.sourceThemes[palette?.id ?? id] ?? wallpapers.look.incomingSource
        let paint = tilePaint(palette, adaptive: adaptive, source: source)
        return Button { select(entry) } label: {
            VStack(spacing: 5) {
                ZStack {
                    LinearGradient(colors: background.isEmpty ? [theme.panel, theme.background] : background,
                                   startPoint: .topLeading, endPoint: .bottomTrailing)
                    if downloading == id {
                        ProgressView()
                    } else if entry?.document == true {
                        Image(systemName: "icloud.and.arrow.down").font(.title2)
                    } else {
                        VStack(spacing: 8) {
                            Capsule().fill(paint)
                                .opacity(adaptive ? 0.9 : 1)
                                .frame(width: 46, height: 18).frame(maxWidth: .infinity, alignment: .leading)
                            Capsule().fill(LinearGradient(colors: palette?.outgoing.map { Color(hex: $0) } ?? [theme.strong],
                                                          startPoint: .topLeading, endPoint: .bottomTrailing))
                                .frame(width: 61, height: 22).frame(maxWidth: .infinity, alignment: .trailing)
                            Text(entry?.emoticon ?? "").font(.title2).frame(height: 28)
                        }.padding(12)
                    }
                }
                .frame(height: 114)
                .clipShape(shape)
                .overlay(shape.strokeBorder(chosen ? theme.strong : theme.line, lineWidth: chosen ? 3 : 1))
                .overlay(alignment: .topTrailing) {
                    if chosen {
                        Image(systemName: "checkmark.circle.fill").symbolRenderingMode(.palette)
                            .foregroundStyle(theme.background, theme.strong).padding(5)
                    }
                }
                Text(entry?.name ?? store.t("Default")).font(theme.font(.caption, bold: chosen))
                    .foregroundStyle(chosen ? theme.strong : theme.text).lineLimit(2, reservesSpace: true)
                    .minimumScaleFactor(0.8).multilineTextAlignment(.center)
            }
        }.buttonStyle(.plain).accessibilityAddTraits(chosen ? .isSelected : [])
    }

    private func section(_ title: String) -> some View {
        Text(store.t(title)).font(theme.font(.subheadline, bold: true)).foregroundStyle(theme.textStyle)
            .frame(maxWidth: .infinity, alignment: .leading)
    }

    private var catalogue: some View {
        let saved = choices.filter { chat.isAll && $0.saved }
        let shared = choices.filter { (!chat.isAll || !$0.saved) && $0.variant(dark) != nil }
        return ScrollView {
            TGIncomingPreference(wallpapers: wallpapers, chat: chat,
                                 themeID: choice?.variant(dark)?.id ?? choice?.id, night: dark)
                .id(selected).padding(.bottom, 10)
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 94), spacing: 10)], spacing: 14) {
                if !saved.isEmpty {
                    Section {
                        ForEach(saved) { item in tile(item) }
                    } header: { section("My themes") }
                }
                Section {
                    tile(nil)
                    ForEach(shared) { item in tile(item) }
                } header: { if !saved.isEmpty { section("Telegram chat themes") } }
            }
        }
    }

    private var browser: some View {
        VStack(spacing: 14) {
            Picker(store.t("Preview"), selection: Binding(get: { dark }, set: { value in
                dark = value
                if chat.isAll, choice?.creator == true, choice?.variant(value) == nil { return }
                if chat.isAll || choice?.variant(value) == nil { selected = selection(value) }
            })) {
                Text(store.t("Light")).tag(false)
                Text(store.t("Dark")).tag(true)
            }.pickerStyle(.segmented)
            // 5.1: over the catalogue instead of above it, which pushed it down and back up on every reload.
            catalogue.overlay { if loading { ProgressView() } }
            if let problem { Text(problem).font(.footnote).foregroundStyle(theme.danger) }
            if chat.isAll {
                if let choice {
                    Text(choice.name).font(theme.font(.subheadline, bold: true)).lineLimit(2).foregroundStyle(theme.textStyle)
                }
                HStack {
                    Button { editing = TGThemeDraft(nil, dark: dark, copy: false) } label: {
                        Label(store.t("New theme"), systemImage: "plus")
                    }
                    Spacer()
                    if let choice, !choice.document {
                        Button { editing = TGThemeDraft(choice, dark: dark, copy: !choice.creator) } label: {
                            Label(store.t(choice.creator ? "Edit theme" : "Edit a copy"), systemImage: "pencil")
                        }
                    }
                    if let link = choice?.link {
                        ShareLink(item: link) { Label(store.t("Share"), systemImage: "square.and.arrow.up").labelStyle(.iconOnly) }
                    }
                }.font(theme.font(.subheadline))
            } else {
                Text(store.t("Visible to everyone in this chat.")).font(.footnote).foregroundStyle(theme.secondaryStyle)
            }
            HStack {
                Button(store.t("Cancelar")) { wallpapers.sheet = nil }
                Spacer()
                if saving { ProgressView() }
                Button(store.t("Apply")) {
                    saving = true
                    Task {
                        defer { saving = false }
                        do {
                            try await wallpapers.setTheme(chat, id: selected, dark: dark)
                            wallpapers.sheet = nil
                        } catch { problem = store.failureText(error) }
                    }
                }.bold().disabled(!loaded || loading || (selected != "" && choice?.variant(dark) == nil))
            }.frame(minHeight: 44)
        }
        .padding(.horizontal, 16)
        .disabled(saving || downloading != nil)
        .navigationTitle(store.t("Telegram chat themes"))
        .navigationBarTitleDisplayMode(.inline)
        .background(theme.backgroundStyle)
    }

    var body: some View {
        NavigationStack {
            browser
                .navigationDestination(item: $editing) { draft in
                    TGCloudThemeEditor(store: store, wallpapers: wallpapers, chat: chat, modern: modern, draft: draft) {
                        editing = nil
                        await reload()
                    }
                }
        }
        .tint(theme.controlStrong)
        .presentationDetents([.large])
        .interactiveDismissDisabled(saving || editing != nil)
        .task(id: downloading) { await resolveDocument() }
        .presentationBackground(theme.background)
        // 5.1: before the first frame (set in the task, the light preview showed for a moment in a dark theme).
        .onAppear { if !shownOnce { shownOnce = true; dark = theme.dark } }
        .task { await reload() }
    }

    private func reload() async {
        loading = true
        loaded = false
        defer { loading = false }
        do {
            choices = try await wallpapers.themes(chat)
            selected = selection(dark)
            loaded = true
            problem = nil
        } catch { problem = store.failureText(error) }
    }
}

private struct TGThemeDraft: Hashable {
    let id, sourceID: String
    let dark: Bool
    var name: String
    private let original: TGChatPalette?
    private let initialColors: [String]
    var colors, outgoing, incoming, accent: [String]
    private let baselineIncoming: String
    var manualIncoming: Bool { incoming != [baselineIncoming] || original?.incomingCustom == true }
    var tinted: Bool { original?.incomingTinted == true }
    var outbox, pattern, photo: String
    var motion, blur: Bool
    var intensity, rotation: Int
    var animated: Bool

    init(_ choice: TGChatTheme?, dark: Bool, copy: Bool) {
        let palette = choice?.variant(dark) ?? choice?.variant(!dark)
        self.dark = dark
        original = choice?.variant(dark)
        id = copy ? "" : choice?.id ?? ""
        sourceID = copy ? choice?.id ?? "" : ""
        name = choice?.name ?? ""
        baselineIncoming = dark ? (palette?.incomingTinted == true ? "#25354a" : "#182533") : "#ffffff"
        incoming = palette?.incomingColors ?? []
        if incoming.isEmpty { incoming = [palette?.incoming ?? baselineIncoming] }
        let background = palette?.colors ?? []
        colors = background.isEmpty ? (dark ? ["#18293e", "#353150"] : ["#b6d59f", "#e7e5b7"]) : background
        initialColors = colors
        outgoing = palette?.outgoing ?? (dark ? ["#4057ad", "#754abb"] : ["#95e19d", "#a9e3ca"])
        accent = palette?.accentColors ?? []
        if accent.isEmpty { accent = [palette?.accent ?? (dark ? "#78bdff" : "#1884cb")] }
        photo = palette?.photo ?? ""
        motion = palette?.motion ?? false
        blur = palette?.blur ?? false
        outbox = palette?.outbox ?? (dark ? "#dfedff" : "#166141")
        pattern = palette?.pattern ?? ""
        intensity = palette?.intensity ?? (dark ? -50 : 50)
        rotation = palette?.rotation ?? 0
        animated = palette?.animated ?? false
    }

    var sameBackground: Bool {
        initialColors == colors && original?.rotation == rotation && original?.intensity == intensity
            && original?.motion == motion && original?.blur == blur
            && (original?.photo == photo || (!photo.isEmpty && original?.photo == photo.components(separatedBy: "-d")[0]))
            && (original?.pattern == pattern || (!pattern.isEmpty && original?.pattern == pattern.components(separatedBy: "-d")[0]))
    }

    var settings: JSONValue {
        return .object(["keep_background": .bool(sameBackground), "colors": .array(colors.map(JSONValue.string)),
                 "source_id": .string(sourceID),
                 "outgoing": .array(outgoing.map(JSONValue.string)),
                 "accent": .string(accent[0]),
                 "accent_colors": .array(accent.count == 1 ? [] : accent.map(JSONValue.string)),
                 "incoming_colors": .array(manualIncoming ? incoming.map(JSONValue.string) : []),
                 "photo": .string(photo), "blur": .bool(!photo.isEmpty && blur), "motion": .bool(motion),
                 "outbox": .string(outbox), "pattern": .string(pattern),
                 "rotation": .number(Double(rotation)), "intensity": .number(Double(intensity)),
                 "animated": .bool(animated && outgoing.count > 1)])
    }
}

/// Keep the pattern and chat content still while the gradient plays. Plain multicolour
/// wallpapers blend the four corners, matching the core's wallpaper renderer.
@available(iOS 17.0, *)
private struct TGThemeBackground: View, Animatable {
    let colors: [Color]
    let corners: Bool
    var degrees: Double
    nonisolated var animatableData: Double {
        get { degrees }
        set { degrees = newValue }
    }

    var body: some View {
        let angle = degrees * .pi / 180
        let x = -sin(angle) / 2, y = cos(angle) / 2
        let start = UnitPoint(x: 0.5 - x, y: 0.5 - y)
        let end = UnitPoint(x: 0.5 + x, y: 0.5 + y)
        if corners && colors.count >= 3 {
            let left = UnitPoint(x: 0.5 - y, y: 0.5 + x)
            let right = UnitPoint(x: 0.5 + y, y: 0.5 - x)
            LinearGradient(colors: [colors[0], colors[1]], startPoint: left, endPoint: right)
                .overlay {
                    LinearGradient(colors: [colors.count == 4 ? colors[3] : colors[0], colors[2]], startPoint: left, endPoint: right)
                        .mask(LinearGradient(colors: [.clear, .white], startPoint: start, endPoint: end))
                }
        } else {
            LinearGradient(colors: colors, startPoint: start, endPoint: end)
        }
    }
}

@available(iOS 17.0, *)
private struct TGCloudThemeEditor: View {
    @ObservedObject var store: TGStore
    @ObservedObject var wallpapers: TGWallpapers
    let chat: TGChat
    let modern: Bool
    @State var draft: TGThemeDraft
    let saved: () async -> Void
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @Environment(\.accessibilityReduceMotion) private var reduced
    @State private var tab = 0
    @State private var index = 0
    @State private var page = 0
    @State private var received = false
    @State private var adaptation: Bool?
    @State private var changedAdaptation = false
    @State private var sourceOverride: TGIncomingSource?
    @State private var changedSource = false
    @State private var photoGallery = false
    @State private var patterns: [TGGalleryWallpaper] = []
    @State private var preview: String?
    @State private var showPatterns = false
    @State private var turn: Double = 0
    @State private var saving = false
    @State private var problem: String?
    @State private var hexValid = true

    private var swatches: [String] {
        switch tab {
        case 0: draft.colors
        case 1: page == 0 ? draft.accent : [draft.outbox]
        default: received ? draft.incoming : draft.outgoing
        }
    }

    private func update(_ values: [String]) {
        guard (1...4).contains(values.count) else { return }
        switch tab {
        case 0: draft.colors = values
        case 1: if page == 0 { draft.accent = values } else { draft.outbox = values[0] }
        default: if received { draft.incoming = values } else { draft.outgoing = values }
        }
    }

    private var position: Int { min(index, swatches.count - 1) }
    private var currentColor: Binding<String> {
        Binding(get: { swatches[position] }, set: { value in
            var values = swatches
            values[position] = value
            update(values)
        })
    }

    private var previewKey: String {
        [draft.pattern, draft.photo, String(patterns.count), draft.photo.isEmpty ? "" : "\(draft.blur)-\(draft.intensity)"].joined(separator: "/")
    }

    private func refreshPattern() async {
        guard (!draft.pattern.isEmpty || !draft.photo.isEmpty), !patterns.isEmpty, let owner = store.account else {
            preview = nil
            return
        }
        do {
            // Avoid rendering intermediate masks when moving quickly between tiles.
            let photo = !draft.photo.isEmpty
            try await Task.sleep(for: .milliseconds(photo ? 300 : 90))
            if !photo { preview = nil }
            let mask: JSONValue = photo
                ? .object(["blur": .bool(draft.blur), "dimming": .number(Double(draft.intensity))])
                : .object(["colors": .array([.string("#ffffff")]), "intensity": .number(100)])
            let answer = try await store.client.applyChatWallpaper(account: .string(owner), target: .string("all"),
                source: .string("gallery"), options: mask, catalogId: .string(photo ? draft.photo : draft.pattern), preview: .bool(true))
            guard !Task.isCancelled, store.account == owner, let file = answer["file"]?.string else { return }
            preview = file
        } catch { if !Task.isCancelled { problem = store.failureText(error) } }
    }

    @State private var field: CGImage?

    @ViewBuilder private func patternFill(_ values: [UInt32]) -> some View {
        Group {
            if let field, values.count >= 3 {
                Image(decorative: field, scale: 1).resizable().interpolation(.high)
            } else {
                TGThemeBackground(colors: draft.colors.map { Color(hex: $0) }, corners: false,
                                  degrees: turn + Double(draft.rotation))
            }
        }
        .task(id: values) {
            guard values.count >= 3 else { field = nil; return }
            let image = await Task.detached(priority: .userInitiated) { TGPattern.colorField(values) }.value
            if !Task.isCancelled { field = image }
        }
    }

    @ViewBuilder private var backdrop: some View {
        if let preview, !draft.photo.isEmpty {
            TGWallpaperPicture(url: store.wallpaperURL(preview, preview: true), vector: false, motion: false)
        } else if let preview, !draft.pattern.isEmpty {
            let values = draft.colors.compactMap { UInt32($0.dropFirst(), radix: 16) }
            let intensity = Double(abs(draft.intensity)) / 100
            let mask = TGWallpaperPicture(url: store.wallpaperURL(preview, preview: true), vector: preview.hasSuffix(".svg"), motion: false)
                .id(preview).colorInvert().luminanceToAlpha()
            if draft.intensity < 0 {
                Color.black.overlay { patternFill(values).opacity(intensity).mask(mask) }
            } else {
                let brightness = TGPattern.brightness(values)
                patternFill(values)
                    .overlay {
                        (brightness > 0.30 ? Color.black : Color.white).mask(mask).opacity(intensity)
                            .blendMode(brightness > 0.01 ? .softLight : .normal)
                    }
                    .compositingGroup()
            }
        } else {
            let corners = draft.colors.count >= 3 && draft.pattern.isEmpty
            TGThemeBackground(colors: draft.colors.map { Color(hex: $0) }, corners: corners,
                              degrees: turn + (corners ? 0 : Double(draft.rotation)))
        }
    }

    private var adaptive: Bool {
        let own = changedAdaptation ? adaptation : wallpapers.look.adaptiveThemes[draft.id]
        return draft.dark && (own ?? wallpapers.look.adaptiveIncoming)
    }

    private var localSource: TGIncomingSource? {
        changedSource ? sourceOverride : wallpapers.look.sourceThemes[draft.id]
    }

    // Resolve the unsaved draft with the same priority and contrast rules as an open chat.
    private var sampleTheme: TGTheme {
        let palette = TGChatPalette([
            "accent": .string(draft.accent[0]), "incoming": .string(draft.incoming[0]),
            "incoming_colors": .array(draft.manualIncoming ? draft.incoming.map(JSONValue.string) : []),
            "incoming_custom": .bool(draft.manualIncoming), "incoming_tinted": .bool(draft.tinted)
        ], id: draft.id)
        var base = store.theme
        base.dark = draft.dark
        base.bubbles = true
        if !adaptive { base.incomingPaint = nil }
        return base.conversation(palette, source: adaptive ? (localSource ?? wallpapers.look.incomingSource) : nil)
    }

    @Namespace private var sampleSpace
    @ViewBuilder private func sampleIncoming(_ palette: TGTheme) -> some View {
        let fill = palette.bubbleIn ?? Color(hex: draft.incoming[0])
        let paint = palette.incomingPaint?.style ?? LinearGradient(colors: [fill, fill], startPoint: .top, endPoint: .bottom)
        if adaptive && !draft.photo.isEmpty {
            TGIncomingFill(theme: palette, fill: fill)
        } else if adaptive && !draft.pattern.isEmpty {
            // In the editor the preview file contains only a white mask. Use the
            // live, unmasked gradient below the sample, including while dragging.
            GeometryReader { proxy in
                if let rect = proxy.bounds(of: .named(sampleSpace)) {
                    patternFill(draft.colors.compactMap { UInt32($0.dropFirst(), radix: 16) })
                        .saturation(draft.colors.count >= 3 ? 1.7 : 1)
                        .frame(width: rect.width, height: rect.height)
                        .offset(x: rect.minX, y: rect.minY)
                }
            }.overlay { paint.opacity(0.9) }
        } else {
            paint.opacity(adaptive ? 0.9 : 1)
        }
    }

    private var sample: some View {
        let incoming = sampleTheme
        let radius: CGFloat = modern ? 15 : theme.bubbleRadius
        let base = RoundedRectangle(cornerRadius: radius)
        let received = TGChatBubbleOutline(base: base, out: false, rtl: store.rtl, tail: theme.presentation.bubbleTails, radius: radius)
        let sent = TGChatBubbleOutline(base: base, out: true, rtl: store.rtl, tail: theme.presentation.bubbleTails, radius: radius)
        return ZStack {
            backdrop
            VStack(spacing: 7) {
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("TeleGraph").bold().foregroundStyle(LinearGradient(colors: draft.accent.map { Color(hex: $0) },
                            startPoint: .topLeading, endPoint: .bottomTrailing))
                        Text(store.t("Preview"))
                    }.foregroundStyle(incoming.bubbleInk(out: false) ?? theme.text)
                        .padding(.horizontal, 13).padding(.vertical, 7)
                        .padding(received.edge, received.extra)
                        .background { sampleIncoming(incoming).clipShape(received).allowsHitTesting(false) }
                        .padding(received.edge, -received.extra)
                    Spacer()
                }
                HStack {
                    Spacer()
                    HStack {
                        Text(store.t("Reply to your message"))
                        Image(systemName: "checkmark").foregroundStyle(theme.messageMetadata(out: true) ?? Color(hex: draft.outbox))
                    }.foregroundStyle(theme.presentation.outgoingText ?? TGTheme.gradientInk(draft.outgoing))
                        .padding(.horizontal, 13).padding(.vertical, 10)
                        .padding(sent.edge, sent.extra)
                        .background {
                            TGMessageGradient(colors: draft.outgoing.map { Color(hex: $0) }, animated: draft.animated && !theme.reduceMotion,
                                              screenWide: false).clipShape(sent)
                        }
                        .padding(sent.edge, -sent.extra)
                }
            }.font(theme.font(.subheadline)).padding(14)
        }.frame(minHeight: 148).clipped()
        .coordinateSpace(name: sampleSpace)
        .tgSampleSurface(wallpapers, file: draft.photo.isEmpty ? nil : preview, enabled: adaptive)
    }

    private var colorRow: some View {
        HStack(spacing: 8) {
            Text(store.t("Colors")).font(.subheadline)
            Spacer()
            ForEach(swatches.indices, id: \.self) { i in
                Button {
                    if position == i && swatches.count > 1 {
                        index = max(0, i - 1)
                        var values = swatches
                        values.remove(at: i)
                        update(values)
                    } else { index = i }
                } label: {
                    Circle().fill(Color(hex: swatches[i])).frame(width: 31, height: 31)
                        .overlay {
                            if position == i && swatches.count > 1 {
                                Image(systemName: "xmark").font(.caption.bold()).foregroundStyle(Color.luminance(hex: swatches[i]) > 0.5 ? Color.black : .white)
                            }
                        }
                        .padding(3).overlay(Circle().stroke(position == i ? theme.strong : theme.line, lineWidth: 2))
                }.accessibilityLabel(store.t(position == i && swatches.count > 1 ? "Remove" : "Color") + " " + swatches[i])
            }
            if swatches.count < 4 {
                Button {
                    let next = ["#41a7e8", "#9658d7", "#f79a78", "#83caa2"][swatches.count]
                    index = swatches.count
                    update(swatches + [next])
                } label: { Label(store.t("Add"), systemImage: "plus.circle.fill").labelStyle(.iconOnly).font(.title) }
            }
        }
    }

    private var patternControls: some View {
        VStack {
            HStack {
                Button {
                    showPatterns = !showPatterns || photoGallery
                    photoGallery = false
                } label: {
                    Label(store.t("Pattern"), systemImage: draft.pattern.isEmpty ? "circle" : "checkmark.circle.fill")
                }
                Button {
                    showPatterns = !showPatterns || !photoGallery
                    photoGallery = true
                } label: {
                    Label(store.t("Image"), systemImage: draft.photo.isEmpty ? "photo" : "checkmark.circle.fill")
                }
                Spacer()
                if draft.photo.isEmpty {
                    Button {
                        withAnimation(.easeInOut(duration: 1.8)) { turn += 360 }
                    } label: { Label(store.t("Play gradient"), systemImage: "play.circle.fill").labelStyle(.iconOnly).font(.title2) }
                    .disabled(draft.colors.count < 2 || reduced || theme.reduceMotion)
                }
            }
            if draft.photo.isEmpty && draft.colors.count == 2 {
                HStack {
                    Text(store.t("Rotation")).font(.subheadline)
                    Slider(value: Binding(get: { Double(draft.rotation) }, set: { draft.rotation = Int($0) }), in: 0...315, step: 45)
                    Text("\(draft.rotation)°").font(.caption.monospacedDigit())
                }
            }
            if showPatterns {
                let items = patterns.filter { $0.pattern != photoGallery }
                if items.isEmpty { Text(store.t("No backgrounds available")).font(.caption) }
                ScrollView(.horizontal) {
                    LazyHStack {
                        Button {
                            draft.pattern = ""
                            draft.photo = ""
                            preview = nil
                        } label: { Image(systemName: "nosign").frame(width: 60, height: 60) }
                            .accessibilityLabel(store.t("Remove"))
                        ForEach(items) { record in
                            Button {
                                preview = nil
                                draft.pattern = record.pattern ? record.id : ""
                                draft.photo = record.pattern ? "" : record.id
                                draft.blur = record.blur
                                draft.motion = record.motion
                                draft.intensity = record.pattern ? min(100, max(-100, record.intensity ?? (draft.dark ? -50 : 50))) : record.dimming
                            } label: {
                                TGGalleryTile(wallpapers: wallpapers, record: record, modern: modern)
                                    .frame(width: 60, height: 65).clipped()
                                    .overlay(RoundedRectangle(cornerRadius: 8)
                                        .stroke(record.id == draft.pattern || record.id == draft.photo ? theme.strong : .clear, lineWidth: 3))
                            }.buttonStyle(.plain).accessibilityLabel(record.name)
                        }
                    }
                }.frame(height: 74)
            }
            TGComposeToggle(label: store.t("Motion"), isOn: $draft.motion, modern: modern)
            if !draft.pattern.isEmpty || !draft.photo.isEmpty {
                if !draft.pattern.isEmpty {
                    TGComposeToggle(label: store.t("Colored silhouettes"), isOn: Binding(get: { draft.intensity < 0 }, set: { on in
                        draft.intensity = (on ? -1 : 1) * (draft.intensity == 0 ? 50 : abs(draft.intensity))
                    }), modern: modern)
                } else {
                    TGComposeToggle(label: store.t("Blur"), isOn: $draft.blur, modern: modern)
                }
                let label = draft.photo.isEmpty ? store.t("Intensity") : store.panelText("Dim image")
                HStack {
                    Text(label)
                    Spacer()
                    Text("\(draft.intensity)%").monospacedDigit()
                }
                Slider(value: Binding(get: { Double(draft.intensity) }, set: { draft.intensity = Int($0) }),
                       in: (draft.photo.isEmpty ? -100.0 : 0.0)...100, step: 1) { Text(label) }
            }
        }
    }

    private var controls: some View {
        VStack(spacing: 12) {
            TextField(store.t("Theme name"), text: $draft.name, prompt: Text(store.t("Theme name")).foregroundStyle(theme.secondaryStyle))
                .padding(11).background(theme.panel, in: RoundedRectangle(cornerRadius: 10))
                .accessibilityLabel(store.t("Theme name"))
            if tab == 0 { patternControls }
            if tab == 2 {
                Picker(store.t("Messages"), selection: $received) {
                    Text(store.panelText("Outgoing messages")).tag(false)
                    Text(store.panelText("Incoming messages")).tag(true)
                }.pickerStyle(.segmented).onChange(of: received) { _, _ in index = 0 }
                if received {
                    TGIncomingChoice(store: store, dark: draft.dark, value: Binding(get: {
                        changedAdaptation ? adaptation : wallpapers.look.adaptiveThemes[draft.id]
                    }, set: { adaptation = $0; changedAdaptation = true }))
                    if (changedAdaptation ? adaptation : wallpapers.look.adaptiveThemes[draft.id]) != false {
                        TGIncomingSourcePicker(store: store, inherited: wallpapers.look.incomingSource,
                                               selection: Binding(get: { localSource }, set: {
                            sourceOverride = $0
                            changedSource = true
                        }))
                    }
                } else {
                    Toggle(store.t("Animated"), isOn: $draft.animated).disabled(draft.outgoing.count < 2)
                }
            }
            if tab == 1 {
                TabView(selection: $page) {
                    Text(store.t("Accent")).tag(0).offset(y: -14)
                    Text(store.t("Messages")).tag(1).offset(y: -14)
                }.tabViewStyle(.page).indexViewStyle(.page(backgroundDisplayMode: .always)).frame(height: 68)
                .onChange(of: page) { _, _ in index = 0 }
                if page == 0 {
                    Text(store.panelText("Additional colors on this device")).font(.footnote).foregroundStyle(theme.secondaryStyle)
                }
            }
            if tab != 0 || draft.photo.isEmpty {
                if tab != 1 || page == 0 { colorRow }
                TGThemeColorField(store: store, hex: currentColor, valid: $hexValid)
                    .id("\(tab)-\(position)-\(page)-\(received)-\(swatches.count)")
            }
            if let problem { Text(problem).foregroundStyle(theme.danger) }
        }.padding(.horizontal, 16).padding(.vertical, 10)
    }

    private func apply() {
        saving = true
        Task {
            defer { saving = false }
            do {
                try await wallpapers.setTheme(chat, id: draft.id, dark: draft.dark, name: draft.name, settings: draft.settings)
                if changedAdaptation || changedSource, let key = wallpapers.look.themes["all"]?.variant(draft.dark)?.id {
                    // The server assigned a new id. Keep a retry from creating a second theme.
                    do {
                        try await wallpapers.adapt(adaptation, theme: key, changeToggle: changedAdaptation,
                                                   source: sourceOverride, changeSource: changedSource)
                    }
                    catch { store.toast = store.failureText(error) }
                }
                await saved()
            } catch { problem = store.failureText(error) }
        }
    }

    var body: some View {
        VStack(spacing: 0) {
            Picker(store.t("Edit theme"), selection: $tab) {
                Text(store.t("Background")).tag(0)
                Text(store.t("Accent")).tag(1)
                Text(store.t("Messages")).tag(2)
            }.pickerStyle(.segmented).padding(12).onChange(of: tab) { _, _ in index = 0 }
            ScrollView {
                VStack(spacing: 0) { sample; controls }
            }.scrollDismissesKeyboard(.interactively)
            HStack {
                Button(store.t("Cancelar")) { dismiss() }
                Spacer()
                if saving { ProgressView() }
                Button(store.t("Save to Telegram"), action: apply).bold()
                    .disabled((!hexValid && (tab != 0 || draft.photo.isEmpty)) || (!draft.sameBackground && (!draft.pattern.isEmpty || !draft.photo.isEmpty) && patterns.isEmpty)
                        || draft.name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || draft.name.count > 128)
            }.frame(minHeight: 50).padding(.horizontal, 20).background(theme.panel)
        }
        .disabled(saving)
        .background(theme.backgroundStyle)
        .foregroundStyle(theme.textStyle)
        .navigationBarBackButtonHidden()
        .navigationTitle(store.t(!draft.sourceID.isEmpty ? "Edit a copy" : (draft.id.isEmpty ? "New theme" : "Edit theme")))
        .navigationBarTitleDisplayMode(.inline)
        .task {
            do {
                patterns = try await wallpapers.themePatterns()
                if !draft.photo.isEmpty, let original = patterns.first(where: { $0.id == draft.photo || $0.id.hasPrefix(draft.photo + "-") }) {
                    draft.photo = original.id
                    photoGallery = true
                }
                if !draft.pattern.isEmpty, let original = patterns.first(where: { $0.id == draft.pattern || $0.id.hasPrefix(draft.pattern + "-") }) {
                    draft.pattern = original.id
                }
            } catch { problem = store.failureText(error) }
        }
        .task(id: previewKey) { await refreshPattern() }
    }
}

@available(iOS 17.0, *)
struct TGThemeColorField: View {
    let store: TGStore
    @Binding var hex: String
    @Binding var valid: Bool
    @State private var text = ""
    @State private var hue: CGFloat = 0
    @State private var saturation: CGFloat = 0
    @State private var brightness: CGFloat = 1

    private func read(_ value: String) {
        var h: CGFloat = 0, s: CGFloat = 0, b: CGFloat = 0
        UIColor(Color(hex: value)).getHue(&h, saturation: &s, brightness: &b, alpha: nil)
        if s > 0 { hue = h }
        saturation = s
        brightness = b
    }

    private func apply() {
        let color = UIColor(hue: hue, saturation: saturation, brightness: brightness, alpha: 1)
        var r: CGFloat = 0, g: CGFloat = 0, b: CGFloat = 0
        color.getRed(&r, green: &g, blue: &b, alpha: nil)
        text = String(format: "%02X%02X%02X", Int((r * 255).rounded()), Int((g * 255).rounded()), Int((b * 255).rounded()))
        hex = "#" + text
        valid = true
    }

    private var spectrum: some View {
        GeometryReader { proxy in
            let size = proxy.size
            LinearGradient(colors: (0...12).map { Color(hue: Double($0) / 12, saturation: 1, brightness: 1) },
                           startPoint: .leading, endPoint: .trailing)
                .overlay(LinearGradient(colors: [.clear, .white], startPoint: .top, endPoint: .bottom))
                .overlay(Color.black.opacity(1 - brightness))
                .clipShape(RoundedRectangle(cornerRadius: 12))
                .overlay(alignment: .topLeading) {
                    Circle().fill(Color(hex: hex)).frame(width: 24, height: 24)
                        .overlay(Circle().strokeBorder(.white, lineWidth: 3)).shadow(radius: 2)
                        .offset(x: hue * (size.width - 24), y: (1 - saturation) * (size.height - 24))
                }
                .contentShape(Rectangle())
                .gesture(DragGesture(minimumDistance: 0).onChanged { event in
                    hue = min(1, max(0, (event.location.x - 12) / max(1, size.width - 24)))
                    saturation = 1 - min(1, max(0, (event.location.y - 12) / max(1, size.height - 24)))
                    apply()
                })
        }
        .frame(height: 130)
        .environment(\.layoutDirection, .leftToRight)
        .accessibilityHidden(true)
    }

    var body: some View {
        VStack(spacing: 10) {
            HStack {
                Circle().fill(Color(hex: hex)).frame(width: 24, height: 24)
                Text("#")
                TextField("RRGGBB", text: Binding(get: { text }, set: { input in
                    let value = input.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
                    text = value.hasPrefix("#") ? String(value.dropFirst()) : value
                    valid = text.utf8.count == 6 && text.allSatisfy(\.isHexDigit)
                    if valid { hex = "#" + text; read(hex) }
                }))
                .font(.body.monospaced()).textInputAutocapitalization(.characters)
                .autocorrectionDisabled().keyboardType(.asciiCapable).accessibilityLabel(store.t("Color"))
                Button { text = ""; valid = false } label: { Image(systemName: "xmark.circle.fill") }
                    .accessibilityLabel(store.t("Remove"))
            }.padding(10).background(.primary.opacity(0.08), in: RoundedRectangle(cornerRadius: 11))
                .environment(\.layoutDirection, .leftToRight)
            spectrum
            HStack {
                Image(systemName: "sun.min")
                Slider(value: Binding(get: { brightness }, set: { brightness = $0; apply() }), in: 0...1) {
                    Text(store.t("Brightness"))
                }.tint(Color(hue: hue, saturation: saturation, brightness: 1))
                Image(systemName: "sun.max.fill")
            }
        }
        .onAppear { text = hex.dropFirst().uppercased(); read(hex); valid = true }
    }
}
