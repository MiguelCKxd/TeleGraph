// 4.0 phase 3l: chat backgrounds (web/wallpapers.js): what each chat's screen shows behind its messages (its
// own background, the one for «Todos los chats», the interface's picture, or the one Telegram keeps for the
// chat when its backgrounds are followed) and «Fondo del chat» with its editor. As
// native/android/App/TGWallpapers.kt; TGWallpaperViews.swift draws it.
import CoreGraphics
import Foundation

/// What a chat's screen shows behind its messages (wallpapers.js resolveChatBackdrop).
public enum TGChatBackdrop: Hashable, Sendable {
    /// The interface's picture of Personalization (or nothing, when there is none): TGBackdrop.
    case interface
    /// An older choice of this chat: one of the interface's pictures (/background), veiled as it is.
    case picture(String)
    /// A chat background (/chat-wallpaper): a picture, or Telegram's drawing of a pattern (an SVG). `motion`
    /// lets it move a little with the phone.
    case wallpaper(file: String, motion: Bool)
}

private func tgColor(_ text: String) -> Bool {
    text.count == 7 && text.hasPrefix("#") && text.dropFirst().allSatisfy(\.isHexDigit)
}

private func tgWallpaperFile(_ text: String) -> Bool {
    let parts = text.split(separator: ".", omittingEmptySubsequences: false)
    return parts.count == 2 && parts[0].count == 32 && parts[0].allSatisfy { $0.isHexDigit && !$0.isUppercase }
        && (parts[1] == "jpg" || parts[1] == "svg")
}

/// The colour a new fill starts with (wallpapers.js).
let tgDefaultWallpaper = "#d6e2d1"

/// What the editor sets (wallpapers.js options()): the colours and their angle, the pattern's intensity,
/// motion and blur.
public struct TGWallpaperOptions: Hashable, Sendable {
    public var colors: [String] = []
    public var rotation: Int?
    public var intensity: Int?
    public var motion: Bool?
    public var blur: Bool?
    public var dimming: Int?
    public var patternColors: [String] = []

    init() {}

    init(_ value: JSONValue?) {
        guard let value, value.object != nil else { return }
        colors = value["colors"]?.array?.compactMap(\.string).filter(tgColor) ?? []
        rotation = value["rotation"]?.int.map { Int($0) }
        intensity = value["intensity"]?.int.map { Int($0) }
        motion = value["motion"]?.bool
        blur = value["blur"]?.bool
        dimming = value["dimming"]?.int.map { min(100, max(0, Int($0))) }
        patternColors = value["pattern_colors"]?.array?.prefix(4).compactMap(\.string).filter(tgColor) ?? []
    }
}

/// One chat's background as the account keeps it (wallpapers.py: records[target]).
public struct TGWallpaperChoice: Hashable, Sendable {
    public var file: String?
    public var motion = false
    /// «Aplicar a»: "" this device, «devices» the account's devices, «both» also the other person.
    public var sync = ""
    /// image, fill or gallery; nil for an interface choice.
    public var source: String?
    public var options = TGWallpaperOptions()
    public var catalogID: String?
    /// «Usar el fondo de la interfaz».
    public var usesInterface = false

    init?(_ value: JSONValue?) {
        guard let value, value.object != nil else { return nil }
        func text(_ key: String) -> String? { value[key]?.string.flatMap { $0.isEmpty ? nil : $0 } }
        file = text("file").flatMap { tgWallpaperFile($0) ? $0 : nil }
        motion = value["motion"]?.bool ?? false
        sync = text("sync") ?? ""
        source = text("source")
        options = TGWallpaperOptions(value["options"])
        catalogID = text("catalog_id") ?? value["catalog_id"]?.int.map { String($0) }
        usesInterface = value["interface"]?.bool ?? false
    }
}

/// A «Fondos de Telegram» entry (wallpaper_gallery).
public struct TGGalleryWallpaper: Identifiable, Hashable, Sendable {
    public let id: String
    public var name: String
    public var colors: [String] = []
    /// A picture or a pattern; a plain fill has none.
    public var hasFile = false
    public var pattern = false
    public var motion = false
    public var blur = false
    public var dimming = 0
    public var intensity: Int?
    public var rotation: Int?
    /// 4.1: made for dark mode (Telegram's own dark ones and those of its themes' night versions).
    public var dark = false

    static func list(_ value: JSONValue?) -> [TGGalleryWallpaper] {
        (value?.array ?? []).compactMap { item in
            guard item.object != nil else { return nil }
            let id = item["id"]?.string ?? item["id"]?.int.map { String($0) } ?? ""
            guard !id.isEmpty else { return nil }
            var record = TGGalleryWallpaper(id: id, name: item["name"]?.string.flatMap { $0.isEmpty ? nil : $0 } ?? id)
            record.colors = item["colors"]?.array?.compactMap(\.string).filter(tgColor) ?? []
            record.hasFile = item["has_file"]?.bool ?? false
            record.pattern = item["pattern"]?.bool ?? false
            record.motion = item["motion"]?.bool ?? false
            record.blur = item["blur"]?.bool ?? false
            record.dimming = min(100, max(0, Int(item["dimming"]?.int ?? (record.pattern ? nil : item["intensity"]?.int) ?? 0)))
            record.intensity = item["intensity"]?.int.map { Int($0) }
            record.rotation = item["rotation"]?.int.map { Int($0) }
            record.dark = item["dark"]?.bool ?? false
            return record
        }
    }
}

enum TGIncomingSource: String, CaseIterable, Sendable {
    case telegraph, auto, telegram

    @available(iOS 17.0, *)
    @MainActor func label(_ store: TGStore) -> String {
        switch self {
        case .telegraph: "TeleGraph"
        case .auto: store.t("Automatic")
        case .telegram: store.t("Original Telegram")
        }
    }

    /// The editor also needs to preview the tinted base before the server sees an edit.
    static func official(_ accent: String, tinted: Bool) -> String {
        guard tinted, accent.count == 7, let raw = Int(accent.dropFirst(), radix: 16) else { return "#1d1d1d" }
        let rgb = raw == 0x0088ff ? 0x2ea6ff : raw
        let r = Double((rgb >> 16) & 255) / 255
        let g = Double((rgb >> 8) & 255) / 255
        let b = Double(rgb & 255) / 255
        let value = max(r,g,b), delta = value - min(r,g,b)
        var hue = 0.0
        if delta > 0 {
            if value == r { hue = (g - b) / delta }
            else if value == g { hue = (b - r) / delta + 2 }
            else { hue = (r - g) / delta + 4 }
            if hue < 0 { hue += 6 }
        }
        let h = min(6, hue * 1.024)
        let saturation = value > 0 ? delta / value * 0.585 : 0
        func channel(_ n: Double) -> Int {
            let k = (n + h).truncatingRemainder(dividingBy: 6)
            let factor = max(0.0, min(k, 4 - k, 1))
            return Int((max(value, 0.18) * 0.25 * (1 - saturation * factor) * 255).rounded())
        }
        return String(format: "#%02x%02x%02x", channel(5), channel(3), channel(1))
    }
}

