// 4.2 point 3: Telegram's «Chat folders» (Ajustes › Chats › Carpetas): create a folder, rename it, give it an
// icon and a tag colour, choose the chats and chat types it shows and the ones it leaves out, order and delete the
// folders, add Telegram's recommended ones, «Show folder tags», and the shared folders («chat folder links»): their
// invite links, joining one from a t.me/addlist link, its new chats and leaving it. Everything is saved to Telegram
// by the core's FolderEditor (folder_editor.py), so the other devices show the same folders.
import SwiftUI

/// The kinds of chat a folder includes, then the ones it leaves out, as Telegram names them.
let tgFolderIncludeRules: [(key: String, label: String, symbol: String)] = [
    ("contacts", "Contacts", "person.fill"), ("non_contacts", "Non-contacts", "person.fill.questionmark"),
    ("groups", "Groups", "person.2.fill"), ("broadcasts", "Channels", "megaphone.fill"), ("bots", "Bots", "cpu.fill"),
]
let tgFolderExcludeRules: [(key: String, label: String, symbol: String)] = [
    ("exclude_muted", "Exclude muted chats", "bell.slash.fill"), ("exclude_read", "Exclude read chats", "checkmark.message.fill"),
    ("exclude_archived", "Exclude archived chats", "archivebox.fill"),
]

/// A chat a folder (or its link) lists: its id, name, kind and photo.
struct TGFolderPeer: Identifiable, Hashable {
    let id: Int64
    let name: String
    let kind: String
    let photo: String?

    init(_ value: JSONValue) {
        id = value["id"]?.int ?? 0
        name = value["name"]?.string ?? ""
        kind = value["kind"]?.string ?? "user"
        photo = value["photo"]?.string
    }

    init(_ chat: TGChat) {
        id = chat.id
        name = chat.name
        kind = chat.kind
        photo = chat.photo
    }

    var chat: TGChat {
        var chat = TGChat(id: id, name: name)
        chat.kind = kind
        chat.photo = photo
        return chat
    }

    static func list(_ value: JSONValue?) -> [TGFolderPeer] { value?.array?.map(TGFolderPeer.init) ?? [] }
}

enum TGFolderEntry: Hashable { case edit, add, share }

private enum TGFolderTabSheet: Identifiable, Hashable {
    case settings
    case folder(Int64, TGFolderEntry)
    var id: Self { self }
}

private struct TGFolderBulkRequest {
    enum Action: String { case read, mute, unmute }
    let folder: TGFolder
    let action: Action
    var label: String {
        switch action {
        case .read: "Read all"
        case .mute: "Mute all"
        case .unmute: "Unmute all"
        }
    }
    var question: String {
        switch action {
        case .read: "Mark all chats in this folder as read?"
        case .mute: "Mute all chats in this folder?"
        case .unmute: "Unmute all chats in this folder?"
        }
    }
}

/// The «Chat folders» screen and every call it makes for the account it was opened for.
@available(iOS 17.0, *)
@MainActor
final class TGFolderManager: ObservableObject {
    let store: TGStore
    private let owner: String?
    @Published private(set) var loaded = false
    /// 5.1: the folders could not be read: «Retry» instead of a spinner for good.
    @Published private(set) var loadFailed = false
    @Published private(set) var folders: [TGFolder] = []
    @Published private var pendingOrder: [Int64]?
    var tabIDs: [Int64] { pendingOrder ?? TGFolder.tabIDs(folders) }
    @Published var deleting: TGFolder?
    @Published private(set) var leaving: [TGFolderPeer] = []
    @Published fileprivate var tabSheet: TGFolderTabSheet?
    @Published fileprivate var bulk: TGFolderBulkRequest?
    // Per-strip positions, including in two separate iPad windows.
    fileprivate var tabFrames: [Int64: CGRect] = [:]
    @Published private(set) var tags = false
    @Published private(set) var suggested: [JSONValue] = []
    @Published private(set) var busy = false
    /// 5.1: calls in flight. One shared flag went false when the first of two overlapping calls ended, and the
    /// list's own echo then put the old order back under a reorder still being saved.
    private var inFlight = 0

    init(store: TGStore) {
        self.store = store
        owner = store.account
    }

    var api: TGClient { store.client }
    var account: JSONValue { owner.map { .string($0) } ?? .null }
    var current: Bool { owner != nil && store.account == owner && !store.locked }
    func t(_ key: String) -> String { store.t(key) }

    /// One call; its error as Telegram gives it, nil when it failed or the account changed meanwhile.
    @discardableResult
    func run(_ work: () async throws -> JSONValue) async -> JSONValue? {
        guard current else { return nil }
        inFlight += 1
        if !busy { busy = true }
        defer {
            inFlight -= 1
            if inFlight == 0 { busy = false }
        }
        do {
            let value = try await work()
            guard current else { return .none }
            return value
        } catch {
            // 5.1: a screen closed while it loaded is no error (failureText is nil for a cancelled call).
            if current, let message = store.failureText(error) { store.toast = message }
            return nil
        }
    }

    /// The chat list's folders, when Telegram sent them (a change made in another app); not during a call.
    func mirror(_ list: [TGFolder]) {
        guard loaded, !busy, list != folders else { return }
        folders = list
    }

    /// The folders as a call answered them, here and in the chat list.
    func adopt(_ value: JSONValue?) {
        guard let value, value.array != nil else { return }
        folders = TGFolder.list(value)
        store.chats.adoptFolders(value)
    }

    func load() async {
        loadFailed = false
        guard let value = await run({ try await api.folderOverview(account: account) }) else {
            if !Task.isCancelled, !loaded { loadFailed = true }
            return
        }
        adopt(value["folders"])
        tags = value["tags"]?.bool ?? false
        suggested = value["suggested"]?.array ?? []
        loaded = true
    }

    func setTags(_ on: Bool) async {
        tags = on
        if await run({ try await api.setFolderTags(enabled: .bool(on), account: account) }) == nil { tags = !on }
    }

    func move(from source: IndexSet, to destination: Int) async {
        var order = tabIDs
        let premium = store.chats.canMoveAllChats
        guard !busy, !source.isEmpty, source.allSatisfy(order.indices.contains), (0...order.count).contains(destination),
              premium || !source.contains(where: { order[$0] == 0 }) else { return }
        order.move(fromOffsets: source, toOffset: destination)
        order = TGFolder.tabIDs(folders, draft: order, premium: premium)
        guard order != tabIDs else { return }
        pendingOrder = order
        defer { pendingOrder = nil }
        adopt(await run { try await api.reorderFolders(order: .array(order.map { .number(Double($0)) }), account: account) })
    }

