// 4.0 alfa: TeleGraph's own controls in SwiftUI, as web/app.css and presentation.css draw them:
// buttons between brackets «[ Text ]», square fields with a line, bars on the panel colour over a
// line, sheets «+-- Title --+» with «> items», dashed separators and the ASCII spinner. Each one
// follows Personalization (control style, corners, colours, decoration, sizes) through TGTheme.
// The same pieces as native/android/App/TGTerminal.kt.
import SwiftUI
import UIKit

// MARK: shapes and lines

@available(iOS 17.0, *)
extension TGTheme {
    /// Buttons, fields, tabs and photos: square unless «Button corners» says otherwise.
    var buttonShape: RoundedRectangle { RoundedRectangle(cornerRadius: buttonRadius, style: .continuous) }
    /// Menus and the toast: square unless «Menu corners» says otherwise.
    var menuShape: RoundedRectangle { RoundedRectangle(cornerRadius: menuRadius, style: .continuous) }
    /// The web's em-based lengths: a multiple of the interface's text size.
    func emLength(_ value: CGFloat) -> CGFloat { layoutEm * value }
    /// The system symbol standing for the web's line icon of a control («Iconos»). 5.1: «back» is the system's
    /// backward chevron, which turns round in right-to-left languages (`chevron.left` pointed forward there).
    static let icons = ["<": "chevron.backward", "≡": "line.3.horizontal", "⋯": "ellipsis", "+": "plus",
                        "✎": "square.and.pencil", "×": "xmark",
                        // 5.1.1: the bar of the search in the chat.
                        "▲": "chevron.up", "▼": "chevron.down", "▦": "calendar", "≣": "list.bullet"]
}

/// A horizontal line: dashed (TeleGraph's), solid or none, as «Separadores de chats».
@available(iOS 17.0, *)
struct TGLine: View {
    var style = "dashed"
    var color: Color
    /// Chat separators are a physical pixel thick. Bars keep the original point-wide dashes.
    var hairline = false
    var paint: AnyShapeStyle?
    @Environment(\.displayScale) private var scale

    var body: some View {
        if style != "none" {
            // 5.1: a shape, not a Canvas: one drawing context per row of the list cost more than the row's text.
            let width = hairline ? 1 / max(scale, 1) : 1
            let dash: [CGFloat] = style == "dashed" ? (hairline ? [0.01, 2] : [3, 3]) : []
            TGLineShape()
                .stroke(paint ?? AnyShapeStyle(color), style: StrokeStyle(lineWidth: width, lineCap: hairline ? .round : .butt, dash: dash))
                .frame(height: width)
                .allowsHitTesting(false)
                .accessibilityHidden(true)
        }
    }
}

/// Centre the stroke in its own box for exact one-pixel rendering at any scale.
struct TGLineShape: Shape {
    func path(in rect: CGRect) -> Path {
        var path = Path()
        path.move(to: CGPoint(x: rect.minX, y: rect.midY))
        path.addLine(to: CGPoint(x: rect.maxX, y: rect.midY))
        return path
    }
}

@available(iOS 17.0, *)
extension View {
    /// One overlay per row. Keep the row layout, gestures and accessibility target intact.
    func tgChatSeparator(_ theme: TGTheme, inset: CGFloat, bottom: CGFloat = 0) -> some View {
        overlay(alignment: .bottom) {
            if theme.presentation.separatorIntensity > 0 {
                TGLine(style: theme.presentation.separators,
                       color: theme.chatSeparatorColor, hairline: true, paint: theme.separatorStyle)
                    .opacity(theme.presentation.separatorIntensity / 100)
                    .padding(.leading, inset)
                    .offset(y: bottom)
                    .allowsHitTesting(false)
            }
        }
        .listRowSeparator(.hidden)
    }

    /// A separator along the bottom edge (`border-bottom`), starting `inset` points in.
    func tgSeparator(_ theme: TGTheme, style: String? = nil, inset: CGFloat = 0, color: Color? = nil, hairline: Bool = false) -> some View {
        overlay(alignment: .bottom) {
            TGLine(style: style ?? theme.presentation.separators, color: color ?? theme.separator, hairline: hairline)
                .padding(.leading, inset)
        }
    }

    /// A solid line along the top edge (sheets, section titles).
    func tgTopLine(_ color: Color) -> some View {
        overlay(alignment: .top) { TGLine(style: "solid", color: color) }
    }
}

// MARK: controls