/// One variant of a Telegram theme. General day/night choices may have different ids.
public struct TGChatPalette: Hashable, Sendable {
    let id: String
    var accent, outbox, incoming: String
    let incomingOfficial: String
    let incomingCustom, incomingTinted: Bool
    var outgoing, colors, incomingColors, accentColors: [String]
    var animated, motion: Bool
    var pattern, photo: String
    var blur: Bool
    var intensity, rotation: Int
    var file: String?

    init?(_ value: JSONValue?, id: String) {
        guard let value, value.object != nil else { return nil }
        self.id = value["id"]?.string ?? id
        func color(_ key: String) -> String? { value[key]?.string.flatMap { tgColor($0) ? $0 : nil } }
        func list(_ key: String) -> [String] { value[key]?.array?.prefix(4).compactMap(\.string).filter(tgColor) ?? [] }
        guard let tint = color("accent") else { return nil }
        accent = tint
        outbox = color("outbox") ?? tint
        incoming = color("incoming") ?? "#ffffff"
        incomingColors = list("incoming_colors")
        incomingTinted = value["incoming_tinted"]?.bool ?? (incoming.lowercased() == "#25354a")
        incomingCustom = value["incoming_custom"]?.bool ?? (!incomingColors.isEmpty ||
            !["#25354a", "#182533"].contains(incoming.lowercased()))
        incomingOfficial = color("incoming_telegram") ?? TGIncomingSource.official(tint, tinted: incomingTinted)
        accentColors = list("accent_colors")
        if let first = incomingColors.first { incoming = first }
        if let first = accentColors.first { accent = first }
        outgoing = list("outgoing")
        if outgoing.isEmpty { outgoing = [tint] }
        colors = list("colors")
        animated = value["animated"]?.bool ?? false
        motion = value["motion"]?.bool ?? false
        pattern = value["pattern"]?.string ?? ""
        blur = value["blur"]?.bool ?? false
        photo = value["photo"]?.string ?? ""
        intensity = min(100, max(photo.isEmpty ? -100 : 0, Int(value["intensity"]?.int ?? (photo.isEmpty ? 50 : 0))))
        rotation = Int(value["rotation"]?.int ?? 0)
        file = value["file"]?.string.flatMap { tgWallpaperFile($0) ? $0 : nil }
    }
}

public struct TGChatTheme: Identifiable, Hashable, Sendable {
    public let id: String
    let name, emoticon: String
    let light, dark: TGChatPalette?
    let creator, saved, document: Bool
    let link: URL?

    func variant(_ night: Bool) -> TGChatPalette? { night ? dark : light }

    init?(_ value: JSONValue) {
        let key = value["id"]?.string ?? ""
        id = key
        name = value["name"]?.string ?? ""
        emoticon = value["emoticon"]?.string ?? ""
        light = TGChatPalette(value["light"], id: key)
        dark = TGChatPalette(value["dark"], id: key)
        creator = value["creator"]?.bool ?? false
        saved = value["saved"]?.bool ?? creator
        document = value["document"]?.bool ?? false
        link = value["link"]?.string.flatMap { $0.hasPrefix("https://t.me/addtheme/") ? URL(string: $0) : nil }
        if light == nil && dark == nil && !(document && saved && !key.isEmpty) { return nil }
    }
}

/// What the account's appearance says of chat backgrounds (Core.appearance).
public struct TGWallpaperLook: Hashable, Sendable {
    /// By chat id, and «all» for every chat.
    public var themes: [String: TGChatTheme] = [:]
    func palette(_ peer: Int64, dark: Bool) -> TGChatPalette? {
        themes[String(peer)]?.variant(dark) ?? themes["all"]?.variant(dark)
    }
    var incomingSource: TGIncomingSource = .auto
    var sourceChats: [String: TGIncomingSource] = [:]
    var sourceThemes: [String: TGIncomingSource] = [:]
    var adaptiveIncoming = false
    var adaptiveChats: [String: Bool] = [:]
    var adaptiveThemes: [String: Bool] = [:]

    func source(_ peer: Int64, dark: Bool) -> TGIncomingSource? {
        guard adapts(peer, dark: dark) else { return nil }
        if let own = sourceChats[String(peer)] { return own }
        if let palette = palette(peer, dark: true), let own = sourceThemes[palette.id] { return own }
        return incomingSource
    }

    func adapts(_ peer: Int64, dark: Bool) -> Bool {
        guard dark else { return false }
        if let own = adaptiveChats[String(peer)] { return own }
        if let palette = palette(peer, dark: true), let value = adaptiveThemes[palette.id] { return value }
        return adaptiveIncoming
    }
    public var choices: [String: TGWallpaperChoice] = [:]
    /// «Usar los fondos de chat de Telegram cuando estén disponibles».
    public var follow = false
    /// Older choices of one chat: one of the interface's pictures, or «interface».
    public var legacy: [String: String] = [:]
    /// The interface's picture of Personalization.
    public var background = ""

    init() {}

    init(_ appearance: JSONValue?) {
        func source(_ value: JSONValue) -> TGIncomingSource? {
            value.string.flatMap(TGIncomingSource.init(rawValue:))
        }
        incomingSource = appearance?["incoming_source"].flatMap(source) ?? .auto
        sourceChats = appearance?["incoming_source_chats"]?.object?.compactMapValues(source) ?? [:]
        sourceThemes = appearance?["incoming_source_themes"]?.object?.compactMapValues(source) ?? [:]
        adaptiveIncoming = appearance?["adaptive_incoming"]?.bool ?? false
        adaptiveChats = appearance?["adaptive_incoming_chats"]?.object?.compactMapValues(\.bool) ?? [:]
        adaptiveThemes = appearance?["adaptive_incoming_themes"]?.object?.compactMapValues(\.bool) ?? [:]
        themes = appearance?["chat_themes"]?.object?.compactMapValues(TGChatTheme.init) ?? [:]
        for (key, value) in appearance?["chat_wallpapers"]?.object ?? [:] where !key.hasPrefix("_") {
            if let choice = TGWallpaperChoice(value) { choices[key] = choice }
        }
        follow = appearance?["chat_wallpapers"]?["_follow"]?.bool ?? false
        for (key, value) in appearance?["chats"]?.object ?? [:] {
            if let name = value.string, !name.isEmpty { legacy[key] = name }
        }
        background = appearance?["background"]?.string ?? ""
    }
}

extension TGChat {
    /// «Todos los chats» of Personalization › Backgrounds (phase 3p): no chat has id 0.
    static func allChats(_ name: String) -> TGChat {
        var chat = TGChat(id: 0, name: name)
        chat.kind = "all"
        return chat
    }
    var isAll: Bool { id == 0 && kind == "all" }
    /// What apply_chat_wallpaper calls it: its id, or «all».
    var target: String { isAll ? "all" : String(id) }
}

/// «Fondo del chat»'s choices (wallpapers.js openWallpaperMenu), in order.
public enum TGWallpaperAction: String, CaseIterable, Sendable {
    case edit = "Preview and edit"
    case image = "Image"
    case fill = "Color / gradient"
    case gallery = "Telegram backgrounds"
    case themes = "Telegram chat themes"
    case interface = "Use the interface background"
    case restore = "Restore default"
}

