// 4.0 alfa: TeleGraph's look in SwiftUI: the palette and text style of `native_look` (the same values
// the watches use), with the ASCII green on black when nothing was chosen, and the rest of the web
// interface's Personalization (native_ui.interface_look): lines, corners, background, swipe actions
// and «Composición de la interfaz».
import SwiftUI
import UIKit

/// «Composición de la interfaz» (presentation.py / web/presentation.js): what the web interface lets
/// each device change in its bars, lists and controls. Zero sizes and absent colours keep the default.
public struct TGPresentation: Equatable, Sendable {
    /// brackets «[ Text ]», plain «Text» or icons.
    public var controls = "brackets"
    /// The list's header action: the menu «≡», or «✎» for a new chat beside «⋯».
    public var primaryAction = "menu"
    public var listTitle = ""
    public var listTitleMode = "app"
    public var listStatus = true
    public var headerAlignment = "left"
    public var dynamicPackOrder = false
    public var showOnline = true
    /// «+-- Title --+», «> item» and «## Section»; off, the plain words.
    public var textDecoration = true
    /// dashed, solid or none.
    public var separators = "dashed"
    public var separatorInset: CGFloat = 0
    public var separatorIntensity = 10.0
    public var rowHeight: CGFloat = 0
    public var avatarSize: CGFloat = 0
    public var previewLines = 2
    public var listAvatars = true, listTimes = true, listBadges = true
    /// 5.1.1: «Tamaño de los chats», a percentage (70 to 150) of Telegram's own row: 1 is Telegram's size.
    public var listScale = 1.0
    /// 5.1.1 (2): «Tamaño de las fotos», a percentage (70 to 150) of Telegram's photo at the chosen chat size.
    public var avatarScale = 1.0
    /// 5.1.1 (2): the «Archivados» row over the chat list (hidden from its own menu, as in Telegram).
    public var archiveRow = true
    public var accountMenuStatus = "badge"
    public var headerStories = false
    public var chatTopGradient = false
    public var telegramBlur = false, peerColors = true
    public var tabStyle = "current", tabOrder = ""
    /// The preview lines of a row, chosen in «Líneas de previsualización» whatever the size (two, as in Telegram, by
    /// default): the text grows or shrinks to fit them (TGTheme.listRowTheme).
    public var listPreviewLines: Int { previewLines }
    /// 5.1.1 (2): the message lines a row shows. As in Telegram, the folder tags take the last of the lines under the
    /// name when they are on (two lines: one of message and the tags), but there is always at least one of message.
    public func listPreviewLines(tags: Bool) -> Int { tags ? max(1, previewLines - 1) : previewLines }
    /// 5.1.1: the black bands over the top and/or bottom safe area that 5.1 removed, back on request.
    public var bandTop = false, bandBottom = false
    /// 5.1.1: «Búsqueda clásica en el chat»: the search sheet of 5.1 instead of Telegram's search in the chat itself.
    public var classicChatSearch = false
    public var defaultPhotoQuality = "sd"
    public var formatPosition = "below", formatVisibility = "selection"
    public var largeEmoji = true, suggestAnimatedEmoji = true
    public var stickerSuggestions = "all"
    public var titleColor: Color?, secondaryColor: Color?, panelColor: Color?
    public var separatorColor: Color?, badgeColor: Color?, controlColor: Color?
    public var messageFontSize: CGFloat = 0
    public var headerFontSize: CGFloat = 0, nameFontSize: CGFloat = 0
    public var previewFontSize: CGFloat = 0, metadataFontSize: CGFloat = 0
    public var titleWeight = 700
    public var buttonHeight: CGFloat = 44

    public init() {}

