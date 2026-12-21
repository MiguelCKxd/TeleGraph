// 5.2.1: optional actions on either side of the list title. Empty lists retain both
// designs' existing title, primary action and menu.
import PhotosUI
import SwiftUI

@available(iOS 17.0, *)
extension TGStore {
    private var headingAccount: TGAccount? {
        locked ? nil : accounts.first { $0.current && $0.key == account }
    }

    func listHeading(_ theme: TGTheme) -> String {
        switch theme.presentation.listTitleMode {
        case "chats": return t("Chats")
        case "account":
            if let me = headingAccount, !me.alias.isEmpty || !me.label.isEmpty { return me.title }
        case "custom":
            if !theme.presentation.listTitle.isEmpty { return theme.presentation.listTitle }
        default: break
        }
        return theme.name
    }

    func listHeadingStatus(_ theme: TGTheme) -> TGEmojiStatus? {
        theme.presentation.listStatus ? headingAccount?.emojiStatus : nil
    }
}

enum TGHeaderAction: String, CaseIterable, Hashable {
    case edit, stories, compose, search, saved, archive, contacts, calls, news, downloads, settings, camera

    var label: String {
        switch self {
        case .edit: "Editar"
        case .camera: "Publish story"
        case .compose: "Nuevo chat"
        case .search: "Buscar"
        case .saved: "Saved Messages"
        case .archive: "Archivados"
        case .contacts: "Contactos"
        case .calls: "Calls"
        case .news: "Noticias"
        case .downloads: "Descargas"
        case .settings: "Ajustes"
        case .stories: "Stories"
        }
    }

    var symbol: String {
        switch self {
        case .edit: "checklist"
        case .camera: "plus.circle.dashed"
        case .compose: "square.and.pencil"
        case .search: "magnifyingglass"
        case .saved: "bookmark"
        case .archive: "archivebox"
        case .contacts: "person.crop.circle"
        case .calls: "phone"
        case .news: "newspaper"
        case .downloads: "arrow.down.circle"
        case .settings: "gearshape"
        case .stories: "circle.dashed"
        }
    }

    @available(iOS 17.0, *) @MainActor
    func enabled(_ store: TGStore) -> Bool {
        switch self {
        case .stories, .camera: store.storiesOn
        case .calls: store.calls.historyOn
        default: true
        }
    }

    static func parse(_ raw: String, excluding others: [Self] = []) -> [Self] {
        var seen = Set(others)
        return raw.split(separator: ",").compactMap { Self(rawValue: String($0)) }.filter { seen.insert($0).inserted }
    }
}

@available(iOS 17.0, *) @MainActor
struct TGListHeader {
    let store: TGStore
    let edit: () -> Void
    let search: () -> Void
    let compose: () -> Void
    let camera: () -> Void
    let push: (TGRoute) -> Void

    var left: [TGHeaderAction] { TGHeaderAction.parse(store.listOptions.headerLeft).filter { $0.enabled(store) } }
    var right: [TGHeaderAction] {
        TGHeaderAction.parse(store.listOptions.headerRight, excluding: left).filter { $0.enabled(store) }
    }
    var primaryCompose: Bool {
        store.theme.presentation.primaryAction == "compose" && !left.contains(.compose) && !right.contains(.compose)
    }

    func run(_ action: TGHeaderAction) {
        switch action {
        case .edit: edit()
        case .camera: camera()
        case .search: search()
        case .compose: compose()
        case .archive: push(.archive)
        case .contacts: push(.contacts)
        case .calls: push(.calls)
        case .stories: push(.stories)
        case .news: push(.news)
        case .settings: push(.settings(nil))
        case .downloads: store.downloads.show()
        case .saved:
            let revision = store.revision, account = store.account
            Task {
                guard let me = await store.chats.savedMessages(), store.revision == revision,
                      store.account == account, !store.locked else { return }
                push(.chat(me))
            }
        }
    }
}

/// Keep controls tappable even in a narrow split column. Long sides fold into a
/// menu in exactly the chosen order, without displacing the list's own menu.
@available(iOS 17.0, *)
struct TGHeaderButtons: View {
    let header: TGListHeader
    let leading: Bool
    var limit = 1
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let actions = leading ? header.left : header.right
        if actions.count > limit {
            Menu {
                ForEach(actions, id: \.self) { action in
                    Button { header.run(action) } label: { Label(header.store.t(action.label), systemImage: action.symbol) }
                }
            } label: {
                Image(systemName: "square.grid.2x2").accessibilityLabel(header.store.t("Chat list header buttons"))
            }
        } else {
            ForEach(actions, id: \.self) { action in
                if action == .edit {
                    Button(header.store.t(action.label)) { header.run(action) }
                } else if #available(iOS 26, *), action == .compose, theme.modern {
                    icon(action).buttonStyle(.glassProminent)
                } else {
                    icon(action)
                }
            }
        }
    }

    private func icon(_ action: TGHeaderAction) -> some View {
        Button { header.run(action) } label: {
            Image(systemName: action.symbol)
                .frame(minWidth: theme.modern ? 0 : 32, minHeight: theme.modern ? 0 : 44)
                .accessibilityLabel(header.store.t(action.label))
        }
    }
}

