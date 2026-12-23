// TG-ASCII for Apple Watch: a companion of the iPhone app. Telegram runs in the
// iPhone app's Python core (watchOS does not allow the TCP connections Telegram
// needs); the watch asks it for chats and messages over WatchConnectivity.
import SwiftUI

@main
struct TGASCIIWatchApp: App {
    var body: some Scene {
        WindowGroup { WatchRoot() }
    }
}

/// The navigation, with the phone app's look and language and the watch's text size.
struct WatchRoot: View {
    @State private var path: [ChatItem] = []
    @AppStorage("watchAccent") private var accent = ""
    @StateObject private var phone = Phone.shared
    @StateObject private var engine = Engine.shared
    @StateObject private var appearance = Appearance.shared
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.dynamicTypeSize) private var textSize
    @Environment(\.locale) private var deviceLocale

    var body: some View {
        // 5.1: the watch's larger text sizes (Settings > Display > Text Size and the accessibility sizes)
        // enlarge the app's text too; it never shrinks below the phone app's own size.
        Theme.textScale = Theme.scale(for: textSize)
        let language = WatchLanguage.current
        return NavigationStack(path: $path) {
            ChatListView(openChat: { path.append($0) })
        }
        // Recreate untyped links and sheets too, including Stories and News.
        .id(engine.accountChanges)
        .onChange(of: engine.own) { _, _ in path.removeAll() }
        .onChange(of: engine.linked) { _, _ in path.removeAll() }
        // 5.1: a chat of an account that is no longer the active one closes instead of failing on every refresh.
        .onChange(of: engine.accountChanges) { _, _ in path.removeAll() }
        .environmentObject(phone)
        .environmentObject(engine)
        .environmentObject(appearance)
        .tint(accent.isEmpty ? Theme.strong : Color(hex: accent))
        .id(WatchLayout(style: appearance.style, textSize: textSize))  // redraw when the phone's theme or the text size changes
        // 5.1: dates in the phone app's language; the watch's own locale stays when it already speaks it. The
        // direction stays the watch's: the system bar (clock, back button) follows the watch's language.
        .environment(\.locale, language == WatchLanguage.device ? deviceLocale : Locale(identifier: language))
        // The phone's «Disable all animations»: screens change without motion.
        .transaction { transaction in
            if reduceMotion || appearance.look.reduce_animations == true {
                transaction.animation = nil
                transaction.disablesAnimations = true
            }
        }
        .task { await appearance.refresh() }
    }
}

private struct WatchLayout: Hashable {
    let style: Look
    let textSize: DynamicTypeSize
}

/// The phone app's look (theme colours, text size, bold / italic, typeface),
/// asked for over WatchConnectivity and kept for when the phone is away.
struct Look: Codable, Hashable {
    var bg = "#08100c", panel = "#0e1b13", text = "#8cf5a6", muted = "#80a98c", strong = "#bdffcd"
    struct Paint: Codable, Hashable {
        let start: String, end: String, ink: String
        var colors: [String]?
        var style: LinearGradient {
            let palette = colors.flatMap { (2...4).contains($0.count) ? $0 : nil } ?? [start, end]
            return LinearGradient(colors: palette.map { Color(hex: $0) }, startPoint: .topLeading, endPoint: .bottomTrailing)
        }
        var foreground: Color { Color(hex: ink) }
    }
    var gradients: [String: Paint]?
    var brand_logo: LogoChoice?
    var name: String?
    var photo_previews: Bool?
    var show_seconds: Bool?
    var large_emoji: Bool?
    var scale = 1.0, bold = false, italic = false, font = "", bubbles = false
    var reduce_animations: Bool?  // absent when the phone app is older
    var translation_mode: String?
    var translation_language: String?
    var language: String?  // 3.5.1: the phone app's language (absent when the phone app is older)
}

@MainActor final class Appearance: ObservableObject {
    static let shared = Appearance()
    @Published var look: Look

    var style: Look {
        var style = look
        style.brand_logo = nil
        // New translation defaults affect the next request, not the identity
        // of a chat already being read (or its draft and scroll position).
        style.translation_mode = nil
        style.translation_language = nil
        return style
    }

