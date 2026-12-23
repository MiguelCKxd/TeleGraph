// 4.0 phase 3n: «Ajustes» (app.js settingsView) for both native designs: its sections and its search, what each
// row shows and saves (Core.api_settings and api_appearance) and the sheets it opens: the default reaction,
// checking notifications, both histories and the app's data. Telegram's notification settings (and each chat's)
// are `TGNotifications`, which the chat list and the profiles also open. Phase 3o: «Cuenta» and «Telegram
// Premium» (TGSettingsAccount.swift) and «Dispositivos» (TGDevices.swift). Phase 3p: «Personalización» and «App
// logos» (TGSettingsLook.swift). As native/android/App/TGSettings.kt; TGSettingsViews.swift draws it.
import Foundation

/// The sections of Settings (app.js SETTINGS_SECTIONS), in its order.
public enum TGSettingsTab: String, CaseIterable, Identifiable, Sendable {
    case appearance, customization, chats, notifications, account, premium, logos, accessibility, advanced, data

    public var id: String { rawValue }

    var label: String {
        switch self {
        case .appearance: "Apariencia"
        case .customization: "Customization"
        case .accessibility: "Accessibility"
        case .chats: "Chats"
        case .notifications: "Notifications"
        case .account: "Cuenta"
        case .premium: "Telegram Premium"
        case .logos: "App logos"
        case .advanced: "Funciones complejas"
        case .data: "App data"
        }
    }
}

/// «Política de privacidad» of «Acerca de» (app.js opens the same page).
let tgPrivacyURL = URL(string: "https://github.com/MiguelCKxd/TeleGraph/blob/main/PRIVACIDAD.md")!

/// Phase 3p: the screen a native design chosen in Settings opens again (TGStore.reopen).
struct TGReopen {
    let design: String
    let route: TGRoute
    var until = Date().addingTimeInterval(10)
}

/// One choice of a list: the value it saves and what it says.
public struct TGSettingOption: Hashable, Sendable {
    let value: String
    let label: String
}

/// This choice belongs to the device. It never enters the shared appearance payload.
enum TGChatListMenuStyle: String {
    case telegraph, system
    static let preference = "tg.native.chat-list-menu"

    static func selected(in defaults: UserDefaults = .standard) -> Self {
        defaults.string(forKey: preference).flatMap(Self.init(rawValue:)) ?? .telegraph
    }

    func save(in defaults: UserDefaults = .standard) {
        defaults.set(rawValue, forKey: Self.preference)
    }
}

/// iOS only. The system's context menu supplies its own feedback; the optional
/// gesture belongs to the TeleGraph preview in the modern chat list.
enum TGPeekFeedback {
    static let preference = "tg.native.chat-list-press-feedback"

    static func enabled(in defaults: UserDefaults = .standard) -> Bool {
        defaults.bool(forKey: preference)
    }

    static func save(_ value: Bool, in defaults: UserDefaults = .standard) {
        if value { defaults.set(true, forKey: preference) }
        else { defaults.removeObject(forKey: preference) }
    }

    static func title(_ language: String) -> String {
        let locale = language.replacingOccurrences(of: "_", with: "-")
        let base = String(locale.prefix { $0 != "-" })
        return titles[locale] ?? titles[base] ?? "Visual feedback on long press (beta)"
    }

    // Local to the Apple interface, as the option does not exist on other devices.
    private static let titles = [
        "af": "Visuele terugvoer wanneer jy lank druk (beta)",
        "an": "Respuesta visual en mantener pretau (beta)",
        "ar": "استجابة مرئية عند الضغط المطوّل (تجريبي)",
        "az": "Uzun basdıqda vizual reaksiya (beta)",
        "be": "Візуальны водгук пры доўгім націсканні (бэта)",
        "bg": "Визуална обратна връзка при задържане (бета)",
        "bn": "চেপে ধরে রাখলে দৃশ্যমান প্রতিক্রিয়া (বিটা)",
        "bs": "Vizuelna povratna informacija pri dugom pritisku (beta)",
        "ca": "Resposta visual en mantenir premut (beta)",
        "cbk": "Respuesta visual al tiene presionao (beta)",
        "cs": "Vizuální odezva při dlouhém stisknutí (beta)",
        "cy": "Ymateb gweledol wrth bwyso a dal (beta)",
        "da": "Visuel feedback ved langt tryk (beta)",
        "el": "Οπτική απόκριση στο παρατεταμένο πάτημα (beta)",
        "eo": "Vida reago ĉe longa premo (beta)",
        "es": "Respuesta visual al mantener pulsado (beta)",
        "et": "Visuaalne tagasiside pikal vajutusel (beeta)",
        "eu": "Erantzun bisuala luze sakatzean (beta)",
        "fa": "بازخورد بصری هنگام لمس طولانی (آزمایشی)",
        "fi": "Visuaalinen palaute pitkästä painalluksesta (beeta)",
        "fil": "Visual na tugon sa matagal na pagpindot (beta)",
        "fr": "Retour visuel lors d’un appui long (bêta)",
        "ga": "Aiseolas amhairc le brú fada (béite)",
        "gl": "Resposta visual ao manter premido (beta)",
        "gu": "લાંબું દબાવતાં દૃશ્ય પ્રતિસાદ (બીટા)",
        "he": "משוב חזותי בלחיצה ארוכה (בטא)",
        "hi": "दबाकर रखने पर दृश्य प्रतिक्रिया (बीटा)",
        "hr": "Vizualna povratna informacija pri dugom pritisku (beta)",
        "hu": "Vizuális visszajelzés hosszú megnyomáskor (béta)",
        "id": "Umpan balik visual saat menekan lama (beta)",
        "is": "Sjónræn svörun þegar ýtt er lengi (beta)",
        "it": "Riscontro visivo alla pressione prolungata (beta)",
        "ja": "長押し時の視覚的なフィードバック（ベータ版）",
        "kk": "Ұзақ басқандағы көрнекі кері байланыс (бета)",
        "kn": "ದೀರ್ಘವಾಗಿ ಒತ್ತಿದಾಗ ದೃಶ್ಯ ಪ್ರತಿಕ್ರಿಯೆ (ಬೀಟಾ)",
        "ko": "길게 누를 때 시각적 피드백 (베타)",
        "lt": "Vaizdinis atsakas ilgai paspaudus (beta)",
        "lv": "Vizuāla reakcija, turot nospiestu (beta)",
        "mk": "Визуелна реакција при долго притискање (бета)",
        "ml": "അമർത്തിപ്പിടിക്കുമ്പോൾ ദൃശ്യ പ്രതികരണം (ബീറ്റ)",
        "mn": "Удаан дарахад харагдах хариу үйлдэл (бета)",
        "mr": "दाबून ठेवल्यावर दृश्य प्रतिसाद (बीटा)",
        "ms": "Maklum balas visual semasa tekan lama (beta)",
        "mt": "Rispons viżiv meta żżomm magħfus (beta)",
        "nb": "Visuell tilbakemelding ved langt trykk (beta)",
        "ne": "थिचिराख्दा देखिने प्रतिक्रिया (बिटा)",
        "nl": "Visuele feedback bij lang indrukken (bèta)",
        "nn": "Visuell tilbakemelding ved langt trykk (beta)",
        "oc-aran": "Responsa visuau en mantier quichat (beta)",
        "pa": "ਦਬਾ ਕੇ ਰੱਖਣ ’ਤੇ ਦਿਖਾਈ ਦੇਣ ਵਾਲੀ ਪ੍ਰਤੀਕਿਰਿਆ (ਬੀਟਾ)",
        "pa-Arab": "دبا کے رکھن تے نظر آؤن والا ردعمل (بیٹا)",
        "pl": "Reakcja wizualna przy długim naciśnięciu (beta)",
        "ps": "د اوږد فشار پر مهال لیدیز غبرګون (بېټا)",
        "pt": "Resposta visual ao manter pressionado (beta)",
        "ro": "Răspuns vizual la apăsare lungă (beta)",
        "ru": "Визуальный отклик при долгом нажатии (бета)",
        "sd": "دٻائي رکڻ تي بصري موٽ (بيٽا)",
        "si": "දිගු වේලාවක් එබූ විට දෘශ්‍ය ප්‍රතිචාරය (බීටා)",
        "sk": "Vizuálna odozva pri dlhom stlačení (beta)",
        "sl": "Vizualni odziv ob dolgem pritisku (beta)",
        "sq": "Reagim vizual kur mbani shtypur (beta)",
        "sr": "Визуелни одзив при дугом притиску (бета)",
        "sv": "Visuell återkoppling vid långtryck (beta)",
        "sw": "Mwitikio unaoonekana unapobonyeza kwa muda mrefu (beta)",
        "ta": "நீண்ட நேரம் அழுத்தும்போது காட்சிப் பின்னூட்டம் (பீட்டா)",
        "te": "ఎక్కువసేపు నొక్కినప్పుడు దృశ్య ప్రతిస్పందన (బీటా)",
        "th": "การตอบสนองทางภาพเมื่อกดค้าง (เบต้า)",
        "tr": "Uzun basıldığında görsel geri bildirim (beta)",
        "uk": "Візуальний відгук на довге натискання (бета)",
        "ur": "دبا کر رکھنے پر بصری ردعمل (بیٹا)",
        "uz": "Uzoq bosganda vizual javob (beta)",
        "vi": "Phản hồi trực quan khi nhấn giữ (thử nghiệm)",
        "zh-Hans": "长按时的视觉反馈（测试版）",
        "zh-Hant": "長按時的視覺回饋（測試版）",
    ]
}

/// A row of Settings. Its `key` says what it changes: `s:` a setting (api_settings), `l:` the appearance
/// (api_appearance), `p:` «Composición de la interfaz», `f:` a complex feature, `a:` an action; phase 3o: `m:` my
/// profile, `k:` the app lock, `g:` Telegram's privacy, `c:` an account and `alias:` its alias; phase 3p: `d:` the
/// design, `n:` an option of the native designs, `e:` an effect, `b:` the backgrounds and `o:` the logo being
/// chosen.
public enum TGSettingRow: Identifiable, Hashable, Sendable {
    case toggle(key: String, label: String, on: Bool, note: String = "")
    case choice(key: String, label: String, value: String, options: [TGSettingOption], numeric: Bool = false)
    /// A number typed or slid; above zero, at least `nonzeroMin`.
    case number(key: String, label: String, value: Int, min: Int, max: Int, nonzeroMin: Int)
    /// A colour (#rrggbb) or "" for the theme's own, `fallback` (a TGTheme colour: text, bg, strong, panel...).
    case colour(key: String, label: String, value: String, fallback: String)
    case field(key: String, label: String, value: String, placeholder: String, limit: Int)
    case button(key: String, label: String, value: String = "", danger: Bool = false)
    case info(key: String, label: String, value: String)
    case note(key: String, text: String)
    /// Phase 3o: a line that leads somewhere (an account, «Devices»), with what it shows on the right.
    case link(key: String, label: String, value: String)
    /// Phase 3o: one of Telegram's colours (#rrggbb, up to three), or none for the default.
    case swatch(key: String, label: String, colors: [String])
    /// Phase 3p: a picture of the core (`path` with `query`): the logo being chosen.
    case picture(key: String, label: String, path: String, query: [String: String])

    var key: String {
        switch self {
        case .toggle(let key, _, _, _), .choice(let key, _, _, _, _), .number(let key, _, _, _, _, _), .colour(let key, _, _, _),
             .field(let key, _, _, _, _), .button(let key, _, _, _), .info(let key, _, _), .note(let key, _),
             .link(let key, _, _), .swatch(let key, _, _), .picture(let key, _, _, _): key
        }
    }

    var label: String {
        switch self {
        case .toggle(_, let label, _, _), .choice(_, let label, _, _, _), .number(_, let label, _, _, _, _), .colour(_, let label, _, _),
             .field(_, let label, _, _, _), .button(_, let label, _, _), .info(_, let label, _), .link(_, let label, _),
             .swatch(_, let label, _), .picture(_, let label, _, _): label
        case .note: ""
        }
    }

    /// The muted text under it.
    var note: String {
        if case .toggle(_, _, _, let note) = self { return note }
        return ""
    }

    /// What it shows besides its label, which the search reads too.
    var shown: String {
        switch self {
        case .toggle: ""
        case .choice(_, _, let value, let options, _): options.first { $0.value == value }?.label ?? value
        case .number(_, _, let value, _, _, _): String(value)
        case .colour(_, _, let value, _): value
        case .field(_, _, let value, let placeholder, _): value.isEmpty ? placeholder : value
        case .button(_, _, let value, _), .info(_, _, let value), .link(_, _, let value): value
        case .note(_, let text): text
        case .swatch, .picture: ""
        }
    }

    public var id: String { key + "|" + label }
}

/// A group of rows, maybe with a title (app.js section).
public struct TGSettingSection: Identifiable, Hashable, Sendable {
    let title: String
    let rows: [TGSettingRow]
    public var id: String { title + "|" + (rows.first?.id ?? "") }
}

/// What the search found: a section of `tab` with the rows that matched.
public struct TGSettingMatch: Identifiable, Hashable, Sendable {
    let tab: TGSettingsTab
    let section: TGSettingSection
    public var id: String { tab.rawValue + "|" + section.id }
}

/// A line of «Comprobar notificaciones»: plain, muted or an error.
public struct TGStatusLine: Hashable, Sendable {
    let text: String
    var kind = ""
}

/// An entry of the notification or download history.
public struct TGHistoryRow: Identifiable, Hashable, Sendable {
    let key: Int64?
    let title: String
    let line: String
    var peer: Int64?
    var messageID: Int64?
    var available = false
    var located = false
    var saved = ""
    /// 4.1: what the entry was: the message of a notification, or the chat a file came from.
    var content = ""
    /// 4.1: the downloaded photo or video's thumbnail, or a symbol for the kind of file.
    var thumbnail: URL?
    var symbol: String?
    public var id: String { key.map(String.init) ?? title + "|" + line }
}

/// Free colours only. The profile/name palettes and the Telegram theme editor
/// have separate server contracts. Native underlines, shadows and the text
/// outline (implemented as a shadow) accept just a UIColor.
struct TGColourStops {
    static func supported(_ key: String) -> Bool {
        switch key {
        case "e:button_border_color", "e:menu_border_color": true
        default: key.hasPrefix("s:") || key.hasPrefix("p:")
        }
    }

    static func canonical(_ key: String) -> String {
        switch key {
        case "s:accent_end_color": "s:accent_color"
        case "s:bubble_in_end_color": "s:bubble_in_color"
        case "s:bubble_out_end_color": "s:bubble_out_color"
        default: key
        }
    }