/// A control's face in the chosen style: «[ Text ]», «Text», or the line icon when it has one.
@available(iOS 17.0, *)
struct TGControlFace: View {
    let text: String
    let color: Color
    var symbol: String?
    var bold = false
    var destructive = false
    /// 5.1: how many lines a long label may take before it is cut (a bot's buttons take two, centred, as Telegram;
    /// in one line their words were cut after a few letters).
    var lines = 1
    @Environment(\.tgTheme) private var theme

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let icon = symbol.flatMap { TGTheme.icons[$0] }
        let filled = bold && color == theme.accentPaint?.ink
        let paint = filled || destructive ? AnyShapeStyle(color) : (bold ? theme.controlStrongStyle : theme.controlStyle)
        let bracket = filled ? color : theme.muted
        let compact = symbol != nil || text.count == 1 || Int(text) != nil
        let face = theme.ems(1, bold: bold, px: compact ? 17 * theme.barFontScale : 0)
        let limit = typeSize.isAccessibilitySize ? nil : max(1, lines)
        switch theme.presentation.controls {
        case "icons" where icon != nil:
            Image(systemName: icon!).font(.system(size: 20, weight: .regular)).foregroundStyle(paint)
        case "brackets":
            // Symbol buttons ([≡], [<]) sit tight; words get the space of «[ Text ]».
            let gap = symbol != nil && text == symbol ? "" : " "
            (Text("[" + gap).foregroundStyle(bracket).fontWeight(.regular)
             + Text(text).foregroundStyle(paint)
             + Text(gap + "]").foregroundStyle(bracket).fontWeight(.regular))
                .font(face).lineLimit(limit).multilineTextAlignment(lines > 1 ? .center : .leading)
        default:
            Text(text).font(face).foregroundStyle(paint).lineLimit(limit).multilineTextAlignment(lines > 1 ? .center : .leading)
        }
    }
}

/// The press of TeleGraph's controls: no fill, the selection colour under the finger.
@available(iOS 17.0, *)
struct TGPressStyle: ButtonStyle {
    var minHeight: CGFloat?
    var fill = false
    var primary = false
    @Environment(\.tgTheme) private var theme
    @Environment(\.isEnabled) private var enabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .frame(minWidth: minHeight ?? theme.presentation.buttonHeight, minHeight: minHeight ?? theme.presentation.buttonHeight)
            .frame(maxWidth: fill ? .infinity : nil, alignment: .leading)
            .contentShape(theme.buttonShape)
            .background {
                if primary, let paint = theme.accentPaint {
                    theme.buttonShape.fill(paint.style)
                        .overlay { if configuration.isPressed { theme.buttonShape.fill(paint.ink.opacity(0.10)) } }
                } else {
                    theme.buttonShape.fill(configuration.isPressed ? theme.selected : .clear)
                }
            }
            .tgButtonEffects(theme, theme.buttonShape)
            .opacity(enabled ? 1 : 0.45)
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.12), value: configuration.isPressed)
    }
}

/// A TeleGraph button (`.btn`): «[ Text ]», bold in the strong colour when it is the main one.
@available(iOS 17.0, *)
struct TGButton: View {
    let text: String
    var primary = false
    var danger = false
    var symbol: String?
    var label: String?
    var lines = 1
    let action: () -> Void
    @Environment(\.tgTheme) private var theme

    init(_ text: String, primary: Bool = false, danger: Bool = false, symbol: String? = nil, label: String? = nil,
         lines: Int = 1, action: @escaping () -> Void) {
        self.text = text
        self.primary = primary
        self.danger = danger
        self.symbol = symbol
        self.label = label
        self.lines = lines
        self.action = action
    }

    var body: some View {
        Button(action: action) {
            TGControlFace(text: text, color: danger ? theme.danger : primary ? (theme.accentPaint?.ink ?? theme.controlStrong) : theme.control,
                          symbol: symbol, bold: primary, destructive: danger, lines: lines)
                .padding(.horizontal, theme.emLength(0.35))
        }
        .buttonStyle(TGPressStyle(primary: primary && !danger))
        .accessibilityLabel(label ?? text)
        .modifier(TGLargeSymbol(symbol: symbol, label: label ?? text))
    }
}

/// Phase 4b: held with the accessibility text sizes, a symbol button shows large with its name, as the system's bar
/// buttons do (bars stop growing). Only symbols: a word already grows, and «>» has a hold of its own.
@available(iOS 17.0, *)
private struct TGLargeSymbol: ViewModifier {
    let symbol: String?
    let label: String

    func body(content: Content) -> some View {
        if let symbol {
            content.accessibilityShowsLargeContentViewer {
                if let icon = TGTheme.icons[symbol] { Image(systemName: icon) }
                Text(label)
            }
        } else {
            content
        }
    }
}

