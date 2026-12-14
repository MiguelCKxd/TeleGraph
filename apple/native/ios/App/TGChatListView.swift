// 4.0 phase 2a, alfa line: the chat list on iOS with TeleGraph's look: the web interface's bar
// «Title ● En linea [≡]», its search field and framed folder tab, rows over dashed lines with «*»
// pinned, «~» muted, text ticks and square counters, sheets «+-- Title --+» with «> items», all
// following Personalization (TGTheme, TGTerminal.swift). What makes it an app: a navigation stack
// (push and the swipe back from the edge, with TeleGraph's bar in place of the system's), the two
// swipe actions chosen in Personalization, a long press that opens the chat's sheet, pinned chats
// reordered by dragging («Editar» in the list's menu) and a floating button that can be carried to
// any corner. The open chat is in TGChatView.swift (phase 2b).
import SwiftUI

/// Where the stack can go from the list.
enum TGRoute: Hashable {
    case chat(TGChat)
    case archive
    /// A chat's profile, straight from the list (the swipe action «Profile»), a contact or a search.
    case profile(TGChat)
    /// The contacts (phase 3b).
    case contacts
    /// A forum's topic (phase 3e); a forum itself is a `.chat` that shows its topics.
    case topic(TGChat, TGForumTopic)
    /// A channel post's comments (phase 3j): the channel and the post.
    case comments(TGChat, Int64)
    /// «Ajustes» (phase 3n), maybe at one of its tabs.
    case settings(String?)
    /// «Dispositivos» of «Ajustes › Cuenta» (phase 3o).
    case devices
    /// «Historias» (phase 3q).
    case stories
    /// «Noticias» (phase 3r).
    case news
    /// «Calls», the history of calls (phase 3s).
    case calls
}

/// A chat, or the list of its topics when it is a group with topics (forums.js openForumList).
@available(iOS 17.0, *)
struct TGChatRoute: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let seed: TGChat
    let modern: Bool
    @ObservedObject private var forums: TGForums

    init(store: TGStore, chats: TGChatList, seed: TGChat, modern: Bool) {
        self.store = store
        self.chats = chats
        self.seed = seed
        self.modern = modern
        forums = store.forums
    }

    var body: some View {
        if forums.isForum(chats.chat(seed.id) ?? seed) {
            if modern { TGModernForumScreen(store: store, chats: chats, seed: seed) } else { TGForumScreen(store: store, chats: chats, seed: seed) }
        } else {
            if modern { TGModernChatScreen(store: store, chats: chats, seed: seed) } else { TGChatScreen(store: store, chats: chats, seed: seed) }
        }
    }
}

/// What a long press or a swipe opens: the chat's sheet, maybe straight at the mute durations.
struct TGMenuRequest: Identifiable {
    let chat: TGChat
    var muting = false
    var id: Int64 { chat.id }
}

/// The web's ticks (TICKS in app.js).
private let tgTicks = ["pending": "◷", "failed": "⚠", "sent": "✓", "read": "✓✓"]

/// The labels of the swipe actions, as Personalization names them (mobile_controls.js swipeOptions).
private let tgSwipeLabels = ["menu": "Menú del chat", "read": "Marcar como leído o no leído",
                             "archive": "Archivar o desarchivar", "mute": "Silenciar", "pin": "Fijar o desfijar",
                             "folders": "Add to folder", "profile": "Profile"]

/// The signed-in app: the list under a navigation stack, the floating button over it; on an iPad or a
/// wide window, the conversation beside the list (phase 4a, TGWide.swift).
@available(iOS 17.0, *)
struct TGHomeView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    @ObservedObject var downloads: TGDownloads
    @ObservedObject var contacts: TGContacts
    @ObservedObject var sharing: TGSharing
    @Environment(\.tgTheme) private var theme
    @StateObject private var router = TGHomeRouter()
    @State private var composing = false
    @State private var searchFocused = false
    /// The chat «Nuevo chat» found: pushed once its sheet has gone, so the two moves do not collide.
    @State private var found: TGChat?

    init(store: TGStore) {
        self.store = store
        chats = store.chats
        downloads = store.downloads
        contacts = store.contacts
        sharing = store.sharing
    }

    /// «Botón flotante» (Personalization) decides whether it is there at all.
    private var floating: Bool { theme.floatingButton && router.atList && chats.query.isEmpty && !searchFocused && chats.selection.isEmpty }

    var body: some View {
        TGHomeStacks(store: store, router: router, modern: false, tabs: TGTab.shown(store, theme), unread: chats.unreadChats,
                     barHidden: searchFocused || !chats.selection.isEmpty) {
            TGChatListView(store: store, chats: chats, archive: false, path: router.listPath, searchFocused: $searchFocused,
                           compose: { composing = true })
        } destination: { route in
            switch route {
            case .chat(let chat): TGChatRoute(store: store, chats: chats, seed: chat, modern: false)
            case .topic(let chat, let topic): TGChatScreen(store: store, chats: chats, seed: chat, topic: topic)
            case .comments(let chat, let post): TGChatScreen(store: store, chats: chats, seed: chat, comments: post)
            case .archive:
                TGChatListView(store: store, chats: chats, archive: true, path: router.listPath, searchFocused: .constant(false),
                               compose: { composing = true })
            case .profile(let chat): TGProfileScreen(store: store, chats: chats, seed: chat)
            case .contacts: TGContactsScreen(store: store, chats: chats)
            case .settings(let tab): TGSettingsScreen(store: store, tab: tab)
            case .devices: TGDevicesScreen(store: store, modern: false)
            case .stories: TGStoriesScreen(store: store, modern: false)
            case .news: TGNewsScreen(store: store, modern: false)
            case .calls: TGCallsScreen(store: store, modern: false)
            }
        } floating: {
            // Phase 3t: under the floating windows (as on Android), so it never covers a window's composer.
            if floating {
                TGFloatingButton(label: store.t("Nuevo chat")) { composing = true }
                    .transition(.scale(scale: 0.6).combined(with: .opacity))
            }
        }
        .animation(theme.spring, value: floating)
        .modifier(TGWindowWorkspace(store: store) { chat in router.open(chat) })
        // 4.2: the QR code screen; a person «Scan QR code» finds opens their card.
        .modifier(TGQRPresenter(store: store, modern: false) { chat in router.go(.profile(chat)) })
        // The floating windows push on the list's stack (the stacks set their own inside).
        .environment(\.tgNavigate) { route in router.go(route) }
        // Phase 3w: a tapped notice opens its chat in place of what was on screen (app.js openChat).
        .onReceive(store.notices.$opening) { chat in
            guard let chat else { return }
            store.notices.opening = nil
            router.show(.chat(chat))
        }
        // Phase 3p: «Diseños» of Settings leads back to Settings in the new design.
        .onAppear { if let route = store.reopened(store.theme.design) { router.show(route) } }
        .overlay(alignment: .top) {
            // Clear of the header above and of the composer or the floating button below.
            TGDownloadIndicator(store: store, downloads: downloads)
                .padding(.top, theme.emLength(3.6)).padding(.bottom, theme.emLength(3.4))
        }
        .animation(theme.spring, value: downloads.latest?.id)
        .sheet(item: $chats.actionSheet) { request in
            TGChatActionSheet(store: store, chats: chats, request: request, modern: false)
        }
        .sheet(isPresented: $downloads.showing) { TGDownloadsSheet(store: store, downloads: downloads) }
        .sheet(isPresented: $composing, onDismiss: {
            if let chat = found { router.open(chat) }
            found = nil
        }) {
            TGNewChatSheet(store: store, chats: chats) { chat in
                found = chat
                composing = false
            }
        }
        // The forms of the contacts and of new groups; what they create or find opens once they have gone.
        .sheet(item: $contacts.form, onDismiss: {
            if let route = contacts.opening { router.go(route) }
            contacts.opening = nil
        }) { form in
            TGContactFormSheet(store: store, contacts: contacts, form: form, modern: false)
        }
        // The chat that receives forwarded messages or contact cards (phase 3c).
        .sheet(item: $sharing.request, onDismiss: { sharing.cancel() }) { request in
            TGShareSheet(store: store, chats: chats, sharing: sharing, request: request, modern: false)
        }
        // Phase 3k: a secret chat's key and exporting a chat, over any screen; a secret chat closed there
        // takes its screens with it.
        .tgSecretExportSheets(store, modern: false) { peer in router.remove(peer: peer) }
        .tgWallpaperSheets(store, modern: false)
        // Phase 3n: Telegram's notification settings, from Settings, a chat's menu or a profile.
        .tgNotificationSheets(store, modern: false)
        // Phase 3s: the call on now over every screen, and the calls' sheets.
        .overlay { TGCallLayer(store: store, modern: false) }
        .tgCallSheets(store, modern: false) { chat in router.go(.profile(chat)) }
        .onChange(of: chats.account) { router.reset() }
    }
}