    static func valid(_ hex: String) -> Bool {
        hex.utf8.count == 7 && hex.first == "#" && hex.dropFirst().allSatisfy { $0.isASCII && $0.isHexDigit }
    }

    static func gradient(_ raw: JSONValue?) -> [String]? {
        guard let array = raw?.array, (2...4).contains(array.count) else { return nil }
        let colors = array.compactMap(\.string)
        guard colors.count == array.count, colors.allSatisfy(valid) else { return nil }
        return colors
    }

    private(set) var colors: [String]
    private(set) var index: Int
    let reset: [String]

    init(key: String, start: String, end: String, stored: [String]?, fallback: String) {
        let editingEnd = key != Self.canonical(key)
        let first = Self.valid(start) ? start : Self.valid(fallback) ? fallback : "#000000"
        var stops = [first]
        if let stored, (2...4).contains(stored.count), stored.allSatisfy(Self.valid) {
            stops = stored
        }
        if stops.count == 1 && (editingEnd || Self.valid(end)) {
            stops.append(Self.valid(end) ? end : first)
        }
        colors = stops
        index = editingEnd ? stops.count - 1 : 0
        // Resetting just the legacy end must not erase a custom start.
        reset = editingEnd && Self.valid(start) ? [start] : []
    }

    mutating func add() {
        guard colors.count < 4 else { return }
        colors.append(colors[index])
        index = colors.count - 1
    }

    mutating func select(_ position: Int) {
        guard colors.indices.contains(position) else { return }
        index = position
    }

    mutating func set(_ color: String, at position: Int) {
        guard colors.indices.contains(position), Self.valid(color) else { return }
        colors[position] = color.lowercased()
    }

    mutating func remove() {
        guard colors.count > 1 else { return }
        colors.remove(at: index)
        index = min(index, colors.count - 1)
    }
}

/// The exception set is shared with every edition, including colour roles
/// that do not have a native renderer here. Never rebuild it from visible rows.
struct TGGradientMotion: Hashable, Sendable {
    let global: Bool
    private(set) var exceptions: Set<String>

    init(global: Bool = false, csv: String = "") {
        self.global = global
        exceptions = Set(csv.split(separator: ",").map(String.init))
    }

    var csv: String { exceptions.sorted().joined(separator: ",") }
    func enabled(_ key: String) -> Bool { global != exceptions.contains(TGColourStops.canonical(key)) }

    mutating func set(_ enabled: Bool, for key: String) {
        let role = TGColourStops.canonical(key)
        if enabled != global { exceptions.insert(role) }
        else { exceptions.remove(role) }
    }
}

/// A text or a number typed in: the app's name, the list's title, a size.
public struct TGSettingPrompt: Hashable, Sendable {
    let key: String
    let title: String
    let value: String
    let placeholder: String
    let limit: Int
    var numeric = false
    var min = 0
    var max = 0
}

/// One of the histories (`kind`: notifications or downloads), maybe choosing entries to delete.
public struct TGHistorySheet: Hashable, Sendable {
    let kind: String
    let rows: [TGHistoryRow]
    var selecting = false
    var chosen: Set<Int64> = []
}

/// A question before something that cannot be undone.
public struct TGSettingQuestion: Identifiable {
    public let id = UUID()
    let text: String
    let danger: Bool
    let action: @MainActor () async -> Void
}

/// The sheet over Settings.
@available(iOS 17.0, *)
public enum TGSettingsSheet: Identifiable {
    /// A list's choices (the language, the theme, the swipes...): a `.choice` row.
    case choose(TGSettingRow)
    case colours(TGSettingRow)
    case prompt(TGSettingPrompt)
    /// «Default reaction»: the standard ones and the custom emoji used lately.
    case reaction(standard: [String], custom: [String], current: String)
    /// «Comprobar notificaciones»: its lines, nil while it asks.
    case status([TGStatusLine]?)
    case history(TGHistorySheet)
    /// «Delete by period» of a history.
    case period(String)
    /// «Ir a la descarga»: where a download of the history is now.
    case download(TGHistoryRow)
    /// Phase 3o: a list of choices (an account's, how long an emoji status lasts...); `name` tells them apart.
    case actions(name: String, title: String, items: [TGSettingItem])
    /// Phase 3o: turning the app lock on, changing its password or turning it off.
    case pin(TGPinForm)
    /// Phase 3o: «Name color» or «Profile color».
    case palette(TGPalette)
    /// Phase 3o: «Nombres de chats para Siri».
    case siri([TGSiriChat])
    /// Phase 3o: the custom emoji of «Emoji status».
    case emojiStatus
    /// 4.1: «Edit profile», as Telegram's.
    case accountEditor
    /// 4.1 (point 16): Telegram Premium's «Profile / Name» screen, open on `field` (profile_color or name_color).
    case profileStyle(String)
    /// 4.2 (point 3): Telegram's «Chat folders».
    case folders
    case tabOrder
    case splitSections
    case actionsMenu(TGMenuSurface)
    case listHeader
    case homeIcons
    case newsSettings
    /// 4.3 (punto 21): a chat or person to add as an exception, with a search field.
    case pick(name: String, title: String, items: [TGSettingItem])
    /// 4.3 (punto 21): a privacy setting with its exceptions.
    case privacy(TGPrivacyRule)
    /// 4.3 (punto 21): a chat's own «Guardar en Fotos».
    case autoSaveException(TGAutoSaveException)

    /// The same sheet while its contents change (a history selecting, a check that answered).
    public var id: String {
        switch self {
        case .choose(let row): "choose-" + row.key
        case .colours(let row): "colours-" + row.key
        case .prompt(let prompt): "prompt-" + prompt.key
        case .reaction: "reaction"
        case .status: "status"
        case .history(let sheet): "history-" + sheet.kind
        case .period(let kind): "period-" + kind
        case .download(let row): "download-" + row.id
        case .actions(let name, _, _): "actions-" + name
        case .pin(let form): "pin-" + form.kind.rawValue
        case .palette(let palette): "palette-" + palette.field
        case .siri: "siri"
        case .emojiStatus: "emoji-status"
        case .accountEditor: "account-editor"
        case .profileStyle(let field): "profile-style-" + field
        case .folders: "folders"
        case .tabOrder: "tab-order"
        case .splitSections: "split-sections"
        case .actionsMenu(let surface): surface.rawValue
        case .listHeader: "list-header"
        case .homeIcons: "home-icons"
        case .newsSettings: "news-settings"
        case .pick(let name, _, _): "pick-" + name
        case .privacy(let rule): "privacy-" + rule.key
        case .autoSaveException(let exception): "auto-save-\(exception.peer)"
        }
    }
}

/// The complex features (app.js MOBILE_FEATURES): key, label and note.
private let tgFeatures: [(String, String, String)] = [
    ("media_originals", "Original media in the viewer", "Show photos at the highest quality available from Telegram, without recompression. Previews stay small. Uses more data and memory."),
    ("native_liquid_glass", "Native Liquid Glass", "Use native Apple glass controls on iOS 26 or later. Respects Reduce Transparency and Reduce Motion. Off by default."),
    ("polls", "Encuestas y cuestionarios", "Crear, votar y consultar resultados."),
    ("checklists", "Listas de tareas", "Crear y editar listas compartidas; requiere Premium para crearlas."),
    ("contacts", "Compartir contactos", "Elegir los datos de contacto que se enviarán."),
    ("articles", "Artículos", "Crear y abrir publicaciones largas."),
    ("stars_gifts", "Estrellas y regalos", "Catálogo, regalos, reacciones de pago y enlaces oficiales de compra."),
    ("links", "Enlaces, menciones y etiquetas", "Abrir enlaces de Telegram, perfiles y búsquedas de hashtags."),
    ("stories", "Historias y publicaciones del perfil", "Consultar y publicar historias sólo al abrir su sección."),
    ("chat_translation", "Traducción de chats", "Traducir el historial del chat seleccionado con Telegram Premium."),
    ("call_history", "Registro de llamadas", "Consultar el historial de llamadas al abrir su pestaña."),
    ("calls", "Calls and video", "Enable calls in Complex features. Microphone and camera start only when you call or answer."),
    ("chat_list_activity", "Activity in the chat list", "Shows ● when a contact is online and ··· while someone is typing, between the chat name and its unread counter."),
    ("contact_list_details", "Contact list details", "Shows profile photo, activity status and Premium emoji status in the contact list."),
    ("keep_loaded", "Keep more loaded", "TeleGraph works like an installed messaging app: profile photos, recent messages, previews and contact details stay ready on this device and screens open from them at once. Only what is really new is asked again. Uses more storage and memory."),
    ("preload_startup", "Prepare content at startup", "Once the chat list loads, profile photos, the latest messages of your first chats, their previews and emoji are prepared in the background. Uses more data and battery at startup."),
]

/// The settings that are on until turned off (tg_ascii.preferences DEFAULTS).
private let tgOnByDefault: Set<String> = ["notifications", "notify_preview", "notify_sound", "animated_emoji", "inline_media",
                                          "photo_previews", "offline_copy", "bubbles"]

/// Off unless turned on (app.js FEATURES_OFF); the rest are on unless turned off.
private let tgFeaturesOff: Set<String> = ["keep_loaded", "preload_startup", "media_originals", "native_liquid_glass"]

/// «Composición de la interfaz» (presentation.py DEFAULTS), for what the appearance file leaves out.
private let tgPresentationDefaults: [String: JSONValue] = [
    "bubble_tails": .bool(false),
    "controls": .string("brackets"), "navigation": .string("menu"), "header_alignment": .string("left"),
    "separators": .string("dashed"), "separator_inset": .number(0), "separator_intensity": .number(10), "row_height": .number(0), "avatar_size": .number(0),
    "title_weight": .number(700), "show_online": .bool(true), "private_sender_names": .bool(true), "bubble_border": .bool(true),
    "list_title_mode": .string("app"), "list_status": .bool(true),
    "bubble_width": .number(88), "list_title": .string(""), "primary_action": .string("menu"), "text_decoration": .bool(true),
    "message_font_size": .number(0), "header_font_size": .number(0), "name_font_size": .number(0), "preview_font_size": .number(0),
    "metadata_font_size": .number(0), "message_line_height": .number(0), "message_gap": .number(0),
    "message_padding_x": .number(0), "message_padding_y": .number(0), "button_height": .number(44), "preview_lines": .number(2),
    "bubble_alignment": .string("direction"), "list_avatars": .bool(true), "list_times": .bool(true), "list_badges": .bool(true), "compact_list": .bool(false),
    "list_size": .number(100), "margin_bands": .string("none"),
    "classic_chat_search": .bool(false),
    "default_photo_quality": .string("sd"), "default_video_quality": .string("original"),
    "format_position": .string("below"), "format_visibility": .string("selection"),
    "large_emoji": .bool(true), "suggest_animated_emoji": .bool(true), "sticker_suggestions": .string("all"),
    "account_menu_status": .string("badge"),
    "header_stories": .bool(false),
    "story_alignment": .string("center"),
    "chat_swipe_mode": .string("actions"),
    "animate_color_stops": .bool(false),
    "align_list_name": "auto", "align_list_preview": "auto", "align_message": "auto",
    "align_composer": "auto", "align_chat_header": "auto", "align_news": "auto",
    "align_menu": "auto", "align_sheet": "auto",
    "story_open_profile": .bool(false),
    "chat_top_gradient": .bool(false),
    "pinned_background": .bool(false), "telegram_blur": .bool(false),
    "peer_colors": .bool(true), "news_peer_colors": .bool(true), "tab_style": .string("current"), "tab_order": .string(""),
    "tab_badge_shape": .string("auto"),
    "tab_labels": .bool(true), "tab_search": .bool(false), "tab_overflow": .string("custom"),
]

/// The words of a search, without case or accents (app.js searchText).
func tgSettingWords(_ text: String) -> [String] {
    text.folding(options: [.caseInsensitive, .diacriticInsensitive], locale: nil).lowercased()
        .split(whereSeparator: \.isWhitespace).map(String.init)
}

/// What a value of the appearance file says, as the lists compare it.
private func tgDescribe(_ value: JSONValue) -> String {
    switch value {
    case .string(let text): text
    // 5.1: a whole number past Int's range is written as it is (Int() trapped on it).
    case .number(let number): number == number.rounded() && abs(number) < 9e18 ? String(Int(number)) : String(number)
    case .bool(let flag): flag ? "true" : "false"
    default: ""
    }
}

/// A string of the core, or a number it sent in its place.
private func tgText(_ value: JSONValue?) -> String {
    value?.string ?? value?.int.map { String($0) } ?? ""
}

/// «Ajustes»: what it shows, its search and the sheet over it.
@available(iOS 17.0, *)
@MainActor
public final class TGSettings: ObservableObject {
    unowned let store: TGStore

    /// The core's settings (settings_snapshot).
    @Published public private(set) var values: JSONValue = .object([:])
    /// The appearance file (Core.appearance).
    @Published public private(set) var look: JSONValue = .object([:])
    @Published public private(set) var languages: [TGSettingOption] = []
    @Published public private(set) var cache = ""
    @Published public var tab: TGSettingsTab = .appearance
    @Published public var query = "" {
        // Phase 3o: what «Cuenta» and «Telegram Premium» show comes from the core, so a search asks for it too.
        didSet {
            guard loaded, !query.isEmpty, me == nil || premium == nil || logos == nil else { return }
            Task { await loadTab(.account); await loadTab(.premium); await loadTab(.logos) }
        }
    }
    @Published public var sheet: TGSettingsSheet?
    /// Phase 3p: the colour row whose system picker should open; the screen clears it as it opens it.
    @Published var colouring: TGSettingRow?
    /// A question before something that cannot be undone, asked once no sheet is up.
    @Published public var question: TGSettingQuestion?
    @Published public private(set) var loaded = false
    /// 5.1: the settings could not be read: the page offers «Retry» instead of «Cargando...» for good.
    @Published public private(set) var loadFailed = false
    /// «Comprobar notificaciones» or a history is asking the core.
    @Published public private(set) var busy = false
    /// Phase 3o: «My profile» (api_my_profile), once asked.
    @Published var me: JSONValue?
    /// 4.3 (punto 23): every signed-in account with its own notification settings (Core.api_account_notifications).
    @Published var accountNotify: [JSONValue] = []
    /// 4.3 (punto 22): the account's «Guardar en Fotos», as Telegram's server has it.
    @Published var autoSave: JSONValue = .null
    /// 4.3 (punto 21): the account's privacy settings and its «Automatic media download».
    @Published var privacyRules: JSONValue = .null
    @Published var autoDownload: JSONValue = .null
    /// Phase 3o: «Telegram Premium» (api_premium_settings), once asked.
    @Published var premium: JSONValue?
    /// Phase 3o: a screen Settings opens (Devices); the screen goes there and clears it.
    @Published var route: TGRoute?
    /// Phase 3o: the tabs whose data is being asked for.
    var asking = Set<TGSettingsTab>()
    /// Phase 3p: App logos' catalogue (api_logo_catalogue), once asked, and the logo chosen before «Apply».
    @Published var logos: TGLogoCatalogue?
    @Published var logosFailed = false
    @Published var logoDraft: [String: String]?
    /// Phase 3p: the system's photo picker is up, for `pickingFor` (the interface's picture with where it
    /// goes, or the logo's); the picker clears `picking` as it closes, before the photo arrives.
    @Published var picking = false
    var pickingFor = ""