/// «Vista previa y edición» (wallpapers.js editWallpaper): where the background comes from and what is set on
/// it, the preview the core drew of it, and «Aplicar a».
public struct TGWallpaperEditor: Hashable, Sendable {
    public var chat: TGChat
    /// image, fill or gallery.
    public var source: String
    /// The picture chosen for «Imagen», staged in the core (nil: the one it already has).
    public var key: String?
    public var record: TGGalleryWallpaper?
    public var colors = [tgDefaultWallpaper]
    public var patternColors = [String]()
    /// 0 to 315, in steps of 45.
    public var rotation = 0
    /// -100 to 100: how much the pattern shows (colors inside the silhouettes under 0).
    public var intensity = 50
    public var motion = false
    public var blur = false
    public var dimming = 0
    public var sync = ""
    /// The preview's file (/chat-wallpaper with preview), once the core drew it.
    public var preview: String?
    public var busy = false
    /// What failed, said inside the sheet (a notice would sit under it).
    public var problem: String?

    /// The colours are chosen for a fill, a pattern, and a Telegram background that has them.
    public var editableColors: Bool { source == "fill" || record?.pattern == true || !(record?.colors.isEmpty ?? true) }
    public var pattern: Bool { record?.pattern == true }
    /// Blur is for pictures: not for a fill nor a pattern.
    public var blurs: Bool { source == "image" || (record?.hasFile == true && !pattern) }
    /// Phase 3p: what «Restablecer» gives back: the Telegram background's colours, or the app's green.
    public var ownColors: [String] {
        let own = Array((record?.colors ?? []).prefix(4))
        return own.isEmpty ? [tgDefaultWallpaper] : own
    }
    public var ownColorsShown: Bool { colors.map { $0.lowercased() } == ownColors.map { $0.lowercased() } }

    /// «Aplicar a»: this device; the account's devices (not for a secret chat nor Saved Messages); and in a
    /// private chat, also the other person (Telegram Premium). For every chat (phase 3p), Telegram's own
    /// backgrounds keep a picture or a Telegram background with its file, not a fill.
    public var syncChoices: [String] {
        var result = [""]
        if chat.isAll {
            if !(source == "fill" || (source == "gallery" && record?.hasFile != true)) { result.append("devices") }
            return result
        }
        if chat.kind != "secret" && !chat.isSelf { result.append("devices") }
        if chat.kind == "user" && !chat.isSelf { result.append("both") }
        return result
    }

    /// What the core gets as `options`.
    var options: JSONValue {
        var object: [String: JSONValue] = ["motion": .bool(motion), "blur": .bool(blur)]
        if editableColors {
            object["colors"] = .array(colors.map(JSONValue.string))
            object["rotation"] = .number(Double(rotation))
        }
        if blurs { object["dimming"] = .number(Double(dimming)) }
        if pattern {
            object["intensity"] = .number(Double(intensity))
            if !patternColors.isEmpty {
                object["pattern_colors"] = .array(patternColors.map(JSONValue.string))
            }
        }
        return .object(object)
    }

    /// What the preview is drawn from: the editor apart from «Aplicar a», what the core drew and what is going on.
    var settings: TGWallpaperEditor {
        var copy = self
        copy.sync = ""
        copy.preview = nil
        copy.busy = false
        copy.problem = nil
        return copy
    }

    /// A new editor from `record` (a Telegram background) and what the chat has now (`current`).
    static func start(_ chat: TGChat, source: String, key: String? = nil, record: TGGalleryWallpaper? = nil,
                      current: TGWallpaperChoice? = nil) -> TGWallpaperEditor {
        let options = current?.options ?? TGWallpaperOptions()
        var editor = TGWallpaperEditor(chat: chat, source: source, key: key, record: record)
        let colors = Array((options.colors.isEmpty ? record?.colors ?? [] : options.colors).prefix(4))
        editor.colors = colors.isEmpty ? [tgDefaultWallpaper] : colors
        editor.rotation = (((options.rotation ?? record?.rotation ?? 0) / 45 * 45) % 360 + 360) % 360
        editor.intensity = min(100, max(-100, options.intensity ?? record?.intensity ?? 50))
        editor.dimming = options.dimming ?? record?.dimming ?? 0
        editor.patternColors = options.patternColors
        editor.motion = options.motion ?? record?.motion ?? false
        editor.blur = options.blur ?? record?.blur ?? false
        if let sync = current?.sync, editor.syncChoices.contains(sync) { editor.sync = sync }
        return editor
    }
}

// MARK: Telegram's patterns

/// One drawing of a pattern: its path, where it goes, and how it is painted.
public struct TGPatternShape: @unchecked Sendable {
    public let path: CGPath
    public let transform: CGAffineTransform
    public let fill: Bool
    public let stroke: Bool
    public var strokeWidth: CGFloat = 1
    public var cap: CGLineCap = .butt
    public var join: CGLineJoin = .miter
    public var miter: CGFloat = 4
    public var evenOdd = false
}

/// A Telegram pattern as the core draws it for the web (wallpapers.py web_pattern): an SVG of the colours'
/// gradient (top to bottom, turned `rotation` degrees) and, over it at `opacity`, paths in black or white.
/// Read here so the phone draws it itself (a web view would be another browser on the screen).
public struct TGPattern: @unchecked Sendable {
    /// x, y, width and height.
    public let viewBox: CGRect
    /// 0xRRGGBB, top to bottom.
    public let colors: [UInt32]
    public let rotation: CGFloat
    /// White in the neutral SVG is the negative intensity marker.
    public let white: Bool
    let field: CGImage?
    let patternColors: [UInt32]
    let patternField: CGImage?
    public let opacity: CGFloat
    public let shapes: [TGPatternShape]

    /// Telegram's pattern ink is determined by the brightness of the averaged RGB color.
    static func brightness(_ colors: [UInt32]) -> Double {
        var channels = SIMD3<Double>.zero
        for color in colors {
            channels += SIMD3(Double(color >> 16 & 255), Double(color >> 8 & 255), Double(color & 255))
        }
        return max(channels.x, channels.y, channels.z) / (Double(max(1, colors.count)) * 255)
    }