@available(iOS 17.0, *)
struct TGChatListView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let archive: Bool
    @Binding var path: [TGRoute]
    @Binding var searchFocused: Bool
    let compose: () -> Void
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @Environment(\.layoutDirection) private var direction
    @State private var editing: EditMode = .inactive
    @State private var menu: TGMenuRequest?
    @State private var listMenu = false
    @State private var pressed: Int64?
    @State private var pendingAction: TGChatActionRequest?
    @State private var archiveQuery = ""
    @State private var searchRevision: Int?
    @StateObject private var history = TGChatHistory()
    private var scope: String { archive ? "archived" : "chats" }
    private var showingHistory: Bool { focused && query.isEmpty }
    private var query: String { archive ? archiveQuery : chats.query }
    private func search(_ text: String) {
        if archive { archiveQuery = text } else { chats.search(text) }
    }
    private func remember(_ value: String? = nil) {
        guard searchRevision == store.revision else { return }
        chats.rememberSearch(value ?? query, scope: scope)
    }
    /// Where a sheet's choice leads once the sheet has gone.
    @State private var pending: TGRoute?
    @FocusState private var focused: Bool
    @Namespace private var tabs

    /// 4.3 (punto 18): the open shared folder's chats you are not in.
    @StateObject private var unjoined = TGFolderUnjoinedModel()
    private var rows: [TGChat] { chats.rows(archive: archive, search: query) }
    private var searching: Bool { !query.trimmingCharacters(in: .whitespaces).isEmpty }

    var body: some View {
        ZStack {
            theme.background.ignoresSafeArea()
            TGBackdrop(store: store)
            VStack(spacing: 0) {
                bar
                if !chats.selection.isEmpty {
                    TGChatSelectionBar(store: store, chats: chats, visible: rows, modern: false)
                }
                searchBox
                if !archive && !chats.folders.isEmpty && !searching { folderTabs }
                list
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .task(id: showingHistory ? store.revision : nil) { await history.load(store, scope: scope, active: showingHistory) }
        .task { if archive { await chats.loadArchived() } }
        .onDisappear { chats.selection.removeAll(); if archive { chats.closeArchive() } }
        .onChange(of: focused) { _, value in
            searchFocused = value
            if value { searchRevision = store.revision } else { remember(); searchRevision = nil }
        }
        .sheet(item: $menu, onDismiss: go) { request in
            TGChatMenu(store: store, chats: chats, request: request, searching: searching,
                       select: { chats.toggleSelection($0) }, action: { pendingAction = $0 }) { route in pending = route }
        }
        .sheet(isPresented: $listMenu, onDismiss: go) {
            TGSheet(title: theme.presentation.listTitle.isEmpty ? theme.name : theme.presentation.listTitle) {
                TGListMenu(store: store, chats: chats, canEdit: rows.contains(where: \.pinned) && !searching,
                           edit: { withAnimation(theme.spring) { editing = .active } }, compose: compose) { route in pending = route }
            }
        }
    }

    private func go() {
        if let pendingAction { chats.present(pendingAction); self.pendingAction = nil }
        if let route = pending { path.append(route) }
        pending = nil
    }

    private var loading: Bool {
        archive ? chats.archived == nil : !chats.loaded && store.connection != "offline"
    }

    // MARK: bar and search

    private var bar: some View {
        TGBar {
            if archive { TGSymbolButton("<", label: store.t("Volver")) { dismiss() } }
            TGBarTitle(archive ? store.t("Archivados") : theme.presentation.listTitle.isEmpty ? theme.name : theme.presentation.listTitle)
            if !archive { TGConnectionStatus(store: store) { Task { await chats.reconnect() } } }
            if editing.isEditing {
                TGButton(store.t("Listo"), primary: true) { withAnimation(theme.spring) { editing = .inactive } }
            } else if !archive {
                if theme.presentation.primaryAction == "compose" {
                    TGSymbolButton("✎", label: store.t("Nuevo chat"), action: compose)
                    TGSymbolButton("⋯", label: store.t("More options")) { listMenu = true }
                } else {
                    TGSymbolButton("≡", label: store.t("More options")) { listMenu = true }
                }
            }
        }
    }

    /// The search field under the bar (`.search`), always there as on the web.
    private var searchBox: some View {
        HStack(spacing: 0) {
            TextField("", text: Binding(get: { query }, set: search),
                      prompt: TGPrompt(store.t("Buscar"), theme))
                .focused($focused)
                .submitLabel(.search)
                .onSubmit { remember() }
            if !query.isEmpty {
                Button { search("") } label: {
                    Text("×").font(theme.ems(1.2)).foregroundStyle(theme.muted).frame(minWidth: 28, minHeight: 28)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(store.t("Cerrar"))
            }
        }
        .tgField(focused: focused)
        .padding(.horizontal, theme.emLength(0.6))
        .padding(.vertical, theme.emLength(0.5))
        .background(theme.bar)
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    /// The folders (`.tabs`): the chosen one is framed in the text colour, and the frame slides to the
    /// next one.
    private var folderTabs: some View {
        ScrollViewReader { reader in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: theme.emLength(0.2)) {
                    tab(nil, store.t("Todos los chats"))
                    ForEach(chats.folders) { folder in tab(folder.id, folder.title) }
                }
                .padding(.horizontal, theme.emLength(0.5))
                .padding(.vertical, theme.emLength(0.3))
            }
            .onChange(of: chats.folder, initial: true) { _, id in
                withAnimation(theme.spring) { reader.scrollTo(id ?? -1, anchor: .center) }
            }
        }
        .background(theme.bar)
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    private func tab(_ id: Int64?, _ title: String) -> some View {
        let on = chats.folder == id
        let folder = chats.folders.first { $0.id == id }
        return Button {
            TGHaptics.tap()
            withAnimation(theme.spring) { chats.folder = id }
        } label: {
            HStack(spacing: 5) {
                TGInlineLabel(store: store, text: title, emoji: folder?.emoji ?? [])
                    .font(theme.ems(1, bold: on))
                    .foregroundStyle(on ? theme.strong : theme.muted)
                    .lineLimit(1)
                if let folder { TGFolderCount(unread: folder.unreadChats(in: chats.chats), modern: false) }
            }
                .padding(.horizontal, theme.emLength(0.6))
                .frame(minHeight: max(theme.presentation.buttonHeight, theme.emLength(2.25)))
                .background {
                    if on { theme.buttonShape.stroke(theme.text, lineWidth: 1).matchedGeometryEffect(id: "frame", in: tabs) }
                }
                .contentShape(theme.buttonShape)
        }
        .buttonStyle(.plain)
        .id(id ?? -1)
        .accessibilityAddTraits(on ? [.isSelected, .isButton] : .isButton)
    }

    // MARK: rows

    /// Pinned chats move only while «Editar» is on: otherwise a long press opens the chat's sheet.
    private var mover: ((IndexSet, Int) -> Void)? {
        guard editing.isEditing else { return nil }
        return { source, destination in move(from: source, to: destination) }
    }

    private var list: some View {
        List {
            if showingHistory {
                TGChatSearchHistory(store: store, history: history, scope: scope, choose: { value in
                    search(value); remember(value)
                }, open: { path.append(.chat($0)) })
            }
            if rows.isEmpty {
                TGEmpty(text: store.t(loading ? "Cargando..." : "No hay chats."), busy: loading)
                    .frame(minHeight: 120)
                    .plainRow(theme)
            }
            ForEach(rows) { chat in row(chat) }
                .onMove(perform: mover)
            if !archive && query.trimmingCharacters(in: .whitespaces).isEmpty {
                TGFolderUnjoined(store: store, chats: chats, model: unjoined, modern: false) { path.append(.chat($0.chat)) }
            }
            if !archive && chats.query.trimmingCharacters(in: .whitespaces).count >= 2 { globalResults }
            // The floating button never hides the last row.
            Color.clear.frame(height: 80).plainRow(theme)
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .scrollDismissesKeyboard(.immediately)
        .environment(\.editMode, $editing)
        .environment(\.defaultMinListRowHeight, 1)
        .animation(theme.spring, value: rows.map(\.id))
        .refreshable { await chats.refresh() }
        .task(id: archive ? nil : chats.folder) { if !archive { await unjoined.load(store, chats: chats) } }
    }

    private func row(_ chat: TGChat) -> some View {
        // The finger's direction on screen; in right-to-left layouts the leading edge is the right.
        let rtl = direction == .rightToLeft
        let leading = rtl ? theme.swipeLeft : theme.swipeRight
        let trailing = rtl ? theme.swipeRight : theme.swipeLeft
        return TGChatRow(store: store, looks: store.rowLooks, chat: chat, typing: chats.isTyping(chat.id), doing: chats.activity(chat.id, store.t),
                         tags: theme.folderTags ? chats.tags(chat.id) : [])
            .padding(.leading, chats.selection.isEmpty ? 0 : theme.emLength(2.4))
            .overlay(alignment: .leading) {
                if !chats.selection.isEmpty {
                    Text(chats.selection.contains(chat.id) ? "[x]" : "[ ]")
                        .foregroundStyle(theme.strong).padding(.leading, 6).accessibilityHidden(true)
                }
            }
            .background((pressed == chat.id || chats.selection.contains(chat.id)) ? theme.selected : .clear)
            .contentShape(Rectangle())
            .onTapGesture {
                if !chats.selection.isEmpty { chats.toggleSelection(chat.id) }
                else if !editing.isEditing { remember(); path.append(.chat(chat)) }
            }
            .accessibilityAddTraits(chats.selection.contains(chat.id) ? .isSelected : [])
            .onLongPressGesture(minimumDuration: 0.45) {
                guard !editing.isEditing else { return }
                TGHaptics.tap()
                menu = TGMenuRequest(chat: chat)
            } onPressingChanged: { pressing in
                pressed = pressing && !editing.isEditing ? chat.id : nil
            }
            .plainRow(theme)
            .moveDisabled(!chat.pinned || searching)
            .swipeActions(edge: .leading, allowsFullSwipe: true) { swipe(leading, chat) }
            .swipeActions(edge: .trailing, allowsFullSwipe: true) { swipe(trailing, chat) }
            .accessibilityElement(children: .combine)
            .accessibilityAddTraits(.isButton)
            .accessibilityActions {
                if chats.selection.isEmpty {
                    Button(store.t(chat.hasUnread ? "Marcar como leido" : "Marcar como no leido")) {
                        Task { chat.hasUnread ? await chats.markRead(chat) : await chats.markUnread(chat) }
                    }
                    Button(store.t(chat.pinned ? "Desfijar" : "Fijar")) { Task { await chats.pin(chat, !chat.pinned) } }
                    Button(store.t(chat.archived ? "Desarchivar" : "Archivar")) { Task { await chats.archive(chat, !chat.archived) } }
                    Button(store.t(chat.muted ? "Activar sonido" : "Silenciar")) { perform("mute", chat) }
                    if chat.pinned && !searching {
                        if rows.first?.id != chat.id {
                            Button(store.t("Move pin up")) { Task { await chats.movePin(chat, by: -1) } }
                        }
                        if rows.prefix(while: { $0.pinned }).last?.id != chat.id {
                            Button(store.t("Move pin down")) { Task { await chats.movePin(chat, by: 1) } }
                        }
                    }
                }
            }
            .accessibilityAction(named: store.t("Menú del chat")) { menu = TGMenuRequest(chat: chat) }
    }

    /// One of the two swipe actions of Personalization («Al deslizar un chat hacia la derecha /
    /// izquierda»), named as there, on the selection colour.
    @ViewBuilder
    private func swipe(_ action: String, _ chat: TGChat) -> some View {
        if action != "none" && !editing.isEditing {
            Button { perform(action, chat) } label: { Text(store.t(tgSwipeLabels[action] ?? "Menú del chat")) }
                .tint(theme.selected)
        }
    }

    private func perform(_ action: String, _ chat: TGChat) {
        TGHaptics.tap()
        switch action {
        case "read": Task { chat.hasUnread ? await chats.markRead(chat) : await chats.markUnread(chat) }
        case "archive": Task { await chats.archive(chat, !chat.archived) }
        case "pin": Task { await chats.pin(chat, !chat.pinned) }
        case "mute":
            if chat.muted { Task { await chats.mute(chat, false) } } else { menu = TGMenuRequest(chat: chat, muting: true) }
        case "folders": chats.present(chats.request(.folders, peers: [chat.id]))
        case "profile": path.append(.profile(chat))
        default: menu = TGMenuRequest(chat: chat)  // menu; folders: the chat's menu has «Add to folder»
        }
    }

    /// A pinned row dropped elsewhere: as many places as it moved, kept among the pinned ones.
    private func move(from source: IndexSet, to destination: Int) {
        let list = rows
        guard let index = source.first, list.indices.contains(index), list[index].pinned else { return }
        let pinned = list.prefix { $0.pinned }.count
        let target = min(max(destination > index ? destination - 1 : destination, 0), pinned - 1)
        guard target != index else { return }
        TGHaptics.tap()
        Task { await chats.movePin(list[index], by: target - index) }
    }

    @ViewBuilder
    private var globalResults: some View {
        TGSectionTitle(store.t("Search in Telegram")).plainRow(theme)
        if let found = chats.global {
            if found.chats.isEmpty && found.messages.isEmpty {
                TGEmpty(text: store.t("Sin resultados.")).plainRow(theme)
            }
            ForEach(found.chats) { chat in
                Button { remember(); path.append(.chat(chat)) } label: { TGChatRow(store: store, looks: store.rowLooks, chat: chat, typing: false, compact: true) }
                    .buttonStyle(TGItemPressStyle())
                    .plainRow(theme)
            }
            ForEach(found.messages) { item in
                let chat = TGChat(found: item)
                Button { remember(); path.append(.chat(chat)) } label: { TGChatRow(store: store, looks: store.rowLooks, chat: chat, typing: false) }
                    .buttonStyle(TGItemPressStyle())
                    .plainRow(theme)
            }
        } else {
            TGEmpty(text: "", busy: true).plainRow(theme)
        }
    }
}

@available(iOS 17.0, *)
private extension View {
    /// A list row that is only what it draws: no system background, separator or insets.
    func plainRow(_ theme: TGTheme) -> some View {
        listRowInsets(EdgeInsets())
            .listRowSeparator(.hidden)
            .listRowBackground(Color.clear)
    }
}

/// The list's menu (≡): the archive, Saved Messages, reordering the pinned chats, reconnecting and
/// «Diseños», which turns the sheet into the designs to choose («[x]» marks the one in use).
@available(iOS 17.0, *)
struct TGListMenu: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let canEdit: Bool
    let edit: () -> Void
    let compose: () -> Void
    let open: (TGRoute) -> Void
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @State private var choosingDesign = false

    var body: some View {
        if choosingDesign {
            ForEach(TGDesign.builtin) { design in
                TGSheetItem((design.id == theme.design ? "[x] " : "[ ] ") + store.t(design.name)) {
                    dismiss()
                    if design.id != theme.design { Task { await store.setDesign(design.id) } }
                }
            }
            TGSheetItem(store.t("Cancelar")) { dismiss() }
        } else {
            items
        }
    }

    /// 4.0.1: what the bottom tabs already open leaves the menu.
    private var tabs: [TGTab] { TGTab.shown(store, theme) }

    @ViewBuilder private var items: some View {
        // Without the floating button (and without «✎» in the bar) a new chat starts here.
        if !theme.floatingButton && theme.presentation.primaryAction != "compose" {
            TGSheetItem(store.t("Nuevo chat")) { dismiss(); compose() }
        }
        if !tabs.contains(.contacts) { TGSheetItem(store.t("Contactos")) { open(.contacts); dismiss() } }
        TGSheetItem(store.t("Nuevo grupo")) { dismiss(); later { store.contacts.form = .community(channel: false) } }
        TGSheetItem(store.t("New channel")) { dismiss(); later { store.contacts.form = .community(channel: true) } }
        TGSheetItem(store.t("Archivados")) { open(.archive); dismiss() }
        // 4.2: with every tab hidden the bar is gone, so they come back from here (only when one is hidden).
        if theme.tabBar && !store.hiddenTabs.isEmpty {
            TGSheetItem(store.t("Show hidden tabs")) { store.hiddenTabs = []; dismiss() }
        }
        TGSheetItem(store.t("Windows")) { dismiss(); later { store.windows.listing = true } }
        if !tabs.contains(.news) { TGSheetItem(store.t("Noticias")) { open(.news); dismiss() } }
        if store.calls.historyOn && !tabs.contains(.calls) { TGSheetItem(store.t("Calls")) { open(.calls); dismiss() } }
        if store.storiesOn && !tabs.contains(.stories) { TGSheetItem(store.t("Stories")) { open(.stories); dismiss() } }
        TGSheetItem(store.t("Descargas")) {
            dismiss()
            // Once this sheet has gone: two sheets cannot rise at once.
            Task {
                try? await Task.sleep(nanoseconds: 450_000_000)
                store.downloads.show()
            }
        }
        TGSheetItem(store.t("Saved Messages")) {
            Task {
                if let me = await chats.savedMessages() { open(.chat(me)) }
                dismiss()
            }
        }
        if canEdit { TGSheetItem(store.t("Editar")) { dismiss(); edit() } }
        TGSheetItem(store.t("Reconnect")) { dismiss(); Task { await chats.reconnect() } }
        if !tabs.contains(.settings) { TGSheetItem(store.t("Ajustes")) { open(.settings(nil)); dismiss() } }
        TGSheetItem(store.t("Diseños")) { withAnimation(theme.spring) { choosingDesign = true } }
        TGSheetItem(store.t("Cancelar")) { dismiss() }
    }

    /// Once this sheet has gone: two sheets cannot rise at once.
    private func later(_ action: @escaping @MainActor () -> Void) {
        Task {
            try? await Task.sleep(nanoseconds: 450_000_000)
            action()
        }
    }
}

/// One chat (`.row`): photo, name, typing or online, ticks and time over the last message (or the
/// draft in red), «*» pinned, «~» muted and the counter.
@available(iOS 17.0, *)
struct TGChatRow: View {
    /// 4.2: not observed: rows draw again when their chat, `looks` (texts and name colours) or the theme
    /// changes, not with every change of the store (a toast, a busy mark, the connection).
    let store: TGStore
    var looks = 0
    let chat: TGChat
    let typing: Bool
    /// 4.0.1: what someone is doing there («escribiendo…», «grabando un audio…»), said instead of the last message.
    var doing: String? = nil
    /// 4.0.1: «Etiquetas de carpetas»: the folders the chat is in.
    var tags: [TGFolder] = []
    var compact = false
    @Environment(\.tgTheme) private var theme

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let look = theme.presentation
        HStack(alignment: .center, spacing: theme.emLength(0.6)) {
            if look.listAvatars {
                TGChatAvatar(store: store, chat: chat, size: look.avatarSize > 0 ? look.avatarSize : theme.emLength(2.6),
                             online: theme.listActivity && chat.online)
            }
            VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
                HStack(spacing: 0) {
                    TGInlineLabel(store: store, text: chat.isSelf ? store.t("Saved Messages") : chat.name, emoji: chat.nameEmoji, status: chat.emojiStatus)
                        .font(theme.ems(1, px: look.nameFontSize, weight: look.titleWeight))
                        .foregroundStyle(chat.isSelf ? theme.title : store.peerPalette.apply(chat.peerStyle).nameColor(dark: theme.dark) ?? theme.title).lineLimit(typeSize.isAccessibilitySize ? nil : 1)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    if !typeSize.isAccessibilitySize { metadata(spaced: true) }
                }
                // Phase 4b: with the accessibility text sizes the name takes the whole width (beside the time it broke
                // in the middle of its words) and the time goes under it.
                if typeSize.isAccessibilitySize {
                    HStack(spacing: theme.emLength(0.4)) { metadata(spaced: false) }
                }
                if !compact {
                    HStack(alignment: .center, spacing: 0) {
                        preview
                            .font(theme.ems(1, px: look.previewFontSize))
                            .lineLimit(typeSize.isAccessibilitySize ? nil : look.previewLines)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        let flags = (chat.pinned ? "*" : "") + (chat.muted ? "~" : "")
                        if !flags.isEmpty {
                            Text(flags).font(theme.ems(1)).foregroundStyle(theme.muted)
                                .padding(.leading, theme.emLength(0.5))
                                // Phase 4b: VoiceOver said «Fijar» and «Silenciar», what to do and not what is; the
                                // row's actions already say it («Desfijar», «Activar sonido»).
                                .accessibilityHidden(true)
                        }
                        if look.listBadges, let count {
                            Text(count).font(theme.ems(0.85, bold: true)).foregroundStyle(theme.background)
                                .padding(.horizontal, theme.emLength(0.4))
                                .background(chat.muted ? theme.muted : theme.badge)
                                .padding(.leading, theme.emLength(0.5))
                                .contentTransition(.numericText())
                        }
                    }
                    if !tags.isEmpty { TGFolderTags(tags: tags, modern: false) }
                }
            }
        }
        .padding(theme.emLength(0.7))
        .frame(minHeight: look.rowHeight, alignment: .center)
        .tgSeparator(theme, inset: look.separatorInset)
        .contentShape(Rectangle())
    }

    /// Online or typing, the ticks and the time, after the name (`spaced`) or on their own line.
    @ViewBuilder private func metadata(spaced: Bool) -> some View {
        if let activity {
            Text(activity).font(theme.ems(0.85)).foregroundStyle(theme.strong)
                .padding(.leading, spaced ? theme.emLength(0.5) : 0)
                .accessibilityLabel(store.t(typing ? "Typing…" : "Online"))
        }
        if let tick = tgTicks[chat.status] {
            Text(tick).font(theme.ems(0.8))
                .foregroundStyle(chat.status == "read" ? theme.strong : chat.status == "failed" ? theme.danger : theme.muted)
                .tracking(chat.status == "failed" ? 0 : -0.15 * theme.em * 0.8)
                .padding(.leading, spaced ? theme.emLength(0.3) : 0)
                // Phase 4b: a screen reader hears what went wrong, not marks; sent and read go unsaid, as in the chat.
                .accessibilityLabel(store.t(chat.status == "failed" ? "No enviado" : "Pendiente de envio"))
                .accessibilityHidden(chat.status == "sent" || chat.status == "read")
        }
        if theme.presentation.listTimes {
            Text(TGChatTime.short(chat.date)).font(theme.ems(0.8, px: theme.presentation.metadataFontSize))
                .foregroundStyle(theme.secondary)
                .padding(.leading, spaced ? theme.emLength(0.5) : 0)
        }
    }

    /// After the name: «···» while someone acts without a known action, and «●» online when the list has no photos
    /// to put the dot on (4.0.1: the action itself goes in place of the last message).
    private var activity: String? {
        guard theme.listActivity else { return nil }
        if typing && doing == nil { return "···" }
        return chat.online && !theme.presentation.listAvatars ? "●" : nil
    }

    private var count: String? {
        if chat.unread > 0 { return String(chat.unread) }
        return chat.unreadMark ? "•" : nil
    }

    @ViewBuilder private var preview: some View {
        if theme.listActivity, let doing { Text(doing).foregroundStyle(theme.strong) }
        else if !chat.draft.isEmpty {
            TGInlineLabel(store: store, text: chat.draft, emoji: chat.draftEmoji, prefix: Text(store.t("Draft") + ": ")).foregroundStyle(theme.danger)
        } else {
            TGInlineLabel(store: store, text: chat.preview, emoji: chat.previewEmoji,
                          prefix: Text(chat.out && !chat.preview.isEmpty ? store.t("Tu") + ": " : "")).foregroundStyle(theme.secondary)
        }
    }
}