    let account: String?
    let platform = "iOS"
    /// What waits for the sheet to go: the next sheets, or a choice's work.
    private var steps = TGSheetSteps()

    init(store: TGStore) {
        self.store = store
        account = store.account
    }

    var api: TGClient { store.client }
    var owner: JSONValue { account.map { .string($0) } ?? .null }
    func t(_ key: String) -> String { store.t(key) }

    func current() -> Bool { store.account == account && !store.locked }

    func dismiss() { sheet = nil }

    /// Another sheet waits for this one to go (two cannot rise at once); the same one changes in place.
    func show(_ new: TGSettingsSheet) {
        if let shown = sheet, shown.id == new.id {
            sheet = new
        } else if sheet != nil || steps.closing {
            wait { [weak self] in self?.sheet = new }
        } else {
            sheet = new
        }
    }

    func ask(_ question: TGSettingQuestion) {
        if sheet != nil || steps.closing {
            wait { [weak self] in self?.question = question }
        } else {
            self.question = question
        }
    }

    /// 5.1: queued, and the sheet's way out counts as busy. A single slot lost the first of two quick choices, and
    /// a sheet asked for while the last one was still sliding away was replaced by the older queued work.
    private func wait(_ work: @escaping () -> Void) {
        steps.wait(work)
        if sheet != nil {
            steps.closing = true
            sheet = nil
        }
    }

    /// The sheet went: what was waiting for it comes now (until one of them raises a sheet again).
    func sheetGone() {
        while let work = steps.next() {
            work()
            if sheet != nil { break }
        }
    }

    /// A choice of a sheet: it goes, then `work` starts.
    func then(_ work: @escaping @MainActor () async -> Void) {
        if sheet == nil && !steps.closing {
            Task { await work() }
            return
        }
        wait { Task { await work() } }
    }

    /// 5.1: `work` runs once the sheet that is up (or about to rise) has gone; that sheet is not closed for it.
    func afterSheet(_ work: @escaping @MainActor () async -> Void) {
        guard sheet != nil || steps.closing else { Task { await work() }; return }
        steps.wait { Task { await work() } }
    }

    /// One call to the core, or nil once it has said what failed.
    func call(_ work: () async throws -> JSONValue) async -> JSONValue? {
        guard current() else { return nil }
        do {
            let result = try await work()
            guard current() else { return .none }
            return result
        } catch {
            if error is CancellationError { return nil }
            if current() {
                store.toast = store.failureText(error) ?? store.toast
                TGHaptics.error()
            }
            return nil
        }
    }

    private var initialPass = 0
    private var detailsReady = false

    /// A cancelled tab task must not cache a partial appearance as defaults.
    /// Keep a valid first paint and resume just the unfinished details.
    func load(_ tab: TGSettingsTab? = nil) async {
        guard current(), !Task.isCancelled, !detailsReady else { return }
        initialPass &+= 1
        let pass = initialPass
        func live() -> Bool { current() && !Task.isCancelled && pass == initialPass }
        if !loaded {
            if let tab { self.tab = tab }
            loadFailed = false
            guard let values = await call({ try await api.settings() }), values.object != nil, live(),
                  let look = await call({ try await api.appearance(account: account.map { .string($0) }) }),
                  look.object != nil, live() else {
                if live() { loadFailed = true }
                return
            }
            self.values = values
            self.look = look
            loaded = true
        }
        let requested = self.tab
        await loadTab(requested)
        guard live() else { return }
        if languages.isEmpty { await refreshLanguages() }
        guard live() else { return }
        if cache.isEmpty { await refreshCache() }
        if live(), !asking.contains(requested), !languages.isEmpty, !cache.isEmpty { detailsReady = true }
    }

    private func refreshLanguages() async {
        let language = text("language")
        if let list = try? await api.languages().array, current(), language == text("language") {
            languages = list.compactMap { pair in pair.array.map { TGSettingOption(value: tgText($0.first), label: tgText($0.dropFirst().first)) } }
        }
    }

    private func refreshCache() async {
        guard let size = try? await api.cacheSize().string, current() else { return }
        cache = size
    }

    func select(_ tab: TGSettingsTab) {
        self.tab = tab
        query = ""
        Task { await loadTab(tab) }
    }

    // MARK: what each section shows (settingsView's pages)

    private func value(_ key: String) -> JSONValue? { values[key].flatMap { $0.isNull ? .none : .some($0) } }
    func bool(_ key: String, _ fallback: Bool = false) -> Bool { value(key)?.bool ?? fallback }
    private func text(_ key: String) -> String { value(key)?.string ?? "" }
    private func whole(_ key: String, _ fallback: Int) -> Int { value(key)?.int.map { Int($0) }.flatMap { $0 == 0 ? nil : $0 } ?? fallback }
    private func lookValue(_ key: String) -> JSONValue? { look[key].flatMap { $0.isNull ? .none : .some($0) } }

    private var presentation: [String: JSONValue] { look["presentation"]?.object ?? [:] }
    private func shown(_ key: String) -> JSONValue { presentation[key].flatMap { $0.isNull ? .none : .some($0) } ?? tgPresentationDefaults[key] ?? .null }

    private func toggle(_ key: String, _ label: String, note: String = "") -> TGSettingRow {
        .toggle(key: "s:" + key, label: t(label), on: bool(key, tgOnByDefault.contains(key)), note: note)
    }

    /// The sections of `tab`; while `searching`, «Telegram Premium» lists its options without asking.
    func sections(_ tab: TGSettingsTab, searching: Bool = false) -> [TGSettingSection] {
        switch tab {
        case .appearance: appearance(searching: searching)
        case .customization: customizationSections()
        case .accessibility: [gestureSettings()]
        case .chats: [TGSettingSection(title: "", rows: chats()), translationSettings()]
        case .notifications: [TGSettingSection(title: "", rows: notifications())] + accountNotifications()
        case .account: accountSections()
        case .premium: premiumSections(searching: searching)
        case .logos: logoSections()
        case .advanced: [TGSettingSection(title: "", rows: advanced())]
        case .data: data()
        }
    }

    private func appearance(searching: Bool) -> [TGSettingSection] {
        var fonts = [("", t("Default")), ("courier", "Courier"), ("sans", "Sans"), ("serif", "Serif"), ("system", t("Sistema")),
                     ("rounded", "Rounded"), ("humanist", "Trebuchet / Roboto"), ("classic", "Palatino"), ("book", "Georgia"),
                     ("mono", "Monospace")]
        let apple = [("sf", "SF Pro"), ("sf_rounded", "SF Pro Rounded"), ("sf_mono", "SF Mono"), ("new_york", "New York"),
                     ("sf_compact", "SF Compact")]
        let android = [("condensed", "Roboto Condensed"), ("light", "Roboto Light"), ("medium", "Roboto Medium"),
                       ("noto_serif", "Noto Serif"), ("typewriter", "Cutive Mono"), ("casual", "Coming Soon"),
                       ("handwriting", "Dancing Script"), ("smallcaps", "Carrois Gothic SC")]
        fonts += platform == "iOS" ? apple : android
        // A choice made on another device stays selected and named here.
        let font = lookValue("font")?.string ?? ""
        if !fonts.contains(where: { $0.0 == font }), let other = (apple + android).first(where: { $0.0 == font }) { fonts.append(other) }
        func colour(_ key: String, _ label: String, _ fallback: String) -> TGSettingRow {
            .colour(key: "s:" + key, label: t(label), value: text(key), fallback: fallback)
        }
        let theme = text("theme")
        let main = TGSettingSection(title: "", rows: [
            .choice(key: "s:language", label: t("Idioma"), value: text("language"), options: languages),
            .field(key: "s:app_display_name", label: t("Nombre visible de la app"), value: text("app_display_name"), placeholder: "TeleGraph", limit: 64),
            .button(key: "a:reset_name", label: t("Restablecer nombre")),
            .choice(key: "s:theme", label: t("Tema"), value: theme.isEmpty ? "dark" : theme, options: [
                TGSettingOption(value: "dark", label: t("Oscuro")), TGSettingOption(value: "light", label: t("Claro")),
                TGSettingOption(value: "system", label: t("Sistema"))]),
            .number(key: "s:font_size", label: t("Tamaño de letra"), value: whole("font_size", 10), min: whole("font_min", 8),
                    max: whole("font_max", 40), nonzeroMin: whole("font_min", 8)),
            .toggle(key: "p:animate_color_stops", label: t("Animate custom gradients"),
                    on: shown("animate_color_stops").bool ?? false),
            colour("text_color", "Text color", "text"),
            colour("background_color", "Background color", "bg"),
            colour("accent_color", "Accent color", "strong"),
            colour("accent_end_color", "Accent gradient end", "strong"),
            colour("bubble_in_color", "Color de burbujas recibidas", "panel"),
            colour("bubble_in_end_color", "Incoming bubble gradient end", "panel"),
            .toggle(key: "l:adaptive_incoming", label: t("Adapt incoming bubbles to wallpaper"),
                    on: lookValue("adaptive_incoming")?.bool == true,
                    note: t("Light themes keep incoming bubbles opaque.")),
            colour("bubble_out_color", "Color de burbujas enviadas", "selected"),
            colour("bubble_out_end_color", "Outgoing bubble gradient end", "selected"),
            .choice(key: "l:font", label: t("Typeface"), value: font, options: fonts.map { TGSettingOption(value: $0.0, label: $0.1) }),
            toggle("bubbles", "Burbujas"),
            .toggle(key: "p:bubble_tails", label: t("Bubble tails"), on: shown("bubble_tails").bool == true),
            .choice(key: "l:layout", label: t("View"), value: lookValue("layout")?.string ?? "auto", options: [
                TGSettingOption(value: "auto", label: t("Automatic")), TGSettingOption(value: "single", label: t("Single view")),
                TGSettingOption(value: "double", label: t("Double view"))]),
            .link(key: "a:split_sections", label: t("Double view by section"),
                  value: t((shown("split_sections").string ?? "").isEmpty ? "All sections" : "Choose sections")),
            .button(key: "a:reset_panels", label: t("Reset panel sizes")),
        ])
        let general: TGSettingSection
        if searching || lookValue("adaptive_incoming")?.bool == true {
            var rows = main.rows
            let key = "l:adaptive_incoming"
            let index = rows.firstIndex { $0.key == key }.map { $0 + 1 } ?? rows.count
            let options = TGIncomingSource.allCases.map { TGSettingOption(value: $0.rawValue, label: $0.label(store)) }
            rows.insert(.choice(key: "l:incoming_source", label: t("Incoming bubble color source"),
                                value: lookValue("incoming_source")?.string ?? "auto", options: options), at: index)
            general = TGSettingSection(title: main.title, rows: rows)
        } else { general = main }
        return [general] + composition() + [TGSettingSection(title: "", rows: [
            .button(key: "a:reset:appearance", label: t("Restablecer ajustes de apariencia"))])]
    }

    /// «Composición de la interfaz» (presentation.js settings), group by group.
    private func overflowChoices(warning: Bool) -> TGSettingRow {
        .choice(key: "p:tab_overflow", label: t(warning ? TGTab.overflowNotice : "When tabs do not fit"),
                value: store.listOptions.tabOverflow, options: [
                    TGSettingOption(value: "custom", label: t(TGTab.customOption)),
                    TGSettingOption(value: "more", label: t(TGTab.moreOption)),
                    TGSettingOption(value: "choose", label: t(TGTab.chooseOption))
                ])
    }