    init(_ value: JSONValue?) {
        guard let value else { return }
        func string(_ key: String, _ fallback: String) -> String { value[key]?.string ?? fallback }
        func number(_ key: String) -> CGFloat { CGFloat(value[key]?.double ?? 0) }
        func flag(_ key: String) -> Bool { value[key]?.bool ?? true }
        func color(_ key: String) -> Color? { value[key]?.string.flatMap { $0.count == 7 ? Color(hex: $0) : nil } }
        controls = string("controls", controls)
        primaryAction = string("primary_action", primaryAction)
        listTitle = string("list_title", "")
        listTitleMode = string("list_title_mode", listTitle.isEmpty ? "app" : "custom")
        listStatus = flag("list_status")
        headerAlignment = string("header_alignment", headerAlignment)
        dynamicPackOrder = value["dynamic_pack_order"]?.bool == true
        showOnline = flag("show_online")
        textDecoration = flag("text_decoration")
        separators = string("separators", separators)
        separatorInset = number("separator_inset")
        separatorIntensity = min(100, max(0, value["separator_intensity"]?.double ?? 10))
        rowHeight = number("row_height")
        avatarSize = number("avatar_size")
        previewLines = min(max(Int(value["preview_lines"]?.double ?? 2), 1), 4)
        listAvatars = flag("list_avatars")
        listTimes = flag("list_times")
        listBadges = flag("list_badges")
        // The five sizes of the first 5.1.1 builds and 5.0.1.1's compact list are read as their percentage.
        let sizes = ["smallest": 70.0, "smaller": 85, "default": 100, "larger": 120, "largest": 140]
        let percent = value["list_size"]?.double ?? value["list_size"]?.string.flatMap { sizes[$0] }
            ?? (value["compact_list"]?.bool == true ? 85 : 100)
        listScale = min(max(percent, 70), 150) / 100
        avatarScale = min(max(value["list_avatar_size"]?.double ?? 100, 70), 150) / 100
        archiveRow = flag("archive_row")
        accountMenuStatus = string("account_menu_status", "badge")
        headerStories = value["header_stories"]?.bool == true
        chatTopGradient = value["chat_top_gradient"]?.bool == true
        telegramBlur = value["telegram_blur"]?.bool == true
        peerColors = flag("peer_colors")
        tabStyle = string("tab_style", "current")
        tabOrder = string("tab_order", "")
        let bands = value["margin_bands"]?.string ?? "none"
        bandTop = bands == "top" || bands == "both"
        bandBottom = bands == "bottom" || bands == "both"
        classicChatSearch = value["classic_chat_search"]?.bool ?? false
        defaultPhotoQuality = string("default_photo_quality", defaultPhotoQuality)
        formatPosition = string("format_position", formatPosition)
        formatVisibility = string("format_visibility", formatVisibility)
        largeEmoji = flag("large_emoji")
        suggestAnimatedEmoji = flag("suggest_animated_emoji")
        stickerSuggestions = string("sticker_suggestions", stickerSuggestions)
        titleColor = color("title_color")
        secondaryColor = color("secondary_color")
        panelColor = color("panel_color")
        separatorColor = color("separator_color")
        badgeColor = color("badge_color")
        controlColor = color("control_color")
        messageFontSize = number("message_font_size")
        headerFontSize = number("header_font_size")
        nameFontSize = number("name_font_size")
        previewFontSize = number("preview_font_size")
        metadataFontSize = number("metadata_font_size")
        titleWeight = Int(value["title_weight"]?.double ?? 700)
        buttonHeight = max(CGFloat(value["button_height"]?.double ?? 44), 44)
    }
}

/// Optional local overrides. Their contrast is calculated once in the shared core.
@available(iOS 17.0, *)
struct TGLocalGradient: Equatable, Sendable {
    let start: Color, end: Color, ink: Color
    let stops: [Color]

    init?(colors: [String], ink: Color) {
        guard let first = colors.first, let last = colors.last else { return nil }
        start = Color(hex: first)
        end = Color(hex: last)
        self.ink = ink
        stops = colors.map { Color(hex: $0) }
    }

    init?(_ value: JSONValue?) {
        func color(_ key: String) -> Color? {
            guard let hex = value?[key]?.string, hex.count == 7, hex.first == "#",
                  UInt32(hex.dropFirst(), radix: 16) != nil else { return nil }
            return Color(hex: hex)
        }
        guard let start = color("start"), let end = color("end"), let ink = color("ink") else { return nil }
        stops = [start, end]
        self.start = start
        self.end = end
        self.ink = ink
    }

    var style: LinearGradient {
        LinearGradient(colors: stops, startPoint: .topLeading, endPoint: .bottomTrailing)
    }
}