/// A symbol button of a bar: «[≡]», «[<]», «[✎]» (or its icon).
@available(iOS 17.0, *)
@MainActor func TGSymbolButton(_ symbol: String, label: String, action: @escaping () -> Void) -> TGButton {
    TGButton(symbol, symbol: symbol, label: label, action: action)
}

/// TeleGraph's switch: «[x]» and «[ ]», or the system switch with the «Iconos» style.
@available(iOS 17.0, *)
struct TGToggle: View {
    @Binding var isOn: Bool
    let label: String
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if theme.presentation.controls == "icons" {
            Toggle(label, isOn: $isOn).labelsHidden().tint(theme.controlStrong)
        } else {
            TGButton(isOn ? "x" : " ", label: label) { isOn.toggle() }
                .accessibilityValue(isOn ? "1" : "0")
                .accessibilityAddTraits(.isToggle)
        }
    }
}

// MARK: bars

/// Phase 4b: `content` with the text no larger than the largest standard size, the theme's em sizes included (the theme
/// is read inside, where the size is already limited).
@available(iOS 17.0, *)
struct TGStandardSize<Content: View>: View {
    @ViewBuilder let content: (TGTheme) -> Content
    var body: some View { TGStandardSizeContent(content: content).dynamicTypeSize(...DynamicTypeSize.xxxLarge) }
}

@available(iOS 17.0, *)
private struct TGStandardSizeContent<Content: View>: View {
    let content: (TGTheme) -> Content
    @Environment(\.tgTheme) private var theme
    var body: some View { content(theme) }
}

/// A bar (`.bar`): the panel colour (or «Panel colour») up to the screen's edge, a line underneath,
/// «[<] Title … [≡]».
@available(iOS 17.0, *)
struct TGBar<Content: View>: View {
    var chat = false
    @ViewBuilder let content: () -> Content

    var body: some View {
        // Phase 4b: like the system's bars, it stops growing at the largest standard text size (with the accessibility
        // sizes a name broke in the middle of its words); its symbol buttons show the large content viewer instead.
        TGBarRow(chat: chat, content: content).dynamicTypeSize(...DynamicTypeSize.xxxLarge)
    }
}

@available(iOS 17.0, *)
private struct TGBarRow<Content: View>: View {
    let chat: Bool
    @ViewBuilder let content: () -> Content
    @Environment(\.tgTheme) private var theme
    @Environment(\.accessibilityReduceTransparency) private var reduceTransparency

    // The classic header occupies its own row. Blur the wallpaper in place, leaving
    // the existing bar height and the positions of its controls unchanged.
    private var surface: AnyShapeStyle {
        guard chat && theme.presentation.chatTopGradient else { return theme.barFill }
        return reduceTransparency ? theme.barStyle : AnyShapeStyle(.thinMaterial)
    }

    var body: some View {
        HStack(spacing: theme.emLength(0.5)) { content() }
            .padding(.horizontal, theme.emLength(0.6))
            .padding(.vertical, theme.emLength(0.2))
            .frame(maxWidth: .infinity, minHeight: max(theme.emLength(3), 48))
            .background {
                if chat && theme.presentation.chatTopGradient {
                    theme.chatHeaderShade.ignoresSafeArea(edges: .top).allowsHitTesting(false)
                }
            }
            .background(surface, ignoresSafeAreaEdges: .top)
            .tgSeparator(theme, style: "solid", color: theme.line)
    }
}

/// A bar's title: «Title colour», «Title weight», «Header size» and «Header alignment».
@available(iOS 17.0, *)
struct TGBarTitle<Leading: View>: View {
    let text: String
    var sub: String?
    var subColor: Color?
    var label: TGInlineLabel?
    var titleColor: Color?
    var conversation = false
    @Environment(\.layoutDirection) private var direction
    @ViewBuilder var leading: () -> Leading
    @Environment(\.tgTheme) private var theme

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let choice = conversation ? theme.presentation.placement(.header) : .auto
        let center = theme.presentation.headerAlignment == "center" && choice == .auto
        HStack(spacing: theme.emLength(0.55)) {
            leading()
            VStack(alignment: center ? .center : choice.horizontal(rtl: direction == .rightToLeft), spacing: 0) {
                Group { if let label { label } else { Text(text) } }
                    .font(theme.ems(1, px: theme.presentation.headerFontSize > 0 ? theme.presentation.headerFontSize : 17 * theme.barFontScale,
                                    weight: theme.presentation.titleWeight))
                    .minimumScaleFactor(0.75).foregroundStyle(theme.titleStyle(overriding: titleColor)).lineLimit(typeSize.isAccessibilitySize ? nil : 1)
                if let sub, !sub.isEmpty {
                    Text(sub).font(theme.ems(0.75, px: theme.presentation.metadataFontSize > 0
                                              ? theme.presentation.metadataFontSize : 12.75 * theme.barFontScale))
                        .foregroundStyle(subColor ?? theme.secondary).lineLimit(typeSize.isAccessibilitySize ? nil : 1)
                        // 5.1: a status that changes («en línea», «escribiendo…») fades into the next in its own line.
                        .contentTransition(.opacity)
                        .animation(theme.reduceMotion ? nil : .easeInOut(duration: 0.2), value: sub)
                }
            }
            .modifier(TGAlignedText(placement: choice, width: .infinity))
        }
        .frame(maxWidth: .infinity, alignment: center ? .center : .leading)
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isHeader)
    }
}