    private func composition() -> [TGSettingSection] {
        func choose(_ key: String, _ label: String, _ values: [(String, String)]) -> TGSettingRow {
            .choice(key: "p:" + key, label: t(label), value: tgDescribe(shown(key)), options: values.map { TGSettingOption(value: $0.0, label: t($0.1)) })
        }
        func number(_ key: String, _ label: String, _ min: Int, _ max: Int, _ nonzeroMin: Int) -> TGSettingRow {
            // 5.1.1: a size of the first 5.1.1 builds, stored by name, is shown as its percentage until it is moved.
            let named = ["smallest": 70, "smaller": 85, "default": 100, "larger": 120, "largest": 140][shown(key).string ?? ""]
            let unset = key == "list_size" ? named ?? 100 : key == "list_avatar_size" ? 100 : 0
            return .number(key: "p:" + key, label: t(label), value: shown(key).int.map { Int($0) } ?? unset, min: min, max: max, nonzeroMin: nonzeroMin)
        }
        func toggle(_ key: String, _ label: String) -> TGSettingRow { .toggle(key: "p:" + key, label: t(label), on: shown(key).bool != false) }
        func colour(_ key: String, _ label: String, _ fallback: String) -> TGSettingRow {
            .colour(key: "p:" + key, label: t(label), value: presentation[key]?.string ?? "", fallback: fallback)
        }
        let name = text("app_display_name")
        let tabs = TGTab.shown(store, store.theme)
        let systemBar = TGTab.usesSystemBar(store.theme) &&
            (!TGTab.overflows(tabs.count, search: store.listOptions.tabSearch) || store.listOptions.tabOverflow == "more")
        var counter: [TGSettingRow] = []
        if tabs.count > 1, tabs.contains(.chats) {
            let shapes = TGPresentation.TabBadgeShape.allCases.filter { !systemBar || $0 == .auto || $0 == .number }
            let titles: [TGPresentation.TabBadgeShape: String] = [
                .auto: "Automatic", .capsule: "Pill", .rounded: "Rounded square",
                .square: "Square", .number: "Number only"
            ]
            let choices = shapes.map { TGSettingOption(value: $0.rawValue, label: t(titles[$0] ?? "Automatic")) }
            let current = store.theme.presentation.tabBadgeShape
            counter.append(.choice(key: "p:tab_badge_shape", label: t("Counter shape"),
                                   value: shapes.contains(current) ? current.rawValue : "auto", options: choices))
            let digitsOnly = shown("tab_badge_shape").string == "number"
            if systemBar {
                if !digitsOnly {
                    counter.append(.colour(key: "b:tab_badge_color", label: t("Counter background"),
                                           value: presentation["tab_badge_color"]?.string ?? "", fallback: "systemBadge"))
                }
                counter.append(.colour(key: "b:tab_badge_text_color", label: t("Counter number"),
                                       value: presentation["tab_badge_text_color"]?.string ?? "",
                                       fallback: digitsOnly ? "strong" : "systemBadgeText"))
            } else {
                if !digitsOnly { counter.append(colour("tab_badge_color", "Counter background", "strong")) }
                counter.append(colour("tab_badge_text_color", "Counter number", digitsOnly ? "strong" : "bg"))
            }
        }
        return [
            TGSettingSection(title: t("Composición de la interfaz") + " · " + t("Texto y legibilidad"), rows: [
                .note(key: "p:note_sizes", text: t("Cero hereda el tamaño general. Los tamaños independientes no cambian la fuente elegida.")),
                number("message_font_size", "Tamaño de mensajes (px)", 0, 72, 8),
                number("header_font_size", "Tamaño de cabecera (px)", 0, 72, 8),
                number("name_font_size", "Tamaño de nombres (px)", 0, 64, 8),
                number("preview_font_size", "Tamaño de previsualización (px)", 0, 48, 8),
                number("metadata_font_size", "Tamaño de metadatos (px)", 0, 40, 8),
                number("message_line_height", "Interlineado de mensajes (%)", 0, 240, 100),
                number("title_weight", "Grosor de títulos", 400, 800, 400),
            ]),
            TGSettingSection(title: t("Text and element alignment"), rows: TGAlignedElement.allCases.map { element in
                choose(element.rawValue, element.label, [
                    ("auto", "Automatic"), ("left", "Left"), ("center", "Centered"), ("right", "Right")
                ])
            }),
            TGSettingSection(title: t("Navegación y controles"), rows: [
                choose("controls", "Estilo de controles", [("brackets", "Entre corchetes"), ("plain", "Sin corchetes"), ("icons", "Iconos")]),
                choose("navigation", "Navegación", [("menu", "Menú"), ("tabs", "Pestañas inferiores")]),
                choose("tab_style", "Bottom bar style", [("current", "TeleGraph"), ("telegram", "Telegram"), ("custom", "Custom")]),
                .link(key: "a:tab_order", label: t("Tab order"), value: ""),
                toggle("tab_search", "Search bubble"),
            ] + (TGTab.usesSystemBar(store.theme) ? [overflowChoices(warning: false)] : []) + [
                .link(key: "a:list_header", label: t("Chat list header buttons"), value: ""),
                .choice(key: "ios:chat_list_menu", label: t("Menú del chat") + " · " + t("Moderno"),
                        value: TGChatListMenuStyle.selected().rawValue, options: [
                            TGSettingOption(value: TGChatListMenuStyle.telegraph.rawValue, label: "TeleGraph"),
                            TGSettingOption(value: TGChatListMenuStyle.system.rawValue, label: t("Sistema") + " (iOS)")
                        ]),
                choose("list_title_mode", "Título de la lista de chats", [("app", "App name"), ("chats", "Chats"),
                    ("account", "Account name"), ("custom", "Custom text")]),
            ] + (shown("list_title_mode").string == "custom" ? [
                .field(key: "p:list_title", label: t("Custom text"), value: tgDescribe(shown("list_title")),
                       placeholder: name.isEmpty ? "TeleGraph" : name, limit: 80),
            ] : []) + [
                choose("account_menu_status", t("Cuentas") + " · " + t("Menú"),
                       [("badge", t("Foto") + " + " + t("Emoji status")),
                        ("unicode", t("Foto") + " + " + t("Emoji") + " (Unicode)"), ("photo", t("Foto"))]),
                toggle("header_stories", "Stories in the chat list header"),
                choose("story_alignment", "Expanded story alignment", [
                    ("left", "Left"), ("center", "Centered"), ("right", "Right")
                ]),
                toggle("story_open_profile", "Open profile instead of chat when tapping a story author"),
                toggle("list_status", "Show my emoji status in the chat list header"),
                choose("primary_action", "Acción de cabecera", [("menu", "Menú"), ("compose", "Nuevo chat")]),
                choose("header_alignment", "Alineación de cabecera", [("left", "Izquierda"), ("center", "Centrada")]),
                number("button_height", "Altura mínima de botones (px)", 44, 80, 44),
                toggle("show_online", "Mostrar estado en línea de la conexión"),
                toggle("text_decoration", "Decoración de títulos y menús"),
                // 5.1.1: the black bands over the top and bottom edges that 5.1 removed, now on request.
                choose("margin_bands", "Margin bands", [("none", "No bands"), ("top", "Top"), ("bottom", "Bottom"),
                                                        ("both", "Top and bottom")]),
            ] + (shown("tab_style").string == "custom"
                ? [toggle("tab_labels", "Show tab labels"), colour("tab_color", "Tab color", "strong")] : [])),
            TGSettingSection(title: t("Chats tab counter"), rows: counter),
            TGSettingSection(title: t("Lista de chats"), rows: [
                // 5.1.1 (2): the three that shape a row, together and first: chat size and photo size in percent of
                // Telegram's (100 % is Telegram's), and the lines under the name; the text adapts to fit them.
                number("list_size", "Chat size (%)", 70, 150, 70),
                number("list_avatar_size", "Photo size (%)", 70, 150, 70),
                number("preview_lines", "Líneas de previsualización", 1, 4, 1),
                number("row_height", "Altura mínima de chats (px)", 0, 160, 0),
                choose("separators", "Separadores de chats", [("dashed", "Discontinuos"), ("solid", "Continuos"), ("none", "Ninguno")]),
                colour("separator_color", "Color de separadores", "chatSeparator"),
                number("separator_intensity", "Chat separator intensity (%)", 0, 100, 0),
                number("separator_inset", "Margen de separadores (px)", 0, 160, 0),
                toggle("list_avatars", "Fotos en la lista de chats"),
                toggle("list_times", "Horas en la lista de chats"),
                toggle("list_badges", "Contadores en la lista de chats"),
                // 5.1.1 (2): the «Archivados» row over the list (it can also be hidden from its own menu).
                toggle("archive_row", "Archived chats in the chat list"),
                toggle("telegram_blur", "Difuminado de la cabecera de la lista de chats"),
                toggle("pinned_background", "Gray background for pinned chats"),
                toggle("peer_colors", "Show peer colors"),
                toggle("news_peer_colors", "Use channel colors in News"),
            ]),
            TGSettingSection(title: t("Mensajes y burbujas"), rows: [
                toggle("chat_top_gradient", "Difuminado de la cabecera del chat"),
                choose("bubble_alignment", "Alineación de burbujas", [("direction", "Según remitente"), ("start", "Todas al inicio"),
                                                                       ("end", "Todas al final"), ("center", "Centradas")]),
                number("bubble_width", "Ancho máximo de burbujas (%)", 50, 100, 50),
                number("message_gap", "Separación entre mensajes (px)", 0, 48, 0),
                number("message_padding_x", "Relleno horizontal de mensajes (px)", 0, 40, 0),
                number("message_padding_y", "Relleno vertical de mensajes (px)", 0, 32, 0),
                toggle("private_sender_names", "Nombres de remitentes en chats privados"),
                toggle("bubble_border", "Bordes de burbujas"),
                toggle("bubble_tails", "Bubble tails"),
                // 5.1.1: the search the app had until 5.1 (a sheet) instead of Telegram's, in the chat itself.
                toggle("classic_chat_search", "Classic in-chat search"),
            ]),
            TGSettingSection(title: t("Media quality"), rows: [
                choose("default_photo_quality", "Default photo quality", TGAttachment.qualities),
                choose("default_video_quality", "Default video quality", [
                    ("original", "Original"), ("480", "480p"), ("720", "720p"), ("1080", "1080p")]),
            ]),
            TGSettingSection(title: t("Formatting"), rows: [
                choose("format_position", "Format bar position", [
                    ("menu", "Selection menu only"), ("above", "Above the message field"), ("below", "Below the message field"),
                ]),
            ] + (shown("format_position").string == "menu" ? [] : [
                choose("format_visibility", "Show format bar", [
                    ("always", "Always"), ("keyboard", "When the message field has focus"),
                    ("typing", "From the first character"), ("selection", "Only when selecting text"),
                ]),
            ])),
            TGSettingSection(title: t("Colores de interfaz y mensajes"), rows: [
                colour("title_color", "Color de títulos", "strong"),
                colour("missed_call_color", "Missed call color", "missedCall"),
                colour("secondary_color", "Color secundario", "muted"),
                colour("panel_color", "Color de paneles", "panel"),
                colour("badge_color", "Color de contadores", "text"),
                colour("control_color", "Color de controles", "text"),
                colour("incoming_text_color", "Texto de mensajes recibidos", "text"),
                colour("outgoing_text_color", "Texto de mensajes enviados", "text"),
                colour("incoming_metadata_color", "Metadatos de mensajes recibidos", "muted"),
                colour("outgoing_metadata_color", "Metadatos de mensajes enviados", "muted"),
                .note(key: "p:note_bubbles", text: t("Los fondos de las burbujas se cambian con los colores de Apariencia.")),
                .note(key: "p:note_device", text: t("Cero mantiene el tamaño habitual. Estas opciones solo cambian el aspecto en este dispositivo.")),
                .button(key: "a:reset_presentation", label: t("Restablecer composición")),
            ]),
        ].filter { !$0.rows.isEmpty }
    }

    /// The swipe actions (mobile_controls.js swipeOptions).
    private func swipes() -> [TGSettingOption] {
        [("menu", "Menú del chat"), ("read", "Marcar como leído o no leído"), ("archive", "Archivar o desarchivar"), ("mute", "Silenciar"),
         ("pin", "Fijar o desfijar"), ("folders", "Add to folder"), ("profile", "Profile"), ("none", "Sin acción")]
            .map { TGSettingOption(value: $0.0, label: t($0.1)) }
    }

    private func gestureSettings() -> TGSettingSection {
        var rows: [TGSettingRow] = []
        for setting in TGGestureSetting.allCases {
            let key = "p:" + setting.rawValue
            let control = setting.control
            let value = setting.read(look["presentation"])
            let label = t(control.label)
            var options = [TGSettingOption(value: "0", label: t("App default"))]
            if setting.hasSystemDefault {
                options.append(TGSettingOption(value: "-1", label: t("System default")))
            }
            options.append(TGSettingOption(value: String(value > 0 ? value : control.initial), label: t("Custom")))
            rows.append(.choice(key: key, label: label, value: String(value), options: options, numeric: true))
            if value > 0 {
                rows.append(.number(key: key, label: label + " (" + control.unit + ")", value: value,
                                    min: control.range.lowerBound, max: control.range.upperBound,
                                    nonzeroMin: control.range.lowerBound))
            }
        }
        rows.append(.toggle(key: "ios:press_feedback", label: TGPeekFeedback.title(store.language),
                            on: TGPeekFeedback.enabled(),
                            note: [t("Moderno"), t("Lista de chats"), t("Menú del chat") + " · TeleGraph"].joined(separator: " → ")))
        rows.append(.note(key: "gesture_note", text: t("Applies to gestures handled by TeleGraph. System controls keep their own settings.")))
        rows.append(.button(key: "a:reset_gestures", label: t("Reset gestures")))
        return TGSettingSection(title: t("Gesture sensitivity"), rows: rows)
    }

    private var translation: TGTranslationTarget { TGTranslationTarget(look["presentation"]) }

    private func translationLanguages() -> TGSettingRow {
        let options = TGTranslationTarget.options(store.conversation.translationLanguages, appLanguages: languages)
        return .choice(key: "p:translation_language", label: t("Idioma"),
                       value: translation.mode == .fixed ? translation.language : "", options: options)
    }

    private func translationSettings() -> TGSettingSection {
        var rows: [TGSettingRow] = [
            .choice(key: "p:translation_mode", label: t("Translation language"), value: translation.mode.rawValue, options: [
                TGSettingOption(value: "ask", label: t("Ask every time")),
                TGSettingOption(value: "auto", label: t("Automatic (app language)")),
                TGSettingOption(value: "fixed", label: t("Always translate to…")),
            ])
        ]
        if translation.mode == .fixed { rows.append(translationLanguages()) }
        rows.append(.choice(key: "p:translation_scope", label: t("Automatic translation"),
                            value: translation.scope.rawValue, options: [
            TGSettingOption(value: "all", label: t("Translate entire chat")),
            TGSettingOption(value: "sent", label: t("Translate sent messages only")),
            TGSettingOption(value: "received", label: t("Translate received messages only")),
        ]))
        return TGSettingSection(title: t("Translation"), rows: rows)
    }

    private func chats() -> [TGSettingRow] {
        let reaction = text("quick_reaction")
        return [
            // 4.2: Telegram's folder editor, first, as Telegram's «Chat folders».
            .button(key: "a:chat_folders", label: t("Folders"), value: ""),
            .button(key: "a:news_settings", label: t("News settings")),
            .button(key: "a:default_reaction", label: t("Default reaction"), value: reaction.isEmpty ? "👍" : reaction),
            toggle("bubbles", "Burbujas"),
            .toggle(key: "p:bubble_tails", label: t("Bubble tails"), on: shown("bubble_tails").bool == true),
            toggle("ascii_text", "Mostrar el texto solo en ASCII"),
            toggle("local_pins", "Unlimited local pins (device only)"),
            toggle("show_seconds", "Mostrar segundos en la hora"),
            toggle("animated_emoji", "Animated emoji"),
            .toggle(key: "n:keep_picker", label: t("Keep the emoji and sticker picker open"), on: look["native"]?["close_picker"]?.bool == false),
            toggle("inline_media", "Show media previews inside chats"),
            toggle("photo_previews", "Previsualizar las fotos"),
            .choice(key: "p:chat_swipe_mode", label: t("Swipe on the chat list"), value: shown("chat_swipe_mode").string ?? "actions",
                    options: [TGSettingOption(value: "actions", label: t("Chat actions")),
                              TGSettingOption(value: "folders", label: t("Switch folders")),
                              TGSettingOption(value: "mixed", label: t("Mixed"))]),
            .choice(key: "l:swipe_right", label: t("Al deslizar un chat hacia la derecha"), value: lookValue("swipe_right")?.string ?? "read", options: swipes()),
            .choice(key: "l:swipe_left", label: t("Al deslizar un chat hacia la izquierda"), value: lookValue("swipe_left")?.string ?? "menu", options: swipes()),
            toggle("offline_copy", "Guardar una copia para usar sin conexion"),
        ]
    }