@available(iOS 17.0, *)
public struct TGTheme: Equatable, Sendable {
    public var background = Color(hex: "#08100c"), panel = Color(hex: "#0e1b13")
    public var text = Color(hex: "#8cf5a6"), muted = Color(hex: "#80a98c"), strong = Color(hex: "#bdffcd")
    public var dark = true
    var pinnedFill: Color { Color(hex: dark ? "#1c1c1d" : "#f7f7f7") }
    public var name = "TeleGraph"
    public var scale: CGFloat = 1
    /// 5.1.1: how much a chat list row's text was grown or shrunk to fit its lines (listRowTheme); the photo and the
    /// room around it do not follow it.
    public var listText: CGFloat = 1
    /// 5.1.1: the text size before listRowTheme, so the photo and the room around it follow only «Tamaño de los chats».
    public var listBaseScale: CGFloat? = nil
    public var bold = false, italic = false
    public var font = ""
    public var reduceMotion = false
    // The rest of the web interface's look (native_ui.interface_look).
    public var line = Color(hex: "#294d34"), selected = Color(hex: "#1d3928"), danger = Color(hex: "#ff8f8f")
    /// «Button corners», «Menu corners» and «Bubble corners» in px; zero keeps TeleGraph's square corners.
    public var buttonRadius: CGFloat = 0, menuRadius: CGFloat = 0, bubbleRadius: CGFloat = 0
    /// The background picture chosen on this device (/background) and how much the palette veils it.
    public var picture = ""
    public var dim = 55
    /// What swiping a chat right and left does (none, menu, read, archive, pin, mute, profile, folders).
    public var swipeRight = "read", swipeLeft = "menu"
    /// «Typing and online in the chat list» (advanced features).
    public var listActivity = true
    /// /logo's parameters (variant, colour, theme) for the app's logo.
    public var brandLogo: [String: String] = [:]
    public var presentation = TGPresentation()
    /// Personalization › Effects (core.effects_json): message text, buttons, panels.
    public var effects = TGEffects()
    /// «Burbujas»: messages in bubbles (with «Bubble corners»), or the web's plain lines.
    public var bubbles = false
    /// «Color de burbujas recibidas / enviadas», or nil for the design's own.
    public var bubbleIn: Color?, bubbleOut: Color?
    var accentPaint: TGLocalGradient?, incomingPaint: TGLocalGradient?, outgoingPaint: TGLocalGradient?

    var accentInk: Color { accentPaint?.ink ?? background }

    func accentFill(_ fallback: Color) -> AnyShapeStyle {
        if let accentPaint { return AnyShapeStyle(accentPaint.style) }
        return AnyShapeStyle(fallback)
    }

    func swatch(_ key: String, _ fallback: Color) -> AnyShapeStyle {
        switch key {
        case "s:accent_end_color": return accentFill(fallback)
        case "s:bubble_in_end_color": if let incomingPaint { return AnyShapeStyle(incomingPaint.style) }
        case "s:bubble_out_end_color": if let outgoingPaint { return AnyShapeStyle(outgoingPaint.style) }
        default: break
        }
        return AnyShapeStyle(fallback)
    }

    /// Phase 4b: how much the text size where the theme is read enlarges the body's 17 pt (nil: the system's), so
    /// a view that limits Dynamic Type, as the bars do, limits the sizes given in em too.
    public var textFactor: CGFloat?
    private var bubbleInHex = "", bubbleOutHex = ""
    var outgoingGradient: [Color] = []
    var animateGradient = false
    private var outgoingInk: Color?
    private var incomingLink: Color?
    private var outgoingLink: Color?

    func chatLink(out: Bool, fallback: Color) -> Color {
        if bubbles, let paint = out ? outgoingPaint : incomingPaint { return paint.ink }
        return (out ? outgoingLink : incomingLink) ?? fallback
    }