/// The plus opens the story camera. On a device without a camera use the same
/// library picker as Stories. Both go through its caption and audience form.
@available(iOS 17.0, *)
struct TGListStoryPicker: View {
    let store: TGStore
    @Binding var presented: Bool
    let deck: TGListStoryDeck
    let showHeader: Bool
    let openChat: (TGChat) -> Void
    @StateObject private var stories: TGStories
    @State private var item: PhotosPickerItem?
    @State private var captured: URL?

    init(store: TGStore, presented: Binding<Bool>, deck: TGListStoryDeck,
         showHeader: Bool, openChat: @escaping (TGChat) -> Void) {
        self.store = store
        self.deck = deck
        self.showHeader = showHeader
        self.openChat = openChat
        _presented = presented
        _stories = StateObject(wrappedValue: TGStories(store: store))
    }

    var body: some View {
        let camera = UIImagePickerController.isSourceTypeAvailable(.camera)
        TGListStorySource(store: store, deck: deck, stories: stories, showHeader: showHeader, openChat: openChat)
            .frame(width: 0, height: 0)
            .tgStorySheets(store, stories, modern: store.theme.modern, inViewer: false)
            .fullScreenCover(isPresented: camera ? $presented : .constant(false), onDismiss: {
                guard let file = captured else { return }
                captured = nil
                Task { await stage(file) }
            }) {
                TGCameraPicker(done: { file in
                    captured = file
                    presented = false
                }).ignoresSafeArea()
            }
            .photosPicker(isPresented: camera ? .constant(false) : $presented, selection: $item, matching: .any(of: [.images, .videos]),
                          preferredItemEncoding: .compatible)
            .onChange(of: item) { _, chosen in
                guard let chosen else { return }
                item = nil
                Task {
                    guard let picked = try? await chosen.loadTransferable(type: TGPickedFile.self) else {
                        store.toast = store.t("Error")
                        return
                    }
                    await stage(picked.url)
                }
            }
            .onChange(of: store.locked) { _, locked in if locked { presented = false; stories.close() } }
    }

    private func stage(_ file: URL) async {
        defer { try? FileManager.default.removeItem(at: file.deletingLastPathComponent()) }
        if !stories.uploading { await stories.stage(file) }
    }
}

@available(iOS 17.0, *)
struct TGListHeaderSheet: View {
    let store: TGStore
    let settings: TGSettings
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @State private var left: [TGHeaderAction]
    @State private var right: [TGHeaderAction]
    @State private var saving = false

    init(store: TGStore, settings: TGSettings, modern: Bool) {
        self.store = store
        self.settings = settings
        self.modern = modern
        let first = TGHeaderAction.parse(store.listOptions.headerLeft)
        _left = State(initialValue: first)
        _right = State(initialValue: TGHeaderAction.parse(store.listOptions.headerRight, excluding: first))
    }

    var body: some View {
        NavigationStack {
            List {
                section("Izquierda", $left)
                section("Derecha", $right)
                Section {
                    Button("Telegram") {
                        left = [.edit]
                        right = store.storiesOn ? [.camera, .compose] : [.compose]
                    }
                    Button(store.t("Restablecer")) { left = []; right = [] }
                } footer: {
                    Text(store.t("The main menu stays available. Extra buttons are grouped when space is limited."))
                }
                .listRowBackground(theme.panel)
            }
            .font(modern ? theme.font(.body) : theme.ems(1))
            .environment(\.editMode, .constant(.active))
            .scrollContentBackground(.hidden)
            .background(theme.background.ignoresSafeArea())
            .navigationTitle(store.t("Lista de chats"))
            .navigationBarTitleDisplayMode(.inline)
            .tgBarBackground(theme)
            .disabled(saving)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t("Listo")) { save() }.disabled(saving)
                }
            }
        }
        .tint(theme.controlStrong)
        .interactiveDismissDisabled(saving)
    }

    private func section(_ title: String, _ items: Binding<[TGHeaderAction]>) -> some View {
        Section(store.t(title)) {
            ForEach(items.wrappedValue, id: \.self) { item in
                Label(store.t(item.label), systemImage: item.symbol).foregroundStyle(theme.text)
            }
            .onDelete { items.wrappedValue.remove(atOffsets: $0) }
            .onMove { items.wrappedValue.move(fromOffsets: $0, toOffset: $1) }
            let available = TGHeaderAction.allCases.filter { $0.enabled(store) && !left.contains($0) && !right.contains($0) }
            if !available.isEmpty {
                Menu {
                    ForEach(available, id: \.self) { item in
                        Button { items.wrappedValue.append(item) } label: {
                            Label(store.t(item.label), systemImage: item.symbol)
                        }
                    }
                } label: { Label(store.t("Add"), systemImage: "plus.circle") }
            }
        }
        .listRowBackground(theme.panel)
    }

    private func save() {
        let changes: JSONValue = .object(["header_left": .string(left.map(\.rawValue).joined(separator: ",")),
                                          "header_right": .string(right.map(\.rawValue).joined(separator: ","))])
        saving = true
        Task {
            if await settings.saveLook(.object(["presentation_changes": changes])) { dismiss() }
            saving = false
        }
    }
}