    private func notifications() -> [TGSettingRow] {
        let days = value("history_retention_days")?.int.map { Int($0) } ?? 90
        return [
            toggle("notifications", "Notificaciones"),
            toggle("notify_preview", "Preview"),
            toggle("notify_sound", "Play a sound"),
            toggle("notify_active", "Notify for the open chat"),
            .button(key: "a:check_notifications", label: t("Comprobar notificaciones")),
            .button(key: "a:notification_history", label: t("Historial de notificaciones")),
            .choice(key: "s:history_retention_days", label: t("Keep histories"), value: String(days),
                    options: [(1, "1 day"), (7, "7 days"), (30, "30 days"), (90, "90 days"), (365, "1 year"), (0, "Unlimited")]
                        .map { TGSettingOption(value: String($0.0), label: t($0.1)) }, numeric: true),
            .button(key: "a:telegram_notifications", label: t("Telegram settings (synchronized)")),
            .toggle(key: "l:keep_connected", label: t("Keep connected in the background"), on: lookValue("keep_connected")?.bool == true,
                    note: platform == "Android" ? t("Android keeps TG-ASCII connected with a permanent notification, so new messages arrive with the app closed. Uses more battery.") : ""),
        ]
    }

    /// 4.3 (punto 23): with several accounts, each one's own switches under the app-wide ones, so one account can
    /// stay silent, or quieter, while another notifies. The app-wide switches stay the master ones.
    private func accountNotifications() -> [TGSettingSection] {
        guard accountNotify.count > 1 else { return [] }
        return accountNotify.compactMap { item in
            guard let key = item["key"]?.string else { return nil }
            let names = [("notifications", "Notificaciones"), ("notify_preview", "Preview"),
                         ("notify_sound", "Play a sound"), ("notify_active", "Notify for the open chat")]
            return TGSettingSection(title: item["label"]?.string ?? key, rows: names.map { name, label in
                .toggle(key: "an:\(key)|\(name)", label: t(label), on: item[name]?.bool ?? (name != "notify_active"))
            })
        }
    }

    /// Saves one account's own notification setting and shows every account's again.
    private func accountNotify(_ target: String, _ value: Bool) async -> Bool {
        guard let split = target.lastIndex(of: "|") else { return false }
        let account = String(target[..<split]), name = String(target[target.index(after: split)...])
        guard let list = await call({ try await api.setAccountNotifications(account: .string(account), name: .string(name),
                                                                             value: .bool(value)) })?.array else { return false }
        accountNotify = list
        return true
    }

    private func advanced() -> [TGSettingRow] {
        let enabled = values["advanced_features"]?.object ?? [:]
        func on(_ key: String) -> Bool { tgFeaturesOff.contains(key) ? enabled[key]?.bool == true : enabled[key]?.bool != false }
        return tgFeatures.filter { $0.0 != "native_liquid_glass" || platform == "iOS" }.map { key, label, note in
            .toggle(key: "f:" + key, label: t(label), on: on(key), note: t(note))
        } + [.toggle(key: "l:watch_own", label: t("Watch with its own connection"), on: lookValue("watch_own")?.bool == true,
                     note: t("The watch connects to Telegram by itself, with its own session approved by this app, and keeps working with the phone off. Off: the watch shows what this app receives."))]
    }

    private func data() -> [TGSettingSection] {
        var rows: [TGSettingRow] = [
            .info(key: "a:cache", label: t("Caché"), value: cache),
            .button(key: "a:clear_cache", label: t("Borrar caché")),
            .button(key: "a:download_history", label: t("Historial de descargas")),
            .button(key: "a:reconnect", label: t("Reconnect")),
            .button(key: "a:restart", label: t("Restart the app")),
        ]
        if platform == "Android" { rows.append(.button(key: "a:quit", label: t("Quit Tg-As"), danger: true)) }
        rows += [
            .button(key: "a:reset:all", label: t("Restablecer todos los ajustes")),
            .button(key: "a:delete_all", label: t("Borrar todos los datos"), danger: true),
        ]
        return autoSaveSections() + autoDownloadSections() + [
            TGSettingSection(title: "", rows: rows),
            TGSettingSection(title: t("Acerca de"), rows: [
                .info(key: "a:version", label: "TeleGraph", value: store.version + " · " + platform),
                .button(key: "a:privacy", label: t("Política de privacidad")),
            ]),
        ]
    }

    private func searchAliases(for key: String) -> String {
        switch key {
        case "a:home_icons":
            " foto iconos personalizados acceso directo atajos aplicación pantalla de inicio custom app icon shortcuts photo home screen"
        case "ios:press_feedback":
            t("Long press duration") + " " + t("Preview") + " " + t("Accessibility") +
                " respuesta visual al mantener pulsado beta pulsación prolongada animación miniatura vista previa long press feedback hold animation preview"
        case "ios:chat_list_menu":
            t("Lista de chats") + " " + t("Preview") + " " + t("Sistema") +
                " menú contextual mantener pulsado miniatura vista previa nativo sistema TeleGraph iOS chat list context menu long press preview system native"
        case "p:story_open_profile":
            t("Stories") + " " + t("Contact card") +
                " historias autor perfil ficha contacto nombre foto avatar stories author contact profile chat"
        case "p:telegram_blur":
            t("Telegram blur") + " " + t("Top gradient") +
                " telegram chat list header blur top gradient degradado superior difuminado desenfoque de la cabecera de la lista de chats"
        case "n:keep_picker":
            t("Close picker after choosing an emoji or sticker")
        default: ""
        }
    }

    // Full names should not match the other header, its buttons or its stories.
    private func headerSearchTarget(_ words: [String]) -> String? {
        switch words.joined(separator: " ") {
        case "cabecera de la lista de chats", "chat list header", "top gradient", "degradado superior",
             "telegram blur", "difuminado de telegram", "chat list header blur":
            return "p:telegram_blur"
        case "cabecera del chat", "chat header", "chat header gradient", "chat header blur":
            return "p:chat_top_gradient"
        default:
            if words == tgSettingWords(t("Top gradient")) || words == tgSettingWords(t("Telegram blur")) {
                return "p:telegram_blur"
            }
            if words == tgSettingWords(t("Chat header gradient")) { return "p:chat_top_gradient" }
            return nil
        }
    }

    /// «Buscar en ajustes»: every row of every section with all the words, its section kept around it.
    func matches(_ query: String? = nil) -> [TGSettingMatch] {
        let words = tgSettingWords(query ?? self.query)
        guard !words.isEmpty else { return [] }
        // Both designs show the actual switch in the results. Match its former
        // translated name separately from the section so "degradado de burbujas"
        // doesn't find the header just because it lives in "Mensajes y burbujas".
        let headerTerms = ["difuminado", "desenfoque", "difuminar", "desenfocar", "degradado",
                           "cabecera", "encabezado", "blur", "gradient", "header"]
        let formerName = tgSettingWords(t("Chat header gradient")).joined(separator: " ")
        let headerText = headerTerms.joined(separator: " ") +
            " appearance apariencia conversation de la del chat barra superior dentro de un chat en la conversacion menu"
        let matchesHeader = words.allSatisfy { formerName.contains($0) } ||
            (words.contains { word in word.count >= 3 && headerTerms.contains { $0.hasPrefix(word) } } &&
             words.allSatisfy { headerText.contains($0) })
        let target = headerSearchTarget(words)
        let tabs: [TGSettingsTab] = target == nil ? TGSettingsTab.allCases : [.appearance]
        var matches = tabs.flatMap { tab in
            let tabLabel = t(tab.label)
            return sections(tab, searching: true).compactMap { section -> TGSettingMatch? in
                let rows = section.rows.filter { row in
                    if let target { return target == row.key }
                    if matchesHeader && row.key == "p:chat_top_gradient" { return true }
                    let alias = searchAliases(for: row.key)
                    let haystack = tgSettingWords([tabLabel, section.title, row.label, row.note, row.shown, alias].joined(separator: " ")).joined(separator: " ")
                    return words.allSatisfy { haystack.contains($0) }
                }
                return rows.isEmpty ? nil : TGSettingMatch(tab: tab, section: TGSettingSection(title: section.title, rows: rows))
            }
        }
        // Keep the conversation control above the list and bubble colours for
        // broad searches, without reordering unrelated results or Settings.
        if matchesHeader, words.contains(where: headerTerms.contains),
           let index = matches.firstIndex(where: { $0.section.rows.first?.key == "p:chat_top_gradient" }), index > 0 {
            let chat = matches.remove(at: index)
            matches.insert(chat, at: 0)
        }
        return matches
    }

    // MARK: what a row does

    /// 5.1: values on their way to the core, shown at once. A switch stayed as it was until the core answered and
    /// then flipped; three quick «+» moved a size by one, each counting from the value still on screen.
    @Published private(set) var pending: [String: JSONValue] = [:]

    /// `row` as it will be once what is on its way is saved.
    func live(_ row: TGSettingRow) -> TGSettingRow {
        switch row {
        case .toggle(let key, let label, _, let note):
            if let on = pending[key]?.bool { return .toggle(key: key, label: label, on: on, note: note) }
        case .number(let key, let label, _, let min, let max, let nonzeroMin):
            if let value = pending[key]?.int { return .number(key: key, label: label, value: Int(value), min: min, max: max, nonzeroMin: nonzeroMin) }
        default: break
        }
        return row
    }

    func live(_ section: TGSettingSection) -> TGSettingSection {
        pending.isEmpty ? section : TGSettingSection(title: section.title, rows: section.rows.map(live))
    }

    /// Saves `value` where `key` says.
    @discardableResult
    func set(_ key: String, _ value: JSONValue) async -> Bool {
        let parts = key.split(separator: ":", maxSplits: 1).map(String.init)
        guard parts.count == 2 else { return false }
        pending[key] = value
        // A later change of the same row keeps its own value shown; this one only clears what it put.
        defer { if pending[key] == value { pending[key] = nil } }
        let name = parts[1]
        switch parts[0] {
        case "ios" where name == "press_feedback":
            guard let enabled = value.bool else { return false }
            TGPeekFeedback.save(enabled)
            return true
        case "ios" where name == "chat_list_menu":
            guard let raw = value.string, let style = TGChatListMenuStyle(rawValue: raw) else { return false }
            style.save()
            return true
        case "s": return await save(.object([name: value]))
        case "f": return await save(.object(["advanced_features": .object([name: value])]))
        case "l": return await saveLook(.object([name: value]))
        case "p":
            var merged: [String: JSONValue] = [:]
            // 5.1: with the other presentation changes still on their way: each sent the whole object, and the
            // second undid the first when both were tapped before the first answer.
            for (other, shown) in pending where other.hasPrefix("p:") { merged[String(other.dropFirst(2))] = shown }
            merged[name] = value
            // An explicit percentage supersedes the older pixel override, also when returning to 100%.
            if merged["list_avatar_size"] != nil { merged["avatar_size"] = .number(0) }
            let saved = await saveLook(.object(["presentation_changes": .object(merged)]))
            if saved, ["tab_search", "tab_style", "navigation"].contains(name),
               TGTab.usesSystemBar(store.theme),
               TGTab.overflows(TGTab.shown(store, store.theme).count, search: store.listOptions.tabSearch) {
                show(.choose(overflowChoices(warning: true)))
            }
            return saved
        case "m": return await saveProfile(name, value.string ?? "")
        case "k": return await lockOption(name, value)
        case "g": return await privacy(name, value.bool ?? false)
        case "an": return await accountNotify(name, value.bool ?? false)
        case "as", "ax": return await setAutoSave(parts[0], name, value)
        case "ad": return await setAutoDownload(name, value)
        case "alias": return await alias(name, value.string ?? "")
        default: return await lookSet(parts[0], name, value)
        }
    }

    /// Settings (api_settings); a new language brings its texts.
    @discardableResult
    func save(_ changes: JSONValue) async -> Bool {
        let before = text("language")
        guard let result = await call({ try await api.settings(values: changes) }), result.object != nil else { return false }
        values = result
        if changes["language"] != nil, result["language"]?.string != before {
            await store.relocalize()
            await refreshLanguages()
        }
        return true
    }

    /// Background and theme sheets can be dismissed onto an already-open Settings screen.
    func followIncomingSource(_ source: TGIncomingSource) {
        guard loaded, current(), var data = look.object,
              data["incoming_source"]?.string != source.rawValue else { return }
        data["incoming_source"] = .string(source.rawValue)
        look = .object(data)
    }

    func followIncomingPreference(_ enabled: Bool) {
        guard loaded, current(), var data = look.object,
              data["adaptive_incoming"]?.bool != enabled else { return }
        data["adaptive_incoming"] = .bool(enabled)
        look = .object(data)
    }

    /// The appearance (api_appearance); the native look follows it.
    @discardableResult
    func saveLook(_ changes: JSONValue) async -> Bool {
        guard let result = await call({ try await api.appearance(values: changes, account: account.map { .string($0) }) }),
              result.object != nil else { return false }
        await adopt(look: result)
        return true
    }

    /// Phase 3p: the appearance an answer brought (a background, a logo's picture); the native look follows it.
    func adopt(look result: JSONValue) async {
        guard result.object != nil else { return }
        look = result
        store.windows.adopt(result)
        await store.refreshLook()
    }

    /// A row was tapped: its sheet, its form or its action.
    func tap(_ row: TGSettingRow) async {
        switch row {
        case .toggle(let key, _, let on, _): await set(key, .bool(!(pending[key]?.bool ?? on)))
        case .choice: show(.choose(row))
        case .number(let key, let label, let value, let min, let max, _):
            show(.prompt(TGSettingPrompt(key: key, title: label, value: String(value), placeholder: "", limit: 4, numeric: true, min: min, max: max)))
        case .colour where TGColourStops.supported(row.key): show(.colours(row))
        case .colour: colouring = row
        case .field(let key, let label, let value, let placeholder, let limit):
            show(.prompt(TGSettingPrompt(key: key, title: label, value: value, placeholder: placeholder, limit: limit)))
        case .button(let key, _, _, _), .link(let key, _, _), .swatch(let key, _, _): await act(key)
        case .info, .note, .picture: break
        }
    }