    /// The unanimated phase of Telegram's freeform gradient, generated once off the main thread.
    /// No need to decode images supplied by an SVG or trust a URL in it.
    static func colorField(_ colors: [UInt32]) -> CGImage? {
        guard (3...4).contains(colors.count), let space = CGColorSpace(name: CGColorSpace.sRGB) else { return nil }
        let anchors = [(0.80, 0.90), (0.35, 0.75), (0.20, 0.10), (0.65, 0.25)]
        let rgb = colors.map { SIMD3(Double($0 >> 16 & 255), Double($0 >> 8 & 255), Double($0 & 255)) }
        var data = Data(capacity: 64 * 64 * 4)
        for row in 0..<64 {
            for column in 0..<64 {
                let x = Double(column) / 64 - 0.5, y = Double(row) / 64 - 0.5
                let angle = 0.784 * (x * x + y * y)
                let u = max(0, min(1, 0.5 + x * cos(angle) - y * sin(angle)))
                let v = max(0, min(1, 0.5 + x * sin(angle) + y * cos(angle)))
                var result = SIMD3<Double>.zero, total = 0.0
                for index in rgb.indices {
                    let distance = hypot(u - anchors[index].0, v - anchors[index].1)
                    let d = max(0, 0.92 - distance)
                    let weight = d * d * d
                    result += rgb[index] * weight
                    total += weight
                }
                result /= max(0.00001, total)
                data.append(UInt8(result.x.rounded()))
                data.append(UInt8(result.y.rounded()))
                data.append(UInt8(result.z.rounded()))
                data.append(255)
            }
        }
        guard let source = CGDataProvider(data: data as CFData) else { return nil }
        return CGImage(width: 64, height: 64, bitsPerComponent: 8, bitsPerPixel: 32, bytesPerRow: 256,
                       space: space, bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.noneSkipLast.rawValue),
                       provider: source, decode: nil, shouldInterpolate: true, intent: .defaultIntent)
    }

    /// The most of a pattern's SVG read (as wallpapers.py: 4 MiB).
    static let limit = 4 * 1024 * 1024

    /// The core's SVG of a pattern; nil when it is not one.
    public static func parse(_ data: Data) -> TGPattern? {
        guard data.count <= limit, let text = String(data: data, encoding: .utf8),
              text.range(of: "<!\\s*(DOCTYPE|ENTITY)", options: [.regularExpression, .caseInsensitive]) == nil else { return nil }
        let reader = TGPatternReader()
        let parser = XMLParser(data: data)
        parser.shouldResolveExternalEntities = false
        parser.delegate = reader
        guard parser.parse(), let box = reader.viewBox, !reader.shapes.isEmpty else { return nil }
        return TGPattern(viewBox: box, colors: reader.colors.isEmpty ? [0xd6e2d1] : reader.colors, rotation: reader.rotation,
                         white: reader.white && reader.patternColors.isEmpty, field: colorField(reader.colors),
                         patternColors: reader.patternColors, patternField: colorField(reader.patternColors), opacity: reader.opacity, shapes: reader.shapes)
    }

    /// The numbers of an SVG list («1,2 3», «-.5-.5»); nil when something else is in it.
    static func numbers(_ text: String) -> [CGFloat]? {
        var scanner = TGPathScanner(text)
        var result: [CGFloat] = []
        while true {
            scanner.skip()
            if scanner.atEnd { return result }
            guard let value = scanner.number() else { return nil }
            result.append(value)
        }
    }

    /// An SVG `transform` as one matrix (nil: one it does not know).
    static func transform(_ text: String?) -> CGAffineTransform? {
        guard let text, !text.trimmingCharacters(in: .whitespaces).isEmpty else { return .identity }
        guard let pattern = try? NSRegularExpression(pattern: "(matrix|translate|scale|rotate|skewX|skewY)\\(([^)]*)\\)") else { return nil }
        let whole = NSRange(text.startIndex..., in: text)
        var result = CGAffineTransform.identity
        var covered = 0
        for match in pattern.matches(in: text, range: whole) {
            guard let nameRange = Range(match.range(at: 1), in: text), let valuesRange = Range(match.range(at: 2), in: text),
                  let values = numbers(String(text[valuesRange])) else { return nil }
            covered += match.range.length
            func at(_ index: Int) -> CGFloat? { index < values.count ? values[index] : nil }
            let step: CGAffineTransform
            switch text[nameRange] {
            case "matrix":
                guard values.count == 6 else { return nil }
                step = CGAffineTransform(a: values[0], b: values[1], c: values[2], d: values[3], tx: values[4], ty: values[5])
            case "translate":
                guard let x = at(0) else { return nil }
                step = CGAffineTransform(translationX: x, y: at(1) ?? 0)
            case "scale":
                guard let x = at(0) else { return nil }
                step = CGAffineTransform(scaleX: x, y: at(1) ?? x)
            case "rotate":
                guard let angle = at(0) else { return nil }
                let x = at(1) ?? 0, y = at(2) ?? 0
                // translate(x y) rotate(angle) translate(-x -y)
                step = CGAffineTransform(translationX: -x, y: -y)
                    .concatenating(CGAffineTransform(rotationAngle: angle * .pi / 180))
                    .concatenating(CGAffineTransform(translationX: x, y: y))
            case "skewX":
                guard let angle = at(0) else { return nil }
                step = CGAffineTransform(a: 1, b: 0, c: tan(angle * .pi / 180), d: 1, tx: 0, ty: 0)
            default:
                guard let angle = at(0) else { return nil }
                step = CGAffineTransform(a: 1, b: tan(angle * .pi / 180), c: 0, d: 1, tx: 0, ty: 0)
            }
            // «A B»: B is done first, then A.
            result = step.concatenating(result)
        }
        // Only the functions and the spaces between them.
        let rest = pattern.stringByReplacingMatches(in: text, range: whole, withTemplate: "")
        return rest.allSatisfy { $0.isWhitespace || $0 == "," } && covered > 0 ? result : nil
    }

    /// SVG path data (`d`): lines, curves and arcs, absolute and relative; nil when it cannot be read.
    static func path(_ data: String) -> CGPath? {
        var scanner = TGPathScanner(data)
        let path = CGMutablePath()
        var current = CGPoint.zero, start = CGPoint.zero
        var cubic: CGPoint?, quad: CGPoint?
        var command: Character?
        var open = false
        while true {
            scanner.skip()
            if scanner.atEnd { break }
            if let letter = scanner.command() {
                command = letter
            } else if let previous = command, previous != "Z", previous != "z", scanner.startsNumber {
                // More numbers repeat the command (after a move, as lines).
                if previous == "M" { command = "L" } else if previous == "m" { command = "l" }
            } else {
                return nil
            }
            guard let letter = command else { return nil }
            let relative = letter.isLowercase
            func point() -> CGPoint? {
                guard let x = scanner.number(), let y = scanner.number() else { return nil }
                return relative ? CGPoint(x: current.x + x, y: current.y + y) : CGPoint(x: x, y: y)
            }
            var nextCubic: CGPoint?, nextQuad: CGPoint?
            switch letter.uppercased() {
            case "M":
                guard let to = point() else { return nil }
                path.move(to: to)
                current = to
                start = to
                open = true
            case "L":
                guard let to = point() else { return nil }
                if !open { path.move(to: current); open = true }
                path.addLine(to: to)
                current = to
            case "H":
                guard let x = scanner.number() else { return nil }
                if !open { path.move(to: current); open = true }
                current = CGPoint(x: relative ? current.x + x : x, y: current.y)
                path.addLine(to: current)
            case "V":
                guard let y = scanner.number() else { return nil }
                if !open { path.move(to: current); open = true }
                current = CGPoint(x: current.x, y: relative ? current.y + y : y)
                path.addLine(to: current)
            case "C":
                guard let one = point(), let two = point(), let to = point() else { return nil }
                if !open { path.move(to: current); open = true }
                path.addCurve(to: to, control1: one, control2: two)
                nextCubic = two
                current = to
            case "S":
                let one = cubic.map { CGPoint(x: 2 * current.x - $0.x, y: 2 * current.y - $0.y) } ?? current
                guard let two = point(), let to = point() else { return nil }
                if !open { path.move(to: current); open = true }
                path.addCurve(to: to, control1: one, control2: two)
                nextCubic = two
                current = to
            case "Q":
                guard let control = point(), let to = point() else { return nil }
                if !open { path.move(to: current); open = true }
                path.addQuadCurve(to: to, control: control)
                nextQuad = control
                current = to
            case "T":
                let control = quad.map { CGPoint(x: 2 * current.x - $0.x, y: 2 * current.y - $0.y) } ?? current
                guard let to = point() else { return nil }
                if !open { path.move(to: current); open = true }
                path.addQuadCurve(to: to, control: control)
                nextQuad = control
                current = to
            case "A":
                guard let rx = scanner.number(), let ry = scanner.number(), let angle = scanner.number(),
                      let large = scanner.flag(), let sweep = scanner.flag(), let to = point() else { return nil }
                if !open { path.move(to: current); open = true }
                addArc(path, from: current, to: to, rx: rx, ry: ry, angle: angle, large: large, sweep: sweep)
                current = to
            default:
                path.closeSubpath()
                current = start
                open = false
            }
            cubic = nextCubic
            quad = nextQuad
        }
        return path.isEmpty ? nil : path
    }

    /// An elliptical arc as cubic curves (SVG 1.1, F.6.5).
    private static func addArc(_ path: CGMutablePath, from: CGPoint, to: CGPoint, rx: CGFloat, ry: CGFloat, angle: CGFloat,
                               large: Bool, sweep: Bool) {
        guard from != to else { return }
        var rx = abs(rx), ry = abs(ry)
        guard rx > 0, ry > 0 else {
            path.addLine(to: to)
            return
        }
        let phi = angle * .pi / 180, cosine = cos(phi), sine = sin(phi)
        let dx = (from.x - to.x) / 2, dy = (from.y - to.y) / 2
        let x1 = cosine * dx + sine * dy, y1 = -sine * dx + cosine * dy
        let lambda = x1 * x1 / (rx * rx) + y1 * y1 / (ry * ry)
        if lambda > 1 {
            rx *= lambda.squareRoot()
            ry *= lambda.squareRoot()
        }
        let numerator = rx * rx * ry * ry - rx * rx * y1 * y1 - ry * ry * x1 * x1
        let denominator = rx * rx * y1 * y1 + ry * ry * x1 * x1
        let coefficient = (large != sweep ? 1 : -1) * (denominator == 0 ? 0 : max(0, numerator / denominator).squareRoot())
        let cx1 = coefficient * rx * y1 / ry, cy1 = -coefficient * ry * x1 / rx
        let cx = cosine * cx1 - sine * cy1 + (from.x + to.x) / 2
        let cy = sine * cx1 + cosine * cy1 + (from.y + to.y) / 2
        func between(_ ux: CGFloat, _ uy: CGFloat, _ vx: CGFloat, _ vy: CGFloat) -> CGFloat { atan2(ux * vy - uy * vx, ux * vx + uy * vy) }
        let ux = (x1 - cx1) / rx, uy = (y1 - cy1) / ry, vx = (-x1 - cx1) / rx, vy = (-y1 - cy1) / ry
        let first = between(1, 0, ux, uy)
        var sweepAngle = between(ux, uy, vx, vy)
        if !sweep && sweepAngle > 0 { sweepAngle -= 2 * .pi }
        if sweep && sweepAngle < 0 { sweepAngle += 2 * .pi }
        let segments = max(1, Int((abs(sweepAngle) / (.pi / 2)).rounded(.up)))
        let delta = sweepAngle / CGFloat(segments)
        let handle = 4 / 3 * tan(delta / 4)
        func place(_ x: CGFloat, _ y: CGFloat) -> CGPoint {
            CGPoint(x: cx + rx * cosine * x - ry * sine * y, y: cy + rx * sine * x + ry * cosine * y)
        }
        for index in 0..<segments {
            let a1 = first + CGFloat(index) * delta, a2 = a1 + delta
            let (c1, s1, c2, s2) = (cos(a1), sin(a1), cos(a2), sin(a2))
            path.addCurve(to: index == segments - 1 ? to : place(c2, s2), control1: place(c1 - handle * s1, s1 + handle * c1),
                          control2: place(c2 + handle * s2, s2 - handle * c2))
        }
    }
}