    static func relativeLight(_ hex: String) -> Double {
        func linear(_ value: Int) -> Double {
            let c = Double(value) / 255
            return c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4)
        }
        let number = Int(hex.dropFirst(), radix: 16) ?? 0
        return 0.2126 * linear(number >> 16 & 0xFF) + 0.7152 * linear(number >> 8 & 0xFF) + 0.0722 * linear(number & 0xFF)
    }

    // Choose the ink with the best worst-case contrast across the entire gradient.
    static func gradientInk(_ colors: [String]) -> Color {
        let stops = colors.map(relativeLight)
        return ((stops.min() ?? 0) + 0.05) / 0.05 >= 1.05 / ((stops.max() ?? 0) + 0.05) ? .black : .white
    }

    private func legible(_ accent: String, on colors: [String]) -> Color? {
        let tint = Self.relativeLight(accent) + 0.05
        if bubbles && !colors.allSatisfy({ color in
            let stop = Self.relativeLight(color) + 0.05
            return max(tint, stop) / min(tint, stop) >= 3
        }) { return nil }
        return Color(hex: accent)
    }

    /// Choose a display fill without overwriting the saved palette. Resolve text
    /// and links against that fill, even when ignoring a light manual gradient.
    func conversation(_ palette: TGChatPalette?, source: TGIncomingSource? = nil) -> Self {
        var copy = applyingPalette(palette)
        guard dark, bubbles, let source, source != .telegraph else { return copy }
        if source == .auto {
            if incomingPaint != nil || palette?.incomingCustom == true { return copy }
            if let manual = bubbleIn, !bubbleInHex.isEmpty {
                copy.bubbleIn = manual
                copy.bubbleInHex = bubbleInHex
                copy.incomingPaint = nil
                copy.incomingLink = palette.flatMap { legible($0.accent, on: [bubbleInHex]) }
                return copy
            }
        }
        let base = palette?.incomingOfficial ?? "#1d1d1d"
        copy.incomingPaint = nil
        copy.bubbleInHex = base
        copy.bubbleIn = Color(hex: base)
        copy.incomingLink = palette.flatMap { legible($0.accent, on: [base]) }
        return copy
    }

    private func applyingPalette(_ palette: TGChatPalette?) -> Self {
        guard let palette else { return self }
        var copy = self
        if accentPaint == nil {
            copy.strong = Color(hex: palette.accent)
            if palette.accentColors.count > 1 {
                copy.accentPaint = TGLocalGradient(colors: palette.accentColors, ink: Self.gradientInk(palette.accentColors))
            }
            copy.presentation.controlColor = copy.strong
        }
        copy.outgoingInk = Self.gradientInk(palette.outgoing)
        if incomingPaint == nil, !palette.incomingColors.isEmpty {
            copy.incomingPaint = TGLocalGradient(colors: palette.incomingColors, ink: Self.gradientInk(palette.incomingColors))
        }
        copy.incomingLink = legible(palette.accent, on: palette.incomingColors.isEmpty ? [palette.incoming] : palette.incomingColors)
        copy.outgoingLink = legible(palette.outbox, on: palette.outgoing)
        copy.bubbleInHex = palette.incoming
        copy.bubbleOutHex = palette.outgoing.first ?? palette.outbox
        copy.bubbleIn = copy.incomingPaint?.start ?? Color(hex: copy.bubbleInHex)
        copy.bubbleOut = outgoingPaint?.start ?? Color(hex: copy.bubbleOutHex)
        copy.outgoingGradient = palette.outgoing.map { Color(hex: $0) }
        copy.animateGradient = palette.animated && !reduceMotion
        return copy
    }

    /// The options only the native designs offer (native_ui.NATIVE_OPTIONS).
    public var closePicker = true
    /// 4.0.1: the folders under each chat, the bottom tabs and Modern's transparent bars.
    public var folderTags = false, tabBar = true, transparent = false
    /// 4.0.1: Moderno's «Modo transparente»: its bars become floating islands of glass over the content.
    public var glassBars: Bool { modern && transparent }
    /// 4.0.2: «Modo transparente» with «Translúcido» too: the chat's name and clip float on glass as well, with no
    /// blurred band under the bar.
    public var glassChat: Bool { glassBars && translucent }
    public var translucent = false, haptics = true, motion = "normal", floatingButton = true
    /// The chosen design («Diseños», designs.py): "classic" (TeleGraph's terminal look) or "modern".
    public var design = "classic"
    public var modern: Bool { design == "modern" }

    /// The text over a chosen bubble colour: black or white by its luminance, as app.js's --bubble-*-ink.
    public func bubbleInk(out: Bool) -> Color? {
        if let paint = out ? outgoingPaint : incomingPaint { return paint.ink }
        if out, let outgoingInk { return outgoingInk }
        let hex = out ? bubbleOutHex : bubbleInHex
        guard hex.count == 7, Int(hex.dropFirst(), radix: 16) != nil else { return nil }
        return Self.relativeLight(hex) > 0.179 ? .black : .white
    }

    public init() {}

    init(_ look: JSONValue) {
        if let value = look["bg"]?.string { background = Color(hex: value) }
        if let value = look["panel"]?.string { panel = Color(hex: value) }
        if let value = look["text"]?.string {
            text = Color(hex: value)
        }
        if let value = look["muted"]?.string { muted = Color(hex: value) }
        if let value = look["strong"]?.string { strong = Color(hex: value) }
        if let value = look["line"]?.string { line = Color(hex: value) }
        if let value = look["selected"]?.string { selected = Color(hex: value) }
        if let value = look["danger"]?.string { danger = Color(hex: value) }
        dark = look["bg"]?.string.map { Color.luminance(hex: $0) < 0.5 } ?? true
        name = look["name"]?.string ?? name
        scale = CGFloat(look["scale"]?.double ?? 1)
        bold = look["bold"]?.bool ?? false
        italic = look["italic"]?.bool ?? false
        font = look["font"]?.string ?? ""
        reduceMotion = look["reduce_animations"]?.bool ?? false
        buttonRadius = CGFloat(look["button_radius"]?.double ?? 0)
        menuRadius = CGFloat(look["menu_radius"]?.double ?? 0)
        bubbleRadius = CGFloat(look["bubble_radius"]?.double ?? 0)
        picture = look["background"]?.string ?? ""
        dim = Int(look["dim"]?.double ?? 55)
        swipeRight = look["swipe_right"]?.string ?? "read"
        swipeLeft = look["swipe_left"]?.string ?? "menu"
        listActivity = look["list_activity"]?.bool ?? true
        for key in ["variant", "color", "theme"] {
            if let value = look["brand_logo"]?[key]?.string { brandLogo[key] = value }
        }
        presentation = TGPresentation(look["presentation"])
        design = look["design"]?.string ?? "classic"
        effects = TGEffects(look["effects"])
        bubbles = look["bubbles"]?.bool ?? false
        bubbleInHex = look["bubble_in"]?.string ?? ""
        bubbleOutHex = look["bubble_out"]?.string ?? ""
        accentPaint = TGLocalGradient(look["gradients"]?["accent"])
        incomingPaint = TGLocalGradient(look["gradients"]?["bubble_in"])
        outgoingPaint = TGLocalGradient(look["gradients"]?["bubble_out"])
        bubbleIn = incomingPaint?.start ?? (bubbleInHex.count == 7 ? Color(hex: bubbleInHex) : nil)
        bubbleOut = outgoingPaint?.start ?? (bubbleOutHex.count == 7 ? Color(hex: bubbleOutHex) : nil)
        translucent = look["native"]?["material"]?.string == "translucent"
        closePicker = look["native"]?["close_picker"]?.bool ?? true
        folderTags = look["native"]?["folder_tags"]?.bool ?? false
        tabBar = look["native"]?["tab_bar"]?.bool ?? true
        transparent = look["native"]?["transparent"]?.bool ?? false
        haptics = look["native"]?["haptics"]?.bool ?? true
        motion = look["native"]?["motion"]?.string ?? "normal"
        floatingButton = look["native"]?["floating_button"]?.bool ?? true
    }

    // The presentation colours over the palette, as presentation.css does.
    public var title: Color { presentation.titleColor ?? strong }
    public var secondary: Color { presentation.secondaryColor ?? muted }
    public var bar: Color { presentation.panelColor ?? panel }
    public var separator: Color { line }
    var chatSeparatorColor: Color { presentation.separatorColor ?? (dark ? .white : .black) }
    public var badge: Color { presentation.badgeColor ?? text }
    public var control: Color { presentation.controlColor ?? text }
    public var controlStrong: Color { presentation.controlColor ?? strong }
    public var decorated: Bool { presentation.textDecoration }

    /// The body's growth at each text size, from the system's own metrics.
    static let textFactors: [DynamicTypeSize: CGFloat] = Dictionary(uniqueKeysWithValues: DynamicTypeSize.allCases.map { size in
        let traits = UITraitCollection(preferredContentSizeCategory: UIContentSizeCategory(size))
        return (size, UIFontMetrics(forTextStyle: .body).scaledValue(for: 170, compatibleWith: traits) / 170)
    })

    /// `value` points of text grown as the body grows.
    private func scaled(_ value: CGFloat) -> CGFloat {
        textFactor.map { value * $0 } ?? UIFontMetrics(forTextStyle: .body).scaledValue(for: value)
    }

    /// One «em» of the interface's text (the web's --size), for sizes the web gives in em; it follows
    /// the system's text size too.
    public var em: CGFloat { scaled(17 * scale) }

    /// The app's typeface at a size of the system's text styles, so Dynamic Type still applies.
    public func font(_ style: Font.TextStyle, bold strong: Bool = false) -> Font {
        // The sizes match TGTextStyle on Android. ems applies the app setting
        // and the Dynamic Type size of this view, including limits on bars.
        let points: CGFloat
        switch style {
        case .largeTitle: points = 34
        case .title: points = 28
        case .title2: points = 22
        case .title3: points = 20
        case .headline, .body: points = 17
        case .callout: points = 16
        case .subheadline: points = 15
        case .footnote: points = 13
        case .caption: points = 12
        case .caption2: points = 11
        default: points = 17
        }
        return ems(points / 17, bold: strong)
    }

    /// The app's typeface at `value` em (the web's font-size: .8em and friends), or at `px` when a
    /// size of «Composición de la interfaz» sets it.
    public func ems(_ value: CGFloat, bold strong: Bool = false, px: CGFloat = 0, weight custom: Int? = nil) -> Font {
        var (design, weight) = face(strong)
        if let custom { weight = Self.weight(custom) }
        let size = px > 0 ? scaled(px) : em * value
        var result = Font.system(size: size, weight: weight, design: design)
        if font == "handwriting" { result = result.italic() }
        return result
    }

    /// Zero inherits the app size. An explicit message size still follows Dynamic Type.
    var messageFont: Font { ems(1, px: presentation.messageFontSize) }

    /// Keep hit targets usable without scaling gaps and margins up with very large text.
    var layoutEm: CGFloat { scaled(17 * min(1.25, max(0.8, scale))) }

    /// Compact symbols and two-line titles share a fixed amount of space with the text field or navigation buttons.
    var barFontScale: CGFloat { min(scale, 1.2) }

    /// «Title weight» for names and titles.
    public var titleFont: Font { ems(1, px: presentation.headerFontSize, weight: presentation.titleWeight) }

    private func face(_ strong: Bool) -> (Font.Design, Font.Weight) {
        let heavy = strong
        switch font {
        case "sans", "system", "sf", "sf_compact", "humanist", "smallcaps": return (.default, heavy ? .bold : .regular)
        case "rounded", "sf_rounded", "casual": return (.rounded, heavy ? .bold : .regular)
        case "serif", "classic", "book", "new_york", "noto_serif", "handwriting": return (.serif, heavy ? .bold : .regular)
        case "light": return (.default, heavy ? .semibold : .light)
        case "medium": return (.default, heavy ? .heavy : .medium)
        default: return (.monospaced, heavy ? .bold : .regular)  // "", courier, mono, typewriter: the ASCII look
        }
    }

    static func weight(_ value: Int) -> Font.Weight {
        switch value {
        case ..<200: .ultraLight
        case ..<300: .thin
        case ..<400: .light
        case ..<500: .regular
        case ..<600: .medium
        case ..<700: .semibold
        case ..<800: .bold
        case ..<900: .heavy
        default: .black
        }
    }

    /// Springs for movement at the chosen speed, or none when «Disable all animations» is on.
    public var spring: Animation? {
        if reduceMotion { return nil }
        switch motion {
        // 4.0.2: fully damped, so nothing that opens, moves or closes overshoots and bounces back.
        case "fast": return .spring(response: 0.24, dampingFraction: 1)
        case "gentle": return .spring(response: 0.6, dampingFraction: 1)
        default: return .spring(response: 0.38, dampingFraction: 1)
        }
    }

    /// Bars, menus and sheets: the palette's colour, or the system's translucent material.
    public func fill(_ color: Color) -> AnyShapeStyle {
        translucent ? AnyShapeStyle(.ultraThinMaterial) : AnyShapeStyle(color)
    }
}