/// The chat's photo (/avatar, with «Button corners») over its initials in a circle on Telegram's
/// gradient while it loads or when there is none, as the web's avatar().
@available(iOS 17.0, *)
struct TGChatAvatar: View {
    /// 4.2: not observed: every change of the store drew every photo of the list again (only the account is read).
    let store: TGStore
    let chat: TGChat
    var size: CGFloat = 44
    /// 4.0.1: the online dot on the photo, as Telegram's list.
    var online = false
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let colors = TGChat.palette[chat.paletteIndex]
        let initials = ZStack {
            LinearGradient(colors: [Color(hex: colors.0), Color(hex: colors.1)], startPoint: .top, endPoint: .bottom)
            Text(chat.initials).font(.system(size: size * 0.36, weight: .semibold)).foregroundStyle(.white)
        }
        .clipShape(Circle())
        Group {
            if let photo = chat.photo, let account = store.account {
                TGCachedImage(url: store.client.resource("/avatar", ["peer": String(chat.id), "account_key": account, "p": photo]),
                              side: size) { initials }
                    .clipShape(theme.buttonShape)
            } else {
                initials
            }
        }
        .frame(width: size, height: size)
        .accessibilityHidden(true)
        .overlay(alignment: .bottomTrailing) {
            if online && !chat.isSelf {
                TGOnlineDot(size: size, ring: theme.background)
                    .accessibilityLabel(store.t("Online"))
            }
        }
    }
}