/// Reads SVG numbers, path commands and arc flags.
struct TGPathScanner {
    private let bytes: [UInt8]
    private var index = 0

    init(_ text: String) { bytes = Array(text.utf8) }

    var atEnd: Bool { index >= bytes.count }

    private func digit(_ at: Int) -> Bool { at < bytes.count && bytes[at] >= 48 && bytes[at] <= 57 }

    mutating func skip() {
        while index < bytes.count, [32, 44, 9, 10, 13].contains(bytes[index]) { index += 1 }
    }

    var startsNumber: Bool {
        guard index < bytes.count else { return false }
        let byte = bytes[index]
        return digit(index) || byte == 45 || byte == 43 || byte == 46
    }

    mutating func command() -> Character? {
        skip()
        guard index < bytes.count else { return nil }
        let letter = Character(UnicodeScalar(bytes[index]))
        guard "MmLlHhVvCcSsQqTtAaZz".contains(letter) else { return nil }
        index += 1
        return letter
    }

    mutating func number() -> CGFloat? {
        skip()
        let start = index
        if index < bytes.count, bytes[index] == 45 || bytes[index] == 43 { index += 1 }
        var digits = false
        while digit(index) { index += 1; digits = true }
        if index < bytes.count, bytes[index] == 46 {
            index += 1
            while digit(index) { index += 1; digits = true }
        }
        guard digits else {
            index = start
            return nil
        }
        if index < bytes.count, bytes[index] == 101 || bytes[index] == 69 {
            let mark = index
            index += 1
            if index < bytes.count, bytes[index] == 45 || bytes[index] == 43 { index += 1 }
            if digit(index) { while digit(index) { index += 1 } } else { index = mark }
        }
        guard let value = Double(String(decoding: bytes[start..<index], as: UTF8.self)), value.isFinite else { return nil }
        return CGFloat(value)
    }

    /// An arc's flag: one «0» or «1», which may touch what follows.
    mutating func flag() -> Bool? {
        skip()
        guard index < bytes.count, bytes[index] == 48 || bytes[index] == 49 else { return nil }
        defer { index += 1 }
        return bytes[index] == 49
    }
}

/// What a pattern's SVG holds, as the parser goes through it.
private final class TGPatternReader: NSObject, XMLParserDelegate {
    var viewBox: CGRect?
    var colors: [UInt32] = []
    var patternColors: [UInt32] = []
    private var readingBackground = false
    var rotation: CGFloat = 0
    var white = false
    var opacity: CGFloat = 0.5
    var shapes: [TGPatternShape] = []
    /// The open elements: their names, their transforms so far, and whether they are part of the drawing.
    private var stack: [(name: String, matrix: CGAffineTransform, drawing: Bool)] = []
    private var groupFound = false