/// Personalization › Effects, as web/app.js applySettings turns them into CSS: sizes in px (zero is
/// off) and colours (nil follows the theme: the background for text, the line for controls).
public struct TGEffects: Equatable, Sendable {
    public var bold = false, italic = false, strike = false, uppercase = false
    public var underline: CGFloat = 0, textShadow: CGFloat = 0, textBorder: CGFloat = 0
    public var buttonBorder: CGFloat = 0, buttonShadow: CGFloat = 0, menuBorder: CGFloat = 0, menuShadow: CGFloat = 0
    public var underlineColor: Color?, textShadowColor: Color?, textBorderColor: Color?
    public var buttonBorderColor: Color?, buttonShadowColor: Color?, menuBorderColor: Color?, menuShadowColor: Color?

    public init() {}

    init(_ value: JSONValue?) {
        guard let value else { return }
        func size(_ key: String) -> CGFloat { CGFloat(value[key]?.double ?? 0) }
        func color(_ key: String) -> Color? { value[key + "_color"]?.string.flatMap { $0.count == 7 ? Color(hex: $0) : nil } }
        bold = value["text_bold"]?.bool ?? false
        italic = value["text_italic"]?.bool ?? false
        strike = value["text_strike"]?.bool ?? false
        uppercase = value["text_uppercase"]?.bool ?? false
        underline = size("text_underline"); underlineColor = color("text_underline")
        textShadow = size("text_shadow"); textShadowColor = color("text_shadow")
        textBorder = size("text_border"); textBorderColor = color("text_border")
        buttonBorder = size("button_border"); buttonBorderColor = color("button_border")
        buttonShadow = size("button_shadow"); buttonShadowColor = color("button_shadow")
        menuBorder = size("menu_border"); menuBorderColor = color("menu_border")
        menuShadow = size("menu_shadow"); menuShadowColor = color("menu_shadow")
    }
}