/// 4.2: the pictures of the lists (chat and account photos), decoded at the size they are shown and kept in
/// memory, so a row that scrolls back in has its photo at once: `AsyncImage` keeps nothing, so each row loaded and
/// decoded it again on the way in and showed the initials meanwhile (frames dropped, photos blinking).
@available(iOS 17.0, *)
@MainActor enum TGPictureCache {
    /// Photos of about 54 points at 3× take some 100 KB each: a few hundred cover several screens of rows.
    private static let mostPictures = 400
    private static let pictures: NSCache<NSString, UIImage> = {
        let cache = NSCache<NSString, UIImage>()
        cache.countLimit = mostPictures
        return cache
    }()
    private static var loading: [NSString: Task<UIImage?, Never>] = [:]

    static func key(_ url: URL, side: CGFloat) -> NSString { "\(url.absoluteString)#\(Int(side.rounded()))" as NSString }

    static func cached(_ url: URL, side: CGFloat) -> UIImage? { pictures.object(forKey: key(url, side: side)) }

    /// The picture, from memory or loaded once however many rows ask for it at the same time; nil when it fails.
    static func load(_ url: URL, side: CGFloat, scale: CGFloat) async -> UIImage? {
        let name = key(url, side: side)
        if let image = pictures.object(forKey: name) { return image }
        if let running = loading[name] { return await running.value }
        let pixels = side * scale
        let task = Task.detached(priority: .userInitiated) { () -> UIImage? in
            guard let (data, response) = try? await URLSession.shared.data(from: url),
                  ((response as? HTTPURLResponse)?.statusCode ?? 200) < 400,
                  let image = UIImage(data: data) else { return nil }
            // Scaled and decoded here, off the main thread, so drawing it while scrolling costs nothing.
            let smallest = min(image.size.width * image.scale, image.size.height * image.scale)
            guard smallest > pixels, pixels > 0 else { return await image.byPreparingForDisplay() ?? image }
            let ratio = pixels / smallest
            let size = CGSize(width: (image.size.width * image.scale * ratio).rounded(),
                              height: (image.size.height * image.scale * ratio).rounded())
            return await image.byPreparingThumbnail(ofSize: size) ?? image
        }
        loading[name] = task
        let image = await task.value
        loading[name] = nil
        if let image { pictures.setObject(image, forKey: name) }
        return image
    }
}