    private init() {
        if let data = UserDefaults.standard.data(forKey: "look"), let saved = try? JSONDecoder().decode(Look.self, from: data) {
            look = saved
            UserDefaults.standard.set(saved.language ?? "", forKey: "appLanguage")
        } else {
            look = Look()
        }
    }

    /// Ask the phone again (at start and when the chat list is refreshed).
    private var refreshID = 0
    func refresh() async {
        refreshID += 1
        let current = refreshID
        guard var fresh = try? await Phone.shared.request(["op": "appearance"], as: Look.self),
              current == refreshID, !Task.isCancelled else { return }
        fresh.large_emoji = fresh.large_emoji ?? look.large_emoji
        guard fresh != look else { return }
        UserDefaults.standard.set(fresh.language ?? "", forKey: "appLanguage")
        look = fresh  // a new language redraws every screen (.id(appearance.style))
        if let data = try? JSONEncoder().encode(fresh) { UserDefaults.standard.set(data, forKey: "look") }
    }
}

extension Color {
    init(hex: String) {
        let value = UInt64(hex.dropFirst(), radix: 16) ?? 0
        self.init(red: Double((value >> 16) & 0xFF) / 255, green: Double((value >> 8) & 0xFF) / 255, blue: Double(value & 0xFF) / 255)
    }
}

enum Theme {
    @MainActor static var look: Look { Appearance.shared.look }
    @MainActor static var background: Color { Color(hex: look.bg) }
    @MainActor static var panel: Color { Color(hex: look.panel) }
    @MainActor static var text: Color { Color(hex: look.text) }
    @MainActor static var muted: Color { Color(hex: look.muted) }
    @MainActor static var strong: Color { Color(hex: UserDefaults.standard.string(forKey: "watchAccent").flatMap { $0.isEmpty ? nil : $0 } ?? look.strong) }
    @MainActor static var accentPaint: Look.Paint? {
        guard (UserDefaults.standard.string(forKey: "watchAccent") ?? "").isEmpty else { return nil }
        return look.gradients?["accent"]
    }

    @MainActor @ViewBuilder static func bubbleBackground(_ paint: Look.Paint?, visible: Bool) -> some View {
        if let paint { Rectangle().fill(paint.style) }
        else { visible ? panel : Color.clear }
    }

    @MainActor static func mono(_ size: CGFloat, bold: Bool = false) -> Font {
        typeface(look.font, size: size * CGFloat(look.scale) * textScale, bold: bold || look.bold, italic: look.italic)
    }

    /// The watch's text size on top of the phone app's (set by WatchRoot, which redraws every screen when it changes).
    @MainActor static var textScale: CGFloat = 1

    /// Up to the largest standard size the app keeps its design; beyond it the text grows step by step.
    static func scale(for size: DynamicTypeSize) -> CGFloat {
        switch size {
        case .xxLarge: return 1.1
        case .xxxLarge: return 1.2
        case .accessibility1: return 1.35
        case .accessibility2: return 1.5
        case .accessibility3: return 1.65
        case .accessibility4: return 1.8
        case .accessibility5: return 2
        default: return 1
        }
    }

    /// 3.2: every phone typeface on watchOS, with Apple's own faces. The
    /// system design is SF Compact on Apple Watch; rounded, monospaced and
    /// serif are SF Compact Rounded, SF Mono and New York.
    static func typeface(_ key: String, size: CGFloat, bold: Bool, italic: Bool) -> Font {
        var weight: Font.Weight = bold ? .bold : .regular
        var design: Font.Design = .monospaced
        var condensed = false
        switch key {
        case "sans", "system", "sf", "sf_compact", "humanist", "smallcaps": design = .default
        case "rounded", "sf_rounded", "casual": design = .rounded
        case "serif", "classic", "book", "new_york", "noto_serif", "handwriting": design = .serif
        case "light": design = .default; weight = bold ? .semibold : .light
        case "medium": design = .default; weight = bold ? .heavy : .medium
        case "condensed": design = .default; condensed = true
        default: design = .monospaced  // "", courier, mono, sf_mono, typewriter: the ASCII look.
        }
        var font = Font.system(size: size, weight: weight, design: design)
        if condensed { font = font.width(.condensed) }
        if italic || key == "handwriting" { font = font.italic() }
        return font
    }
}