    /// A list's choice.
    func choose(_ row: TGSettingRow, _ option: TGSettingOption) async {
        guard current(), case .choice(let key, _, let value, _, let numeric) = row else { return }
        if key == "p:translation_mode", option.value == "fixed" {
            // Cancelling the language sheet keeps both previous settings.
            show(.choose(translationLanguages()))
            return
        }
        guard option.value != value else { return }
        if key == "p:translation_language" {
            if let changes = TGTranslationTarget.fixed(option.value) { await saveLook(changes) }
            return
        }
        if key == "p:tab_overflow", option.value == "choose" { show(.tabOrder); return }
        await set(key, numeric ? .number(Double(Int(option.value) ?? 0)) : .string(option.value))
    }

    /// A number typed or slid: zero keeps the usual size where zero is allowed; otherwise it stays within the
    /// row's bounds (numericSlider and presentation.js number()).
    @discardableResult
    func number(_ row: TGSettingRow, _ typed: Int) async -> Bool {
        guard case .number(let key, _, let value, let min, let max, let nonzeroMin) = live(row) else { return false }
        var bounded = Swift.min(Swift.max(typed, min), max)
        if bounded != 0 && bounded < nonzeroMin { bounded = nonzeroMin }
        if bounded == value { return true }
        return await set(key, .number(Double(bounded)))
    }

    /// «−» and «+» of «Clásico»: one more or one less; a size where zero is the usual one goes between zero and its least.
    func step(_ row: TGSettingRow, _ delta: Int) async {
        guard case .number(_, _, let value, let min, _, let nonzeroMin) = live(row) else { return }
        let next: Int
        if min == 0 && delta > 0 && value == 0 { next = Swift.max(nonzeroMin, 1) }
        else if min == 0 && delta < 0 && value <= nonzeroMin { next = 0 }
        else { next = value + delta }
        await number(row, next)
    }

    /// A prompt's «Guardar».
    @discardableResult
    func submit(_ prompt: TGSettingPrompt, _ typed: String) async -> Bool {
        if prompt.numeric {
            guard let value = Int(typed.trimmingCharacters(in: .whitespacesAndNewlines)) else {
                store.toast = t("Error")
                TGHaptics.error()
                return false
            }
            let least = prompt.key.hasPrefix("p:") && prompt.min == 0 ? minimum(prompt.key) : prompt.min
            return await number(.number(key: prompt.key, label: prompt.title, value: Int(prompt.value) ?? 0, min: prompt.min,
                                        max: prompt.max, nonzeroMin: least), value)
        }
        let value = String(typed.trimmingCharacters(in: .whitespacesAndNewlines).prefix(prompt.limit))
        return value == prompt.value ? true : await set(prompt.key, .string(value))
    }

    /// The least a size of the composition may be once it is not zero.
    private func minimum(_ key: String) -> Int {
        for row in composition().flatMap(\.rows) {
            if case .number(let rowKey, _, _, _, _, let nonzeroMin) = row, rowKey == key { return nonzeroMin }
        }
        return 0
    }

    private var gradientMotion: TGGradientMotion {
        TGGradientMotion(global: shown("animate_color_stops").bool ?? false,
                         csv: shown("color_motion_exceptions").string ?? "")
    }

    func colourMotion(_ row: TGSettingRow) -> Bool { gradientMotion.enabled(row.key) }

    func colourStops(_ row: TGSettingRow, fallback: String) -> TGColourStops {
        let key = TGColourStops.canonical(row.key)
        let name = String(key.dropFirst(2))
        let start: String
        switch key.prefix(2) {
        case "p:": start = presentation[name]?.string ?? ""
        case "e:": start = look["effects"]?[name]?.string ?? ""
        default: start = text(name)
        }
        let end = ["accent_color", "bubble_in_color", "bubble_out_color"].contains(name)
            ? text(name.replacingOccurrences(of: "_color", with: "_end_color")) : ""
        return TGColourStops(key: row.key, start: start, end: end,
                             stored: TGColourStops.gradient(look["color_stops"]?[key]), fallback: fallback)
    }

    /// The edit stays local until Save. One atomic write updates the primary
    /// value, any legacy end and all intermediate stops together.
    func saveColours(_ row: TGSettingRow, _ colors: [String], animated: Bool? = nil) async -> Bool {
        guard current(), case .colour = row, TGColourStops.supported(row.key),
              colors.count <= 4, colors.allSatisfy(TGColourStops.valid) else { return false }
        let key = TGColourStops.canonical(row.key)
        let array = colors.map { JSONValue.string($0.lowercased()) }
        var changes: [String: JSONValue] = ["color_stops": .object([key: .array(array)])]
        var motion = gradientMotion
        motion.set(colors.count > 1 ? (animated ?? motion.enabled(key)) : motion.global, for: key)
        if motion != gradientMotion {
            changes["presentation_changes"] = .object(["color_motion_exceptions": .string(motion.csv)])
        }
        guard await saveLook(.object(changes)), current() else { return false }
        if key.hasPrefix("s:") {
            guard let fresh = await call({ try await api.settings() }), fresh.object != nil else { return false }
            values = fresh
        }
        return true
    }

    /// A colour chosen, or "" back at the theme's.
    @discardableResult
    func colour(_ row: TGSettingRow, _ chosen: String) async -> Bool {
        guard current(), case .colour(let key, _, _, _) = row else { return false }
        // UIKit accepts one colour. Edit the initial stop without losing a custom bar's other stops.
        if key == "b:tab_badge_color" || key == "b:tab_badge_text_color" {
            let name = "p:" + key.dropFirst(2)
            let gradient = TGColourStops.gradient(look["color_stops"]?[name]) ?? []
            let target = TGSettingRow.colour(key: name, label: row.label, value: row.shown, fallback: "")
            return await saveColours(target, chosen.isEmpty ? [] : [chosen] + gradient.dropFirst())
        }
        if chosen.isEmpty, TGColourStops.supported(key) {
            return await saveColours(row, colourStops(row, fallback: "#000000").reset)
        }
        // The picker can stay open across saves. Its original row is a stale snapshot.
        let name = String(key.dropFirst(2))
        let value: String
        switch key.prefix(2) {
        case "p:": value = presentation[name]?.string ?? ""
        case "e:": value = look["effects"]?[name]?.string ?? ""
        default: value = text(name)
        }
        let colour = chosen.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        if !colour.isEmpty, colour.range(of: "^#[0-9a-f]{6}$", options: .regularExpression) == nil { return false }
        return colour == value.lowercased() ? true : await set(key, .string(colour))
    }

    /// What a button does.
    func act(_ key: String) async {
        if key.hasPrefix("a:menu_"), let surface = TGMenuSurface(rawValue: String(key.dropFirst(2))) {
            show(.actionsMenu(surface))
            return
        }
        switch key {
        case "a:reset_name": await save(.object(["app_display_name": .string("")]))
        case "a:split_sections": show(.splitSections)
        case "a:reset_panels": await saveLook(.object(["side_width": .number(0), "windows": .array([])]))
        case "a:reset_gestures":
            if await saveLook(TGGestureSetting.reset) {
                TGPeekFeedback.save(false)
                objectWillChange.send()
            }
        case "a:reset_presentation": await saveLook(.object(["presentation": .object([:])]))
        case "a:reset:appearance": reset("appearance")
        case "a:reset:customization": reset("customization")
        case "a:reset:all": reset("all")
        case "a:default_reaction": await reactions()
        case "a:chat_folders": show(.folders)
        case "a:tab_order": show(.tabOrder)
        case "a:list_header": show(.listHeader)
        case "a:news_settings": show(.newsSettings)
        case "a:check_notifications": await checkNotifications()
        case "a:notification_history": await history("notifications")
        case "a:download_history": await history("downloads")
        case "a:auto_save_clear": clearAutoSaveExceptions()
        case "a:telegram_notifications": store.notifications.telegram()
        case "a:clear_cache":
            guard let freed = await call({ try await api.clearCache() })?.string else { return }
            store.toast = t("Liberado: {size}").replacingOccurrences(of: "{size}", with: freed)
            TGHaptics.success()
            await refreshCache()
        case "a:reconnect": await store.chats.reconnect()
        case "a:restart": if await call({ try await api.restart() }) != nil { await store.synchronize() }
        case "a:quit": _ = await call { try await api.quit() }
        case "a:delete_all":
            ask(TGSettingQuestion(text: t("¿Borrar todos los datos? Se cerraran todas las sesiones de este dispositivo."), danger: true) {
                [weak self] in
                guard let self else { return }
                _ = await call { try await self.api.deleteAll() }
            })
        default:
            if await exceptionAct(key) { return }
            if await !lookAct(key) { await accountAct(key) }
        }
    }

    /// «Restablecer ajustes de apariencia» or «… todos los ajustes», after its question (app.js reset).
    private func reset(_ scope: String) {
        let question = t(scope == "all"
            ? "Se restablecerán todos los ajustes de esta app en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán."
            : "Se restablecerán los ajustes de esta sección en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.")
        ask(TGSettingQuestion(text: question, danger: true) { [weak self] in
            guard let self else { return }
            let before = text("language")
            guard let result = await call({ try await self.api.resetSettings(scope: .string(scope), account: self.owner) }), result.object != nil else { return }
            if scope == "appearance" || scope == "all" { TGChatListMenuStyle.telegraph.save() }
            if scope == "all" { TGPeekFeedback.save(false) }
            if result["settings"]?.object != nil { values = result["settings"]! }
            if result["appearance"]?.object != nil { look = result["appearance"]! }
            logoDraft = nil
            TGHaptics.success()
            await store.refreshLook()
            if text("language") != before {
                await store.relocalize()
                await refreshLanguages()
            }
        })
    }

    // MARK: «Default reaction» (chooseDefaultReaction)

    private func reactions() async {
        guard let data = await call({ try await api.defaultReactionChoices() }), data.object != nil else { return }
        func list(_ name: String) -> [String] { (data[name]?.array ?? []).map { tgText($0) } }
        show(.reaction(standard: list("standard"), custom: list("custom"), current: tgText(data["current"])))
    }

    /// A reaction chosen: saved here and, when Telegram takes it, there too.
    func react(_ value: String) async {
        dismiss()
        guard let result = await call({ try await api.setDefaultReaction(value: .string(value), account: owner) }), result.object != nil else { return }
        var merged = values.object ?? [:]
        merged["quick_reaction"] = .string(tgText(result["current"]))
        values = .object(merged)
        store.toast = result["synced"]?.bool == true ? t("Saved.") : t("Saved.") + " · " + t("This device")
        TGHaptics.success()
    }

    // MARK: «Comprobar notificaciones» (checkNotificationStatus)

    func checkNotifications() async {
        show(.status(nil))
        guard current() else { return }
        let status = try? await api.notificationStatus()
        guard current(), case .status = sheet else { return }
        if let status, status.object != nil {
            show(.status(statusLines(status)))
        } else {
            show(.status([TGStatusLine(text: t("No se pudo consultar el estado. Vuelve a intentarlo."), kind: "error")]))
        }
    }

    /// What the check says (checkNotificationStatus's text, its failure details and the permission).
    func statusLines(_ status: JSONValue) -> [TGStatusLine] {
        var lines: [TGStatusLine] = []
        let registered = status["registered_accounts"]?.int.map { Int($0) } ?? 0
        let connected = status["connected_accounts"]?.int.map { Int($0) } ?? 0
        let state = status["state"]?.string ?? ""
        let disabled = values["notifications"]?.bool == false || state == "disabled"
        let accepted = state == "registered" && registered > 0 && connected > 0 && registered >= connected
        let failed = !disabled && (state == "retrying" || state == "unavailable")
        let headline: String
        if disabled { headline = t("Las notificaciones están desactivadas en esta app.") }
        else if accepted { headline = t("Telegram ha aceptado el registro de {count} cuenta(s).").replacingOccurrences(of: "{count}", with: String(registered)) }
        else if state == "retrying" { headline = t("La activación de las notificaciones no se ha completado. La app volverá a intentarlo automáticamente.") }
        else if connected == 0 { headline = t("Conecta una cuenta para comprobar el registro de notificaciones.") }
        else if state == "unavailable" { headline = t("No se pudo completar la activación de las notificaciones.") }
        else { headline = t("Esperando a que se complete el registro de notificaciones.") }
        lines.append(TGStatusLine(text: headline))
        if failed {
            lines.append(TGStatusLine(text: t("Cuentas registradas en Telegram: {registered}. Cuentas conectadas: {connected}.")
                .replacingOccurrences(of: "{registered}", with: String(registered))
                .replacingOccurrences(of: "{connected}", with: String(connected)), kind: "muted"))
            lines += failureDetails(status["phase"]?.string ?? "", status["error"]?.string ?? "", status["provider"]?.string ?? "")
        }
        let warning = disabled ? "" : status["privacy_warning"]?.string ?? ""
        if !warning.isEmpty {
            lines.append(TGStatusLine(text: t("Pendiente de confirmar la privacidad de los avisos. La app volverá a intentarlo; esto no anula los registros que Telegram ya ha aceptado.")))
            lines += failureDetails("privacy", warning, "", kind: "muted")
        }
        let error = status["error"]?.string ?? ""
        var permission = status["permission"]?.string ?? ""
        if permission.isEmpty {
            permission = error == "permission_denied" ? "denied" : error == "permission_not_requested" ? "not_requested" : "unknown"
        }
        let said: String
        switch permission {
        case "denied": said = "Permiso denegado. Activa las notificaciones en Ajustes del sistema."
        case "not_requested": said = "Todavía no se ha concedido permiso para las notificaciones."
        case "granted": said = "Permiso de notificaciones concedido por el sistema."
        default: said = "Permiso del sistema: sin comprobar."
        }
        lines.append(TGStatusLine(text: t(said), kind: permission == "denied" ? "error" : "muted"))
        if status["provider"]?.string == "APNs", status["token_received"]?.bool == true {
            lines.append(TGStatusLine(text: t(status["sandbox"]?.bool == true ? "Entorno de Apple: desarrollo." : "Entorno de Apple: distribución."), kind: "muted"))
        }
        if accepted && !disabled && warning.isEmpty && permission != "denied" && permission != "not_requested" {
            lines.append(TGStatusLine(text: t("Si no aparecen avisos, revisa el permiso de notificaciones y los modos de concentración en Ajustes del sistema."), kind: "muted"))
        }
        return lines
    }