@available(iOS 17.0, *)
extension View {
    /// «Message text» effects on a message's text: bold, italic, strikethrough, capitals, underline,
    /// shadow and outline, in both designs.
    func tgMessageText(_ theme: TGTheme) -> some View {
        let effects = theme.effects
        return self
            .bold(effects.bold).italic(effects.italic)
            .strikethrough(effects.strike)
            .underline(effects.underline > 0, color: effects.underlineColor)
            .textCase(effects.uppercase ? .uppercase : nil)
            .modifier(TGTextShadows(shadow: effects.textShadow > 0 ? (effects.textShadowColor ?? theme.background) : nil,
                                    radius: effects.textShadow / 2,
                                    border: effects.textBorder > 0 ? (effects.textBorderColor ?? theme.background) : nil,
                                    width: effects.textBorder / 4))
    }

    /// Buttons' «Border» and «Shadow» effects around `shape`.
    func tgButtonEffects<S: InsettableShape>(_ theme: TGTheme, _ shape: S) -> some View {
        let effects = theme.effects
        return self
            .overlay(shape.strokeBorder(effects.buttonBorderColor ?? theme.line, lineWidth: effects.buttonBorder)
                .opacity(effects.buttonBorder > 0 ? 1 : 0))
            .shadow(color: effects.buttonShadow > 0 ? (effects.buttonShadowColor ?? theme.line) : .clear,
                    radius: effects.buttonShadow / 2)
    }