/// 4.2: a list picture through `TGPictureCache`, with `placeholder` (the initials) only while it is not loaded yet.
@available(iOS 17.0, *)
struct TGCachedImage<Placeholder: View>: View {
    let url: URL
    let side: CGFloat
    @ViewBuilder let placeholder: () -> Placeholder
    @State private var loaded: UIImage?
    @Environment(\.displayScale) private var scale

    var body: some View {
        Group {
            if let image = loaded ?? TGPictureCache.cached(url, side: side) {
                Image(uiImage: image).resizable().scaledToFill()
            } else {
                placeholder()
            }
        }
        .task(id: TGPictureCache.key(url, side: side)) {
            loaded = await TGPictureCache.load(url, side: side, scale: scale)
        }
    }
}

/// 4.0.1: «en línea» on a chat's photo: a green dot ringed with the list's background, as Telegram draws it.
struct TGOnlineDot: View {
    let size: CGFloat
    let ring: Color

    var body: some View {
        let side = max(13, size * 0.32)
        Circle().fill(Color(red: 0.2, green: 0.78, blue: 0.35))
            .frame(width: side, height: side)
            .overlay(Circle().strokeBorder(ring, lineWidth: max(2, side * 0.14)))
    }
}

/// 4.0.1: «Etiquetas de carpetas»: the folders a chat is in, each in its colour (none: the muted one), under the row.
/// Classic writes them as terminal tags («[Trabajo]»); Modern as Telegram's small rounded labels.
@available(iOS 17.0, *)
struct TGFolderTags: View {
    let tags: [TGFolder]
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        HStack(spacing: theme.emLength(0.35)) {
            ForEach(tags) { folder in
                let color = folder.color.map { TGFolder.tagColor($0) } ?? theme.muted
                if modern {
                    Text(folder.tag).font(.system(size: 11, weight: .semibold)).foregroundStyle(color).lineLimit(1)
                        .padding(.horizontal, 5).padding(.vertical, 1.5)
                        .background(color.opacity(0.14), in: RoundedRectangle(cornerRadius: 4, style: .continuous))
                } else {
                    Text("[" + folder.tag + "]").font(theme.ems(0.75)).foregroundStyle(color).lineLimit(1)
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .combine)
    }
}

/// One counter for the folder strip in both designs. It follows the user's badge colour.
@available(iOS 17.0, *)
struct TGFolderCount: View {
    let unread: Int
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if unread > 0 {
            if modern {
                Text(verbatim: String(unread)).font(theme.font(.caption, bold: true)).foregroundStyle(theme.background)
                    .padding(.horizontal, 5).frame(minWidth: 18, minHeight: 18).background(theme.modernBadge, in: Capsule())
            } else {
                Text(verbatim: String(unread)).font(theme.ems(0.75, bold: true)).foregroundStyle(theme.background)
                    .padding(.horizontal, 4).background(theme.strong)
            }
        }
    }
}

@available(iOS 17.0, *)
extension TGFolder {
    func unreadChats(in list: [TGChat]) -> Int {
        list.lazy.filter { $0.hasUnread && !$0.muted && chats.contains($0.id) }.count
    }

    /// The SwiftUI colour of a tag colour index (0-6).
    static func tagColor(_ index: Int) -> Color {
        let value = tagColors[max(0, min(index, tagColors.count - 1))]
        return Color(red: Double((value >> 16) & 0xFF) / 255, green: Double((value >> 8) & 0xFF) / 255,
                     blue: Double(value & 0xFF) / 255)
    }
}

/// A chat's last message as the web draws a message (`.msg`), in the long-press sheet of the list.
@available(iOS 17.0, *)
struct TGChatPreviewMessage: View {
    @ObservedObject var store: TGStore
    let chat: TGChat
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: theme.emLength(0.6)) {
                Text(chat.out ? store.t("Tú") : chat.name).font(theme.ems(0.82, bold: true))
                    .foregroundStyle(chat.out ? theme.strong : chat.peerStyle.nameColor(dark: theme.dark) ?? theme.strong).lineLimit(1)
                Text(TGChatTime.clock(chat.date)).font(theme.ems(0.82)).foregroundStyle(theme.muted)
            }
            TGInlineLabel(store: store, text: chat.preview, emoji: chat.previewEmoji).font(theme.ems(1)).foregroundStyle(theme.text).tgMessageText(theme)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, theme.emLength(0.45))
        .padding(.vertical, theme.emLength(0.35))
        // «Burbujas»: the message in its bubble with «Bubble corners»; off, the web's plain line.
        .background(theme.bubbles ? (chat.out ? theme.selected : theme.panel) : .clear,
                    in: RoundedRectangle(cornerRadius: theme.bubbleRadius, style: .continuous))
        .overlay(alignment: .leading) { if chat.out && !theme.bubbles { Rectangle().fill(theme.line).frame(width: 2) } }
        .accessibilityElement(children: .combine)
    }
}