    /// The step that failed and why, from fixed codes only (notificationFailureDetails).
    private func failureDetails(_ phase: String, _ error: String, _ provider: String, kind: String = "error") -> [TGStatusLine] {
        let connection = "La conexión falló durante la solicitud."
        let app = "La app no pudo preparar o procesar la solicitud."
        let telegram = "Telegram devolvió un error al procesar la solicitud."
        let token = "Telegram rechazó el identificador de notificaciones del dispositivo."
        let missing = "Falta la configuración del proveedor de notificaciones de esta app en Telegram."
        let session = "Telegram no pudo validar la sesión de esta cuenta."
        let flood = "Telegram ha limitado temporalmente estas solicitudes."
        let causes: [String: String] = [
            "permission_denied": "El sistema no ha autorizado los avisos.",
            "permission_not_requested": "Falta solicitar el permiso de notificaciones.",
            "permission_query_failed": "No se pudo consultar el permiso de notificaciones del sistema.",
            "privacy_registration": "Telegram no confirmó los ajustes de privacidad de los avisos.",
            "registration_rejected": "Telegram no confirmó el registro de este dispositivo.",
            "registration_error": "La activación falló por un error no identificado.",
            "TimeoutError": "No se recibió a tiempo una respuesta a la solicitud.",
            "ConnectionError": connection, "ConnectionResetError": connection, "ConnectionAbortedError": connection,
            "BrokenPipeError": connection, "OSError": connection,
            "TypeError": app, "ValueError": app, "RuntimeError": app,
            "RPCError": telegram, "BadRequestError": telegram, "ServerError": telegram, "RpcCallFailError": telegram,
            "TokenInvalidError": token, "TokenEmptyError": token, "TokenTypeInvalidError": token, "TokenWasInvalidatedError": token,
            "TOKEN_EMPTY": token, "TOKEN_INVALID": token, "TOKEN_TYPE_INVALID": token, "TOKEN_WAS_INVALIDATED": token,
            "AppPushApiKeyMissingError": missing, "APP_PUSH_APIKEY_MISSING": missing,
            "AuthKeyUnregisteredError": session, "AuthKeyInvalidError": session, "AuthKeyDuplicatedError": session,
            "SessionRevokedError": session, "SessionExpiredError": session,
            "FloodWaitError": flood, "FloodPremiumWaitError": flood,
        ]
        let apple = error.range(of: "^APNs_-?\\d{1,10}$", options: .regularExpression) != nil
        let code: String? = apple || causes[error] != nil ? error : nil
        let phases: [String: String] = [
            "permission": "Paso: permiso de notificaciones del sistema.",
            "native": provider == "APNs" ? "Paso: registro del dispositivo con Apple." : "Paso: registro del dispositivo con el sistema.",
            "privacy": "Paso: privacidad de los avisos en Telegram.",
            "telegram": "Paso: registro con Telegram.",
        ]
        var fallback: String?
        if code?.hasPrefix("permission_") == true { fallback = "permission" }
        else if code == "privacy_registration" { fallback = "privacy" }
        else if apple { fallback = "native" }
        else if code != nil { fallback = "telegram" }
        let step = phases[phase] != nil ? phase : fallback
        var lines = [TGStatusLine(text: t(step.flatMap { phases[$0] } ?? "Paso: activación de las notificaciones."))]
        let cause = apple ? "Apple no pudo registrar el dispositivo para recibir avisos."
            : code.flatMap { causes[$0] } ?? "No hay un código de error disponible para esta comprobación."
        lines.append(TGStatusLine(text: t(cause), kind: kind))
        if let code { lines.append(TGStatusLine(text: t("Código: {code}.").replacingOccurrences(of: "{code}", with: code), kind: "muted")) }
        return lines
    }

    // MARK: both histories (historySheet, 3.5.1)

    /// The notification or the download history.
    func history(_ kind: String) async {
        busy = true
        let rows = await call {
            if kind == "downloads" { return try await api.downloadHistory(account: owner) }
            return try await api.notificationHistory(account: account.map { .string($0) })
        }
        busy = false
        guard let list = rows?.array else { return }
        show(.history(TGHistorySheet(kind: kind, rows: historyRows(kind, list))))
    }

    /// The rows as the sheet shows them: what happened, where from and when; or the file, its state, size and date.
    func historyRows(_ kind: String, _ rows: [JSONValue]) -> [TGHistoryRow] {
        let formatter = DateFormatter()
        formatter.locale = TGJoined.locale(store.language)
        formatter.dateStyle = .medium
        formatter.timeStyle = .short
        func date(_ value: JSONValue?) -> String { formatter.string(from: Date(timeIntervalSince1970: value?.double ?? 0)) }
        return rows.compactMap { row in
            guard row.object != nil else { return nil }
            let key = row["id"]?.int
            if kind == "downloads" {
                let states = ["ready": "Descarga completada", "failed": "Descarga fallida", "cancelled": "Descarga cancelada"]
                let state = row["state"]?.string ?? ""
                let total = row["total"]?.int ?? 0
                let name = row["name"]?.string ?? ""
                let line = [states[state].map(t) ?? state, total > 0 ? ByteCountFormatter.string(fromByteCount: total, countStyle: .file) : "",
                            date(row["stamp"])].filter { !$0.isEmpty }.joined(separator: " · ")
                let peer = row["peer"]?.int ?? 0
                let messageID = row["message_id"]?.int ?? 0
                var entry = TGHistoryRow(key: key, title: name.isEmpty ? t("File") : name, line: line, peer: peer,
                                         messageID: messageID, available: row["available"]?.bool ?? false,
                                         located: row["located"]?.bool ?? false, saved: row["saved"]?.string ?? "")
                // 4.1: the chat it came from and what the file is.
                entry.content = store.chats.chat(peer)?.name ?? ""
                let kind = Self.fileKind(name)
                entry.symbol = kind.symbol
                if kind.visual, peer != 0, messageID > 0, store.inlineMedia, !store.locked,
                   let account, account == store.account {
                    entry.thumbnail = api.bound(to: account).resource("/media", ["peer": String(peer), "id": String(messageID), "thumb": "1"])
                }
                return entry
            }
            let phases = ["received": "Received", "duplicate": "Duplicate suppressed", "suppressed": "Not shown",
                          "in_app": "Shown in app", "submitted": "Submitted to system", "failed": "Delivery failed"]
            let phase = row["phase"]?.string ?? ""
            let what = (phases[phase].map(t) ?? phase) + " · " + (row["source"]?.string ?? "")
            // 4.1: a notification shown keeps «chat: message»; the entry leads with who wrote and what.
            let content = row["content"]?.string ?? ""
            guard !content.isEmpty else {
                return TGHistoryRow(key: key, title: what, line: date(row["stamp"]))
            }
            let parts = content.split(separator: ":", maxSplits: 1).map { $0.trimmingCharacters(in: .whitespaces) }
            var entry = TGHistoryRow(key: key, title: parts.count == 2 && !parts[0].isEmpty ? parts[0] : what,
                                     line: [what, date(row["stamp"])].joined(separator: " · "))
            entry.content = parts.count == 2 && !parts[0].isEmpty ? parts[1] : content
            entry.symbol = "bell"
            return entry
        }
    }

    /// What kind of file a downloaded name is: its symbol, and whether it has a picture to show.
    static func fileKind(_ name: String) -> (symbol: String, visual: Bool) {
        switch (name as NSString).pathExtension.lowercased() {
        case "jpg", "jpeg", "png", "heic", "heif", "webp", "gif", "bmp", "tif", "tiff": ("photo", true)
        case "mp4", "mov", "m4v", "webm", "mkv", "avi", "3gp": ("film", true)
        case "mp3", "m4a", "ogg", "oga", "opus", "wav", "flac", "aac": ("music.note", false)
        case "zip", "rar", "7z", "tar", "gz", "xz": ("archivebox", false)
        case "pdf": ("doc.richtext", false)
        case "apk", "ipa": ("shippingbox", false)
        default: ("doc", false)
        }
    }

    /// «Select» / «Cancel»: choosing entries to delete together.
    func selecting(_ on: Bool) {
        guard case .history(var history) = sheet else { return }
        history.selecting = on
        history.chosen = []
        show(.history(history))
    }

    func choose(_ id: Int64) {
        guard case .history(var history) = sheet else { return }
        if history.chosen.contains(id) { history.chosen.remove(id) } else { history.chosen.insert(id) }
        show(.history(history))
    }

    /// Deletes `ids` (one entry or the chosen ones) and shows the history again.
    func delete(_ kind: String, _ ids: [Int64]) async {
        guard !ids.isEmpty else { return }
        let list = JSONValue.array(ids.map { .number(Double($0)) })
        guard await call({
            if kind == "downloads" { return try await api.downloadHistoryDelete(rows: list, account: owner) }
            return try await api.notificationHistoryDelete(ids: list, account: account.map { .string($0) })
        }) != nil else { return }
        await history(kind)
    }

    /// «Delete» of «Delete by period»: first its question. `from` and `to` are days (yyyy-MM-dd) of the device;
    /// false when one of them is not a day.
    func askDeletePeriod(_ kind: String, _ period: String, from: String = "", to: String = "") -> Bool {
        var range: (Double, Double)?
        if period == "range" {
            guard let days = dayRange(from, to) else { return false }
            range = days
        }
        ask(TGSettingQuestion(text: t("Delete the entries of this period? Saved files are kept."), danger: true) { [weak self] in
            await self?.deletePeriod(kind, period, range)
        })
        return true
    }

    /// Two whole days of the device (both included, either order): from the first's midnight to the instant before
    /// the midnight after the last. Nil when one is not a day; an empty one is today.
    func dayRange(_ from: String, _ to: String) -> (Double, Double)? {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.dateFormat = "yyyy-MM-dd"
        formatter.isLenient = false
        let today = formatter.string(from: Date())
        var days: [Date] = []
        for text in [from, to] {
            let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
            guard let day = formatter.date(from: trimmed.isEmpty ? today : trimmed) else { return nil }
            days.append(day)
        }
        days.sort()
        guard let after = Calendar.current.date(byAdding: .day, value: 1, to: days[1]) else { return nil }
        return (days[0].timeIntervalSince1970, after.timeIntervalSince1970 - 0.001)
    }

    /// «Delete by period»: a preset, or `range` (seconds) for «Between two dates».
    func deletePeriod(_ kind: String, _ period: String, _ range: (Double, Double)? = nil) async {
        let chosen: JSONValue? = range == nil ? .string(period) : nil
        let start: JSONValue? = range.map { .number($0.0) }
        let end: JSONValue? = range.map { .number($0.1) }
        guard await call({
            if kind == "downloads" { return try await api.downloadHistoryDeleteRange(account: owner, period: chosen, start: start, end: end) }
            return try await api.notificationHistoryDeleteRange(account: account.map { .string($0) }, period: chosen, start: start, end: end)
        }) != nil else { return }
        await history(kind)
    }

    /// «Clear history», after its question.
    func askClear(_ kind: String) {
        ask(TGSettingQuestion(text: t("Delete the whole history?"), danger: true) { [weak self] in
            guard let self else { return }
            guard await call({
                if kind == "downloads" { return try await self.api.downloadHistoryClear(account: self.owner) }
                return try await self.api.notificationHistoryClear(account: self.account.map { .string($0) })
            }) != nil else { return }
            await history(kind)
        })
    }

    func askPeriod(_ kind: String) { show(.period(kind)) }

    /// «Ir a la descarga» (goToDownload): its choices.
    func goToDownload(_ row: TGHistoryRow) { show(.download(row)) }

    /// «Abrir la app Archivos» / «Abrir la copia guardada»: false when the copy is gone.
    @discardableResult
    func locate(_ row: TGHistoryRow) async -> Bool {
        guard let key = row.key else { return false }
        let opened = (try? await api.downloadHistoryLocate(row: .number(Double(key)), account: owner))?["opened"]?.bool == true
        if !opened, current() { store.toast = t("La copia guardada ya no está disponible.") }
        return opened
    }

    /// «Ir a la descarga»'s choices that apply to `row`, in goToDownload's order.
    func downloadChoices(_ row: TGHistoryRow) -> [(String, String)] {
        var choices: [(String, String)] = []
        if row.located {
            choices.append(("locate", t(row.saved == "save_gallery" ? (platform == "iOS" ? "Abrir Fotos" : "Abrir en la galería")
                                        : (platform == "iOS" ? "Abrir la app Archivos" : "Abrir la copia guardada"))))
        }
        if row.available { choices.append(("manage", t("Gestionar en Descargas"))) }
        choices.append(("message", t("Ir al mensaje")))
        if !row.available { choices.append(("again", t("Descargar de nuevo"))) }
        return choices
    }

    /// One of `downloadChoices`. «Ir al mensaje» answers the chat to open (the caller opens its screen and
    /// `TGConversation.jumpWhenOpen` brings the message into view); the rest happen here.
    func download(_ row: TGHistoryRow, _ choice: String) async -> TGChat? {
        dismiss()
        guard let peer = row.peer else { return nil }
        switch choice {
        case "locate": await locate(row)
        case "manage": store.downloads.show()
        case "again":
            guard let id = row.messageID else { return nil }
            let named = !row.title.isEmpty && row.title != t("File")
            guard await call({
                try await api.downloadStart(peer: .number(Double(peer)), id: .number(Double(id)), account: owner,
                                            name: named ? .string(row.title) : nil)
            }) != nil else { return nil }
            store.downloads.show()
        case "message": return store.chats.chat(peer) ?? TGChat(id: peer, name: "…")
        default: break
        }
        return nil
    }
}

/// A ringtone saved in the account (api_ringtones).
public struct TGRingtone: Hashable, Sendable {
    let id: String
    let title: String
}

/// Telegram's notification settings of a kind of chat or of one chat (notification_settings.read_settings).
public struct TGNotifySettings: Hashable, Sendable {
    static let forever: Int64 = 2147483647

    var showPreviews = true
    var silent = false
    var storiesMuted = false
    var storiesHideSender = false
    /// Seconds since 1970; nil when not muted, `forever` for ever.
    var muteUntil: Int64?
    var sound: String?
    var storiesSound: String?

    init() {}

    init(_ value: JSONValue?) {
        showPreviews = value?["show_previews"]?.bool ?? true
        silent = value?["silent"]?.bool ?? false
        storiesMuted = value?["stories_muted"]?.bool ?? false
        storiesHideSender = value?["stories_hide_sender"]?.bool ?? false
        muteUntil = value?["mute_until"]?.int
        sound = value?["sound"]?.string
        storiesSound = value?["stories_sound"]?.string
    }
}

/// Telegram's reaction notifications (notification_settings.read_reactions).
public struct TGReactionNotify: Hashable, Sendable {
    var messages = "off"
    var stories = "off"
    var pollVotes = "off"
    var showPreviews = true
    var sound: String?