    func askToDelete(_ folder: TGFolder) {
        guard !busy, current, folder.id != 0 else { return }
        leaving = []
        if folder.shared {
            Task {
                leaving = await leaveSuggestions(folder)
                if current { deleting = folder }
            }
        } else {
            deleting = folder
        }
    }

    @discardableResult
    func delete(_ folder: TGFolder, leave: [Int64] = []) async -> Bool {
        guard current, folder.id != 0, !store.chats.savingFolderOrder else { return false }
        store.chats.removingFolder = true
        defer { if current { store.chats.removingFolder = false } }
        guard let reply = await run({
            try await api.deleteFolder(folder: .number(Double(folder.id)), leave: .array(leave.map { .number(Double($0)) }),
                                       account: account)
        }), reply.array != nil else { return false }
        adopt(reply)
        return true
    }

    fileprivate func apply(_ request: TGFolderBulkRequest) async {
        guard current, !busy else { return }
        let folder = request.folder
        guard store.chats.folders.first(where: { $0.id == folder.id })?.chats == folder.chats else {
            store.toast = t("Folder changed. Refresh and try again.")
            return
        }
        guard let result = await run({
            try await api.folderBulk(folder: .number(Double(folder.id)), action: .string(request.action.rawValue), account: account)
        }) else { return }
        adopt(result["folders"])
        if (result["failed"]?.int ?? 0) > 0 { store.toast = t("Some chats could not be updated.") }
        else { TGHaptics.success() }
    }

    func leaveSuggestions(_ folder: TGFolder) async -> [TGFolderPeer] {
        TGFolderPeer.list(await run { try await api.folderLeaveSuggestions(folder: .number(Double(folder.id)), account: account) })
    }

    /// A recommended folder, added as Telegram suggests it.
    func add(_ suggestion: JSONValue) async {
        guard let value = await run({
            try await api.saveFolder(title: suggestion["title"] ?? .string(""), include: suggestion["include"],
                                     exclude: suggestion["exclude"], rules: suggestion["rules"], icon: suggestion["icon"],
                                     account: account)
        }) else { return }
        adopt(value["folders"])
        TGHaptics.success()
        suggested.removeAll { $0["title"] == suggestion["title"] }
    }
}

/// The settings list, a tab's menu and the X on a moving tab share the same confirmation, including
/// the choice to keep chats when leaving a shared folder.
@available(iOS 17.0, *)
private struct TGConfirmFolderDeletion: ViewModifier {
    @ObservedObject var manager: TGFolderManager

    func body(content: Content) -> some View {
        let title = manager.t(manager.deleting?.shared == true ? "Leave folder" : "Eliminar carpeta") + "?"
        let leaving = manager.leaving
        content.confirmationDialog(title, isPresented: Binding(get: { manager.deleting != nil },
                                   set: { if !$0 { manager.deleting = nil } }),
                                   titleVisibility: .visible, presenting: manager.deleting) { folder in
            if folder.shared && !leaving.isEmpty {
                Button(manager.t("Leave folder and its chats"), role: .destructive) {
                    Task { await manager.delete(folder, leave: leaving.map(\.id)) }
                }
                Button(manager.t("Leave folder, keep the chats")) { Task { await manager.delete(folder) } }
            } else {
                Button(manager.t("Eliminar carpeta"), role: .destructive) { Task { await manager.delete(folder) } }
            }
            Button(manager.t("Cancelar"), role: .cancel) {}
        } message: { folder in
            Text(folder.title + "\n" + (folder.shared && !leaving.isEmpty
                 ? leaving.map(\.name).joined(separator: ", ")
                 : manager.t("Eliminar esta carpeta de Telegram? Los chats se conservan.")))
        }
    }
}

@available(iOS 17.0, *)
extension View {
    func tgFolderTabMenu(store: TGStore, chats: TGChatList, id: Int64?) -> some View {
        modifier(TGFolderTabMenu(store: store, chats: chats, id: id ?? 0))
    }

    func tgFolderTabEditor(store: TGStore, chats: TGChatList, modern: Bool) -> some View {
        modifier(TGFolderTabEditor(store: store, modern: modern)).id(chats.account)
    }
}

/// Present from the whole strip, so moving a tab does not replace its dialog or sheet.
@available(iOS 17.0, *)
private struct TGFolderTabEditor: ViewModifier {
    @StateObject private var manager: TGFolderManager
    let modern: Bool

    init(store: TGStore, modern: Bool) {
        _manager = StateObject(wrappedValue: TGFolderManager(store: store))
        self.modern = modern
    }

    func body(content: Content) -> some View {
        content
            .environmentObject(manager)
            .modifier(TGConfirmFolderDeletion(manager: manager))
            .confirmationDialog(manager.bulk.map { manager.t($0.question) } ?? "",
                                isPresented: Binding(get: { manager.bulk != nil }, set: { if !$0 { manager.bulk = nil } }),
                                titleVisibility: .visible, presenting: manager.bulk) { request in
                Button(manager.t(request.label)) { Task { await manager.apply(request) } }
                Button(manager.t("Cancelar"), role: .cancel) {}
            } message: { request in
                Text(request.folder.title)
            }
            .sheet(item: $manager.tabSheet) { route in
                switch route {
                case .settings:
                    TGFoldersScreen(store: manager.store, modern: modern)
                case let .folder(id, entry):
                    NavigationStack {
                        TGFolderForm(manager: manager, folder: id, modern: modern, entry: entry) {
                            if manager.tabSheet == route { manager.tabSheet = nil }
                        }
                        .toolbar {
                            ToolbarItem(placement: .cancellationAction) {
                                Button(manager.t("Cancelar")) { manager.tabSheet = nil }
                            }
                        }
                    }
                }
            }
    }
}

@available(iOS 17.0, *)
private struct TGFolderTabMenu: ViewModifier {
    let store: TGStore
    @ObservedObject var chats: TGChatList
    let id: Int64
    @EnvironmentObject private var manager: TGFolderManager
    @Environment(\.tgTheme) private var theme
    @GestureState private var dragX: CGFloat?
    @State private var centerX: CGFloat = 0

    func body(content: Content) -> some View {
        if chats.reorderingFolders {
            if id == 0 && !chats.canMoveAllChats {
                content.disabled(true)
            } else {
                movable(content).disabled(chats.savingFolderOrder || manager.busy)
            }
        } else {
            Menu {
                TGFolderTabActions(store: store, chats: chats, id: id)
            } label: {
                content.contentShape(Rectangle())
            } primaryAction: {
                guard manager.current, !chats.reorderingFolders else { return }
                TGHaptics.tap()
                withAnimation(theme.spring) { chats.folder = id == 0 ? nil : id }
            }
            .menuIndicator(.hidden)
            .buttonStyle(.plain)
        }
    }

