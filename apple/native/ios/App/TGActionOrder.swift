// Stable, untranslated identifiers shared with presentation.py. Menus still own
// their actions and permissions. This layer can only move or omit existing rows.
import SwiftUI

public enum TGMenuSurface: String, Sendable, CaseIterable {
    case chat = "menu_chat", message = "menu_message"
    case chatSelection = "menu_chat_selection", messageSelection = "menu_message_selection"
    case chats = "menu_chats", conversation = "menu_conversation"
    case news = "menu_news", contactSelection = "menu_contact_selection"

    var featuredKey: String? {
        switch self {
        case .message: "menu_top_message"
        case .news: "menu_top_news"
        default: nil
        }
    }

    var defaultFeatured: [String] {
        switch self {
        case .message: ["reply", "copy", "forward"]
        case .news: ["more", "less"]
        default: []
        }
    }

    static let tools = ["call", "video", "conference", "group_call", "notifications", "start_secret",
                        "secret_key", "export", "new_window", "wallpaper"]
    static let saved = ["as_messages", "as_chats", "search_tags", "search"]
    static let cloud = ["calendar", "identity", "shortcuts", "tags", "admin", "invites", "moderation", "protect", "stats", "tools"]
    /// The order of potential rows. Availability is evaluated by the original menu at opening time.
    func items(modern: Bool) -> [String] {
        switch self {
        case .chat:
            let head = modern ? ["select", "folder", "tv", "tv_disconnect", "open", "preview", "scheduled"]
                              : ["select", "preview", "scheduled", "folder", "tv", "tv_disconnect"]
            return head + ["read", "pin", "mute", "archive", "move_up", "move_down"] + Self.tools + ["clear", "delete"]
        case .news: return ["more", "less", "share", "tv", "open"]
        case .contactSelection: return modern ? ["select_all", "new_group", "share"] : ["select_all", "share", "new_group", "profile"]
        case .message: return Self.messageLabels.map(\.0)
        case .chats:
            return ["new_chat", "contacts", "new_group", "new_channel", "archive", "show_archive", "show_tabs",
                    "windows", "news", "calls", "stories", "downloads", "saved"]
                + (modern ? ["reconnect", "edit"] : ["edit", "reconnect"]) + ["settings", "designs"]
        case .conversation:
            let middle = modern ? ["folder", "tv", "tv_disconnect"] + Self.cloud + ["scheduled"]
                                : ["profile"] + Self.cloud + ["pin", "scheduled", "folder", "tv_disconnect", "tv"]
            return Self.saved + middle + ["discussion"] + Self.tools + ["translate", "clear", "delete"]
        case .chatSelection:
            return ["select_all", "archive", "unarchive", "mute", "unmute", "read", "unread", "pin", "unpin", "folder", "delete"]
        case .messageSelection:
            return ["select_all", "copy", "forward", "save_messages", "delete"] + (modern ? [] : ["delete_everyone"])
        }
    }

    /// The keys are matched before localisation. Two bookmark actions and
    /// three different selection actions must never share an identity.
    static let messageLabels = [
        ("reply", "Responder"), ("reply_photo", "Reply to photo"), ("quote", "Quote selection"),
        ("copy", "Copy text"), ("select_text", "Select text"), ("translate", "Translation"),
        ("summarize", "Summarize with Telegram AI"), ("transcribe", "Transcribe audio"),
        ("gif", "Saved GIFs"), ("tags", "Member tags"), ("saved_tags", "Edit tags"), ("edit", "Editar"),
        ("tone", "Save for notifications"), ("profile_music", "Add to profile"), ("sticker", "Create sticker"),
        ("open", "Open"), ("save", "Save"), ("share", "Share"), ("open_link", "Open link"), ("copy_link", "Copy link"),
        ("forward", "Reenviar"), ("save_messages", "Save to Saved Messages"), ("pin", "Fijar"),
        ("report", "Denunciar mensaje"), ("react", "Reactions"), ("delete", "Eliminar"),
        ("delete_everyone", "Eliminar para todos"), ("select", "Select"), ("select_album", "Select {count} items"), ("pack", "View pack")
    ]
    static let featuredSymbols = [
        "reply": "arrowshape.turn.up.left", "reply_photo": "photo", "quote": "text.quote", "copy": "doc.on.doc",
        "select_text": "selection.pin.in.out", "translate": "translate", "summarize": "text.redaction", "transcribe": "waveform",
        "gif": "bookmark", "tags": "person.text.rectangle", "saved_tags": "tag", "edit": "pencil", "tone": "bell.badge",
        "profile_music": "music.note.list", "sticker": "sticker", "open": "arrow.up.forward.app",
        "save": "square.and.arrow.down", "share": "square.and.arrow.up", "open_link": "safari", "copy_link": "link",
        "forward": "arrowshape.turn.up.right", "save_messages": "bookmark", "pin": "pin", "report": "exclamationmark.bubble",
        "react": "face.smiling", "delete": "trash", "delete_everyone": "trash.fill", "select": "checkmark.circle",
        "select_album": "rectangle.stack.badge.checkmark", "pack": "square.grid.2x2", "more": "hand.thumbsup",
        "less": "hand.thumbsdown", "tv": "appletv"
    ]
    private static let messageKeys = Dictionary(uniqueKeysWithValues: messageLabels.map { ($0.1, $0.0) })
    static func messageID(_ key: String) -> String? { key == "Desfijar" ? "pin" : messageKeys[key] }