@available(iOS 17.0, *)
extension TGBarTitle where Leading == EmptyView {
    init(_ text: String, sub: String? = nil, subColor: Color? = nil, conversation: Bool = false) {
        self.init(text: text, sub: sub, subColor: subColor, conversation: conversation) { EmptyView() }
    }
}

/// The connection (statusNode): «● En linea», or «◌ Conectando...» that reconnects when tapped.
@available(iOS 17.0, *)
struct TGConnectionStatus: View {
    @ObservedObject var store: TGStore
    let reconnect: () -> Void
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let connection = store.connection
        let online = connection == "online" || connection.isEmpty
        let offline = connection == "offline" || connection == "reconnecting"
        if !online || theme.presentation.showOnline {
            Button(action: { if !online { reconnect() } }) {
                Text((online ? "● " : "◌ ") + store.t(online ? "En linea" : "Conectando..."))
                    .font(theme.ems(0.78)).foregroundStyle(offline ? theme.danger : theme.secondary).tgReadableLines()
                    .frame(minHeight: 44)
            }
            .buttonStyle(.plain)
            .allowsHitTesting(!online)
            // Phase 4b: a screen reader says the state, not the dot before it.
            .accessibilityLabel(store.t(online ? "En linea" : "Conectando..."))
            .accessibilityHint(online ? "" : store.t("Reconnect"))
            .animation(theme.spring, value: online)
        }
    }
}

// MARK: fields

/// A text field's frame (`input`): the panel colour inside a line that takes the text colour while
/// the field has the focus.
@available(iOS 17.0, *)
struct TGFieldFrame: ViewModifier {
    let focused: Bool
    @Environment(\.tgTheme) private var theme

    func body(content: Content) -> some View {
        content
            .font(theme.ems(1))
            .foregroundStyle(theme.textStyle)
            .tint(theme.text)
            .autocorrectionDisabled()
            .textInputAutocapitalization(.never)
            .padding(.horizontal, theme.emLength(0.6))
            .padding(.vertical, theme.emLength(0.55))
            .background(theme.fill(theme.panel), in: theme.buttonShape)
            .overlay(theme.buttonShape.stroke(focused ? theme.text : theme.line, lineWidth: 1))
            .tgPanelEffects(theme, theme.buttonShape)
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.15), value: focused)
    }
}

@available(iOS 17.0, *)
extension View {
    func tgField(focused: Bool) -> some View { modifier(TGFieldFrame(focused: focused)) }
}

/// A placeholder in the muted colour (the system's grey does not belong to every palette).
@available(iOS 17.0, *)
@MainActor func TGPrompt(_ text: String, _ theme: TGTheme) -> Text { Text(text).foregroundStyle(theme.muted) }

/// A field with its label above (`.field label`) and the help below, as the web's sign-in forms.
@available(iOS 17.0, *)
struct TGLabeledField<Content: View>: View {
    let label: String
    var help: String?
    @ViewBuilder let content: () -> Content
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.35)) {
            Text(label).font(theme.ems(0.85)).foregroundStyle(theme.muted)
            content()
            if let help { Text(help).font(theme.ems(0.82)).foregroundStyle(theme.muted) }
        }
        .frame(maxWidth: 520)
    }
}

// MARK: sheets

/// A sheet (`.sheet`): panel colour, a line in the text colour on top, «+-- Title --+», then its
/// items; exactly as tall as what it holds, with the corners of «Menu corners».
@available(iOS 17.0, *)
struct TGSheet<Content: View>: View {
    var title: String?
    @ViewBuilder let content: () -> Content
    @Environment(\.tgTheme) private var theme
    /// 5.1: the last height a sheet of this title had, so it opens at it instead of at 320 and then jumping.
    @State private var measured: CGFloat?
    /// 5.1: where its height is remembered: `key`, or the place in the code that raises it, and that with the title.
    /// Keyed by the title alone, a title with a count or a name in it («Selected: 3», «Leave: Ana?») was new every
    /// time, so the sheet rose at 320 and then snapped to its height.
    private let site: String
    private let exact: String