    /// A short hold distinguishes moving a tab from scrolling the strip. Use the actual positions:
    /// titles can differ in width, the strip scrolls, and its reading order can be right to left.
    private var drag: some Gesture {
        LongPressGesture(minimumDuration: theme.presentation.gestures.hold(0.16))
            .sequenced(before: DragGesture(minimumDistance: 1, coordinateSpace: .global))
            .updating($dragX) { value, x, _ in
                if case .second(true, let movement?) = value { x = movement.location.x }
            }
            .onChanged { value in
                guard case .second(true, let movement?) = value, manager.current, !manager.busy,
                      let origin = manager.tabFrames[id] else { return }
                let x = movement.location.x
                guard let target = manager.tabFrames.first(where: { key, frame in
                    guard key != id, key != 0 || chats.canMoveAllChats else { return false }
                    return frame.midX > origin.midX ? x >= frame.midX && x <= frame.maxX :
                        x <= frame.midX && x >= frame.minX
                })?.key else { return }
                withAnimation(theme.spring) { chats.moveFolderTab(id, onto: target) }
            }
    }

    private func movable(_ content: Content) -> some View {
        content
            .padding(.leading, id == 0 ? 0 : 16)
            .contentShape(Rectangle())
            .accessibilityElement(children: .combine)
            .highPriorityGesture(drag)
            .accessibilityAdjustableAction { direction in
                let movable = chats.folderTabIDs.filter { $0 != 0 || chats.canMoveAllChats }
                guard let index = movable.firstIndex(of: id) else { return }
                let next = index + (direction == .increment ? 1 : -1)
                if movable.indices.contains(next) { chats.moveFolderTab(id, onto: movable[next]) }
            }
            .overlay(alignment: .topLeading) {
                if let folder = chats.folders.first(where: { $0.id == id }) {
                    Button { manager.askToDelete(folder) } label: {
                        Image(systemName: "xmark.circle.fill").font(.body.weight(.semibold))
                            .symbolRenderingMode(.palette).foregroundStyle(theme.background, theme.text)
                            .frame(width: 28, height: 28).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(store.t("Delete") + " " + folder.title)
                }
            }
            .background { if dragX != nil { Capsule().fill(.regularMaterial) } }
            .offset(x: dragX.map { $0 - centerX } ?? 0)
            .zIndex(dragX == nil ? 0 : 1)
            .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { frame in
                centerX = frame.midX
                manager.tabFrames[id] = frame
            }
            .onDisappear { manager.tabFrames[id] = nil }
    }
}

/// Shared by the original tab menu and the native segmented folder strip.
@available(iOS 17.0, *)
struct TGFolderTabActions: View {
    let store: TGStore
    @ObservedObject var chats: TGChatList
    let id: Int64
    @EnvironmentObject private var manager: TGFolderManager
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if id == 0 {
            Button { manager.tabSheet = .settings } label: {
                Label(store.t("Edit folders"), systemImage: "folder.badge.gearshape")
            }
            if chats.chats.contains(where: \.hasUnread) { showUnread }
        } else if let folder = chats.folders.first(where: { $0.id == id }) {
            actions(folder)
        }
        if chats.folders.count > 1 || chats.canMoveAllChats {
            Divider()
            Button { withAnimation(theme.spring) { chats.beginFolderOrder() } } label: {
                Label(store.t("Reorder tabs"), systemImage: "arrow.left.arrow.right")
            }
            .disabled(manager.busy)
        }
    }

    @ViewBuilder private var showUnread: some View {
        if !chats.showingUnread {
            Button { withAnimation(theme.spring) { chats.showUnread(in: id) } } label: {
                Label(store.t("Show unread"), systemImage: "envelope.badge")
            }
        }
    }

    @ViewBuilder private func actions(_ folder: TGFolder) -> some View {
        let unread = (folder.unreadCount ?? chats.unread(in: folder)) > 0
        Button { manager.tabSheet = .folder(id, .edit) } label: { Label(store.t("Edit folder"), systemImage: "pencil") }
        Button { manager.tabSheet = .folder(id, .add) } label: { Label(store.t("Add chats"), systemImage: "plus") }
        if unread { bulkButton(folder, .read, "checkmark.message") }
        if (1...200).contains(folder.chats.count) {
            bulkButton(folder, folder.mutedAll ? .unmute : .mute, folder.mutedAll ? "bell" : "bell.slash")
        }
        if unread && !folder.excludeRead { showUnread }
        if folder.canShare {
            Button { manager.tabSheet = .folder(id, .share) } label: {
                Label(store.t("Share folder"), systemImage: "square.and.arrow.up")
            }
        }
        Button(role: .destructive) { manager.askToDelete(folder) } label: {
            Label(store.t("Delete"), systemImage: "trash")
        }
        .disabled(manager.busy)
    }

    private func bulkButton(_ folder: TGFolder, _ action: TGFolderBulkRequest.Action, _ icon: String) -> some View {
        let request = TGFolderBulkRequest(folder: folder, action: action)
        return Button { manager.bulk = request } label: {
            Label(store.t(request.label), systemImage: icon)
        }.disabled(manager.busy)
    }
}

/// «Chat folders», as Telegram's: the picture and its note, «Create a folder», «All chats» and the folders
/// («Edit» orders and deletes them), the recommended folders and «Show folder tags».
@available(iOS 17.0, *)
struct TGFoldersScreen: View {
    @StateObject private var manager: TGFolderManager
    let modern: Bool
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @State private var editing: EditMode = .inactive
    @State private var path: [TGFolderRoute] = []

    init(store: TGStore, modern: Bool) {
        _manager = StateObject(wrappedValue: TGFolderManager(store: store))
        self.modern = modern
    }

    private var store: TGStore { manager.store }
    private func t(_ key: String) -> String { store.t(key) }