    func parser(_ parser: XMLParser, didStartElement elementName: String, namespaceURI: String?, qualifiedName: String?,
                attributes: [String: String] = [:]) {
        let name = elementName.split(separator: ":").last.map(String.init) ?? elementName
        let parent = stack.last
        var drawing = false
        var matrix = parent?.matrix ?? .identity
        switch (parent?.name, name) {
        case (nil, "svg"):
            patternColors = attributes["data-pattern-colors"]?.split(separator: ",").prefix(4).compactMap { part in
                tgColor(String(part)) ? UInt32(part.dropFirst(), radix: 16) : nil
            } ?? []
            if let box = attributes["viewBox"].flatMap(TGPattern.numbers), box.count == 4, box[2] > 0, box[3] > 0 {
                viewBox = CGRect(x: box[0], y: box[1], width: box[2], height: box[3])
            }
        case ("defs", "linearGradient"):
            readingBackground = colors.isEmpty
            guard readingBackground else { break }
            let turn = attributes["gradientTransform"] ?? ""
            if let found = turn.range(of: "rotate\\(\\s*[-+0-9.eE]+", options: .regularExpression),
               let value = Double(turn[found].dropFirst("rotate(".count).trimmingCharacters(in: .whitespaces)) {
                rotation = CGFloat(value)
            }
        case ("linearGradient", "stop") where readingBackground && colors.count < 4:
            if let color = attributes["stop-color"], tgColor(color), let value = UInt32(color.dropFirst(), radix: 16) {
                colors.append(value)
            }
        case ("svg", "g") where !groupFound, ("mask", "g") where !groupFound && !patternColors.isEmpty:
            // The drawing: black or white, at the pattern's intensity.
            groupFound = true
            white = attributes["fill"] == "white"
            opacity = attributes["opacity"].flatMap(Double.init).map { CGFloat(min(1, max(0, $0))) } ?? 0.5
            if let local = TGPattern.transform(attributes["transform"]) {
                matrix = local.concatenating(matrix)
                drawing = true
            }
        case (_, "g") where parent?.drawing == true:
            if let local = TGPattern.transform(attributes["transform"]) {
                matrix = local.concatenating(matrix)
                drawing = true
            }
        case (_, "path") where parent?.drawing == true && shapes.count < 20_000:
            guard let local = TGPattern.transform(attributes["transform"]), let data = attributes["d"],
                  let path = TGPattern.path(data) else { break }
            func number(_ key: String, _ fallback: CGFloat) -> CGFloat {
                attributes[key].flatMap(Double.init).flatMap { $0.isFinite && $0 >= 0 ? CGFloat($0) : nil } ?? fallback
            }
            let stroke = attributes["stroke"].map { !$0.isEmpty && $0 != "none" } ?? false
            var shape = TGPatternShape(path: path, transform: local.concatenating(matrix), fill: attributes["fill"] != "none",
                                       stroke: stroke)
            shape.strokeWidth = number("stroke-width", 1)
            shape.miter = number("stroke-miterlimit", 4)
            shape.cap = attributes["stroke-linecap"] == "round" ? .round : attributes["stroke-linecap"] == "square" ? .square : .butt
            shape.join = attributes["stroke-linejoin"] == "round" ? .round : attributes["stroke-linejoin"] == "bevel" ? .bevel : .miter
            shape.evenOdd = attributes["fill-rule"] == "evenodd"
            shapes.append(shape)
        default:
            break
        }
        stack.append((name, matrix, drawing))
    }

    func parser(_ parser: XMLParser, didEndElement elementName: String, namespaceURI: String?, qualifiedName: String?) {
        _ = stack.popLast()
    }
}

// MARK: the model

/// The sheets of «Fondo del chat»; one shows at a time.
public enum TGWallpaperSheet: Identifiable, Hashable {
    case menu(TGChat)
    case gallery(TGChat, [TGGalleryWallpaper])
    case themes(TGChat)
    case restore(TGChat)
    case editor(TGChat)

    public var id: String {
        switch self {
        case .menu(let chat): "menu-\(chat.id)"
        case .themes(let chat): "themes-\(chat.id)"
        case .gallery(let chat, _): "gallery-\(chat.id)"
        case .restore(let chat): "restore-\(chat.id)"
        case .editor(let chat): "editor-\(chat.id)"
        }
    }
}

@available(iOS 17.0, *)
@MainActor
public final class TGWallpapers: ObservableObject {
    unowned let store: TGStore

    @Published public private(set) var look = TGWallpaperLook()
    /// What Telegram has for each chat (nil: nothing), for the chats whose backgrounds follow Telegram's.
    @Published public private(set) var remote: [String: TGWallpaperChoice?] = [:]
    /// The sheet up: «Fondo del chat», «Fondos de Telegram», where to restore, or the editor.
    @Published public var sheet: TGWallpaperSheet?
    @Published public private(set) var editor: TGWallpaperEditor?
    /// «Imagen»: the system's photo picker, for this chat.
    @Published public var picking: TGChat?
    @Published public private(set) var busy = false

    /// The account the sheets are about.
    private var account: String?
    /// When each chat's Telegram background may be asked for again (wallpapers.js: a minute, ten seconds after
    /// a failure), by account and chat.
    private var asked: [String: Date] = [:]
    private var lookOwner: String?
    private(set) var refreshRevision = 0
    private var previewing: Task<Void, Never>?
    /// What comes once the sheet up has gone (another sheet, or work).
    private var next: (() -> Void)?

    init(store: TGStore) {
        self.store = store
    }

    private var api: TGClient { store.client }

    private func current(_ owner: String?) -> Bool { owner != nil && store.account == owner && !store.locked && store.stage == .ready }

    private func failed(_ error: Error, _ owner: String?, inEditor: Bool = false) {
        guard current(owner) else { return }
        guard let text = store.failureText(error) else { return }
        TGHaptics.error()
        busy = false
        if inEditor, editor != nil {
            editor?.problem = text
            editor?.busy = false
        } else {
            store.toast = text
        }
    }

    /// The account's appearance (the `state` snapshot and the `appearance` event): what each chat shows.
    func update(_ appearance: JSONValue?) {
        // A stage-only or partial event is not a request to restore the default.
        // A complete snapshot includes empty dictionaries for an explicit reset.
        if lookOwner == store.account, lookOwner != nil,
           appearance?["chat_wallpapers"]?.object == nil, appearance?["chat_themes"]?.object == nil,
           appearance?["chats"]?.object == nil { return }
        let updated = TGWallpaperLook(appearance)
        if lookOwner != store.account {
            lookOwner = store.account
            asked = [:]
            refreshRevision += 1
            if !remote.isEmpty { remote = [:] }
        } else if updated.choices != look.choices || updated.follow != look.follow || updated.legacy != look.legacy {
            // 5.1: Telegram is asked again for every chat, but only the chats whose own choice changed forget its last
            // answer. Forgetting them all (a reconnect sends the look again) showed each chat's own background until
            // Telegram answered, then Telegram's again.
            asked = [:]
            refreshRevision += 1
            for key in Set(look.choices.keys).union(updated.choices.keys).union(look.legacy.keys).union(updated.legacy.keys)
            where look.choices[key] != updated.choices[key] || look.legacy[key] != updated.legacy[key] {
                remote.removeValue(forKey: key)
            }
        }
        if updated.themes != look.themes {
            // A service message may have also changed a followed Telegram wallpaper.
            for key in Set(look.themes.keys).union(updated.themes.keys) where key != "all" && follows(key) {
                guard look.themes[key] != updated.themes[key] else { continue }
                // Keep the last confirmed picture during a theme refresh. An explicit
                // wallpaper change above, a server answer or an account switch replaces it.
                if let owner = lookOwner { asked.removeValue(forKey: owner + "/" + key) }
                refreshRevision += 1
            }
        }
        if updated != look { look = updated }
    }