    /// Panels' («Panels and controls») «Border» and «Shadow» effects around `shape`: sheets, menus,
    /// the search field.
    func tgPanelEffects<S: InsettableShape>(_ theme: TGTheme, _ shape: S) -> some View {
        let effects = theme.effects
        return self
            .overlay(shape.strokeBorder(effects.menuBorderColor ?? theme.line, lineWidth: effects.menuBorder)
                .opacity(effects.menuBorder > 0 ? 1 : 0))
            .shadow(color: effects.menuShadow > 0 ? (effects.menuShadowColor ?? theme.line) : .clear,
                    radius: effects.menuShadow / 2)
    }
}

/// The designs that come with the app (designs.py BUILTIN): what the native menus offer. «Web» makes
/// the app shell swap the window back to the web interface.
public struct TGDesign: Identifiable, Sendable {
    public let id: String
    public let name: String  // a key of the interface's texts
    public static let builtin = [TGDesign(id: "web", name: "Web"), TGDesign(id: "classic", name: "Clásico"),
                                 TGDesign(id: "modern", name: "Moderno")]
}

extension Color {
    init(hex: String) {
        let value = UInt64(hex.drop { $0 == "#" }, radix: 16) ?? 0
        self.init(red: Double((value >> 16) & 0xFF) / 255, green: Double((value >> 8) & 0xFF) / 255,
                  blue: Double(value & 0xFF) / 255)
    }

    static func luminance(hex: String) -> Double {
        let value = UInt64(hex.drop { $0 == "#" }, radix: 16) ?? 0
        let red = Double((value >> 16) & 0xFF), green = Double((value >> 8) & 0xFF), blue = Double(value & 0xFF)
        return (0.2126 * red + 0.7152 * green + 0.0722 * blue) / 255
    }
}

/// Keep compact labels in standard sizes and let them wrap at accessibility sizes.
@available(iOS 17.0, *)
private struct TGReadableLines: ViewModifier {
    let count: Int
    @Environment(\.dynamicTypeSize) private var size

    func body(content: Content) -> some View {
        content.lineLimit(size.isAccessibilitySize ? nil : count)
    }
}

@available(iOS 17.0, *)
extension View {
    func tgReadableLines(_ count: Int = 1) -> some View { modifier(TGReadableLines(count: count)) }
}

@available(iOS 17.0, *)
private struct ThemeKey: EnvironmentKey {
    static let defaultValue = TGTheme()
}