    var body: some View {
        NavigationStack(path: $path) {
            List {
                header
                Section {
                    if !editing.isEditing {
                        Button { path.append(.folder(nil)) } label: {
                            Label(t("Create a folder"), systemImage: "plus.circle.fill")
                        }
                    }
                    ForEach(manager.tabIDs, id: \.self) { id in
                        if let folder = manager.folders.first(where: { $0.id == id }) {
                            folderRow(folder).moveDisabled(manager.busy)
                        } else {
                            allChatsRow.deleteDisabled(true).moveDisabled(manager.busy || !store.chats.canMoveAllChats)
                        }
                    }
                    .onMove { source, destination in Task { await manager.move(from: source, to: destination) } }
                    .onDelete { offsets in
                        guard let index = offsets.first, manager.tabIDs.indices.contains(index),
                              let folder = manager.folders.first(where: { $0.id == manager.tabIDs[index] }) else { return }
                        manager.askToDelete(folder)
                    }
                } header: { Text(t("Folders")) } footer: {
                    if !manager.folders.isEmpty { Text(t("Tap “Edit” to reorder or delete folders.")) }
                }
                if !manager.suggested.isEmpty && !editing.isEditing {
                    Section(t("Suggested folders")) {
                        ForEach(Array(manager.suggested.enumerated()), id: \.offset) { _, suggestion in suggestionRow(suggestion) }
                    }
                }
                Section {
                    Toggle(t("Show folder tags (Premium)"), isOn: Binding(get: { manager.tags },
                                                                         set: { on in Task { await manager.setTags(on) } }))
                } footer: { Text(t("Display folder names for each chat in the chat list.")) }
            }
            .environment(\.editMode, $editing)
            // 4.2: folders changed in another Telegram app (or by this one) show here at once.
            .onReceive(store.chats.$folders) { manager.mirror($0) }
            .tgAccountFormLook(modern: modern, theme: theme)
            .overlay {
                if manager.loadFailed && !manager.loaded {
                    TGFolderRetry(text: t("Sin conexion"), retry: t("Retry")) { Task { await manager.load() } }
                } else if !manager.loaded {
                    ProgressView().accessibilityLabel(t("Cargando..."))
                }
            }
            .navigationTitle(t("Folders"))
            .navigationBarTitleDisplayMode(.inline)
            .navigationDestination(for: TGFolderRoute.self) { route in
                switch route {
                case .folder(let id):
                    // 5.1: only while this folder's form is still the one on top. Saving, going back and opening
                    // another folder before the answer came closed that other form and lost its edits.
                    TGFolderForm(manager: manager, folder: id, modern: modern) {
                        if path.last == route { path.removeLast() }
                    }
                }
            }
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button { dismiss() } label: { Image(systemName: "xmark") }.accessibilityLabel(t("Cancelar"))
                }
                ToolbarItem(placement: .primaryAction) {
                    Button(editing.isEditing ? t("Done") : t("Edit")) {
                        withAnimation(theme.spring) { editing = editing.isEditing ? .inactive : .active }
                    }
                    .disabled(manager.folders.isEmpty)
                }
            }
            .modifier(TGConfirmFolderDeletion(manager: manager))
        }
        .task { await manager.load() }
    }

    private var header: some View {
        Section {
            VStack(spacing: 12) {
                Image(systemName: "folder.fill")
                    .font(.system(size: 64)).foregroundStyle(modern ? Color.orange.gradient : theme.strong.gradient)
                    .accessibilityHidden(true)
                Text(t("Create folders for different groups of chats and quickly switch between them."))
                    .multilineTextAlignment(.center)
                    .foregroundStyle(modern ? Color.secondary : theme.muted)
                    .font(modern ? .subheadline : theme.ems(0.9))
            }
            .frame(maxWidth: .infinity)
            .listRowBackground(Color.clear)
        }
    }

    private var allChatsRow: some View {
        Text(t("Todos los chats")).foregroundStyle(modern ? Color.primary : theme.text)
    }

    private func folderRow(_ folder: TGFolder) -> some View {
        Button { path.append(.folder(folder.id)) } label: {
            HStack(spacing: 10) {
                if !folder.icon.isEmpty && folder.emoji.isEmpty { Text(folder.icon) }
                TGInlineLabel(store: store, text: folder.title, emoji: folder.emoji)
                    .foregroundStyle(modern ? Color.primary : theme.text).lineLimit(1)
                Spacer(minLength: 8)
                if folder.shared {
                    Image(systemName: "link").foregroundStyle(modern ? Color.secondary : theme.muted)
                        .accessibilityLabel(t("Share folder"))
                }
                if let color = folder.color {
                    Circle().fill(TGFolder.tagColor(color)).frame(width: 22, height: 22).accessibilityHidden(true)
                }
                Image(systemName: "chevron.right").font(.footnote.weight(.semibold))
                    .foregroundStyle(modern ? Color.secondary.opacity(0.6) : theme.muted)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }

    private func suggestionRow(_ suggestion: JSONValue) -> some View {
        HStack(spacing: 10) {
            VStack(alignment: .leading, spacing: 2) {
                Text(suggestion["title"]?.string ?? "").foregroundStyle(modern ? Color.primary : theme.text)
                Text(suggestion["description"]?.string ?? "").font(modern ? .footnote : theme.ems(0.8))
                    .foregroundStyle(modern ? Color.secondary : theme.muted)
            }
            Spacer(minLength: 8)
            Button(t("Add").uppercased()) { Task { await manager.add(suggestion) } }
                .font(modern ? .footnote.weight(.bold) : theme.ems(0.8, bold: true))
                .buttonStyle(.borderedProminent).buttonBorderShape(.capsule)
                .disabled(manager.busy)
        }
    }
}

enum TGFolderRoute: Hashable {
    /// A folder to edit; nil: a new one.
    case folder(Int64?)
}

/// One folder, as Telegram's «Edit folder»: its name (custom emoji included, with «Disable animations») and icon,
/// the chats and chat types it includes and excludes, its tag colour with the tag as it will look, «Share folder»
/// with its invite links, and «Delete folder». The ✓ sends it all to Telegram.
@available(iOS 17.0, *)
struct TGFolderForm: View {
    @ObservedObject var manager: TGFolderManager
    let folder: Int64?
    let modern: Bool
    var entry: TGFolderEntry = .edit
    let close: () -> Void
    @Environment(\.tgTheme) private var theme
    @State private var details: JSONValue?
    /// 5.1: the folder's details could not be read: «Retry» instead of a spinner for good.
    @State private var failed = false
    @State private var title = ""
    @State private var emoji: [TGDraftEmoji] = []
    @State private var still = false
    @State private var icon = ""
    @State private var color: Int?
    @State private var rules: [String: Bool] = [:]
    @State private var include: [TGFolderPeer] = []
    @State private var exclude: [TGFolderPeer] = []
    @State private var picking: Bool?
    @State private var choosingIcon = false
    @State private var choosingEmoji = false
    @State private var showAll: Set<Bool> = []
    @State private var links: [JSONValue] = []
    @State private var shareable: [TGFolderPeer] = []
    @State private var link: TGFolderLinkDraft?
    @State private var updates: [TGFolderPeer] = []
    @State private var deleting = false

    /// Rows a chat list shows before «Show N more chats», as Telegram's.
    private static let folded = 5
    /// Telegram's order of the tag colours in this picker (its indexes 0-6).
    private static let colourOrder = [5, 3, 1, 0, 2, 4, 6]

    private var store: TGStore { manager.store }
    private func t(_ key: String) -> String { store.t(key) }
    /// A shared folder (Telegram's chatlist): it has an invite link, or came from someone else's.
    private var shared: Bool { details?["shared"]?.bool ?? false || !links.isEmpty }
    private var limit: Int { Int(details?["title_limit"]?.int ?? 12) }
    // 5.1: Moderno follows the chosen theme too, instead of the system's colours.
    private var ink: Color { modern ? theme.title : theme.text }
    private var faint: Color { modern ? theme.secondary : theme.muted }
    private var link_: Color { modern ? theme.controlStrong : theme.strong }
    private var canSave: Bool {
        !title.trimmingCharacters(in: .whitespaces).isEmpty
            && (!include.isEmpty || tgFolderIncludeRules.contains { rules[$0.key] == true })
    }

    var body: some View {
        Form {
            nameSection
            if !updates.isEmpty { updatesSection }
            chatsSection(included: true)
            if !shared { chatsSection(included: false) }
            colourSection
            if folder != nil { linksSection }
            if folder != nil {
                Section {
                    Button(shared ? t("Leave folder") : t("Eliminar carpeta"), role: .destructive) { deleting = true }
                        .frame(maxWidth: .infinity)
                }
            }
        }
        .tgAccountFormLook(modern: modern, theme: theme)
        // 5.1: only Save waits for a save; the whole form dimmed and the keyboard dropped while one was on its way.
        .disabled(details == nil)
        .overlay {
            if details == nil && failed {
                TGFolderRetry(text: t("Sin conexion"), retry: t("Retry")) { Task { await load() } }
            } else if details == nil {
                ProgressView().accessibilityLabel(t("Cargando..."))
            }
        }
        .navigationTitle(folder == nil ? t("Nueva carpeta") : t("Edit folder"))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .confirmationAction) {
                Button { Task { await save() } } label: {
                    if modern { Image(systemName: "checkmark") } else { Text(t("Save")) }
                }
                .accessibilityLabel(t("Save"))
                .disabled(!canSave || manager.busy)
            }
        }
        .task { await load() }
        .sheet(isPresented: Binding(get: { picking != nil }, set: { if !$0 { picking = nil } })) {
            if let included = picking {
                TGFolderChatPicker(store: store, included: included, modern: modern,
                                   rules: $rules, chosen: included ? $include : $exclude,
                                   other: included ? exclude.map(\.id) : include.map(\.id))
            }
        }
        .sheet(isPresented: $choosingIcon) {
            TGFolderIconPicker(icons: details?["icons"]?.array?.compactMap(\.string) ?? [], chosen: $icon, title: t("Folder icon"))
                .presentationDetents([.medium])
        }
        .sheet(isPresented: $choosingEmoji) {
            TGStickerSheet(store: store, conversation: store.conversation, custom: true, reactTo: nil, modern: modern,
                           then: { work in choosingEmoji = false; work() }, pickTitle: t("Folder name"),
                           pickEmoji: { id, alt in insert(id: id, alt: alt) })
        }
        .sheet(item: $link) { draft in
            TGFolderLinkSheet(manager: manager, folder: folder ?? 0, draft: draft, shareable: shareable, modern: modern) { value in
                adoptLinks(value)
            }
        }
        .confirmationDialog((shared ? t("Leave folder") : t("Eliminar carpeta")) + "?", isPresented: $deleting,
                            titleVisibility: .visible) {
            Button(shared ? t("Leave folder") : t("Eliminar carpeta"), role: .destructive) {
                Task {
                    guard let folder, let found = store.chats.folders.first(where: { $0.id == folder }) else { return }
                    if await manager.delete(found) { close() }
                }
            }
            Button(t("Cancelar"), role: .cancel) {}
        } message: { Text(t("Eliminar esta carpeta de Telegram? Los chats se conservan.")) }
    }

    // MARK: sections

    private var iconLabel: some View {
        Text(icon.isEmpty ? "📁" : icon).font(.system(size: 22))
            .frame(width: 36, height: 36)
            .background(modern ? Color.secondary.opacity(0.15) : theme.panel, in: RoundedRectangle(cornerRadius: 9))
    }

    @ViewBuilder private var iconButton: some View {
        Button { choosingIcon = true } label: { iconLabel }
    }

    private var nameSection: some View {
        Section {
            HStack(spacing: 12) {
                iconButton.buttonStyle(.plain).accessibilityLabel(t("Folder icon"))
                TextField(t("Folder name"), text: Binding(get: { title }, set: { rename($0) }))
                Button { choosingEmoji = true } label: {
                    Image(systemName: "face.smiling").font(.title3).foregroundStyle(faint)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(t("Custom emoji"))
            }
        } header: {
            HStack {
                Text(t("Folder name"))
                Spacer()
                if !emoji.isEmpty {
                    Button(still ? t("Enable animations") : t("Disable animations")) { still.toggle() }
                        .font(.footnote).foregroundStyle(link_).textCase(nil)
                }
            }
        }
    }

    /// The name typed: the custom emoji follow the text they stand for, and the name stays within Telegram's limit.
    private func rename(_ value: String) {
        var value = value
        while value.utf16.count > limit { value.removeLast() }
        emoji = TGDraftEmoji.follow(emoji, from: title, to: value)
        title = value
    }

    /// An emoji from the picker, at the end of the name: a custom one keeps its design.
    private func insert(id: String, alt: String) {
        guard !alt.isEmpty, title.utf16.count + alt.utf16.count <= limit else {
            store.toast = t("The folder name must have 1 to 12 characters.")
            return
        }
        let at = title.utf16.count
        title += alt
        if !id.isEmpty { emoji.append(TGDraftEmoji(id: id, alt: alt, at: at)) }
    }

    @ViewBuilder private func chatsSection(included: Bool) -> some View {
        let kinds = (included ? tgFolderIncludeRules : tgFolderExcludeRules).filter { rules[$0.key] == true }
        let chats = included ? include : exclude
        let total = kinds.count + chats.count
        let open = showAll.contains(included) || total <= Self.folded + 1
        let shownKinds = open ? kinds : Array(kinds.prefix(Self.folded))
        let shownChats = open ? chats : Array(chats.prefix(max(0, Self.folded - shownKinds.count)))
        Section {
            Button { picking = included } label: {
                Label { Text(included ? t("Add chats") : t("Add chats to exclude")).foregroundStyle(link_) } icon: {
                    Image(systemName: "plus").foregroundStyle(link_)
                }
            }
            .disabled(included && shared)
            ForEach(shownKinds, id: \.key) { kind in
                HStack(spacing: 12) {
                    TGFolderKindIcon(key: kind.key, symbol: kind.symbol, size: 30)
                    Text(t(kind.label)).foregroundStyle(ink)
                }
                .swipeActions { Button(t("Remove"), role: .destructive) { rules[kind.key] = false } }
            }
            ForEach(shownChats) { peer in
                peerRow(peer)
                    .swipeActions {
                        Button(t("Remove"), role: .destructive) {
                            if included { include.removeAll { $0.id == peer.id } } else { exclude.removeAll { $0.id == peer.id } }
                        }
                    }
            }
            if !open {
                Button { withAnimation(theme.spring) { _ = showAll.insert(included) } } label: {
                    Label { Text(String(format: t("Show %d more chats"), total - shownKinds.count - shownChats.count)).foregroundStyle(link_) }
                        icon: { Image(systemName: "chevron.down").foregroundStyle(link_) }
                }
            }
        } header: { Text(included ? t("Included chats") : t("Excluded chats")) } footer: {
            Text(included ? t("Choose chats or types of chats that will appear in this folder.")
                          : t("Choose chats or types of chats that will never appear in this folder."))
        }
    }

    private var colourSection: some View {
        Section {
            HStack(spacing: 0) {
                ForEach(Self.colourOrder, id: \.self) { index in
                    swatch(index).frame(maxWidth: .infinity)
                }
                swatch(nil).frame(maxWidth: .infinity)
            }
            .padding(.vertical, 6)
        } header: {
            HStack(spacing: 8) {
                Text(t("Folder color"))
                if let color, color >= 0, !title.isEmpty {
                    TGInlineLabel(store: store, text: title.uppercased(), emoji: emoji)
                        .font(.caption2.weight(.semibold))
                        .foregroundStyle(TGFolder.tagColor(color))
                        .padding(.horizontal, 6).padding(.vertical, 2)
                        .background(TGFolder.tagColor(color).opacity(0.18), in: RoundedRectangle(cornerRadius: 5))
                        .lineLimit(1)
                        .accessibilityHidden(true)
                }
            }
        } footer: { Text(t("This color will be used for the folder's tag in the chat list.")) }
    }

    private func swatch(_ index: Int?) -> some View {
        let chosen = index.map { color == $0 } ?? (color == nil || color == -1)
        return Button { color = index ?? -1 } label: {
            ZStack {
                if let index {
                    Circle().fill(TGFolder.tagColor(index))
                    if chosen {
                        Circle().strokeBorder(modern ? theme.panel : theme.background, lineWidth: 3)
                            .padding(3)
                    }
                } else {
                    Circle().fill(Color.gray.opacity(0.55))
                    Image(systemName: "xmark").font(.system(size: 13, weight: .bold)).foregroundStyle(.white)
                    if chosen { Circle().strokeBorder(Color.gray, lineWidth: 2).padding(-4) }
                }
            }
            .frame(width: 32, height: 32)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(index == nil ? t("No color") : t("Color") + " \(index! + 1)")
        .accessibilityAddTraits(chosen ? .isSelected : [])
    }

    private var linksSection: some View {
        Section {
            Button { link = TGFolderLinkDraft(url: nil, title: "", peers: Set(shareable.map(\.id))) } label: {
                Label { Text(t("Create an invite link")).foregroundStyle(link_) } icon: {
                    Image(systemName: "link").foregroundStyle(link_)
                }
            }
            .disabled(shareable.isEmpty)
            ForEach(Array(links.enumerated()), id: \.offset) { _, item in
                Button {
                    link = TGFolderLinkDraft(url: item["url"]?.string, title: item["title"]?.string ?? "",
                                             peers: Set(item["peers"]?.array?.compactMap(\.int) ?? []))
                } label: {
                    HStack(spacing: 12) {
                        Image(systemName: "link").foregroundStyle(.white).frame(width: 30, height: 30)
                            .background(Color.accentColor.gradient, in: Circle())
                        VStack(alignment: .leading, spacing: 2) {
                            Text(item["title"]?.string.flatMap { $0.isEmpty ? nil : $0 } ?? (item["url"]?.string ?? ""))
                                .foregroundStyle(ink).lineLimit(1)
                            Text(chatCount(item["peers"]?.array?.count ?? 0))
                                .font(modern ? .footnote : theme.ems(0.8)).foregroundStyle(faint)
                        }
                    }
                }
            }
        } header: { Text(t("Share folder")) } footer: {
            Text(shareable.isEmpty ? t("Only groups and channels you can invite others to can be shared.")
                                   : t("Share access to some of this folder's groups and channels with others."))
        }
    }

    private var updatesSection: some View {
        Section {
            ForEach(updates) { peer in peerRow(peer) }
            Button(t("Join chats")) {
                Task {
                    guard let folder else { return }
                    manager.adopt(await manager.run {
                        try await manager.api.answerFolderUpdates(folder: .number(Double(folder)),
                                                                  peers: .array(updates.map { .number(Double($0.id)) }),
                                                                  account: manager.account)
                    })
                    updates = []
                }
            }
            Button(t("Not now")) {
                Task {
                    guard let folder else { return }
                    await manager.run { try await manager.api.answerFolderUpdates(folder: .number(Double(folder)), account: manager.account) }
                    updates = []
                }
            }
        } header: { Text(t("New chats in this folder")) }
    }

    private func peerRow(_ peer: TGFolderPeer) -> some View {
        HStack(spacing: 12) {
            TGModernChatAvatar(store: store, chat: peer.chat, size: 30)
            Text(peer.name).foregroundStyle(ink).lineLimit(1)
        }
    }

    // MARK: calls

    private func load() async {
        guard details == nil else { return }
        failed = false
        let value = await manager.run {
            try await manager.api.folderDetails(folder: folder.map { .number(Double($0)) }, account: manager.account)
        }
        guard let value else {
            if !Task.isCancelled { failed = true }
            return
        }
        details = value
        title = value["title"]?.string ?? ""
        emoji = TGDraftEmoji.placed(value["emojis"], in: title)
        still = value["still"]?.bool ?? false
        icon = value["icon"]?.string ?? ""
        color = value["color"]?.int.map(Int.init)
        rules = value["rules"]?.object?.mapValues { $0.bool ?? false } ?? [:]
        include = TGFolderPeer.list(value["include"])
        exclude = TGFolderPeer.list(value["exclude"])
        if entry == .add { picking = true }
        if let folder {
            adoptLinks(await manager.run { try await manager.api.folderLinks(folder: .number(Double(folder)), account: manager.account) })
            if entry == .share {
                if !shareable.isEmpty {
                    link = TGFolderLinkDraft(url: nil, title: "", peers: Set(shareable.map(\.id)))
                } else {
                    store.toast = t("Only groups and channels you can invite others to can be shared.")
                }
            }
            if shared {
                updates = TGFolderPeer.list(await manager.run {
                    try await manager.api.folderUpdates(folder: .number(Double(folder)), account: manager.account)
                })
            }
        }
    }

    private func adoptLinks(_ value: JSONValue?) {
        guard let value else { return }
        let first = links.isEmpty
        links = value["links"]?.array ?? []
        shareable = TGFolderPeer.list(value["shareable"])
        // The first link makes it a shared folder in Telegram: the list shows its link icon.
        if first, !links.isEmpty, details?["shared"]?.bool != true { Task { await manager.load() } }
    }

    private func chatCount(_ count: Int) -> String {
        count == 1 ? t("1 chat") : String(format: t("%d chats"), count)
    }

    private func save() async {
        let name = title.trimmingCharacters(in: .whitespaces)
        let lead = title.utf16.count - title.drop(while: { $0.isWhitespace }).utf16.count
        let kept = TGDraftEmoji.follow(emoji, from: title, to: title).filter { $0.at >= lead }
        let pairs: [JSONValue] = kept.sorted { $0.at < $1.at }.map { .array([.string($0.id), .string($0.alt)]) }
        let saved = await manager.run {
            try await manager.api.saveFolder(
                title: .string(name),
                include: .array(include.map { .number(Double($0.id)) }), exclude: .array(exclude.map { .number(Double($0.id)) }),
                rules: .object(rules.mapValues { .bool($0) }), icon: .string(icon),
                color: color.map { .number(Double($0)) } ?? .null,
                folder: folder.map { .number(Double($0)) }, emojis: .array(pairs), still: .bool(still), account: manager.account)
        }
        guard let saved else { return }
        manager.adopt(saved["folders"])
        TGHaptics.success()
        close()
    }
}

/// A chat type as Telegram draws it: its symbol in white on a rounded square of its own colour.
@available(iOS 17.0, *)
struct TGFolderKindIcon: View {
    let key: String
    let symbol: String
    var size: CGFloat = 30

    private static let colours: [String: Color] = [
        "contacts": .blue, "non_contacts": .orange, "groups": .green, "broadcasts": .red, "bots": .purple,
        "exclude_muted": .red, "exclude_read": .blue, "exclude_archived": .teal,
    ]

    var body: some View {
        Image(systemName: symbol)
            .font(.system(size: size * 0.5, weight: .semibold))
            .foregroundStyle(.white)
            .frame(width: size, height: size)
            .background((Self.colours[key] ?? .gray).gradient, in: RoundedRectangle(cornerRadius: size * 0.26, style: .continuous))
            .accessibilityHidden(true)
    }
}

/// «Add chats» / «Remove chats»: the chat types, then every chat of the list with a search, ticked when chosen.
@available(iOS 17.0, *)
struct TGFolderChatPicker: View {
    @ObservedObject var store: TGStore
    let included: Bool
    let modern: Bool
    @Binding var rules: [String: Bool]
    @Binding var chosen: [TGFolderPeer]
    /// The chats on the other side, which a chat leaves when it is ticked here.
    let other: [Int64]
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @State private var query = ""

    private func t(_ key: String) -> String { store.t(key) }

    private var chats: [TGChat] {
        let all = store.chats.chats
        let text = query.trimmingCharacters(in: .whitespaces)
        return text.isEmpty ? all : all.filter { $0.name.localizedCaseInsensitiveContains(text) }
    }

    var body: some View {
        NavigationStack {
            List {
                if query.isEmpty {
                    Section(t("Chat types")) {
                        ForEach(included ? tgFolderIncludeRules : tgFolderExcludeRules, id: \.key) { kind in
                            Button { rules[kind.key] = !(rules[kind.key] ?? false) } label: {
                                HStack(spacing: 12) {
                                    TGFolderKindIcon(key: kind.key, symbol: kind.symbol, size: 30)
                                    Text(t(kind.label)).foregroundStyle(modern ? Color.primary : theme.text)
                                    Spacer()
                                    tick(rules[kind.key] == true)
                                }
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
                Section(t("Chats")) {
                    ForEach(chats) { chat in
                        let on = chosen.contains { $0.id == chat.id }
                        Button {
                            if on { chosen.removeAll { $0.id == chat.id } } else if !other.contains(chat.id) { chosen.append(TGFolderPeer(chat)) }
                        } label: {
                            HStack(spacing: 10) {
                                if modern { TGModernChatAvatar(store: store, chat: chat, size: 36) }
                                TGInlineLabel(store: store, text: chat.isSelf ? t("Saved Messages") : chat.name, emoji: chat.nameEmoji)
                                    .foregroundStyle(modern ? Color.primary : theme.text).lineLimit(1)
                                Spacer()
                                tick(on)
                            }
                            .contentShape(Rectangle())
                            .opacity(other.contains(chat.id) ? 0.4 : 1)
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(on ? .isSelected : [])
                    }
                }
            }
            .tgAccountFormLook(modern: modern, theme: theme)
            .searchable(text: $query, placement: .navigationBarDrawer(displayMode: .always), prompt: t("Search"))
            .navigationTitle(included ? t("Included chats") : t("Excluded chats"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) { Button(t("Done")) { dismiss() } }
            }
        }
    }

    private func tick(_ on: Bool) -> some View {
        Image(systemName: on ? "checkmark.circle.fill" : "circle")
            .font(.title3).foregroundStyle(on ? (modern ? Color.accentColor : theme.strong) : (modern ? Color.secondary : theme.muted))
    }
}

/// The icons Telegram offers for a folder.
@available(iOS 17.0, *)
struct TGFolderIconPicker: View {
    let icons: [String]
    @Binding var chosen: String
    let title: String
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                LazyVGrid(columns: Array(repeating: GridItem(.flexible()), count: 6), spacing: 14) {
                    ForEach(icons, id: \.self) { icon in
                        Button { chosen = icon; dismiss() } label: {
                            Text(icon).font(.system(size: 30)).frame(width: 48, height: 48)
                                .background(chosen == icon ? Color.accentColor.opacity(0.25) : .clear, in: Circle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(chosen == icon ? .isSelected : [])
                    }
                }
                .padding()
            }
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
        }
    }
}

/// An invite link being made or changed: its name and the chats it shares.
struct TGFolderLinkDraft: Identifiable {
    let url: String?
    var title: String
    var peers: Set<Int64>
    var id: String { url ?? "new" }
}

/// One invite link of a shared folder: its name, the chats it shares, «Copy», «Share» and «Delete link».
@available(iOS 17.0, *)
struct TGFolderLinkSheet: View {
    @ObservedObject var manager: TGFolderManager
    let folder: Int64
    @State var draft: TGFolderLinkDraft
    let shareable: [TGFolderPeer]
    let modern: Bool
    let saved: (JSONValue?) -> Void
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme

    private func t(_ key: String) -> String { manager.store.t(key) }

    var body: some View {
        NavigationStack {
            Form {
                if let url = draft.url {
                    Section {
                        Text(url).textSelection(.enabled).lineLimit(1)
                        HStack {
                            Button(t("Copy link")) { UIPasteboard.general.string = url; manager.store.toast = t("Copied") }
                            Spacer()
                            if let link = URL(string: url) { ShareLink(t("Share"), item: link) }
                        }
                        .buttonStyle(.borderless)
                    }
                }
                Section(t("Link name")) {
                    TextField(t("Link name"), text: $draft.title)
                }
                Section {
                    ForEach(shareable) { peer in
                        Button {
                            if draft.peers.contains(peer.id) { draft.peers.remove(peer.id) } else { draft.peers.insert(peer.id) }
                        } label: {
                            HStack {
                                if modern { TGModernChatAvatar(store: manager.store, chat: peer.chat, size: 32) }
                                Text(peer.name).foregroundStyle(modern ? Color.primary : theme.text)
                                Spacer()
                                Image(systemName: draft.peers.contains(peer.id) ? "checkmark.circle.fill" : "circle")
                            }
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                    }
                } header: { Text(t("Chats")) } footer: {
                    Text(t("Anyone with this link can add the folder and join the chats you choose."))
                }
                if let url = draft.url {
                    Section {
                        Button(t("Delete link"), role: .destructive) {
                            Task {
                                saved(await manager.run {
                                    try await manager.api.deleteFolderLink(folder: .number(Double(folder)), url: .string(url),
                                                                           account: manager.account)
                                })
                                dismiss()
                            }
                        }
                    }
                }
            }
            .tgAccountFormLook(modern: modern, theme: theme)
            .navigationTitle(draft.url == nil ? t("Create an invite link") : t("Invite link"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(t("Cancelar")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(t("Save")) {
                        Task {
                            let value = await manager.run {
                                try await manager.api.saveFolderLink(
                                    folder: .number(Double(folder)), peers: .array(draft.peers.map { .number(Double($0)) }),
                                    title: .string(draft.title), url: draft.url.map { .string($0) }, account: manager.account)
                            }
                            guard value != nil else { return }
                            saved(value)
                            dismiss()
                        }
                    }
                    .disabled(draft.peers.isEmpty || manager.busy)
                }
            }
        }
    }
}

/// A t.me/addlist link: the folder it adds (or the chats new to one already added) and «Add folder».
@available(iOS 17.0, *)
struct TGFolderJoinSheet: View {
    @StateObject private var manager: TGFolderManager
    let url: String
    let modern: Bool
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @State private var preview: JSONValue?
    @State private var chosen: Set<Int64> = []

    init(store: TGStore, url: String, modern: Bool) {
        _manager = StateObject(wrappedValue: TGFolderManager(store: store))
        self.url = url
        self.modern = modern
    }

    private func t(_ key: String) -> String { manager.store.t(key) }
    private var peers: [TGFolderPeer] { TGFolderPeer.list(preview?["peers"]) }
    private var already: Bool { preview?["folder"]?.int != nil }

    var body: some View {
        NavigationStack {
            List {
                Section {
                    VStack(spacing: 8) {
                        Text(preview?["icon"]?.string.flatMap { $0.isEmpty ? nil : $0 } ?? "📁").font(.system(size: 52))
                        Text(already ? t("Add chats to folder") : (preview?["title"]?.string ?? ""))
                            .font(modern ? .title3.bold() : theme.ems(1.2, bold: true))
                        Text(already ? t("Join the checked chats and add them to the folder?")
                                     : t("Add this folder and join the checked chats?"))
                            .multilineTextAlignment(.center).foregroundStyle(modern ? Color.secondary : theme.muted)
                    }
                    .frame(maxWidth: .infinity)
                    .listRowBackground(Color.clear)
                }
                Section(t("Chats")) {
                    ForEach(peers) { peer in
                        Button {
                            if chosen.contains(peer.id) { chosen.remove(peer.id) } else { chosen.insert(peer.id) }
                        } label: {
                            HStack {
                                if modern { TGModernChatAvatar(store: manager.store, chat: peer.chat, size: 36) }
                                Text(peer.name).foregroundStyle(modern ? Color.primary : theme.text)
                                Spacer()
                                Image(systemName: chosen.contains(peer.id) ? "checkmark.circle.fill" : "circle")
                            }
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                    }
                    if preview != nil && peers.isEmpty { Text(t("No new accessible chats in this folder.")) }
                }
            }
            .tgAccountFormLook(modern: modern, theme: theme)
            .overlay { if preview == nil { ProgressView() } }
            .navigationTitle(t("Join folder link"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(t("Cancelar")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(already ? t("Join chats") : t("Add folder")) {
                        Task {
                            let value = await manager.run {
                                try await manager.api.joinFolderLink(url: .string(url), peers: .array(chosen.map { .number(Double($0)) }),
                                                                     account: manager.account)
                            }
                            guard value != nil else { return }
                            manager.adopt(value)
                            TGHaptics.success()
                            dismiss()
                        }
                    }
                    .disabled(chosen.isEmpty || manager.busy)
                }
            }
        }
        .task {
            preview = await manager.run { try await manager.api.folderLinkPreview(url: .string(url), account: manager.account) }
            chosen = Set(peers.map(\.id))
            if preview == nil { dismiss() }
        }
    }
}

/// A Telegram chat folder link (t.me/addlist/…, tg://addlist?slug=…), which the app opens itself.
func tgIsFolderLink(_ url: URL) -> Bool {
    if url.scheme == "tg" { return url.host == "addlist" }
    guard let host = url.host?.lowercased(), ["t.me", "telegram.me", "www.t.me"].contains(host) else { return false }
    return url.path.hasPrefix("/addlist/")
}

/// 5.1: what a folder screen shows when it could not be read: why, and «Retry». Outside the disabled form, so the
/// button still works.
@available(iOS 17.0, *)
private struct TGFolderRetry: View {
    let text: String
    let retry: String
    let action: () -> Void
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(spacing: 12) {
            Text(text).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle)
            Button(retry, action: action).font(theme.font(.body, bold: true)).tint(theme.controlStrong).frame(minHeight: 44)
        }
        .padding(24)
    }
}