    /// Follows the shell: another account, the lock or signing out closes the sheets.
    func follow() {
        guard account != nil, !current(account) else { return }
        let key = editor?.key
        account = nil
        previewing?.cancel()
        sheet = nil
        editor = nil
        picking = nil
        busy = false
        next = nil
        if let key { Task { _ = try? await api.discardFiles(keys: .array([.string(key)])) } }
    }

    /// Whether `peer` follows Telegram's backgrounds: its own background is also there, or (with none of its
    /// own) all of them follow (wallpapers.js).
    private func follows(_ key: String) -> Bool {
        if let local = look.choices[key] { return !local.sync.isEmpty }
        return look.legacy[key] == nil && look.follow
    }

    /// What `peer`'s screen shows behind its messages (wallpapers.js resolveChatBackdrop).
    public func backdrop(_ peer: Int64) -> TGChatBackdrop {
        let key = String(peer)
        let local = look.choices[key], legacy = look.legacy[key]
        var chosen = local
        // 5.1: Telegram's last answer stands while the connection comes back (it is a file the core already has):
        // asking for «online» here switched the background away and back on every reconnect and return to the app.
        if follows(key), let found = remote[key] { chosen = found }
        if local == nil, let legacy { return legacy == "interface" ? .interface : .picture(legacy) }
        if chosen?.usesInterface == true { return .interface }
        if let chosen, let file = chosen.file { return .wallpaper(file: file, motion: chosen.motion) }
        let dark = store.theme.dark
        if let palette = look.themes[key]?.variant(dark), let file = palette.file {
            return .wallpaper(file: file, motion: palette.motion)
        }
        if let global = look.choices["all"], let file = global.file { return .wallpaper(file: file, motion: global.motion) }
        if let palette = look.themes["all"]?.variant(dark), let file = palette.file {
            return .wallpaper(file: file, motion: palette.motion)
        }
        if look.palette(peer, dark: dark) == nil, let previous = look.choices["fallback"], let file = previous.file {
            return .wallpaper(file: file, motion: previous.motion)
        }
        return .interface
    }

    /// One profile query for theme and opt-in background, throttled independently of appearance events.
    public func refresh(_ peer: Int64) {
        guard let owner = store.account, current(owner), store.connection == "online" else { return }
        let key = String(peer), seen = refreshRevision
        let slot = owner + "/" + key
        if let until = asked[slot], until > Date() { return }
        asked[slot] = Date().addingTimeInterval(60)
        Task {
            do {
                let answer = try await api.remoteChatWallpaper(account: .string(owner), peer: .number(Double(peer)), themes: .bool(true))
                guard current(owner), refreshRevision == seen, follows(key) else { return }
                let choice = TGWallpaperChoice(answer)
                if remote[key] != .some(choice) { remote.updateValue(choice, forKey: key) }
            } catch {
                if refreshRevision == seen { asked[slot] = Date().addingTimeInterval(10) }
            }
        }
    }

    /// «Fondo del chat»'s choices for `chat` (wallpapers.js openWallpaperMenu); every chat's has no «interface».
    public func actions(_ chat: TGChat) -> [TGWallpaperAction] {
        let key = chat.target
        let choice = look.choices[key]
        var result: [TGWallpaperAction] = []
        if choice?.source != nil { result.append(.edit) }
        result += [.image, .fill, .gallery]
        if chat.isAll || (!chat.isSelf && chat.kind != "secret") { result.append(.themes) }
        if !look.background.isEmpty && !chat.isAll { result.append(.interface) }
        if choice != nil || look.legacy[key] != nil { result.append(.restore) }
        return result
    }

    /// «Fondo del chat»: its sheet.
    public func open(_ chat: TGChat, themes: Bool = false) {
        guard let owner = store.account, current(owner) else { return }
        account = owner
        show(themes ? .themes(chat) : .menu(chat))
    }

    /// `wanted` once the sheet up (if any) has gone: SwiftUI shows one at a time.
    private func show(_ wanted: TGWallpaperSheet) {
        if sheet == nil {
            sheet = wanted
        } else {
            next = { [weak self] in self?.sheet = wanted }
            sheet = nil
        }
    }

    /// The sheet went: what was waiting for it comes now.
    public func sheetGone() {
        let work = next
        next = nil
        if case .editor = sheet { return }
        if work == nil, editor != nil, sheet == nil { closeEditor() }
        work?()
    }

    /// A choice of a sheet: it goes, then `work` starts.
    public func then(_ work: @escaping @MainActor () async -> Void) {
        next = { Task { await work() } }
        sheet = nil
    }

    /// A choice of «Fondo del chat».
    public func choose(_ chat: TGChat, _ action: TGWallpaperAction) async {
        guard let owner = account, current(owner) else { return }
        let choice = look.choices[chat.target]
        switch action {
        case .edit:
            guard let choice, let source = choice.source else { return }
            var record: TGGalleryWallpaper?
            if source == "gallery" {
                guard let records = await gallery(owner) else { return }
                record = records.first { $0.id == choice.catalogID }
                if record == nil {
                    store.toast = store.t("No backgrounds available")
                    return
                }
            }
            edit(.start(chat, source: source, record: record, current: choice))
        case .image:
            picking = chat
        case .fill:
            edit(.start(chat, source: "fill"))
        case .themes:
            show(.themes(chat))
        case .gallery:
            guard let records = await gallery(owner) else { return }
            if records.isEmpty { store.toast = store.t("No backgrounds available") } else { show(.gallery(chat, records)) }
        case .interface:
            await apply(chat, source: "interface", sync: "")
        case .restore:
            if let sync = choice?.sync, !sync.isEmpty { show(.restore(chat)) } else { await apply(chat, source: "reset", sync: "") }
        }
    }

    func themes(_ chat: TGChat, id: String? = nil) async throws -> [TGChatTheme] {
        guard let owner = account, current(owner) else { throw CancellationError() }
        let answer = try await api.chatThemes(account: .string(owner), target: .string(chat.target),
                                              themeId: id.map(JSONValue.string))
        guard current(owner) else { throw CancellationError() }
        return answer.array?.compactMap(TGChatTheme.init) ?? []
    }

    func themePatterns() async throws -> [TGGalleryWallpaper] {
        guard let owner = account, current(owner) else { throw CancellationError() }
        let records = TGGalleryWallpaper.list(try await api.wallpaperGallery(account: .string(owner)))
        guard current(owner) else { throw CancellationError() }
        return records.filter(\.hasFile)
    }