/// A long press: «+-- Chat --+», its last message, then «> actions» (mute leads to its durations).
@available(iOS 17.0, *)
struct TGChatMenu: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let request: TGMenuRequest
    let searching: Bool
    var select: ((Int64) -> Void)? = nil
    var action: ((TGChatActionRequest?) -> Void)? = nil
    let open: (TGRoute) -> Void
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgNavigate) private var navigate
    @State private var muting = false
    /// Phase 3j: «Clear history», «Leave» or «Delete chat», asked in the same sheet before it happens.
    @State private var ending: TGEnding?

    var body: some View {
        let chat = request.chat
        TGScrollableChatMenu(title: ending.map { store.question($0) } ?? chat.name) {
            if let ending {
                VStack(spacing: 0) {
                    TGSheetItem(store.label(ending), danger: true) { finish { _ = await store.end(ending) } }
                    TGSheetItem(store.t("Cancelar")) { dismiss() }
                }
                .transition(.opacity)
            } else {
                options(chat)
            }
        }
    }

    @ViewBuilder
    private func options(_ chat: TGChat) -> some View {
            if !chat.preview.isEmpty {
                Button { open(.chat(chat)); dismiss() } label: { TGChatPreviewMessage(store: store, chat: chat) }
                    .buttonStyle(TGItemPressStyle())
                    .padding(.horizontal, theme.emLength(0.4))
                    .padding(.bottom, theme.emLength(0.4))
                    .accessibilityHint(store.t("Abrir chat"))
            }
            VStack(spacing: 0) {
                if muting || request.muting {
                    ForEach([("For 1 hour", 3600), ("For 8 hours", 8 * 3600), ("For 1 day", 86400), ("For 7 days", 7 * 86400)], id: \.1) { item in
                        TGSheetItem(store.t(item.0)) { finish { await chats.mute(chat, true, duration: item.1) } }
                    }
                    TGSheetItem(store.t("Forever")) { finish { await chats.mute(chat, true) } }
                    TGSheetItem(store.t("Cancelar")) {
                        if request.muting { dismiss() } else { withAnimation(theme.spring) { muting = false } }
                    }
                } else {
                    if let select {
                        TGSheetItem(store.t("Select")) { select(chat.id); dismiss() }
                    }
                    // 4.3: Web's «Vista previa»: the chat opens without marking it as read.
                    TGSheetItem(store.t("Preview")) {
                        store.conversation.previewNext = chat.id
                        open(.chat(chat)); dismiss()
                    }
                    // 4.3: the chat's messages for later, over the chat once it is open.
                    if chat.kind != "secret" {
                        TGSheetItem(store.t("Scheduled messages")) {
                            store.conversation.scheduledNext = chat.id
                            open(.chat(chat)); dismiss()
                        }
                    }
                    if let action {
                        TGSheetItem(store.t("Add to folder")) { action(chats.request(.folders, peers: [chat.id])); dismiss() }
                        if chat.kind != "secret" {
                            TGSheetItem(store.t("Mostrar en Apple TV")) {
                                action(chats.request(.television(chat, nil), peers: [chat.id])); dismiss()
                            }
                        }
                        TGSheetItem(store.t("Desconectar Apple TV")) {
                            let request = chats.request(.television(chat, nil), peers: [chat.id])
                            finish { await chats.disconnectTV(request) }
                        }
                    }
                    TGSheetItem(store.t(chat.hasUnread ? "Marcar como leido" : "Marcar como no leido")) {
                        finish { chat.hasUnread ? await chats.markRead(chat) : await chats.markUnread(chat) }
                    }
                    TGSheetItem(store.t(chat.pinned ? "Desfijar" : "Fijar")) { finish { await chats.pin(chat, !chat.pinned) } }
                    TGSheetItem(store.t(chat.muted ? "Activar sonido" : "Silenciar")) {
                        if chat.muted { finish { await chats.mute(chat, false) } } else { withAnimation(theme.spring) { muting = true } }
                    }
                    TGSheetItem(store.t(chat.archived ? "Desarchivar" : "Archivar")) { finish { await chats.archive(chat, !chat.archived) } }
                    if chat.pinned && !searching {
                        TGSheetItem(store.t("Move pin up")) { finish { await chats.movePin(chat, by: -1) } }
                        TGSheetItem(store.t("Move pin down")) { finish { await chats.movePin(chat, by: 1) } }
                    }
                    // Phase 3k (app.js chatTools): a secret chat with this person, its key, or exporting it.
                    ForEach(store.chatTools(chat) { started in navigate(.chat(started)) }) { tool in
                        TGSheetItem(tool.title(modern: false)) { finish { await tool.work() } }
                    }
                    // Phase 3j (app.js leaveItems): clearing, leaving or deleting it, asked first.
                    ForEach(store.endings(chat), id: \.ending.id) { item in
                        TGSheetItem(item.label, danger: true) { withAnimation(theme.spring) { ending = item.ending } }
                    }
                    TGSheetItem(store.t("Cancelar")) { dismiss() }
                }
            }
            .transition(.opacity)
    }

    private func finish(_ work: @escaping () async -> Void) {
        dismiss()
        Task { await work() }
    }
}

/// «Nuevo chat»: an @username or an international phone, then the chat opens over the list.
@available(iOS 17.0, *)
struct TGNewChatSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let open: (TGChat) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var value = "@"
    @State private var busy = false
    @FocusState private var focused: Bool

    var body: some View {
        TGSheet(title: store.t("Nuevo chat")) {
            VStack(alignment: .leading, spacing: theme.emLength(0.5)) {
                TextField("", text: $value)
                    .keyboardType(.URL)
                    .tgField(focused: focused)
                    .focused($focused)
                    .submitLabel(.go)
                    .onSubmit(go)
                    .disabled(busy)
                    .accessibilityLabel(store.t("Nuevo chat"))
                Text(store.t("Introduce un @usuario o telefono internacional.")).font(theme.ems(0.82)).foregroundStyle(theme.muted)
                HStack(spacing: theme.emLength(0.4)) {
                    if busy { TGSpinner(color: theme.strong) }
                    TGButton(store.t("Continuar"), primary: true, action: go)
                        .disabled(busy || value.trimmingCharacters(in: .whitespaces).count < 2)
                }
                .frame(maxWidth: .infinity)
            }
            .padding(.horizontal, theme.emLength(0.4))
        }
        .task {
            // After the sheet has risen: focusing during its animation may leave the keyboard down.
            try? await Task.sleep(nanoseconds: 450_000_000)
            focused = true
        }
    }

    private func go() {
        let text = value.trimmingCharacters(in: .whitespaces)
        guard !busy, text.count >= 2 else { return }
        busy = true
        Task {
            let chat = await chats.resolve(text)
            busy = false
            if let chat { open(chat) }
        }
    }
}

/// A square button over the list (the person's «Button corners»), framed in the text colour, that
/// the finger can carry to any corner; it stays where it was left.
@available(iOS 17.0, *)
struct TGFloatingButton: View {
    let label: String
    let action: () -> Void
    @Environment(\.tgTheme) private var theme
    /// 0 top leading, 1 top trailing, 2 bottom leading, 3 bottom trailing.
    @AppStorage("tg.native.floating-corner") private var corner = 3
    @GestureState private var drag: CGSize = .zero
    @State private var lifted = false

    private let size: CGFloat = 56, margin: CGFloat = 18