    init(_ value: JSONValue?) {
        messages = value?["messages"]?.string ?? "off"
        stories = value?["stories"]?.string ?? "off"
        pollVotes = value?["poll_votes"]?.string ?? "off"
        showPreviews = value?["show_previews"]?.bool ?? true
        sound = value?["sound"]?.string
    }
}

/// Whose notification settings a form changes: a kind of chat (private, groups or channels) or one chat.
public enum TGNotifyTarget: Hashable, Sendable {
    case kind(String)
    case chat(Int64)

    var json: JSONValue {
        switch self {
        case .kind(let kind): .string(kind)
        case .chat(let id): .number(Double(id))
        }
    }
}

/// A chat with its own notification settings («Exceptions»).
public struct TGNotifyChat: Identifiable, Hashable, Sendable {
    public let id: Int64
    let name: String
    /// 4.3 (punto 21): private, groups or channels, and whether it is muted now.
    var kind = ""
    var muted = false
}

/// The form of a kind of chat or of one chat.
public struct TGNotifyForm: Hashable, Sendable {
    let title: String
    let target: TGNotifyTarget
    let current: TGNotifySettings
    let ringtones: [TGRingtone]
}

/// «Reactions» and «Contact joined Telegram».
public struct TGNotifyReactions: Hashable, Sendable {
    let current: TGReactionNotify
    let contacts: Bool
    let ringtones: [TGRingtone]
}

/// The sheet of Telegram's notification settings.
public enum TGNotifySheet: Identifiable {
    /// «Telegram settings (synchronized)»: private chats, groups, channels, exceptions, reactions and reset.
    case menu
    case tones
    case exceptions([TGNotifyChat])
    case form(TGNotifyForm)
    case reactions(TGNotifyReactions)
    /// 4.3 (punto 21): «Add exception», a chat to give its own settings.
    case pick([TGNotifyChat])

    public var id: String {
        switch self {
        case .menu: "menu"
        case .tones: "tones"
        case .pick: "pick"
        case .exceptions: "exceptions"
        case .form(let form): "form-" + String(describing: form.target)
        case .reactions: "reactions"
        }
    }
}

/// Telegram's notification settings (app.js telegramNotifications, notificationForm, reactionNotifications and
/// chatNotifications): Settings opens them, and each chat's from its menu and its profile.
@available(iOS 17.0, *)
@MainActor
public final class TGNotifications: ObservableObject {
    unowned let store: TGStore

    @Published public var sheet: TGNotifySheet?
    @Published public var question: TGSettingQuestion?
    /// The account the sheet belongs to.
    private var account: String?
    private var saving = false
    private var steps = TGSheetSteps()

    init(store: TGStore) {
        self.store = store
    }

    private var api: TGClient { store.client }
    private func t(_ key: String) -> String { store.t(key) }
    private func current(_ owner: String?) -> Bool { store.account == owner && !store.locked }

    func dismiss() { sheet = nil }

    /// Another sheet waits for this one to go; the same one changes in place.
    private func show(_ new: TGNotifySheet, _ owner: String?) {
        account = owner
        if let shown = sheet, shown.id == new.id {
            sheet = new
        } else if sheet != nil || steps.closing {
            wait { [weak self] in self?.sheet = new }
        } else {
            sheet = new
        }
    }

    private func wait(_ work: @escaping () -> Void) {
        steps.wait(work)
        if sheet != nil {
            steps.closing = true
            sheet = nil
        }
    }

    /// The sheet went: what was waiting for it comes now.
    func sheetGone() {
        while let work = steps.next() {
            work()
            if sheet != nil { break }
        }
    }

    /// A choice of a sheet: it goes, then `work` starts.
    func then(_ work: @escaping @MainActor () async -> Void) {
        if sheet == nil && !steps.closing {
            Task { await work() }
            return
        }
        wait { Task { await work() } }
    }

    /// The account the sheet belongs to went: it goes too.
    func follow() {
        guard sheet != nil || question != nil, !current(account) else { return }
        steps.clear()
        sheet = nil
        question = nil
    }

    private func call(_ owner: String?, _ work: () async throws -> JSONValue) async -> JSONValue? {
        guard current(owner) else { return nil }
        do {
            let result = try await work()
            guard current(owner) else { return .none }
            return result
        } catch {
            if error is CancellationError { return nil }
            if current(owner) {
                store.toast = store.failureText(error) ?? store.toast
                TGHaptics.error()
            }
            return nil
        }
    }

    private func ringtones() async -> [TGRingtone] {
        guard let items = try? await api.ringtones().array else { return [] }
        return items.compactMap { item in item.object == nil ? nil : TGRingtone(id: tgText(item["id"]), title: item["title"]?.string ?? "") }
    }

    /// «Telegram settings (synchronized)».
    func telegram() { show(.menu, store.account) }
    func tones() { show(.tones, store.account) }

    /// Private chats, groups or channels.
    func kind(_ target: String, title: String) async {
        let owner = store.account
        guard let all = await call(owner, { try await api.notifyPreferences() }), all.object != nil else { return }
        let sounds = await ringtones()
        if current(owner) {
            show(.form(TGNotifyForm(title: title, target: .kind(target), current: TGNotifySettings(all[target]), ringtones: sounds)), owner)
        }
    }

    /// «Notifications» of one chat (chatNotifications).
    func chat(_ peer: Int64, name: String) async {
        let owner = store.account
        guard let settings = await call(owner, { try await api.notifyPreferences(peer: .number(Double(peer))) }) else { return }
        let sounds = await ringtones()
        if current(owner) {
            show(.form(TGNotifyForm(title: name, target: .chat(peer), current: TGNotifySettings(settings), ringtones: sounds)), owner)
        }
    }

    /// «Exceptions»: the chats with their own settings, «Add exception» and «Delete all exceptions» (4.3, punto 21).
    func exceptions() async {
        let owner = store.account
        guard let items = await call(owner, { try await api.notifyExceptions() })?.array else { return }
        let chats = items.compactMap { item -> TGNotifyChat? in
            guard item.object != nil, let id = item["id"]?.int else { return nil }
            return TGNotifyChat(id: id, name: item["name"]?.string ?? "", kind: item["kind"]?.string ?? "",
                                muted: item["muted"]?.bool ?? false)
        }
        if current(owner) { show(.exceptions(chats), owner) }
    }

    /// «Add exception»: a chat without its own settings yet; its form saves them on Telegram's server.
    func addException(_ taken: [TGNotifyChat]) {
        let owner = store.account
        let skip = Set(taken.map(\.id))
        let chats = store.chats.chats.filter { !skip.contains($0.id) }
        show(.pick(chats.map { TGNotifyChat(id: $0.id, name: $0.name) }), owner)
    }

    /// «Remove» of a chat's form: Telegram's defaults for it again.
    func removeException(_ peer: Int64) {
        let owner = account
        then { [weak self] in
            guard let self else { return }
            if await call(owner, { try await self.api.removeNotifyException(peer: .number(Double(peer)), account: owner.map { .string($0) } ?? .null) }) != nil {
                store.toast = t("Saved.")
                TGHaptics.success()
            }
        }
    }

    /// «Delete all exceptions», after its question.
    func askClearExceptions() {
        let owner = account
        let question = TGSettingQuestion(text: t("Delete all exceptions?"), danger: true) { [weak self] in
            guard let self else { return }
            if await call(owner, { try await self.api.clearNotifyExceptions(account: owner.map { .string($0) } ?? .null) }) != nil {
                store.toast = t("Saved.")
                TGHaptics.success()
            }
        }
        if sheet != nil || steps.closing {
            wait { [weak self] in self?.question = question }
        } else {
            self.question = question
        }
    }

    /// «Reactions» and «Contact joined Telegram».
    func reactions() async {
        let owner = store.account
        guard let data = await call(owner, { try await api.notifyReactionsAndContacts() }), data.object != nil else { return }
        let sounds = await ringtones()
        if current(owner) {
            show(.reactions(TGNotifyReactions(current: TGReactionNotify(data["reactions"]), contacts: data["contacts_joining"]?.bool ?? false,
                                              ringtones: sounds)), owner)
        }
    }

    /// «Reset all notifications», after its question.
    func askReset() {
        let owner = store.account
        account = owner
        let question = TGSettingQuestion(text: t("Reset every notification setting, exceptions included, to Telegram’s defaults?"), danger: true) {
            [weak self] in
            guard let self else { return }
            if await call(owner, { try await self.api.notifyReset(account: owner.map { .string($0) } ?? .null) }) != nil {
                store.toast = t("Saved.")
                TGHaptics.success()
            }
        }
        if sheet != nil || steps.closing {
            wait { [weak self] in self?.question = question }
        } else {
            self.question = question
        }
    }

    /// The choices of «Mute until»: the current state first, then the durations, «Forever» and «Date».
    func muteChoices(_ current: TGNotifySettings, now: Int64 = Int64(Date().timeIntervalSince1970)) -> [TGSettingOption] {
        let keep: String
        if let until = current.muteUntil, until >= TGNotifySettings.forever { keep = t("Forever") }
        else if let until = current.muteUntil, until > now {
            let formatter = DateFormatter()
            formatter.locale = TGJoined.locale(store.language)
            formatter.dateStyle = .medium
            formatter.timeStyle = .short
            keep = formatter.string(from: Date(timeIntervalSince1970: Double(until)))
        } else { keep = t("Settings") }
        return [TGSettingOption(value: "keep", label: keep), TGSettingOption(value: "0", label: t("Activar sonido")),
                TGSettingOption(value: "3600", label: t("For 1 hour")), TGSettingOption(value: "86400", label: t("For 1 day")),
                TGSettingOption(value: "604800", label: t("For 7 days")), TGSettingOption(value: "forever", label: t("Forever")),
                TGSettingOption(value: "date", label: t("Date"))]
    }

    /// A sound's choices: as it is now, the default, off and the account's ringtones (notificationSound).
    func soundChoices(_ current: String?, _ ringtones: [TGRingtone]) -> [TGSettingOption] {
        let now: String
        if let named = ringtones.first(where: { $0.id == current }) { now = "♪ " + named.title }
        else {
            switch current {
            case "none": now = t("Off")
            case "default": now = t("Default")
            case "custom": now = t("Custom")
            default: now = t("Settings")
            }
        }
        var choices = [TGSettingOption(value: "", label: now)]
        if current != "default" { choices.append(TGSettingOption(value: "default", label: t("Default"))) }
        if current != "none" { choices.append(TGSettingOption(value: "none", label: t("Off"))) }
        return choices + ringtones.filter { $0.id != current }.map { TGSettingOption(value: $0.id, label: "♪ " + $0.title) }
    }

    /// «Guardar» of a form: only what changed; `mute` is a choice of `muteChoices` (`date` for «Date», in seconds).
    /// False (the form stays) when the date is not in the future or Telegram refused it.
    func save(_ form: TGNotifyForm, flags: [String: Bool], sound: String, storiesSound: String, mute: String, date: Int64? = nil,
              now: Int64 = Int64(Date().timeIntervalSince1970)) async -> Bool {
        guard !saving else { return false }
        let owner = account
        let before = ["show_previews": form.current.showPreviews, "silent": form.current.silent,
                      "stories_muted": form.current.storiesMuted, "stories_hide_sender": form.current.storiesHideSender]
        var changes: [String: JSONValue] = [:]
        for (key, on) in flags where before[key] != nil && before[key] != on { changes[key] = .bool(on) }
        if !sound.isEmpty { changes["sound"] = .string(sound) }
        if !storiesSound.isEmpty { changes["stories_sound"] = .string(storiesSound) }
        switch mute {
        case "keep": break
        case "forever": changes["mute_until"] = .number(Double(TGNotifySettings.forever))
        case "date":
            guard let date, date > now, date <= TGNotifySettings.forever else {
                store.toast = t("Invalid date")
                TGHaptics.error()
                return false
            }
            changes["mute_until"] = .number(Double(date))
        default:
            let seconds = Int64(mute) ?? 0
            changes["mute_until"] = .number(Double(seconds > 0 ? now + seconds : 0))
        }
        if changes.isEmpty { return true }
        saving = true
        defer { saving = false }
        guard await call(owner, {
            try await api.saveNotifyPreferences(target: form.target.json, changes: .object(changes), account: owner.map { .string($0) } ?? .null)
        }) != nil else { return false }
        TGHaptics.success()
        if case .chat = form.target, changes["mute_until"] != nil { await store.chats.refresh() }
        return true
    }

    /// «Guardar» of «Reactions»: the reactions that changed, then «Contact joined Telegram» if it changed.
    func saveReactions(_ form: TGNotifyReactions, scopes: [String: String], preview: Bool, sound: String, contacts: Bool) async -> Bool {
        guard !saving else { return false }
        let owner = account
        let before = ["messages": form.current.messages, "stories": form.current.stories, "poll_votes": form.current.pollVotes]
        var changes: [String: JSONValue] = [:]
        for (key, value) in scopes where before[key] != nil && before[key] != value { changes[key] = .string(value) }
        if preview != form.current.showPreviews { changes["show_previews"] = .bool(preview) }
        if !sound.isEmpty { changes["sound"] = .string(sound) }
        saving = true
        defer { saving = false }
        let who: JSONValue = owner.map { .string($0) } ?? .null
        if !changes.isEmpty, await call(owner, { try await api.saveNotifyReactions(changes: .object(changes), account: who) }) == nil { return false }
        if contacts != form.contacts, await call(owner, { try await api.saveNotifyContacts(enabled: .bool(contacts), account: who) }) == nil { return false }
        TGHaptics.success()
        return true
    }
}


/// 5.1: what waits for a sheet to finish going, in order. `closing` is true from the moment the model hides its
/// sheet until the sheet says it went (or a second later, if the screen that showed it went away first and that
/// never comes: then the old queue is dropped rather than run at some later, unrelated sheet).
@MainActor struct TGSheetSteps {
    private var queue: [() -> Void] = []
    private var since: Date?

    var closing: Bool {
        get { since.map { Date().timeIntervalSince($0) < 1 } ?? false }
        set { since = newValue ? Date() : nil }
    }

    mutating func wait(_ work: @escaping () -> Void) {
        if since != nil && !closing { queue.removeAll() }
        queue.append(work)
    }

    mutating func next() -> (() -> Void)? {
        since = nil
        return queue.isEmpty ? nil : queue.removeFirst()
    }

    mutating func clear() {
        queue.removeAll()
        since = nil
    }
}