    init(title: String? = nil, key: String? = nil, file: StaticString = #fileID, line: UInt = #line,
         @ViewBuilder content: @escaping () -> Content) {
        self.title = title
        self.content = content
        site = "sheet|" + (key ?? "\(file):\(line)")
        // The same place may raise sheets of different lengths (a helper's title): its own title's height first.
        exact = key == nil ? site + "|" + (title ?? "") : site
    }

    private var remembered: CGFloat { measured ?? TGSheetHeights.known[exact] ?? TGSheetHeights.known[site] ?? 320 }

    var body: some View {
        // Phase 4a: a phone in landscape (or a short window) does not fit every item; they scroll then.
        ScrollView(.vertical) {
            VStack(alignment: .leading, spacing: 0) {
                if let title { TGSheetTitle(title) }
                content()
            }
            .padding(.horizontal, theme.emLength(0.4))
            .padding(.top, theme.emLength(0.6))
            .padding(.bottom, theme.emLength(0.6))
            .frame(maxWidth: .infinity, alignment: .leading)
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { value in
                measured = value
                TGSheetHeights.known[exact] = value
                TGSheetHeights.known[site] = value
            }
        }
        .scrollBounceBehavior(.basedOnSize)
        .frame(maxHeight: .infinity, alignment: .top)
        .tgTopLine(theme.text)
        .tgPanelEffects(theme, theme.menuShape)
        .presentationDetents([.height(remembered)])
        .presentationDragIndicator(.hidden)
        .presentationBackground(theme.fill(theme.panel))
        .presentationCornerRadius(theme.menuRadius)
        .environment(\.tgTheme, theme)
        .preferredColorScheme(theme.dark ? .dark : .light)
    }
}

/// «+-- Title --+» (or the plain title without «Decoración de títulos y menús»).
@available(iOS 17.0, *)
struct TGSheetTitle: View {
    let text: String
    @Environment(\.tgTheme) private var theme

    init(_ text: String) { self.text = text }

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        (Text(theme.decorated ? "+-- " : "").foregroundStyle(theme.muted)
         + Text(text).foregroundStyle(theme.accentFill(theme.strong))
         + Text(theme.decorated ? " --+" : "").foregroundStyle(theme.muted))
            .font(theme.ems(1, bold: true)).lineLimit(typeSize.isAccessibilitySize ? nil : 1)
            .padding(.horizontal, theme.emLength(0.4))
            .padding(.top, theme.emLength(0.2))
            .padding(.bottom, theme.emLength(0.5))
            .tgTextAlignment(theme, .sheet)
            .accessibilityLabel(text)
            .accessibilityAddTraits(.isHeader)
    }
}

/// A sheet's item (`.sheet .item`): «> Text» over a dashed line; danger items in red.
@available(iOS 17.0, *)
struct TGSheetItem: View {
    let text: String
    var danger = false
    let action: () -> Void
    @Environment(\.tgTheme) private var theme

    private let label: TGInlineLabel?

    init(_ text: String, danger: Bool = false, label: TGInlineLabel? = nil, action: @escaping () -> Void) {
        self.label = label
        self.text = text
        self.danger = danger
        self.action = action
    }

    var body: some View {
        Button(action: action) {
            Group {
                if let label { label.foregroundStyle(theme.controlStyle) }
                else {
                    Text(theme.decorated ? "> " : "").foregroundStyle(theme.muted)
                    + Text(text).foregroundStyle(danger ? theme.danger : theme.control)
                }
            }
                .font(theme.ems(1))
                .tgTextAlignment(theme, .menu)
                .frame(maxWidth: .infinity, minHeight: max(theme.presentation.buttonHeight, 48), alignment: .leading)
                .padding(.horizontal, theme.emLength(0.6))
                .contentShape(Rectangle())
        }
        .buttonStyle(TGItemPressStyle())
        .tgSeparator(theme, style: "dashed", color: theme.line)
        .accessibilityLabel(text)
    }
}

/// The selection colour under the finger, edge to edge (rows and sheet items).
@available(iOS 17.0, *)
struct TGItemPressStyle: ButtonStyle {
    @Environment(\.tgTheme) private var theme

    func makeBody(configuration: Configuration) -> some View {
        configuration.label.background(configuration.isPressed ? theme.selected : .clear)
    }
}

/// «## Section» (`.section-title`): a quiet heading under a line.
@available(iOS 17.0, *)
struct TGSectionTitle: View {
    let text: String
    @Environment(\.tgTheme) private var theme

    init(_ text: String) { self.text = text }