    static let labels: [String: String] = [
        "folder": "Add to folder", "tv": "Mostrar en Apple TV", "tv_disconnect": "Desconectar Apple TV",
        "preview": "Preview", "scheduled": "Scheduled messages", "read": "Marcar como leido",
        "unread": "Marcar como no leido", "mute": "Silenciar", "unmute": "Activar sonido",
        "archive": "Archivar", "unarchive": "Desarchivar", "unpin": "Desfijar",
        "move_up": "Move pin up", "move_down": "Move pin down", "call": "Call", "video": "Video call",
        "conference": "Conference call", "group_call": "Group call", "notifications": "Notifications",
        "start_secret": "Iniciar chat secreto", "secret_key": "Clave de cifrado y autodestrucción",
        "export": "Exportar chat", "new_window": "Open chat in new window", "wallpaper": "Chat background",
        "clear": "Clear history", "new_chat": "Nuevo chat", "contacts": "Contactos", "new_group": "Nuevo grupo",
        "new_channel": "New channel", "show_archive": "Show archived chats", "show_tabs": "Show hidden tabs",
        "windows": "Windows", "news": "Noticias", "calls": "Calls", "stories": "Stories", "downloads": "Descargas",
        "saved": "Saved Messages", "reconnect": "Reconnect", "settings": "Ajustes", "designs": "Diseños",
        "as_messages": "View as Messages", "as_chats": "View as Chats", "search_tags": "Search by tags",
        "search": "Buscar en el chat", "profile": "Profile", "discussion": "Debate vinculado", "select_all": "Select all"
    ]

    func label(_ id: String, modern: Bool) -> String {
        switch (self, id) {
        case (.contactSelection, "new_group"): return "Nuevo grupo con seleccionados"
        case (.contactSelection, "share"): return "Share contact"
        case (.contactSelection, "profile"): return "Contact card"
        case (.news, "more"): return "More like this"
        case (.news, "less"): return "Less like this"
        case (.news, "open"): return "Abrir publicación"
        case (.chat, "open"): return "Abrir chat"
        case (.chat, "read"): return "Marcar como leído o no leído"
        case (.chat, "archive"): return "Archivar o desarchivar"
        case (.chat, "delete"), (.chatSelection, "delete"), (.conversation, "delete"): return "Delete chat"
        case (.chats, "archive"): return "Archivados"
        case (.conversation, "pin"): return "Pinned messages"
        case (.conversation, "translate"): return "Automatic translation (Premium)"
        case (.messageSelection, "forward"): return "Forward message"
        case (.messageSelection, "delete") where !modern: return "Delete for me"
        case (.messageSelection, "delete_everyone"): return "Delete for everyone"
        default: return Self.labels[id] ?? Self.messageLabels.first { $0.0 == id }?.1 ?? id
        }
    }
}

/// Keep foreign and newer commands in their original slots when editing on
/// another client. Never turn arbitrary input into a new executable command.
struct TGMenuOrder: Equatable, Sendable {
    private let original: [String]
    private let known: Set<String>
    private let saved: [String]
    var order: [String]
    private(set) var hidden: Set<String>
    var custom: Bool { !hidden.isEmpty || order != original }

    // Accessibility may ask every visible chat for its commands during scrolling.
    // Share only the immutable default order. Row permissions are evaluated live.
    private static let classicChat = TGMenuOrder("", items: TGMenuSurface.chat.items(modern: false))
    private static let modernChat = TGMenuOrder("", items: TGMenuSurface.chat.items(modern: true))