@available(iOS 17.0, *)
extension EnvironmentValues {
    public var tgTheme: TGTheme {
        get {
            var theme = self[ThemeKey.self]
            theme.reduceMotion = theme.reduceMotion || accessibilityReduceMotion
            theme.textFactor = TGTheme.textFactors[dynamicTypeSize]
            return theme
        }
        set { self[ThemeKey.self] = newValue }
    }
}

/// 5.1: the text's «Shadow» and «Border» effects only when they are on. Two clear shadows on every message's text
/// still made the system draw each one off screen, every frame of a scroll.
struct TGTextShadows: ViewModifier {
    let shadow: Color?
    let radius: CGFloat
    let border: Color?
    let width: CGFloat

    func body(content: Content) -> some View {
        switch (shadow, border) {
        case let (shadow?, border?): content.shadow(color: shadow, radius: radius, x: 1, y: 1).shadow(color: border, radius: width)
        case let (shadow?, nil): content.shadow(color: shadow, radius: radius, x: 1, y: 1)
        case let (nil, border?): content.shadow(color: border, radius: width)
        case (nil, nil): content
        }
    }
}

@available(iOS 17.0, *)
extension TGTheme {
    /// 5.1.1 (2): Telegram's chat list row and photo on iPhone, in points, measured on Miguel's iPhone 17 Pro: 56 between
    /// separators with a 49 photo, 16 from the edge, and the text 11 after it.
    static let telegramRow: CGFloat = 56, telegramAvatar: CGFloat = 49, telegramAvatarGap: CGFloat = 11

    /// 5.1.1: a chat's photo in the list: at 100 % of «Tamaño de los chats» and «Tamaño de las fotos» Telegram's; it
    /// grows and shrinks with both percentages. A size in px from before 5.1.1 (2) only counts while the new one is unset.
    func listAvatar(modern: Bool) -> CGFloat {
        let look = presentation
        if look.avatarSize > 0 && look.avatarScale == 1 { return look.avatarSize }
        let side = (Self.telegramAvatar * look.listScale * look.avatarScale).rounded()
        // The list and photo percentages are device settings. Terminal fonts and
        // dynamic type must not silently replace the requested photo diameter.
        return side
    }

    /// 5.1.1 (2): the height of a chat list row for «Tamaño de los chats», Telegram's at 100 %; a bigger photo makes the
    /// row taller instead of overflowing it.
    func listRowHeight(modern: Bool) -> CGFloat {
        let row = (Self.telegramRow * presentation.listScale).rounded()
        return presentation.listAvatars ? max(row, listAvatar(modern: modern) + 4) : row
    }

    /// The theme before listRowTheme scaled the row's text.
    private var listBase: TGTheme {
        var base = self
        if let listBaseScale { base.scale = listBaseScale }
        return base
    }

    /// 5.1.1: the room above and below a row of the chat list for «Tamaño de los chats»: Telegram's few points at
    /// 100 %, none at the smallest, more as the rows grow.
    func listPadding(modern: Bool) -> CGFloat {
        let grown = presentation.listScale - 1
        if modern {
            // Reserve the padding inside the row, including at 150% and with large photos.
            let room = presentation.listAvatars ? (listRowHeight(modern: true) - listAvatar(modern: true) - 4) / 2 : 4
            return max(0, min(room, (grown * 8).rounded()))
        }
        let desired = min(listBase.emLength(max(0.05, 0.3 + grown)), max(1, (7 + grown * 22).rounded()))
        guard presentation.listAvatars else { return desired }
        return min(desired, (listRowHeight(modern: false) - listAvatar(modern: false)) / 2)
    }

    /// 5.1.1 (2): how much a row's text grows or shrinks so the name, the message lines and the folder tags (when they
    /// are on) fit the row of «Tamaño de los chats». At 100 % with Telegram's two lines under the name it is Telegram's
    /// text (name 13 pt, message 12 pt). Between 0.5 and 1.6, so it stays legible and never huge; past them the row
    /// grows instead of anything spilling out of it.
    var listTextFactor: CGFloat {
        let look = presentation
        let needed = 1.15 + CGFloat(look.listPreviewLines(tags: folderTags)) + (folderTags ? 0.9 : 0)
        return min(max(look.listScale * 2.39 / needed, 0.5), 1.6)
    }

    /// 5.1.1: the theme of a chat list row: its text scaled by listTextFactor.
    var listRowTheme: TGTheme {
        var row = self
        let factor = listTextFactor
        row.listBaseScale = listBaseScale ?? scale
        row.scale = (listBaseScale ?? scale) * factor
        row.listText = factor
        return row
    }
}