    var body: some View {
        Text((theme.decorated ? "## " : "") + text)
            .font(theme.ems(0.85)).foregroundStyle(theme.muted)
            .tgTextAlignment(theme, .sheet)
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(.horizontal, theme.emLength(0.7))
            .padding(.top, theme.emLength(0.7))
            .padding(.bottom, theme.emLength(0.3))
            .tgTopLine(theme.line)
            .accessibilityAddTraits(.isHeader)
    }
}

// MARK: spinner, logo, empty, background

/// The web's spinner: | / - \ turning in place (still when animations are off).
@available(iOS 17.0, *)
struct TGSpinner: View {
    var color: Color?
    var size: CGFloat = 1
    @Environment(\.tgTheme) private var theme

    private static let glyphs = ["|", "/", "-", "\\"]

    var body: some View {
        if theme.modern {
            // 5.1: Moderno's own spinner where a view shared by both designs shows one (the history's edge).
            ProgressView().controlSize(size < 1 ? .small : .regular).tint(color ?? theme.secondary)
                .accessibilityLabel("…")
        } else {
            TimelineView(.periodic(from: .now, by: theme.reduceMotion ? 3600 : 0.15)) { context in
                let frame = theme.reduceMotion ? 0 : Int(context.date.timeIntervalSinceReferenceDate / 0.15) % 4
                // 5.1: one cell as wide as the widest glyph, the current one centred in it: in a proportional font
                // «|» and «-» differ, and the words beside the spinner shook sideways four times a second.
                ZStack {
                    ForEach(Self.glyphs, id: \.self) { Text($0).hidden() }
                    Text(Self.glyphs[frame]).foregroundStyle(color ?? theme.text)
                }
                .font(theme.ems(size))
            }
            .accessibilityLabel("…")
        }
    }
}

/// The app's logo (/logo, the one chosen in Personalization) with the name in text while it loads,
/// or when there is none.
@available(iOS 17.0, *)
struct TGLogo: View {
    @ObservedObject var store: TGStore
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let query = theme.brandLogo.isEmpty
            ? ["variant": "title-short", "color": "default", "theme": theme.dark ? "dark" : "light"] : theme.brandLogo
        // 5.1: from the shared picture cache; `AsyncImage` loaded it again on every visit, showing the wordmark first.
        TGCachedImage(url: store.client.resource("/logo", query.merging(["face": "3"]) { $1 }), side: 340, fit: true) {
            TGWordmark()
        }
        .frame(maxWidth: 340).padding(.horizontal, 40)
        .accessibilityLabel(theme.name)
    }
}

/// Text in the middle of an empty area (`.empty`).
@available(iOS 17.0, *)
struct TGEmpty: View {
    let text: String
    var busy = false
    @Environment(\.tgTheme) private var theme

    var body: some View {
        HStack(spacing: theme.emLength(0.5)) {
            if busy { TGSpinner(color: theme.muted) }
            if !text.isEmpty { Text(text).font(theme.ems(1)).foregroundStyle(theme.muted).multilineTextAlignment(.center) }
        }
        .padding(theme.emLength(2))
        .frame(maxWidth: .infinity)
    }
}

/// The background picture chosen in Personalization (or phase 3l: `name`, one of its pictures a chat kept),
/// veiled by the palette (the web's backdrop()).
@available(iOS 17.0, *)
struct TGBackdrop: View {
    /// 5.1: not observed: it only needs the client's address, and every notice or busy mark of the store redrew the
    /// picture under each screen.
    let store: TGStore
    var name: String?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let picture = name ?? theme.picture
        if !picture.isEmpty {
            // The picture covers the place it is given and no more: filling it must not widen the screen
            // it sits behind (in «Clásico» it is a layer of the screen's ZStack).
            Color.clear.overlay {
                TGBackdropPicture(url: store.client.resource("/background", ["name": picture]),
                                  dim: theme.background.opacity(Double(theme.dim) / 100))
            }
            .clipped()
            .ignoresSafeArea()
            .allowsHitTesting(false)
            .accessibilityHidden(true)
        }
    }
}

/// 5.0: the background picture through `TGPictureCache`: decoded once off the main thread and drawn at once on
/// every later screen, where `AsyncImage` loaded and decoded it again each time (plain colour, then the picture).
@available(iOS 17.0, *)
private struct TGBackdropPicture: View {
    @Environment(\.tgShareChatArt) private var shareHeader
    let url: URL
    let dim: Color
    @State private var loaded: UIImage?
    @State private var loadedKey: NSString?
    @Environment(\.displayScale) private var scale

    /// Enough for the picture to cover the screen in either orientation.
    private var side: CGFloat { max(UIScreen.main.bounds.width, UIScreen.main.bounds.height) }