    var body: some View {
        GeometryReader { proxy in
            let point = place(corner, in: proxy.size)
            Group {
                if theme.presentation.controls == "icons" {
                    Image(systemName: "square.and.pencil").font(.system(size: 22)).foregroundStyle(theme.strong)
                } else {
                    Text("✎").font(theme.ems(1.5)).foregroundStyle(theme.strong)
                }
            }
            .frame(width: size, height: size)
            .background(theme.panel, in: theme.buttonShape)
            .overlay(theme.buttonShape.stroke(theme.text, lineWidth: 1))
            .shadow(color: .black.opacity(lifted ? 0.4 : 0.25), radius: lifted ? 16 : 8, y: lifted ? 8 : 4)
            .scaleEffect(lifted ? 1.12 : 1)
            .position(x: point.x + drag.width, y: point.y + drag.height)
            .onTapGesture { TGHaptics.tap(); action() }
            .gesture(
                DragGesture(minimumDistance: 6)
                    .updating($drag) { value, state, _ in state = value.translation }
                    .onChanged { _ in if !lifted { lifted = true; TGHaptics.tap() } }
                    .onEnded { value in
                        let end = CGPoint(x: point.x + value.predictedEndTranslation.width,
                                          y: point.y + value.predictedEndTranslation.height)
                        let nearest = (0..<4).min { distance(place($0, in: proxy.size), end) < distance(place($1, in: proxy.size), end) } ?? corner
                        withAnimation(theme.spring) { corner = nearest; lifted = false }
                        TGHaptics.tap()
                    }
            )
            .animation(theme.spring, value: lifted)
            .accessibilityElement()
            .accessibilityLabel(label)
            .accessibilityAddTraits(.isButton)
            .accessibilityAction { action() }
            .accessibilityValue(Text("\(corner + 1) / 4"))
            .accessibilityAdjustableAction { direction in
                switch direction {
                case .increment: corner = (corner + 1) % 4
                case .decrement: corner = (corner + 3) % 4
                @unknown default: break
                }
            }
        }
    }

    private func place(_ corner: Int, in area: CGSize) -> CGPoint {
        let x = corner % 2 == 0 ? margin + size / 2 : area.width - margin - size / 2
        let y = corner < 2 ? theme.emLength(9) + 24 + size / 2 : area.height - margin - size / 2
        return CGPoint(x: x, y: y)
    }

    private func distance(_ a: CGPoint, _ b: CGPoint) -> CGFloat { hypot(a.x - b.x, a.y - b.y) }
}

extension TGChat {
    /// A message of the global search as a row: its chat, with the message as the preview.
    init(found: TGFoundMessage) {
        self.init(id: found.peer, name: found.name)
        preview = found.text
        previewEmoji = found.emoji
        date = found.date
    }
}

/// The list's times: the hour today, the weekday this week, the date before (app.js's shortTime).
enum TGChatTime {
    nonisolated(unsafe) static var locale = Locale.current

    static func short(_ seconds: Double?) -> String {
        guard let seconds, seconds > 0 else { return "" }
        let date = Date(timeIntervalSince1970: seconds)
        if Calendar.current.isDateInToday(date) { return clock(seconds) }
        if Date().timeIntervalSince(date) < 7 * 86400 { return date.formatted(.dateTime.weekday(.abbreviated).locale(locale)) }
        return date.formatted(.dateTime.day(.twoDigits).month(.twoDigits).year(.twoDigits))
    }

    static func clock(_ seconds: Double?) -> String {
        guard let seconds, seconds > 0 else { return "" }
        let formatter = DateFormatter()
        formatter.dateFormat = "HH:mm"
        return formatter.string(from: Date(timeIntervalSince1970: seconds))
    }
}

/// The same operations, in the same order, in the menu and the original sheet.
private let tgChatBatchOptions = [
    ("archive", "Archivar", "Desarchivar", "archivebox", "tray.and.arrow.up"),
    ("mute", "Silenciar", "Activar sonido", "bell.slash", "bell"),
    ("read", "Marcar como leido", "Marcar como no leido", "envelope.open", "envelope.badge"),
    ("pin", "Fijar", "Desfijar", "pin", "pin.slash")
]

/// Shared by the canonical and modern list. Each command captures the visible account and peers at tap time.
@available(iOS 17.0, *)
struct TGChatSelectionBar: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let visible: [TGChat]
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var deleting: TGChatActionRequest?
    @State private var busy = false

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(store.t("Selected") + " · \(chats.selection.count)")
                .font(theme.font(.subheadline, bold: true))
            ViewThatFits(in: .horizontal) {
                HStack { commands }
                VStack(alignment: .leading) { commands }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(8)
        .background(theme.bar)
        .disabled(busy)
        .confirmationDialog(store.t("Delete chat") + " (\(deleting?.peers.count ?? 0))?",
                            isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }),
                            titleVisibility: .visible, presenting: deleting) { request in
            Button(store.t("Delete chat"), role: .destructive) { batch(request, "delete", true) }
            Button(store.t("Volver"), role: .cancel) {}
        }
    }

    @ViewBuilder private var commands: some View {
        command("Select all") { chats.selection = Set(visible.map(\.id)) }
        command("Desmarcar todos") { chats.selection.removeAll() }
        if modern && theme.systemMenus {
            if busy { ProgressView() }
            else if let request = chats.request(.selection(visible: visible.map(\.id)), peers: chats.selection.sorted()) {
                Menu {
                    if case let .selection(ids) = request.kind {
                        Button {
                            if chats.valid(request) { chats.selection = Set(ids) }
                        } label: { Label(store.t("Select all"), systemImage: "checkmark.circle") }
                    }
                    ForEach(tgChatBatchOptions, id: \.0) { option in
                        Button { batch(request, option.0, true) } label: { Label(store.t(option.1), systemImage: option.3) }
                        Button { batch(request, option.0, false) } label: { Label(store.t(option.2), systemImage: option.4) }
                    }
                    Button { chats.present(request) } label: { Label(store.t("Add to folder"), systemImage: "folder.badge.plus") }
                    Divider()
                    Button(role: .destructive) {
                        if chats.valid(request) { deleting = request }
                    } label: { Label(store.t("Delete chat"), systemImage: "trash") }
                } label: { Text(store.t("Actions")) }
                .menuOrder(.fixed)
                .buttonStyle(.bordered)
            }
        } else {
            command("Actions") { chats.present(chats.request(.selection(visible: visible.map(\.id)), peers: chats.selection.sorted())) }
        }
    }

    private func batch(_ request: TGChatActionRequest, _ action: String, _ value: Bool) {
        guard !busy, chats.valid(request) else { return }
        busy = true
        Task {
            defer { busy = false }
            guard await chats.batch(request, action: action, value: .bool(value)), chats.valid(request) else { return }
            chats.selection.subtract(request.peers)
        }
    }

    @ViewBuilder private func command(_ key: String, _ action: @escaping () -> Void) -> some View {
        if modern { Button(store.t(key), action: action).buttonStyle(.bordered) }
        else { TGButton(store.t(key), action: action) }
    }
}