    static func layout(_ surface: TGMenuSurface, modern: Bool, csv: String?) -> Self {
        if surface == .chat, csv?.isEmpty != false { return modern ? modernChat : classicChat }
        return Self(csv ?? "", items: surface.items(modern: modern))
    }

    init(_ csv: String, items: [String]) {
        original = items
        let available = Set(items)
        known = available
        var tokens = [String](), active = [String](), seen = Set<String>(), off = Set<String>()
        for part in csv.split(separator: ",") {
            let id = String(part.dropFirst(part.first == "-" ? 1 : 0))
            guard (1...48).contains(id.utf8.count), let first = id.utf8.first, (97...122).contains(first),
                  id.utf8.allSatisfy({ (97...122).contains($0) || (48...57).contains($0) || $0 == 95 }),
                  seen.insert(id).inserted else { continue }
            tokens.append(String(part))
            guard available.contains(id) else { continue }
            active.append(id)
            if part.first == "-", id != "settings" { off.insert(id) }
        }
        saved = tokens
        order = active + items.filter { !seen.contains($0) }
        hidden = off
    }

    var visible: [String] { hidden.isEmpty ? order : order.filter { !hidden.contains($0) } }

    mutating func toggle(_ id: String) {
        guard known.contains(id), id != "settings" else { return }
        if !hidden.insert(id).inserted { hidden.remove(id) }
    }

    mutating func reset() { order = original; hidden = [] }

    /// A reset removes this editor's preferences only. An untouched foreign
    /// entry (including its visibility) is still available on its own client.
    var csv: String {
        let edits = custom ? order.map { hidden.contains($0) ? "-" + $0 : $0 } : []
        return Self.merge(edits, into: saved, known: known).joined(separator: ",")
    }

    static func merge(_ edits: [String], into saved: [String], known: Set<String>) -> [String] {
        var edited = edits.makeIterator()
        var result = [String]()
        for token in saved {
            let id = token.hasPrefix("-") ? String(token.dropFirst()) : token
            if !known.contains(id) { result.append(token) }
            else if let value = edited.next() { result.append(value) }
        }
        while let value = edited.next() { result.append(value) }
        return result
    }

    /// This also handles commands introduced after the menu was saved. Filter
    /// first, so an unavailable action can never be restored by a preference.
    func apply<T>(_ items: [T], id: (T) -> String?) -> [T] {
        guard custom else { return items }
        let ranks = Dictionary(uniqueKeysWithValues: order.enumerated().map { ($0.element, $0.offset) })
        let available = items.enumerated().filter { !hidden.contains(id($0.element) ?? "") }
        return available.sorted {
            let a = ranks[id($0.element) ?? ""] ?? .max, b = ranks[id($1.element) ?? ""] ?? .max
            return a == b ? $0.offset < $1.offset : a < b
        }.map(\.element)
    }
}

/// The first three medium commands retain their labels. Four use Apple's
/// compact icon-only layout. Unavailable commands never leave empty slots.
struct TGFeaturedActions: Equatable, Sendable {
    static let limit = 4
    private let defaults: [String]
    private let defaultEnabled: Bool
    private let available: Set<String>
    private let saved: [String]
    var enabled: Bool
    var items: [String]
    private(set) var automatic: Bool

    init(_ csv: String, surface: TGMenuSurface, modern: Bool) {
        let known = Set(surface.items(modern: modern))
        let tokens = csv.dropFirst(csv.first == "!" ? 1 : 0).split(separator: ",").map(String.init)
        var seen = Set<String>()
        let unique = tokens.filter { id in
            guard (1...48).contains(id.utf8.count), let first = id.utf8.first, (97...122).contains(first),
                  id.utf8.allSatisfy({ (97...122).contains($0) || (48...57).contains($0) || $0 == 95 })
            else { return false }
            return seen.insert(id).inserted
        }
        defaults = surface.defaultFeatured
        // The Classic message sheet did not have a highlighted row before
        // this preference. Leave it off until explicitly requested.
        defaultEnabled = modern || surface != .message
        available = known
        saved = unique
        enabled = csv.isEmpty ? defaultEnabled : csv.first != "!"
        automatic = csv.isEmpty
        items = csv.isEmpty ? defaults : Array(unique.filter { known.contains($0) }.prefix(Self.limit))
    }

    mutating func setEnabled(_ on: Bool) {
        enabled = on
        if enabled && items.isEmpty { items = defaults }
        automatic = false
    }

    mutating func toggle(_ id: String) {
        guard available.contains(id) else { return }
        if let position = items.firstIndex(of: id) { items.remove(at: position) }
        else if items.count < Self.limit { items.append(id) }
        else { return }
        automatic = false
    }