    var body: some View {
        Group {
            if let image = (loadedKey == TGPictureCache.key(url, side: side, scale: scale) ? loaded : nil) ?? TGPictureCache.cached(url, side: side, scale: scale) {
                ZStack {
                    Image(uiImage: image).resizable().scaledToFill()
                    dim
                }
                .anchorPreference(key: TGChatHeaderArt.self, value: .bounds) { bounds in
                    .init(art: shareHeader ? .init(image: image, dim: dim, pattern: false, tilt: nil, bounds: bounds) : nil)
                }
            }
        }
        .task(id: TGPictureCache.Request(url: url, side: side, scale: scale)) {
            let key = TGPictureCache.key(url, side: side, scale: scale)
            guard loadedKey != key, let image = await TGPictureCache.load(url, side: side, scale: scale),
                  !Task.isCancelled else { return }
            loadedKey = key
            loaded = image
        }
    }
}

// MARK: the swipe back without the system's bar

/// The screens draw TeleGraph's own bar, so the system's navigation bar is hidden; this keeps the
/// swipe from the edge that goes back and, from iOS 26, the one from anywhere on the screen.
extension UINavigationController: @retroactive UIGestureRecognizerDelegate {
    override open func viewDidLoad() {
        super.viewDidLoad()
        interactivePopGestureRecognizer?.delegate = self
        if #available(iOS 26.0, *), let swipe = interactiveContentPopGestureRecognizer {
            TGContentSwipe.stand(in: swipe, for: self)
        }
    }

    public func gestureRecognizerShouldBegin(_ gestureRecognizer: UIGestureRecognizer) -> Bool {
        // 5.1: never during a push or pop. A swipe started mid-transition left a blank or frozen screen and a
        // navigation path out of step with what was shown.
        viewControllers.count > 1 && transitionCoordinator == nil
    }

    /// 5.1: the edge swipe goes first; the scroll views under it wait for it to fail, which it does at once for a
    /// touch away from the edge. Standing in for the system's delegate lost that order: with the keyboard up the
    /// conversation's scroll view tracks every drag (to take the keyboard down with the finger) and took the edge
    /// swipe too, so the chat did not go back.
    public func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer,
                                  shouldBeRequiredToFailBy other: UIGestureRecognizer) -> Bool {
        gestureRecognizer === interactivePopGestureRecognizer && TGContentSwipe.scrolling(other, in: view)
    }
}

/// From iOS 26 the system goes back with a swipe from anywhere on the screen, but not while its bar is hidden
/// (it does not even take the touches), so in Clásico only the edge went back. This stands in for the
/// system's delegate of that swipe with the delegate's public questions: with the bar shown the system answers them
/// all; with it hidden, a sideways swipe towards the back begins unless what is under the finger still scrolls that
/// way, as the edge swipe always did.
private final class TGContentSwipe: NSObject, UIGestureRecognizerDelegate {
    private static let key = UnsafeMutableRawPointer.allocate(byteCount: 1, alignment: 1)
    private weak var navigation: UINavigationController?
    private weak var system: (any UIGestureRecognizerDelegate)?

    /// With the system's bar shown the system decides everything, as without this.
    private var systems: (any UIGestureRecognizerDelegate)? { navigation?.isNavigationBarHidden == false ? system : nil }

    static func stand(in swipe: UIGestureRecognizer, for navigation: UINavigationController) {
        guard !(swipe.delegate is TGContentSwipe) else { return }
        let stand = TGContentSwipe()
        stand.navigation = navigation
        stand.system = swipe.delegate
        // The swipe holds its delegate weakly: the navigation keeps this one.
        objc_setAssociatedObject(navigation, key, stand, .OBJC_ASSOCIATION_RETAIN_NONATOMIC)
        swipe.delegate = stand
    }

    func gestureRecognizerShouldBegin(_ swipe: UIGestureRecognizer) -> Bool {
        guard let navigation, navigation.viewControllers.count > 1, navigation.transitionCoordinator == nil else { return false }
        if let systems { return systems.gestureRecognizerShouldBegin?(swipe) ?? true }
        guard let pan = swipe as? UIPanGestureRecognizer, let view = pan.view else { return false }
        let back: CGFloat = view.effectiveUserInterfaceLayoutDirection == .rightToLeft ? -1 : 1
        let speed = pan.velocity(in: view)
        guard speed.x * back > 0, abs(speed.x) > abs(speed.y) else { return false }
        return !Self.scrolls(view.hitTest(pan.location(in: view), with: nil), back: back)
    }