@available(iOS 17.0, *)
struct TGModernFolderAssignment: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let request: TGChatActionRequest
    private enum Phase { case loading, choosing, applying }
    @State private var phase = Phase.loading
    @State private var showing = false
    @State private var folders: [TGFolder]?
    @State private var attempt = 0
    @State private var problem: String?

    private var current: Bool { chats.valid(request) && chats.actionSheet?.id == request.id }

    var body: some View {
        ZStack {
            if phase != .choosing {
                Color.black.opacity(0.1).ignoresSafeArea()
                VStack {
                    ProgressView(store.t("Add to folder"))
                    if phase == .loading { Button(store.t("Cancelar")) { close() } }
                }
                .padding().background(.regularMaterial, in: RoundedRectangle(cornerRadius: 16))
            }
            Color.clear.frame(width: 1, height: 1)
                .confirmationDialog(store.t("Add to folder"), isPresented: $showing, titleVisibility: .visible) {
                    if let folders {
                        ForEach(folders) { folder in
                            let inside = request.peers.count == 1 && folder.chats.contains(request.peers[0])
                            Button((inside ? "✓ " : "") + folder.title) { assign(folder) }
                        }
                    } else {
                        Button(store.t("Reintentar")) { phase = .loading; attempt += 1 }
                    }
                    Button(store.t("Cancelar"), role: .cancel) {}
                } message: {
                    if let problem {
                        Text(problem)
                    } else if folders?.isEmpty == true {
                        Text(store.t("No folders yet. Create one in Folders."))
                    }
                }
        }
        .task(id: attempt) {
            let result = await chats.loadMembership(request)
            guard !Task.isCancelled, current else { return }
            folders = result
            problem = result == nil ? (store.toast ?? store.t("Error")) : nil
            phase = .choosing
            showing = true
        }
        .onChange(of: showing) { _, visible in
            if !visible, phase == .choosing { close() }
        }
    }

    private func close() {
        if chats.actionSheet?.id == request.id { chats.actionSheet = nil }
    }

    private func assign(_ folder: TGFolder) {
        guard current, phase == .choosing else { return }
        phase = .applying
        Task {
            let success = await chats.applyFolder(folder, request: request)
            guard current else { return }
            if success {
                if case .selection = request.kind { chats.selection.subtract(request.peers) }
                close()
            } else {
                problem = store.toast ?? store.t("Error")
                phase = .choosing
                showing = true
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGChatActionSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let request: TGChatActionRequest
    let modern: Bool
    @State private var choosingFolder = false
    @State private var folders: [TGFolder]?
    @State private var loadingFailed = false
    @State private var confirmingDelete = false
    @State private var replies = false
    @State private var card = false
    @State private var busy = false
    @State private var problem: String?
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss

    private var folderMode: Bool {
        if case .folders = request.kind { return true }
        return choosingFolder
    }

    private var title: String {
        if folderMode { return store.t("Add to folder") }
        if case .television = request.kind { return store.t("Compartir con Apple TV") }
        return store.t(confirmingDelete ? "Delete chat" : "Selected") + " (\(request.peers.count))"
    }

    var body: some View {
        Group {
            if modern {
                NavigationStack {
                    List { options }
                        .navigationTitle(title).navigationBarTitleDisplayMode(.inline)
                        .toolbar { ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { dismiss() } } }
                }
                .presentationDetents([.medium, .large])
            } else {
                VStack(spacing: 0) {
                    TGSheetTitle(title)
                    ScrollView { VStack(alignment: .leading, spacing: 4) { options }.padding(.horizontal, 12) }
                    TGSheetItem(store.t("Cancelar")) { dismiss() }
                }
                .background(theme.panel)
                .presentationDetents([.medium, .large])
                .presentationCornerRadius(theme.menuRadius)
            }
        }
        .disabled(busy)
        .interactiveDismissDisabled(busy)
        .task(id: folderMode) { if folderMode { await loadFolders() } }
    }

    @ViewBuilder private var options: some View {
        if let problem { Text(problem).foregroundStyle(theme.danger) }
        if folderMode {
            if let folders {
                if folders.isEmpty { Text(store.t("No folders yet. Create one in Folders.")) }
                ForEach(folders) { folder in
                    let inside = request.peers.count == 1 && folder.chats.contains(request.peers[0])
                    option((inside ? "✓ " : "") + folder.title) {
                        perform { await chats.applyFolder(folder, request: request) }
                    }
                }
            } else if loadingFailed {
                option(store.t("Reintentar")) { Task { await loadFolders() } }
            } else { ProgressView() }
        } else if case let .television(chat, topic) = request.kind {
            Text([chat.name, topic?.title].compactMap { $0 }.joined(separator: " · "))
            if chat.kind != "channel" {
                Toggle(store.t("Permitir avisos y respuestas para este chat mientras ambos dispositivos estén abiertos"), isOn: $replies)
            }
            if chat.kind == "user", !chat.isSelf {
                Toggle(store.t("Contact card"), isOn: $card)
            }
            option(store.t("Compartir")) { perform { await chats.share(request, replies: replies, card: card) } }
        } else if confirmingDelete {
            option(store.t("Delete chat") + " (\(request.peers.count))?", danger: true) { batch("delete", true) }
            option(store.t("Volver")) { confirmingDelete = false }
        } else {
            if case let .selection(visible) = request.kind {
                option(store.t("Select all")) { chats.selection = Set(visible); dismiss() }
            }
            ForEach(tgChatBatchOptions, id: \.0) { action in
                option(store.t(action.1)) { batch(action.0, true) }
                option(store.t(action.2)) { batch(action.0, false) }
            }
            option(store.t("Add to folder")) { choosingFolder = true }
            option(store.t("Delete chat"), danger: true) { confirmingDelete = true }
        }
        if busy { ProgressView() }
    }

    @ViewBuilder private func option(_ title: String, danger: Bool = false, action: @escaping () -> Void) -> some View {
        if modern { Button(title, role: danger ? .destructive : nil, action: action) }
        else { TGSheetItem(title, danger: danger, action: action) }
    }

    private func loadFolders() async {
        loadingFailed = false
        problem = nil
        folders = await chats.loadMembership(request)
        loadingFailed = folders == nil
        if loadingFailed { problem = store.toast }
    }

    private func batch(_ action: String, _ value: Bool) {
        perform { await chats.batch(request, action: action, value: .bool(value)) }
    }

    private func perform(_ work: @escaping @MainActor () async -> Bool) {
        guard !busy, chats.valid(request) else { return }
        busy = true
        problem = nil
        Task {
            let success = await work()
            guard chats.valid(request), chats.actionSheet?.id == request.id else { return }
            busy = false
            if success {
                if case .selection = request.kind { chats.selection.removeAll() }
                dismiss()
            } else {
                problem = store.toast ?? store.t("Error")
            }
        }
    }
}

/// Lives with the search field so its asynchronous load can start even when the list has no suggestions yet.
@MainActor
@available(iOS 17.0, *)
final class TGChatHistory: ObservableObject {
    @Published private(set) var revision: Int?
    @Published private(set) var queries = [String]()
    @Published private(set) var frequent = [TGChat]()
    private var version = 0

    func load(_ store: TGStore, scope: String, active: Bool) async {
        version += 1
        let request = version, revision = store.revision
        queries = []
        frequent = []
        self.revision = active ? revision : nil
        guard active, !store.locked, let account = store.account else { return }
        let recent = try? await store.client.recentSearches(account: .string(account), scope: .string(scope))
        guard !Task.isCancelled, store.revision == revision else { return }
        if request == version { queries = recent?.array?.compactMap(\.string) ?? [] }
        if scope == "chats" {
            let peers = try? await store.client.frequentPeers(account: .string(account))
            guard !Task.isCancelled, store.revision == revision else { return }
            frequent = TGChat.list(peers)
        }
    }

    func clear(_ store: TGStore, scope: String) {
        guard !store.locked, let account = store.account else { return }
        let revision = store.revision
        version += 1
        Task {
            guard store.revision == revision else { return }
            do {
                _ = try await store.client.recentSearches(account: .string(account), scope: .string(scope), clear: .bool(true))
                if store.revision == revision { queries = [] }
            } catch {
                if store.revision == revision { store.toast = store.failureText(error) ?? store.toast }
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGChatSearchHistory: View {
    @ObservedObject var store: TGStore
    @ObservedObject var history: TGChatHistory
    let scope: String
    let choose: (String) -> Void
    var open: ((TGChat) -> Void)? = nil

    var body: some View {
        if history.revision == store.revision, !history.queries.isEmpty {
            Section(store.t("Búsquedas recientes")) {
                ForEach(history.queries, id: \.self) { query in Button(query) { choose(query) } }
                Button(store.t("Borrar búsquedas recientes")) { history.clear(store, scope: scope) }
            }
        }
        if history.revision == store.revision, let open, !history.frequent.isEmpty {
            Section(store.t("Chats frecuentes")) {
                ForEach(history.frequent) { peer in Button(peer.name) { open(store.chats.chat(peer.id) ?? peer) } }
            }
        }
    }
}

/// Long chat menus also fit a compact landscape phone and large text sizes.
@available(iOS 17.0, *)
struct TGScrollableChatMenu<Content: View>: View {
    let title: String
    @ViewBuilder let content: () -> Content
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            TGSheetTitle(title)
            ScrollView {
                VStack(alignment: .leading, spacing: 0, content: content)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
        .padding(.horizontal, theme.emLength(0.4))
        .padding(.vertical, theme.emLength(0.6))
        .tgTopLine(theme.text)
        .tgPanelEffects(theme, theme.menuShape)
        .presentationDetents([.medium, .large])
        .presentationBackground(theme.fill(theme.panel))
        .presentationCornerRadius(theme.menuRadius)
    }
}