    mutating func moved() { automatic = false }
    mutating func reset() { items = defaults; enabled = defaultEnabled; automatic = true }
    var csv: String {
        if automatic && saved.allSatisfy(available.contains) { return "" }
        let visible = TGMenuOrder.merge(Array(items.prefix(Self.limit)), into: saved, known: available)
        return (enabled && !visible.isEmpty ? "" : "!") + visible.joined(separator: ",")
    }
    func shown(in visible: [String]) -> [String] {
        guard enabled else { return [] }
        return items.filter { visible.contains($0) }
    }
}

@available(iOS 17.0, *)
extension TGTheme {
    func featuredActions(_ surface: TGMenuSurface) -> TGFeaturedActions {
        let csv = surface.featuredKey.flatMap { presentation.menuCSV[$0] } ?? ""
        return TGFeaturedActions(csv, surface: surface, modern: modern)
    }

    func menuOrder(_ surface: TGMenuSurface) -> TGMenuOrder {
        TGMenuOrder.layout(surface, modern: modern, csv: presentation.menuCSV[surface.rawValue])
    }
}

@available(iOS 17.0, *)
extension TGMenuSurface {
    @MainActor func title(_ store: TGStore) -> String {
        switch self {
        case .news: store.t("Noticias")
        case .contactSelection: store.t("Selected contacts")
        case .chat: store.t("Menú del chat")
        case .message: store.t("Mensajes")
        case .chatSelection: store.t("Selected chats")
        case .messageSelection: store.t("Selected messages")
        case .chats: store.t("Chat list header")
        case .conversation: store.t("Chat header")
        }
    }

    @MainActor func text(_ id: String, _ store: TGStore, modern: Bool) -> String {
        if self == .conversation, Self.cloud.contains(id), let item = TGCloudEntry(rawValue: id) {
            return store.panelText(item.title)
        }
        let key = label(id, modern: modern)
        return store.panelText(key).replacingOccurrences(of: "{count}", with: "3")
    }
}

/// The preview has no chat, message or executable callback. A real UIButton
/// keeps UIKit's menu active even while the enclosing list is in edit mode.
@available(iOS 17.0, *)
private struct TGActionPreview: UIViewRepresentable {
    let store: TGStore
    let modern: Bool
    let surface: TGMenuSurface
    let visible: [String]
    let top: [String]

    func makeUIView(context: Context) -> UIButton {
        let button = UIButton(type: .system)
        button.contentHorizontalAlignment = .leading
        button.showsMenuAsPrimaryAction = true
        button.preferredMenuElementOrder = .fixed
        button.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        return button
    }

    func updateUIView(_ button: UIButton, context: Context) {
        var config = UIButton.Configuration.plain()
        config.image = UIImage(systemName: "eye")
        config.imagePadding = 12
        config.contentInsets = .zero
        config.title = store.t("Preview")
        button.configuration = config
        button.isEnabled = !visible.isEmpty

        func sample(_ id: String) -> UIMenuElement {
            let icon = TGMenuSurface.featuredSymbols[id].flatMap { UIImage(systemName: $0) }
            let danger = id == "delete" || id == "delete_everyone" || id == "clear"
            return UIAction(title: surface.text(id, store, modern: modern), image: icon,
                            attributes: danger ? .destructive : []) { _ in }
        }
        var entries = [UIMenuElement]()
        if !top.isEmpty {
            let group = UIMenu(options: .displayInline, children: top.map(sample))
            group.preferredElementSize = top.count == 4 ? .small : .medium
            entries.append(group)
        }
        entries.append(contentsOf: visible.filter { !top.contains($0) }.map(sample))
        button.menu = UIMenu(children: entries)
    }
}