    /// Whether a scroll view under the finger can still scroll the way the finger goes (a row that scrolls sideways).
    private static func scrolls(_ view: UIView?, back: CGFloat) -> Bool {
        var view = view
        while let current = view {
            if let scroll = current as? UIScrollView, scroll.isScrollEnabled, scroll.contentSize.width > scroll.bounds.width + 1 {
                let least = -scroll.adjustedContentInset.left
                let most = scroll.contentSize.width - scroll.bounds.width + scroll.adjustedContentInset.right
                if back > 0 ? scroll.contentOffset.x > least + 0.5 : scroll.contentOffset.x < most - 0.5 { return true }
            }
            view = current.superview
        }
        return false
    }

    func gestureRecognizer(_ swipe: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
        systems?.gestureRecognizer?(swipe, shouldReceive: touch) ?? true
    }

    func gestureRecognizer(_ swipe: UIGestureRecognizer, shouldReceive press: UIPress) -> Bool {
        systems?.gestureRecognizer?(swipe, shouldReceive: press) ?? true
    }

    func gestureRecognizer(_ swipe: UIGestureRecognizer, shouldReceive event: UIEvent) -> Bool {
        systems?.gestureRecognizer?(swipe, shouldReceive: event) ?? true
    }

    func gestureRecognizer(_ swipe: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool {
        systems?.gestureRecognizer?(swipe, shouldRecognizeSimultaneouslyWith: other) ?? false
    }

    func gestureRecognizer(_ swipe: UIGestureRecognizer, shouldRequireFailureOf other: UIGestureRecognizer) -> Bool {
        systems?.gestureRecognizer?(swipe, shouldRequireFailureOf: other) ?? false
    }

    func gestureRecognizer(_ swipe: UIGestureRecognizer, shouldBeRequiredToFailBy other: UIGestureRecognizer) -> Bool {
        if let systems { return systems.gestureRecognizer?(swipe, shouldBeRequiredToFailBy: other) ?? false }
        // 5.1: with the bar hidden, the scroll views under the finger wait for this one to decide, as they do for
        // the system's; it decides on its first step (a sideways swipe towards the back, not over something that
        // still scrolls that way). Started over a message the conversation's scroll view took the swipe first, so it
        // never went back from there. Sliders and other drags keep theirs.
        guard let navigation else { return false }
        return Self.scrolling(other, in: navigation.view)
    }

    /// Whether `other` is the pan of a scroll view inside `container`.
    static func scrolling(_ other: UIGestureRecognizer, in container: UIView?) -> Bool {
        guard let container, let scroll = other.view as? UIScrollView, other === scroll.panGestureRecognizer else { return false }
        return scroll.isDescendant(of: container)
    }
}

extension View {
    /// 5.1: lays the view out at the width of `widest` (the same label in bold) and draws it centred on top. Tabs whose
    /// label turned bold when chosen grew a little wider and pushed every tab after them sideways.
    func tgReservingWidth<Widest: View>(of widest: Widest) -> some View {
        widest.hidden().overlay(self)
    }
}

@MainActor private enum TGSheetHeights { static var known: [String: CGFloat] = [:] }

/// 5.1: a sheet exactly as tall as what it holds, remembered by `key` so it opens at that height the next time.
/// Fixed heights cut off the button with large text sizes and left a gap with small ones.
@available(iOS 17.0, *)
struct TGFittedDetent: ViewModifier {
    let key: String
    let fallback: CGFloat
    @State private var height: CGFloat?

    func body(content: Content) -> some View {
        content
            .fixedSize(horizontal: false, vertical: true)
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { value in
                height = value
                TGSheetHeights.known[key] = value
            }
            .frame(maxHeight: .infinity, alignment: .top)
            .presentationDetents([.height(height ?? TGSheetHeights.known[key] ?? fallback)])
    }
}

@available(iOS 17.0, *)
extension View {
    func tgFittedDetent(_ key: String, fallback: CGFloat) -> some View { modifier(TGFittedDetent(key: key, fallback: fallback)) }
}

/// 5.1: date formatters made once per language and style. Making one is slow (it loads the locale's rules), and rows
/// that made their own on every redraw (reactions, scheduled messages) stuttered while scrolling.
@MainActor enum TGDateFormatters {
    private static var made: [String: DateFormatter] = [:]

    static func formatter(_ locale: Locale, date: DateFormatter.Style, time: DateFormatter.Style,
                          relative: Bool = false) -> DateFormatter {
        let key = "\(locale.identifier)|\(date.rawValue)|\(time.rawValue)|\(relative)"
        if let known = made[key] { return known }
        let formatter = DateFormatter()
        formatter.locale = locale
        formatter.doesRelativeDateFormatting = relative
        formatter.dateStyle = date
        formatter.timeStyle = time
        made[key] = formatter
        return formatter
    }
}