    /// Local only. A null exception follows the next level of the preference.
    func adapt(_ enabled: Bool?, peer: String? = nil, theme: String? = nil,
               changeToggle: Bool = true, source: TGIncomingSource? = nil, changeSource: Bool = false) async throws {
        guard let owner = account, current(owner) else { throw CancellationError() }
        var changes: [String: JSONValue] = [:]
        if let target = peer ?? theme {
            let suffix = peer == nil ? "_theme" : "_chat"
            if changeToggle {
                changes["adaptive_incoming" + suffix] = .object(["target": .string(target),
                                                                "enabled": enabled.map(JSONValue.bool) ?? .null])
            }
            if changeSource {
                changes["incoming_source" + suffix] = .object(["target": .string(target),
                                                               "source": source.map { .string($0.rawValue) } ?? .null])
            }
        } else {
            if changeToggle, let enabled { changes["adaptive_incoming"] = .bool(enabled) }
            if changeSource, let source { changes["incoming_source"] = .string(source.rawValue) }
        }
        guard !changes.isEmpty else { return }
        let answer = try await api.appearance(values: .object(changes), account: .string(owner))
        guard current(owner) else { throw CancellationError() }
        update(answer)
    }

    func setTheme(_ chat: TGChat, id: String, dark: Bool, name: String = "", settings: JSONValue? = nil) async throws {
        guard let owner = account, current(owner) else { throw CancellationError() }
        let answer: JSONValue
        if let settings {
            answer = try await api.saveChatTheme(account: .string(owner), themeId: .string(id), name: .string(name),
                                                 dark: .bool(dark), settings: settings)
        } else {
            answer = try await api.applyChatTheme(account: .string(owner), target: .string(chat.target),
                                                  themeId: .string(id), dark: .bool(dark))
        }
        guard current(owner) else { throw CancellationError() }
        update(answer)
    }

    /// «Fondos de Telegram» (wallpaper_gallery); nil when it failed (said).
    private func gallery(_ owner: String) async -> [TGGalleryWallpaper]? {
        do {
            let records = TGGalleryWallpaper.list(try await api.wallpaperGallery(account: .string(owner)))
            return current(owner) ? records : nil
        } catch {
            failed(error, owner)
            return nil
        }
    }

    /// 4.1: the small picture of a «Fondos de Telegram» entry, drawn by the core once; nil when it has none.
    public func preview(_ record: TGGalleryWallpaper) async -> URL? {
        guard let owner = account, current(owner),
              let name = try? await api.wallpaperPreview(account: .string(owner), id: .string(record.id)).string,
              current(owner) else { return nil }
        return store.wallpaperURL(name, preview: true)
    }

    /// A Telegram background chosen from «Fondos de Telegram»: its editor.
    public func pick(_ chat: TGChat, _ record: TGGalleryWallpaper) {
        edit(.start(chat, source: "gallery", record: record))
    }

    /// «Imagen»: the picture the system's picker gave, staged in the core, then its editor.
    public func picked(_ chat: TGChat, file: URL) async {
        guard let owner = account, current(owner) else { return }
        let answer: JSONValue
        do {
            answer = try await api.upload(file, name: file.lastPathComponent.isEmpty ? "photo.jpg" : file.lastPathComponent)
        } catch {
            failed(error, owner)
            return
        }
        guard let key = answer["result"]?["key"]?.string else {
            store.toast = store.t("Error")
            return
        }
        guard current(owner) else {
            _ = try? await api.discardFiles(keys: .array([.string(key)]))
            return
        }
        edit(.start(chat, source: "image", key: key))
    }

    private func edit(_ wanted: TGWallpaperEditor) {
        editor = wanted
        show(.editor(wanted.chat))
        previewSoon(0)
    }

    /// A change in the editor; its preview is drawn again a moment later («Aplicar a» does not change it).
    public func change(_ change: (inout TGWallpaperEditor) -> Void) {
        guard let old = editor else { return }
        var new = old
        change(&new)
        new.problem = nil
        guard new != old else { return }
        editor = new
        if new.settings != old.settings { previewSoon(0.4) }
    }

    private func previewSoon(_ wait: Double) {
        previewing?.cancel()
        previewing = Task { [weak self] in
            if wait > 0 { try? await Task.sleep(nanoseconds: UInt64(wait * 1_000_000_000)) }
            guard !Task.isCancelled else { return }
            await self?.preview()
        }
    }

    /// The core draws the background as the editor has it (apply_chat_wallpaper with `preview`).
    func preview() async {
        guard let owner = account, let asked = editor else { return }
        do {
            let answer = try await api.applyChatWallpaper(account: .string(owner), target: .string(asked.chat.target),
                                                          source: .string(asked.source), options: asked.options,
                                                          key: asked.key.map(JSONValue.string), catalogId: asked.record.map { .string($0.id) },
                                                          preview: .bool(true))
            guard current(owner), let file = answer["file"]?.string, tgWallpaperFile(file) else { return }
            // Only for the editor that asked (another may have opened, or a later change asked again).
            if editor?.settings == asked.settings { editor?.preview = file }
        } catch {
            // A later change asked again: this one is not a failure (URLSession says so as a URLError).
            if Task.isCancelled || error is CancellationError { return }
            failed(error, owner, inEditor: true)
        }
    }

    /// «Aplicar»: the background for the chat, where «Aplicar a» says. True when it went (the sheet goes).
    @discardableResult
    public func applyEditor() async -> Bool {
        guard let owner = account, let asked = editor, !asked.busy, current(owner) else { return false }
        previewing?.cancel()
        editor?.busy = true
        editor?.problem = nil
        do {
            let answer = try await api.applyChatWallpaper(account: .string(owner), target: .string(asked.chat.target),
                                                          source: .string(asked.source), options: asked.options, sync: .string(asked.sync),
                                                          key: asked.key.map(JSONValue.string), catalogId: asked.record.map { .string($0.id) })
            guard current(owner) else { return false }
            update(answer)
            // The picture now belongs to the background: it is not thrown away with the sheet.
            editor = nil
            sheet = nil
            TGHaptics.success()
            return true
        } catch {
            failed(error, owner, inEditor: true)
            return false
        }
    }

    /// The editor went without «Aplicar»: a picture chosen for it is thrown away (wallpapers.js onDismiss).
    public func closeEditor() {
        guard let gone = editor else { return }
        previewing?.cancel()
        editor = nil
        if case .editor = sheet { sheet = nil }
        if !gone.busy, let key = gone.key { Task { _ = try? await api.discardFiles(keys: .array([.string(key)])) } }
    }

    /// «Restaurar predeterminado» (`sync`: "" only here, or where the background also is), and «Usar el fondo
    /// de la interfaz» (`source` «interface»).
    public func apply(_ chat: TGChat, source: String, sync: String) async {
        guard let owner = account, current(owner) else { return }
        busy = true
        do {
            let answer = try await api.applyChatWallpaper(account: .string(owner), target: .string(chat.target),
                                                          source: .string(source), sync: .string(sync))
            guard current(owner) else { return }
            busy = false
            update(answer)
        } catch {
            failed(error, owner)
        }
    }
}