@available(iOS 17.0, *)
struct TGActionOrderSheet: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let modern: Bool
    let surface: TGMenuSurface
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @State private var draft: TGMenuOrder
    @State private var featured: TGFeaturedActions
    @State private var saving = false
    @State private var failed = false

    init(store: TGStore, settings: TGSettings, modern: Bool, surface: TGMenuSurface) {
        self.store = store
        self.settings = settings
        self.modern = modern
        self.surface = surface
        let csv = settings.look["presentation"]?[surface.rawValue]?.string ?? ""
        let top = surface.featuredKey.flatMap { settings.look["presentation"]?[$0]?.string } ?? ""
        let layout = TGMenuOrder(csv, items: surface.items(modern: modern))
        var highlights = TGFeaturedActions(top, surface: surface, modern: modern)
        highlights.items.removeAll(where: layout.hidden.contains)
        _featured = State(initialValue: highlights)
        _draft = State(initialValue: layout)
    }

    var body: some View {
        NavigationStack {
            List {
                Section {
                    TGActionPreview(store: store, modern: modern, surface: surface, visible: draft.visible,
                                    top: featured.shown(in: draft.visible))
                        .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                    Button(store.t("Restablecer")) { draft.reset(); featured.reset() }
                    if failed { Text(store.t("Error")).foregroundStyle(theme.danger) }
                } footer: {
                    Text(store.t("Tap to show or hide an action. Drag to reorder."))
                }
                .listRowBackground(theme.panel)
                if surface.featuredKey != nil {
                    Section {
                        Toggle(isOn: Binding(get: { featured.enabled }, set: {
                            featured.setEnabled($0)
                            featured.items.removeAll(where: draft.hidden.contains)
                        })) {
                            Text(store.t("Featured actions"))
                        }
                        if featured.enabled {
                            ForEach(featured.items, id: \.self) { id in
                                Button { featured.toggle(id) } label: {
                                    Label(surface.text(id, store, modern: modern), systemImage: "star.fill")
                                }
                                .accessibilityHint(store.t("Remove highlight"))
                            }
                            .onMove { from, to in
                                featured.items.move(fromOffsets: from, toOffset: to)
                                featured.moved()
                            }
                        }
                    } header: {
                        Text(store.t("Featured actions") + " · \(featured.items.count)/\(TGFeaturedActions.limit)")
                    }
                    .listRowBackground(theme.panel)
                }
                Section {
                    ForEach(draft.order, id: \.self) { id in
                        action(id)
                    }
                    .onMove { from, to in draft.order.move(fromOffsets: from, toOffset: to) }
                }
                .listRowBackground(theme.panel)
            }
            .environment(\.editMode, .constant(.active))
            .scrollContentBackground(.hidden)
            .background(theme.backdrop.ignoresSafeArea())
            .navigationTitle(surface.title(store))
            .navigationBarTitleDisplayMode(.inline)
            .tgBarBackground(theme)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) { Button(store.t("Guardar")) { save() } }
            }
            .disabled(saving)
        }
        .tint(theme.controlStrong)
        .interactiveDismissDisabled(saving)
    }

    private func action(_ id: String) -> some View {
        let visible = !draft.hidden.contains(id)
        let text = surface.text(id, store, modern: modern)
        return HStack {
            Button {
                draft.toggle(id)
                if draft.hidden.contains(id) && featured.items.contains(id) { featured.toggle(id) }
            } label: {
                HStack(spacing: 12) {
                    Image(systemName: id == "settings" ? "lock" : (visible ? "checkmark.circle.fill" : "circle"))
                        .foregroundStyle(visible ? theme.controlStrong : theme.muted)
                        .accessibilityHidden(true)
                    Text(text)
                        .font(modern ? theme.font(.body) : theme.ems(1))
                        .foregroundStyle(visible ? theme.text : theme.muted)
                        .multilineTextAlignment(.leading)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                .frame(minHeight: 40)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .disabled(id == "settings")
            .accessibilityAddTraits(visible ? [.isSelected] : [])
            .accessibilityIdentifier("TG.menu." + surface.rawValue + "." + id)
            if surface.featuredKey != nil && featured.enabled {
                let on = featured.items.contains(id)
                Button { featured.toggle(id) } label: {
                    Image(systemName: on ? "star.fill" : "star")
                        .frame(width: 44, height: 44)
                        .contentShape(Rectangle())
                }
                .buttonStyle(.borderless)
                .accessibilityLabel(store.t(on ? "Remove highlight" : "Highlight action") + " · " + text)
                .disabled(!visible || (!on && featured.items.count >= TGFeaturedActions.limit))
            }
        }
    }

    private func save() {
        guard !saving, settings.current() else { return }
        let revision = store.revision
        var values: [String: JSONValue] = [surface.rawValue: .string(draft.csv)]
        if let key = surface.featuredKey { values[key] = .string(featured.csv) }
        let changes = JSONValue.object(["presentation_changes": .object(values)])
        saving = true
        failed = false
        Task {
            defer { saving = false }
            guard settings.current(), store.revision == revision else { return }
            let saved = await settings.saveLook(changes)
            guard settings.current(), store.revision == revision else { return }
            if saved { dismiss() } else { failed = true }
        }
    }
}
