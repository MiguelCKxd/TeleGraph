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
    case profile(TGChat, fromChat: Bool = false)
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

    /// 5.1: a route is the screen it names, not the snapshot it was opened with. Compared over the whole chat
    /// (unread count, preview, online…), tapping the chat already open after any change rebuilt it (flash, lost
    /// scroll, reload) and a quick double tap could push a profile or a topic twice.
    private var key: String {
        switch self {
        case .chat(let chat): "chat|\(chat.id)"
        case .archive: "archive"
        case .profile(let chat, _): "profile|\(chat.id)"
        case .contacts: "contacts"
        case .topic(let chat, let topic): "topic|\(chat.id)|\(topic.id)"
        case .comments(let chat, let post): "comments|\(chat.id)|\(post)"
        case .settings(let tab): "settings|\(tab ?? "")"
        case .devices: "devices"
        case .stories: "stories"
        case .news: "news"
        case .calls: "calls"
        }
    }

    static func == (a: TGRoute, b: TGRoute) -> Bool { a.key == b.key }
    func hash(into hasher: inout Hasher) { hasher.combine(key) }
}

/// A chat, or the list of its topics when it is a group with topics (forums.js openForumList).
@available(iOS 17.0, *)
struct TGChatRoute: View {
    @ObservedObject var store: TGStore
    /// 5.1: read, not watched. Watching the whole list redrew the open chat on every event of any other chat,
    /// undoing what TGChatWatch saves inside the chat screen.
    let chats: TGChatList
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
        if store.stage != .ready {
            // 5.0: opened from the saved chats while the core still connects: the chat appears once it is ready.
            VStack(spacing: 12) {
                ProgressView().tint(store.theme.muted)
                Text(store.t("Conectando...")).font(store.theme.font(.footnote)).foregroundStyle(store.theme.muted)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(store.theme.backdrop.ignoresSafeArea())
            .navigationTitle(seed.name)
        } else if forums.isForum(chats.chat(seed.id) ?? seed) {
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

/// 5.1: a swipe action says what it will do to this chat («Fijar» or «Desfijar»), as Moderno's do; the long names of
/// Personalization («Fijar o desfijar») belong to its settings.
func tgSwipeLabel(_ action: String, _ chat: TGChat) -> String {
    switch action {
    case "read": chat.hasUnread ? "Marcar como leido" : "Marcar como no leido"
    case "archive": chat.archived ? "Desarchivar" : "Archivar"
    case "mute": chat.muted ? "Activar sonido" : "Silenciar"
    case "pin": chat.pinned ? "Desfijar" : "Fijar"
    case "folders": "Add to folder"
    case "profile": "Profile"
    default: "Menú del chat"
    }
}

/// The signed-in app: the list under a navigation stack, the floating button over it; on an iPad or a
/// wide window, the conversation beside the list (phase 4a, TGWide.swift).
@available(iOS 17.0, *)
struct TGHomeView: View {
    @ObservedObject var store: TGStore
    let chats: TGChatList
    @ObservedObject private var signals: TGHomeSignals
    // 5.0: observed only by the small layers that show them (`TGHomeDownloads`, `TGHomeForms`): a download's
    // progress or a form opening no longer redraws the whole home.
    let downloads: TGDownloads
    let contacts: TGContacts
    let sharing: TGSharing
    @Environment(\.tgTheme) private var theme
    @StateObject private var router = TGHomeRouter()
    @State private var composing = false
    @State private var searchFocused = false
    /// The chat «Nuevo chat» found: pushed once its sheet has gone, so the two moves do not collide.
    @State private var found: TGChat?

    init(store: TGStore) {
        self.store = store
        chats = store.chats
        signals = store.chats.signals
        downloads = store.downloads
        contacts = store.contacts
        sharing = store.sharing
    }

    /// «Botón flotante» (Personalization) decides whether it is there at all.
    private var floating: Bool { wanted && router.atList }
    private var wanted: Bool { theme.floatingButton && signals.quiet && !searchFocused }

    var body: some View {
        TGHomeStacks(store: store, router: router, modern: false, tabs: TGTab.shown(store, theme), unread: signals.unread,
                     barHidden: searchFocused || signals.selecting, compose: { composing = true }) {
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
            case .profile(let chat, let fromChat): TGProfileScreen(store: store, chats: chats, seed: chat, fromChat: fromChat)
            case .contacts: TGContactsScreen(store: store, chats: chats)
            case .settings(let tab): TGSettingsScreen(store: store, tab: tab)
            case .devices: TGDevicesScreen(store: store, modern: false)
            case .stories: TGStoriesScreen(store: store, modern: false)
            case .news: TGNewsScreen(store: store, modern: false)
            case .calls: TGCallsScreen(store: store, modern: false)
            }
        } floating: {
            // Phase 3t: under the floating windows (as on Android), so it never covers a window's composer.
            // 5.1: the spring belongs to the button alone; set on the whole home, it also animated whatever changed
            // with it (the list as a search began, the push into a chat), which then lagged and wobbled.
            ZStack {
                if floating {
                    TGFloatingButton(label: store.t("Nuevo chat")) { composing = true }
                        .transition(.scale(scale: 0.6).combined(with: .opacity))
                }
            }
            // 5.1: opening a chat (or coming back) only fades it, quickly: with the spring it shrank for half a
            // second over the chat sliding in, since the button sits above the stack and does not move with the list.
            .animation(theme.reduceMotion ? nil : theme.spring, value: wanted)
            .animation(theme.reduceMotion ? nil : router.atList ? .easeOut(duration: 0.2).delay(0.15) : .easeOut(duration: 0.14),
                       value: router.atList)
        }
        .modifier(TGWindowWorkspace(store: store) { chat in router.open(chat) })
        // 4.2: the QR code screen; a person «Scan QR code» finds opens their card.
        .modifier(TGQRPresenter(store: store, modern: false) { chat in router.go(.profile(chat)) })
        // The floating windows push on the list's stack (the stacks set their own inside).
        .tgNavigation(router)
        // Phase 3w: a tapped notice opens its chat in place of what was on screen (app.js openChat).
        .onReceive(store.notices.$opening) { chat in
            guard let chat else { return }
            store.notices.opening = nil
            router.show(.chat(chat))
        }
        // Phase 3p: «Diseños» of Settings leads back to Settings in the new design.
        .onAppear { if let route = store.reopened(store.theme.design) { router.show(route) } }
        .modifier(TGHomeDownloads(store: store, downloads: downloads, modern: false))
        .modifier(TGHomeListLayer(store: store, chats: chats, modern: false, removed: router.closeBeside) { router.reset() })
        .sheet(isPresented: $composing, onDismiss: {
            if let chat = found { router.open(chat) }
            found = nil
        }) {
            TGNewChatSheet(store: store, chats: chats) { chat in
                guard composing else { return }   // 5.1: a late answer, after the sheet went (see Moderno's).
                found = chat
                composing = false
            }
        }
        .modifier(TGHomeForms(store: store, chats: chats, contacts: contacts, sharing: sharing, modern: false) { router.go($0) })
        // Phase 3k: a secret chat's key and exporting a chat, over any screen; a secret chat closed there
        // takes its screens with it.
        .tgSecretExportSheets(store, modern: false) { peer in router.remove(peer: peer) }
        .tgWallpaperSheets(store, modern: false)
        // Phase 3n: Telegram's notification settings, from Settings, a chat's menu or a profile.
        .tgNotificationSheets(store, modern: false)
        // Phase 3s: the call on now over every screen, and the calls' sheets.
        .overlay { TGCallLayer(store: store, modern: false) }
        .tgCallSheets(store, modern: false) { chat in router.go(.profile(chat)) }
    }
}

/// 5.0: content built only when SwiftUI draws it (a menu when it opens, VoiceOver's actions when asked), not when
/// the view that carries it is built.
struct TGDeferred<Content: View>: View {
    let content: () -> Content
    init(@ViewBuilder _ content: @escaping () -> Content) { self.content = content }
    var body: some View { content() }
}

/// 5.0: the download indicator and the downloads sheet, observing the downloads on their own, so a download's
/// progress redraws them and not the whole home under them.
@available(iOS 17.0, *)
struct TGHomeDownloads: ViewModifier {
    let store: TGStore
    @ObservedObject var downloads: TGDownloads
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    func body(content: Content) -> some View {
        content
            .overlay(alignment: .top) {
                Group {
                    // Clear of the header above and of the composer, the floating button or the tab bar below.
                    if modern {
                        TGDownloadIndicator(store: store, downloads: downloads, modern: true).padding(.top, 52).padding(.bottom, 64)
                    } else {
                        TGDownloadIndicator(store: store, downloads: downloads)
                            .padding(.top, theme.emLength(3.6)).padding(.bottom, theme.emLength(3.4))
                    }
                }
                .animation(theme.spring, value: downloads.latest?.id)
            }
            .sheet(isPresented: $downloads.showing) {
                if modern { TGModernDownloadsSheet(store: store, downloads: downloads) } else { TGDownloadsSheet(store: store, downloads: downloads) }
            }
    }
}

/// 5.0: the forms of the contacts and of new groups, and the chat that receives forwarded messages or contact cards
/// (phase 3c), observing their own models. What a form creates or finds opens once it has gone.
@available(iOS 17.0, *)
struct TGHomeForms: ViewModifier {
    let store: TGStore
    let chats: TGChatList
    @ObservedObject var contacts: TGContacts
    @ObservedObject var sharing: TGSharing
    let modern: Bool
    let go: (TGRoute) -> Void

    func body(content: Content) -> some View {
        content
            .sheet(item: $contacts.form, onDismiss: {
                if let route = contacts.opening { go(route) }
                contacts.opening = nil
            }) { form in
                TGContactFormSheet(store: store, contacts: contacts, form: form, modern: modern)
            }
            .sheet(item: $sharing.request, onDismiss: { sharing.cancel() }) { request in
                TGShareSheet(store: store, chats: chats, sharing: sharing, request: request, modern: modern)
            }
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
    @State private var afterMenu: TGAfterMenu?
    @State private var pendingAction: TGChatActionRequest?
    @State private var storyPicker = false
    @State private var storyDeck = TGListStoryDeck()
    private var storyHeader: Bool {
        !archive && theme.presentation.headerStories && !editingList && chats.selection.isEmpty
            && !searching && !searchActive
    }
    private var header: TGListHeader {
        TGListHeader(store: store, edit: { withAnimation(theme.spring) { editing = .active } },
                     search: { focused = true }, compose: compose, camera: { storyPicker = true }, push: push)
    }
    private var editingList: Bool { !archive && editing.isEditing }

    @State private var searchRevision: Int?
    @StateObject private var history = TGChatHistory()
    /// 5.1: the chat opened from this list, lit until the list shows again and then faded, as iOS lists do.
    @State private var opened: Int64?
    /// 5.1: the list menu has been told to go and has not finished going.
    @State private var menuClosing = false
    /// 5.1: the times change at midnight (or with the clock or the time zone) without waiting for news.
    @State private var clockTick = 0
    @Environment(\.tgSearchRequest) private var searchRequest
    @Environment(\.tgScrollTopRequest) private var scrollTopRequest
    /// 5.1: the list's top is in sight, and the list itself (for `TGChatList.orderHeld`).
    @State private var topShown = true
    @State private var pinEdge = TGPinCoverage()
    @State private var listShown = false
    private var scope: String { archive ? "archived" : "chats" }
    private var showingHistory: Bool { (focused || searchFocused) && query.isEmpty && (archive || !chats.globalFilter.active) }
    private var query: String { archive ? chats.archiveQuery : chats.query }
    /// 5.1: the archive with news, as a row over «Todos los chats» (as in Telegram), while nothing is searched or chosen.
    private var showsArchiveRow: Bool {
        !archive && chats.folder == nil && chats.archiveSummary.shown && theme.presentation.archiveRow && chats.selection.isEmpty
            && !searching
    }
    private func search(_ text: String) {
        if archive { chats.archiveQuery = text } else { chats.search(text) }
    }
    private func remember(_ value: String? = nil) {
        guard searchRevision == store.revision else { return }
        chats.rememberSearch(value ?? query, scope: scope)
    }
    /// Where a sheet's choice leads once the sheet has gone.
    @State private var pending: TGRoute?
    @FocusState private var focused: Bool
    @FocusState private var activeField: Bool
    @Namespace private var tabs

    /// 4.3 (punto 18): the open shared folder's chats you are not in.
    @StateObject private var unjoined = TGFolderUnjoinedModel()
    private var rows: [TGChat] { !archive && chats.globalFilter.active ? [] : chats.rows(archive: archive, search: query) }
    private var searching: Bool { (!archive && chats.globalFilter.active) || !query.trimmingCharacters(in: .whitespaces).isEmpty }

    var body: some View {
        ZStack {
            theme.backdrop.ignoresSafeArea()
            TGBackdrop(store: store)
            VStack(spacing: 0) {
                // 5.1: what slides in or out (the selection bar, the folders) passes under the bars above it.
                TGClassicListBar(edge: pinEdge, pins: showPins) { bar }.zIndex(3)
                if !chats.selection.isEmpty {
                    TGChatSelectionBar(store: store, chats: chats, visible: rows, modern: false)
                        .transition(.move(edge: .top).combined(with: .opacity))
                        .zIndex(2)
                }
                // A pinned List header can resign first responder as its rows
                // change. Host the active search independently of those rows.
                if searchFocused {
                    searchBox
                        .transition(.identity)
                        .task { activeField = true }
                }
                list
                    .background(alignment: .top) { if showPins { TGPinUnderlay(edge: pinEdge.start) } }
                    .coordinateSpace(name: TGPinMarker.space)
                    .overlay(alignment: .top) {
                        if theme.presentation.telegramBlur {
                            TGListFade(edge: pinEdge, pins: showPins).frame(height: 12)
                        }
                    }
            }
            .animation(theme.spring, value: searchActive)
            .animation(theme.spring, value: chats.selection.isEmpty)
        }
        .toolbar(.hidden, for: .navigationBar)
        .onAppear {
            // A field focused when the list went (a tab, a turn of the iPad) is focused no longer.
            if searchFocused != focused { searchFocused = focused }
            // 5.1: ⌘F that opened the tab built this list: the request came before it could watch for it.
            if !archive, searchRequest.fresh { focused = true }
            listShown = true
            syncHold()
        }
        // 5.1: back from the chat: its row fades out once the list is really back (a back swipe given up halfway
        // returns to the chat with the row still lit).
        // 5.1: ⌥↑/⌥↓ change the chat on top: that one is lit on the way back, not the first one opened.
        .onChange(of: path) { if case .chat(let chat) = path.last, opened != nil, opened != chat.id { opened = chat.id } }
        .background(TGAppearWatch {
            if opened != nil { withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.3).delay(0.15)) { opened = nil } }
        }.frame(width: 0, height: 0).accessibilityHidden(true))
        .onChange(of: openChat) { if opened != nil { opened = nil } }
        .onChange(of: searchRequest) { if !archive { focused = true } }
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.significantTimeChangeNotification)) { _ in
            TGChatTime.reset()
            clockTick &+= 1
        }
        .onChange(of: listMenu) { _, shown in if !shown { menuClosing = true } }
        .background {
            if !archive {
                TGListStoryPicker(store: store, presented: $storyPicker, deck: storyDeck, showHeader: storyHeader,
                                  openRoute: push).id(store.revision)
            }
        }
        .onChange(of: store.revision) { storyPicker = false }
        .task(id: showingHistory ? store.revision : nil) { await history.load(store, scope: scope, active: showingHistory) }
        .task { if archive { await chats.loadArchived() } }
        // 5.1: the archive is only forgotten when it leaves the path. Opening one of its chats covers it, and
        // emptying it then made the way back show «Cargando…» and lose the scroll position.
        .onDisappear {
            chats.selection.removeAll()
            listShown = false
            syncHold()
            // 5.1: a list taken away while its search was focused (an iPad turning narrow) never said it lost the
            // focus, and the tab bar and the new-chat button stayed hidden.
            if searchFocused { searchFocused = false }
            if archive, !path.contains(where: { if case .archive = $0 { true } else { false } }) {
                chats.closeArchive()
            }
        }
        .onChange(of: focused) { _, value in
            // The pinned section may briefly resign its field when the folders
            // retract or the filter sheet opens. Keep the search session until
            // Cancel so a media-only query also works with the keyboard hidden.
            if value {
                searchFocused = true
                searchRevision = store.revision
            } else if archive || !searchFocused {
                remember()
                searchRevision = nil
            }
        }
        // On an iPad the menu is a popover on its row (see `row`); here, the iPhone's sheet.
        .sheet(item: Binding(get: { popovers ? nil : menu }, set: { menu = $0 }), onDismiss: go) { request in
            chatMenu(request)
        }
        .sheet(isPresented: $listMenu, onDismiss: go) {
            TGSheet(title: store.listHeading(theme)) {
                TGListMenu(store: store, chats: chats, canEdit: rows.contains(where: \.pinned) && !searching,
                           edit: { withAnimation(theme.spring) { editing = .active } }, compose: compose,
                           savedMessages: openSavedMessages,
                           afterClosing: { afterMenu = TGAfterMenu(run: $0) }) { route in pending = route }
            }
        }
    }

    /// 5.1: «Saved Messages» from the list's menu: the menu goes at once and the chat opens when the core answers,
    /// only while the list is still what is shown and for the same account. It waited for the answer with no sign of
    /// it, and an answer that came after the menu was closed by hand opened the chat at the next, unrelated sheet.
    private func openSavedMessages() {
        let account = store.account, revision = store.revision
        Task {
            guard let me = await chats.savedMessages(), store.account == account, store.revision == revision else { return }
            if listMenu || menuClosing { pending = .chat(me) }
            else if path.isEmpty { path.append(.chat(me)) }
        }
    }

    /// 5.1: the main list holds its order while its top is out of sight (see `TGChatList.orderHeld`).
    private func syncHold() {
        guard !archive else { return }
        let held = listShown && !topShown
        if chats.orderHeld != held { chats.orderHeld = held }
    }

    /// 5.1: a chat opened from the list. Only from the list itself: a second tap while the first chat slides in pushed
    /// another one over it (and back led to the first).
    private func push(_ route: TGRoute) {
        guard path.isEmpty || archive && path.count == 1 else { return }
        path.append(route)
    }

    /// 5.1: a message Telegram found: its chat opens at that message.
    private func open(_ item: TGFoundMessage, as chat: TGChat) {
        guard path.isEmpty || archive && path.count == 1 else { return }
        remember()
        if item.message != 0 {
            let conversation = store.conversation
            Task { await conversation.jumpWhenOpen(item.peer, item.message, topicID: item.topicID) }
        }
        if let root = item.topicID {
            path.append(.topic(chat, TGForumTopic(id: root, title: chat.name)))
            return
        }
        path.append(.chat(chat))
    }

    /// 5.1: on an iPad the chat's menu points at its row, as a popover, instead of a large sheet in the middle of the
    /// screen far from the narrow list. In a compact window (Slide Over, a narrow split) it becomes the sheet again.
    private var popovers: Bool { UIDevice.current.userInterfaceIdiom == .pad }

    private func chatMenu(_ request: TGMenuRequest) -> some View {
        TGChatMenu(store: store, chats: chats, request: request, searching: searching,
                   select: { chats.toggleSelection($0) }, action: { pendingAction = $0 }) { route in pending = route }
    }

    /// The menu of this row alone, for its popover.
    private func popoverMenu(for chat: TGChat) -> Binding<TGMenuRequest?> {
        Binding(get: { popovers && menu?.chat.id == chat.id ? menu : nil },
                set: { value in if value != nil || menu?.chat.id == chat.id { menu = value } })
    }

    private func go() {
        menuClosing = false
        if let afterMenu { self.afterMenu = nil; afterMenu.run() }
        if let pendingAction { chats.present(pendingAction); self.pendingAction = nil }
        if let route = pending { path.append(route) }
        pending = nil
    }

    private var loading: Bool {
        archive ? chats.archived == nil && !chats.archiveFailed : !chats.loaded && store.connection != "offline"
    }

    /// 5.1: a search under way: the field focused or something typed in it.
    private var searchActive: Bool { focused || searchFocused || searching }
    private var showPins: Bool { store.listOptions.pinnedBackground && !searchActive }

    /// 5.1: what an empty list says: what is happening (loading, offline, a failed archive) or why it is empty.
    private var emptyText: String {
        if loading { return store.t("Cargando...") }
        if archive && chats.archiveFailed { return store.t(store.connection == "offline" ? "Sin conexion" : "Error") }
        if searching { return store.t("Sin resultados.") }
        if !archive && !chats.loaded && store.connection == "offline" { return store.t("Sin conexion") }
        return store.t("No hay chats.")
    }

    /// Telegram is asked as well: it says what it found (or that it found nothing) below.
    private var asksTelegram: Bool { !archive && chats.globalFilter.accepts(chats.query) }

    // MARK: bar and search

    private var bar: some View {
        TGBar {
            if archive { TGSymbolButton("<", label: store.t("Volver")) { dismiss() } }
            if folderEditing {
                TGButton(store.t("Listo"), primary: true) { finishFolderEditing() }.disabled(chats.savingFolderOrder)
            } else if !archive && !editingList && chats.selection.isEmpty && !header.left.isEmpty {
                TGHeaderButtons(header: header, leading: true)
            }
            let title = archive ? store.t("Archivados") : store.listHeading(theme)
            TGBarTitle(text: title, label: TGInlineLabel(store: store, text: title,
                status: archive ? nil : store.listHeadingStatus(theme), account: store.account)) {
                    if storyHeader { TGCompactStories(deck: storyDeck, motion: storyDeck.motion, store: store) }
                }
            if !archive { TGConnectionStatus(store: store) { Task { await chats.reconnect() } } }
            if editing.isEditing {
                TGButton(store.t("Listo"), primary: true) { withAnimation(theme.spring) { editing = .inactive; chats.selection.removeAll() } }
            } else if !chats.selection.isEmpty {
                // 5.1: a way out of the selection other than unticking every chat.
                TGButton(store.t("Listo"), primary: true) { withAnimation(theme.spring) { chats.selection.removeAll() } }
            } else if !archive && !chats.reorderingFolders {
                if !header.right.isEmpty { TGHeaderButtons(header: header, leading: false) }
                if header.primaryCompose {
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
        HStack(spacing: theme.emLength(0.5)) {
            field
            // 5.1: as the system's search: a way to leave it that also puts the keyboard away.
            if searchActive {
                TGButton(store.t("Cancelar")) {
                    remember()
                    searchRevision = nil
                    activeField = false
                    searchFocused = false
                    search("")
                    if !archive { chats.filterGlobal(TGGlobalFilter()) }
                    focused = false
                }
                .transition(.move(edge: .trailing).combined(with: .opacity))
            }
        }
        .padding(.horizontal, theme.emLength(0.6))
        .padding(.vertical, theme.emLength(0.5))
        .background { TGListSurface(edge: pinEdge, base: theme.barStyle, pins: showPins) }
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    private var field: some View {
        HStack(spacing: 0) {
            TextField("", text: Binding(get: { query }, set: search),
                      prompt: TGPrompt(store.t("Buscar"), theme))
                .focused(searchFocused ? $activeField : $focused)
                .submitLabel(.search)
                .onSubmit { remember() }
            if !query.isEmpty {
                // 5.1: the × keeps its size, but the finger gets a full 44-point square.
                Button { search("") } label: {
                    Text("×").font(theme.ems(1.2)).foregroundStyle(theme.muted)
                        .frame(minWidth: 44, minHeight: 44).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .padding(.vertical, -10)
                .padding(.trailing, -8)
                .accessibilityLabel(store.t("Cerrar"))
            }
        }
        .tgField(focused: focused || activeField)
    }

    /// The folders (`.tabs`): the chosen one is framed in the text colour, and the frame slides to the
    /// next one.
    private var folderMode: TGFolderSwipeMode {
        if archive || chats.folders.isEmpty || searching { return .actions }
        return TGFolderSwipeMode(rawValue: theme.presentation.chatSwipeMode) ?? .actions
    }

    private var folderEditing: Bool { !archive && (chats.reorderingFolders || chats.showingUnread) }

    private func finishFolderEditing() {
        if chats.reorderingFolders { Task { await chats.saveFolderOrder() } }
        else { chats.showingUnread = false }
    }

    private var pageEnabled: Bool {
        listShown && path.isEmpty && !editing.isEditing && !chats.reorderingFolders
            && chats.selection.isEmpty && !archive && !store.locked && !searching
            && !searchActive && menu == nil && !listMenu && !menuClosing
    }

    private var folderTabs: some View {
        ScrollViewReader { reader in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: theme.emLength(0.2)) {
                    ForEach(chats.folderTabIDs, id: \.self) { key in
                        tab(key == 0 ? nil : key, key == 0 ? store.t("Todos los chats")
                            : chats.folders.first(where: { $0.id == key })?.title ?? "")
                    }
                }
                .padding(.horizontal, theme.emLength(0.5))
                .padding(.vertical, theme.emLength(0.3))
            }
            .onChange(of: chats.folder, initial: true) { previous, id in
                withAnimation(previous == id || theme.reduceMotion ? nil : theme.spring) {
                    reader.scrollTo(id ?? -1, anchor: .center)
                }
            }
        }
        .tgFolderTabEditor(store: store, chats: chats, modern: false)
        .background {
            if folderMode != .actions {
                TGFolderPaging(store: store, chats: chats, theme: theme, modern: false, openChat: openChat,
                               storyDeck: storyDeck, mode: folderMode, rtl: direction == .rightToLeft, enabled: pageEnabled)
            }
        }
        .background { TGListSurface(edge: pinEdge, base: theme.barStyle, pins: showPins) }
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    private func tab(_ id: Int64?, _ title: String) -> some View {
        let on = chats.folder == id
        let folder = chats.folders.first { $0.id == id }
        return Group {
            HStack(spacing: 5) {
                TGInlineLabel(store: store, text: title, emoji: folder?.emoji ?? [])
                    .font(theme.ems(1, bold: on))
                    .foregroundStyle(on ? theme.strong : theme.muted)
                    .lineLimit(1)
                    .tgReservingWidth(of: TGInlineLabel(store: store, text: title, emoji: folder?.emoji ?? [])
                        .font(theme.ems(1, bold: true)).lineLimit(1))
                if !chats.reorderingFolders, let folder { TGFolderCount(unread: chats.unread(in: folder), active: on || chats.hasUnmutedUnread(in: folder), modern: false) }
            }
                .padding(.horizontal, theme.emLength(0.6))
                .frame(minHeight: max(theme.presentation.buttonHeight, theme.emLength(2.25)))
                .background {
                    if on { theme.buttonShape.stroke(theme.text, lineWidth: 1).matchedGeometryEffect(id: "frame", in: tabs) }
                }
                .contentShape(theme.buttonShape)
        }
        .tgFolderTabMenu(store: store, chats: chats, id: id)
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

    /// One pinned section in Clásico. The terminal field stays reachable even
    /// after a long scroll and bounces together with the folders and the first chat.
    private var listSection: some View {
        Section {
            // 5.1: the top of the list, where a new folder starts.
            Color.clear.frame(height: 0).plainRow(theme).id(TGListTop.id).accessibilityHidden(true)
                .background { if storyHeader { TGStoryPullProbe(motion: storyDeck.motion) } }
                .onAppear { topShown = true; syncHold() }
                .onDisappear { topShown = false; syncHold() }
            if !archive && searchActive {
                TGGlobalFilters(chats: chats)
                    .listRowInsets(EdgeInsets())
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)
            }
            if showingHistory {
                TGChatSearchHistory(store: store, history: history, scope: scope, choose: { value in
                    search(value); remember(value)
                }, open: { push(.chat($0)) }, design: .classic)
            }
            // 5.1: one empty message: while Telegram is asked, its own section says what it found.
            if rows.isEmpty && loading && !searching && !showingHistory {
                // 5.1: rows shaped like chats from the first frame, not an empty screen.
                TGChatListSkeleton(label: emptyText, modern: false).plainRow(theme)
            } else if rows.isEmpty && (archive || !chats.globalFilter.active) && !(searching && asksTelegram) && !(showingHistory && !history.isEmpty) {
                VStack(spacing: 0) {
                    TGEmpty(text: emptyText, busy: loading)
                    if archive && chats.archiveFailed {
                        TGButton(store.t("Reintentar")) { Task { await chats.loadArchived() } }
                    }
                }
                .frame(minHeight: 120)
                .plainRow(theme)
            }
            if showsArchiveRow {
                Button { push(.archive) } label: { TGArchiveRow(store: store, summary: chats.archiveSummary, modern: false).environment(\.tgTheme, theme.listRowTheme) }
                    .buttonStyle(TGItemPressStyle())
                    // 5.1.1 (2): as in Telegram, swiped or held, the row hides itself; the list's menu shows it again.
                    .tgFolderRowState(chats.reorderingFolders)
                    .swipeActions(edge: .trailing, allowsFullSwipe: true) {
                        if folderMode != .folders && !chats.reorderingFolders {
                            Button { store.showArchiveRow(false) } label: { Label(store.t("Hide archived chats"), systemImage: "eye.slash") }
                                .tint(theme.muted)
                        }
                    }
                    .contextMenu {
                        Button { store.showArchiveRow(false) } label: { Label(store.t("Hide archived chats"), systemImage: "eye.slash") }
                    }
                    .background {
                        if showPins {
                            TGPinMarker(edge: pinEdge).background(theme.pinnedFill)
                            TGPinStartMarker(edge: pinEdge.start)
                        }
                    }
                    .plainRow(theme)
            }
            let first = rows.first?.id
            ForEach(rows) { chat in
                row(chat).tgFolderRowState(chats.reorderingFolders).background {
                    if chat.id == first && chat.pinned && showPins && !showsArchiveRow {
                        TGPinStartMarker(edge: pinEdge.start)
                    }
                }
            }
            .onMove(perform: mover)
            if !archive && !searching {
                TGFolderUnjoined(store: store, chats: chats, model: unjoined, modern: false) { path.append(.chat($0.chat)) }
                    .tgFolderRowState(chats.reorderingFolders)
            }
            if asksTelegram { globalResults }
            // The floating button never hides the last row.
            Color.clear.frame(height: 80).plainRow(theme)
        } header: {
            VStack(spacing: 0) {
                if !searchFocused { searchBox.tgFolderRowState(chats.reorderingFolders) }
                if !archive && !chats.folders.isEmpty && !searchActive {
                    folderTabs.transition(.move(edge: .top).combined(with: .opacity))
                }
            }
            .textCase(nil)
            .listRowInsets(EdgeInsets())
        }
    }

    private var list: some View {
        ScrollViewReader { reader in
            List {
                listSection
            }
            .listStyle(.plain)
            .listSectionSpacing(0)
            .scrollContentBackground(.hidden)
            .scrollDismissesKeyboard(.immediately)
            .environment(\.editMode, $editing)
            .environment(\.defaultMinListRowHeight, 1)
            // A new folder replaces the rows at once: animating them made both folders' rows slide over each other.
            // Only the folder frame slides; a chat moving within the same folder still animates.
            .transaction(value: chats.folder) { $0.animation = nil }
            // The first rows (launch, another account, the lock opening) appear in place instead of springing in.
            .transaction(value: rows.isEmpty) { $0.animation = nil }
            .animation(theme.spring, value: chats.orderRevision)
            // 5.1: the archive refreshes the archive (it refreshed the main list under it).
            .modifier(TGListStoryRefresh(deck: storyDeck, available: !archive, enabled: storyHeader, store: store, picker: $storyPicker) {
                if archive { await chats.loadArchived() } else { await chats.refresh() }
            })
            .task(id: archive ? nil : chats.folder) { if !archive { await unjoined.load(store, chats: chats) } }
            // 5.1: another folder starts at its top, not at the place the last one was scrolled to.
            .onChange(of: chats.folder) { TGListTop.scroll(reader) }
            // 5.1: «Chats» touched again: back to the top.
            .onChange(of: scrollTopRequest) {
                withAnimation(theme.reduceMotion ? nil : theme.spring) { reader.scrollTo(TGListTop.id, anchor: .top) }
            }
        }
    }

    @Environment(\.tgOpenChat) private var openChat

    /// 5.1: lit: chosen, open beside the list, just opened, or with its menu open.
    private func lit(_ chat: TGChat) -> Bool {
        chats.selection.contains(chat.id) || openChat == chat.id || opened == chat.id || menu?.chat.id == chat.id
    }

    private func row(_ chat: TGChat) -> some View {
        // The finger's direction on screen; in right-to-left layouts the leading edge is the right.
        let rtl = direction == .rightToLeft
        let leading = rtl ? theme.swipeLeft : theme.swipeRight
        let trailing = rtl ? theme.swipeRight : theme.swipeLeft
        return TGChatRow(store: store, looks: store.rowLooks &+ clockTick, chat: chat, typing: chats.isTyping(chat.id),
                         doing: chats.activity(chat.id, store.t), tags: theme.folderTags ? chats.tags(chat.id) : [],
                         ring: lit(chat) ? theme.selected : (showPins && chat.pinned ? theme.pinnedFill : nil))
            // 5.1.1: the text fits the size and the lines chosen.
            .environment(\.tgTheme, theme.listRowTheme)
            .padding(.leading, chats.selection.isEmpty && !editingList ? 0 : theme.emLength(2.4))
            .overlay(alignment: .leading) {
                if editingList || !chats.selection.isEmpty {
                    Text(chats.selection.contains(chat.id) ? "[x]" : "[ ]").font(theme.ems(1))
                        .foregroundStyle(theme.accentFill(theme.strong)).padding(.leading, 6).accessibilityHidden(true)
                        .transition(.opacity)
                }
            }
            .modifier(TGRowPress(selected: lit(chat), color: theme.selected,
                                 editing: editing.isEditing,
                                 tap: {
                                     if editingList || !chats.selection.isEmpty { chats.toggleSelection(chat.id) }
                                     else if !editing.isEditing, path.isEmpty || archive && path.count == 1 {
                                         remember(); opened = chat.id; path.append(.chat(chat))
                                     }
                                 }, hold: {
                                     guard !editing.isEditing else { return }
                                     TGHaptics.tap()
                                     menu = TGMenuRequest(chat: chat)
                                 }))
            .accessibilityAddTraits(chats.selection.contains(chat.id) ? .isSelected : [])
            .tgSecondaryClick {
                guard !editing.isEditing else { return }
                menu = TGMenuRequest(chat: chat)
            }
            // 5.1: a right click with a mouse or trackpad on an iPad opens the same menu (on a Mac the line above does).
            .modifier(TGPointerSecondaryClick {
                guard !editing.isEditing else { return }
                menu = TGMenuRequest(chat: chat)
            })
            .background { if showPins && chat.pinned { TGPinMarker(edge: pinEdge).background(theme.pinnedFill) } }
            .padding(.trailing, chat.botHasMainApp && !editing.isEditing && chats.selection.isEmpty ? 80 : 0)
            .overlay(alignment: .leading) {
                if !archive && theme.presentation.listAvatars && !editingList && chats.selection.isEmpty {
                    TGListStoryRing(deck: storyDeck, chat: chat, modern: false)
                }
            }
            .overlay(alignment: .trailing) {
                if chat.botHasMainApp && !editing.isEditing && chats.selection.isEmpty {
                    TGOpenBotApp(store: store, peer: chat.id, name: chat.name)
                }
            }
            .tgHoverHighlight()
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
            .popover(item: popoverMenu(for: chat), arrowEdge: .trailing) { request in
                chatMenu(request)
                    .frame(width: 340)
                    .frame(minHeight: 280, idealHeight: 480)
                    .presentationCompactAdaptation(.sheet)
                    // What the menu chose (a chat, a sheet) once it has gone, as the sheet's onDismiss does.
                    .onDisappear(perform: go)
            }
    }

    /// One of the two swipe actions of Personalization («Al deslizar un chat hacia la derecha /
    /// izquierda»), named as there, on the selection colour.
    @ViewBuilder
    private func swipe(_ action: String, _ chat: TGChat) -> some View {
        if action != "none" && !editing.isEditing && folderMode != .folders && !chats.reorderingFolders {
            Button { perform(action, chat) } label: { Text(store.t(tgSwipeLabel(action, chat))) }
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
            // 5.1: chats already listed above are not listed again; the rows they open are the list's own.
            let others = chats.globalChats(found, shown: rows)
            if found.failed {
                TGEmpty(text: store.t(store.connection == "offline" ? "Sin conexion" : "Search failed.")).plainRow(theme)
            } else if others.isEmpty && found.messages.isEmpty {
                TGEmpty(text: store.t("Sin resultados.")).plainRow(theme)
            }
            Group {
                ForEach(others) { chat in
                    Button { remember(); push(.chat(chat)) } label: {
                        TGChatRow(store: store, looks: store.rowLooks &+ clockTick, chat: chat, typing: false, compact: true)
                    }
                    .buttonStyle(TGItemPressStyle())
                    .plainRow(theme)
                }
                ForEach(found.messages) { item in
                    let chat = chats.row(for: item)
                    Button { open(item, as: chat) } label: {
                        TGChatRow(store: store, looks: store.rowLooks &+ clockTick, chat: chat, typing: false)
                    }
                    .buttonStyle(TGItemPressStyle())
                    .plainRow(theme)
                }
            }
            // 5.1: the answer for the last words stays, dimmed, until the new one comes.
            .opacity(chats.searching ? 0.45 : 1)
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.2), value: chats.searching)
            TGGlobalNext(chats: chats, page: found).plainRow(theme)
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
    /// 5.1: «Saved Messages»: the list opens it once the core answers (the sheet goes at once).
    var savedMessages: () -> Void = {}
    /// 5.1: what to do once this sheet has gone (another sheet, a form), run by the list as the sheet finishes closing.
    var afterClosing: (@escaping @MainActor () -> Void) -> Void = { $0() }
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
        ForEach(theme.menuOrder(.chats).visible, id: \.self) { id in
            switch id {
            case "new_chat":
                // Without the floating button (and without «✎» in the bar) a new chat starts here.
                if !theme.floatingButton && theme.presentation.primaryAction != "compose" {
                    TGSheetItem(store.t("Nuevo chat")) { dismiss(); compose() }
                }
            case "contacts":
                if !tabs.contains(.contacts) { TGSheetItem(store.t("Contactos")) { open(.contacts); dismiss() } }
            case "new_group":
                TGSheetItem(store.t("Nuevo grupo")) { dismiss(); later { store.contacts.form = .community(channel: false) } }
            case "new_channel":
                TGSheetItem(store.t("New channel")) { dismiss(); later { store.contacts.form = .community(channel: true) } }
            case "archive":
                TGSheetItem(store.t("Archivados")) { open(.archive); dismiss() }
            case "show_archive":
                // 5.1.1 (2): the archive's row, hidden from its own menu, comes back from here (as in Telegram).
                if !theme.presentation.archiveRow {
                    TGSheetItem(store.t("Show archived chats")) { store.showArchiveRow(true); dismiss() }
                }
            case "show_tabs":
                // 4.2: with every tab hidden the bar is gone, so they come back from here (only when one is hidden).
                if theme.tabBar && !store.hiddenTabs.isEmpty {
                    TGSheetItem(store.t("Show hidden tabs")) { store.hiddenTabs = []; dismiss() }
                }
            case "windows":
                TGSheetItem(store.t("Windows")) { dismiss(); later { store.windows.listing = true } }
            case "news":
                if !tabs.contains(.news) { TGSheetItem(store.t("Noticias")) { open(.news); dismiss() } }
            case "calls":
                if store.calls.historyOn && !tabs.contains(.calls) { TGSheetItem(store.t("Calls")) { open(.calls); dismiss() } }
            case "stories":
                if store.storiesOn && !tabs.contains(.stories) { TGSheetItem(store.t("Stories")) { open(.stories); dismiss() } }
            case "downloads":
                TGSheetItem(store.t("Descargas")) {
                    dismiss()
                    // Once this sheet has gone: two sheets cannot rise at once.
                    afterClosing { store.downloads.show() }
                }
            case "saved":
                TGSheetItem(store.t("Saved Messages")) {
                    dismiss()
                    savedMessages()
                }
            case "edit":
                if canEdit { TGSheetItem(store.t("Editar")) { dismiss(); edit() } }
            case "reconnect":
                TGSheetItem(store.t("Reconnect")) { dismiss(); Task { await chats.reconnect() } }
            case "settings":
                if !tabs.contains(.settings) { TGSheetItem(store.t("Ajustes")) { open(.settings(nil)); dismiss() } }
            case "designs":
                TGSheetItem(store.t("Diseños")) { withAnimation(theme.spring) { choosingDesign = true } }
            default: EmptyView()
            }
        }
        TGSheetItem(store.t("Cancelar")) { dismiss() }
    }

    /// Once this sheet has gone: two sheets cannot rise at once. 5.1: as soon as it has, instead of a guessed
    /// 450 ms (a beat too long on a fast phone, and too short with Reduce Motion off on a slow one).
    private func later(_ action: @escaping @MainActor () -> Void) { afterClosing(action) }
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
    /// 5.1: the colour under the row when it is lit (the online dot's ring matches it).
    var ring: Color? = nil
    @Environment(\.tgTheme) private var theme

    @Environment(\.dynamicTypeSize) private var typeSize

    /// 5.1: lengths of the row stop growing past the largest standard text size: with the accessibility sizes the
    /// photo reached some 140 points and left the name a third of the row (the text itself keeps growing).
    private func length(_ ems: CGFloat, cap: CGFloat) -> CGFloat { min(theme.emLength(ems), cap) }

    var body: some View {
        let look = theme.presentation
        HStack(alignment: .center, spacing: length(0.6, cap: 12)) {
            if look.listAvatars {
                // 5.1.1: «Tamaño de los chats»: the photo, the padding and the preview lines follow the size.
                TGChatAvatar(store: store, chat: chat, size: theme.listAvatar(modern: false),
                             online: theme.listActivity && chat.online, ring: ring)
            }
            VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
                // 5.1: the name and the time on one baseline, whatever their sizes.
                HStack(alignment: .firstTextBaseline, spacing: 0) {
                    HStack(alignment: .firstTextBaseline, spacing: 0) {
                        // 5.1: a secret chat is told from the normal one with the same person, as in Telegram.
                        if chat.kind == "secret" {
                            Image(systemName: "lock.fill").font(theme.ems(0.75)).foregroundStyle(theme.accentFill(theme.strong))
                                .padding(.trailing, theme.emLength(0.3))
                                .accessibilityLabel(store.t("Secret chat"))
                        }
                        if let id = chat.verificationIcon, !chat.isSelf {
                            TGVerificationIcon(store: store, id: id)
                                .padding(.trailing, theme.emLength(0.3))
                        }
                        TGInlineLabel(store: store, text: chat.isSelf ? store.t("Saved Messages") : chat.name, emoji: chat.nameEmoji, status: chat.emojiStatus)
                            .font(theme.ems(1, px: look.nameFontSize, weight: look.titleWeight))
                            .foregroundStyle(theme.titleStyle(overriding: chat.isSelf ? nil : chat.kind == "secret" ? theme.strong
                                             : store.peerPalette.apply(chat.peerStyle).nameColor(dark: theme.dark, enabled: theme.presentation.peerColors)))
                            .lineLimit(typeSize.isAccessibilitySize ? nil : 1)
                        TGNameMarks(store: store, chat: chat, modern: false)
                            .frame(maxWidth: look.placement(.name) == .auto ? .infinity : nil, alignment: .leading)
                    }
                    .tgTextAlignment(theme, .name)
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
                            // 5.1: every row keeps room for its preview lines, so one short message does not make a
                            // shorter row and the names below stop lining up.
                            .modifier(TGPreviewLines(lines: typeSize.isAccessibilitySize ? nil : look.listPreviewLines(tags: theme.folderTags)))
                            .tgTextAlignment(theme, .preview)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        let flags = (chat.pinned ? "*" : "") + (chat.muted ? "~" : "")
                        if !flags.isEmpty {
                            Text(flags).font(theme.ems(1)).foregroundStyle(theme.muted)
                                .padding(.leading, theme.emLength(0.5))
                                // Phase 4b: VoiceOver said «Fijar» and «Silenciar», what to do and not what is; the
                                // row's actions already say it («Desfijar», «Activar sonido»).
                                .accessibilityHidden(true)
                        }
                        // 5.1: unread reactions and @-mentions before the counter, as in Telegram.
                        if look.listBadges, chat.pollVotes > 0 { TGPollBadge(store: store, count: chat.pollVotes) }
                        if look.listBadges, chat.reactions > 0 {
                            Text("♥").font(theme.ems(0.85, bold: true)).foregroundStyle(theme.background)
                                .padding(.horizontal, theme.emLength(0.4))
                                .background(theme.danger)
                                .padding(.leading, theme.emLength(0.5))
                                .accessibilityLabel(store.t("Unread reactions"))
                        }
                        if look.listBadges, chat.mentions > 0 {
                            Text("@").font(theme.ems(0.85, bold: true)).foregroundStyle(theme.background)
                                .padding(.horizontal, theme.emLength(0.4))
                                .background(theme.badgeStyle)
                                .padding(.leading, theme.emLength(0.5))
                                .accessibilityLabel(store.t("Unread mentions"))
                        }
                        if look.listBadges, let count {
                            Text(count).font(theme.ems(0.85, bold: true)).foregroundStyle(theme.background)
                                .padding(.horizontal, theme.emLength(0.4))
                                .background(chat.muted ? AnyShapeStyle(theme.muted) : theme.badgeStyle)
                                .padding(.leading, theme.emLength(0.5))
                                .contentTransition(.numericText())
                                .accessibilityLabel(tgUnreadLabel(chat, store.t))
                        }
                    }
                    // 5.1: the counter and the preview change together (only the counter moved, the text jumped).
                    .animation(theme.spring, value: count)
                    if !tags.isEmpty { TGFolderTags(store: store, tags: tags, modern: false) }
                }
            }
        }
        .padding(.horizontal, length(0.7, cap: 16))
        .padding(.vertical, theme.listPadding(modern: false))
        .frame(minHeight: compact ? look.rowHeight : max(look.rowHeight, theme.listRowHeight(modern: false)), alignment: .center)
        .tgChatSeparator(theme, inset: separatorStart)
        .contentShape(Rectangle())
    }

    private var separatorStart: CGFloat {
        let look = theme.presentation
        if look.separatorInset > 0 { return look.separatorInset }
        return length(0.7, cap: 16) + (look.listAvatars ? theme.listAvatar(modern: false) + length(0.6, cap: 12) : 0)
    }

    /// Online or typing, the ticks and the time, after the name (`spaced`) or on their own line.
    @ViewBuilder private func metadata(spaced: Bool) -> some View {
        if let activity {
            Text(activity).font(theme.ems(0.85)).foregroundStyle(theme.accentFill(theme.strong))
                .padding(.leading, spaced ? theme.emLength(0.5) : 0)
                .accessibilityLabel(store.t("Online"))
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
                .foregroundStyle(theme.secondaryStyle)
                .padding(.leading, spaced ? theme.emLength(0.5) : 0)
        }
    }

    /// After the name: «●» online when the list has no photos to put the dot on (4.0.1: what someone is doing goes in
    /// place of the last message).
    private var activity: String? {
        guard theme.listActivity else { return nil }
        return chat.online && !theme.presentation.listAvatars ? "●" : nil
    }

    /// 5.1: capped as Moderno's.
    private var count: String? {
        if chat.unread > 0 { return chat.unread > 999 ? "999+" : String(chat.unread) }
        return chat.unreadMark ? "•" : nil
    }

    @ViewBuilder private var preview: some View {
        if theme.listActivity, let doing { Text(doing).foregroundStyle(theme.accentFill(theme.strong)) }
        else if !chat.draft.isEmpty {
            TGInlineLabel(store: store, text: chat.draft, emoji: chat.draftEmoji, prefix: Text(store.t("Draft") + ": ")).foregroundStyle(theme.danger)
        } else {
            TGChatPreviewLine(store: store, chat: chat,
                          prefix: chat.out && !chat.preview.isEmpty ? Text(store.t("Tu") + ": ")
                              : chat.previewAuthor.map { Text($0 + ": ").foregroundStyle(theme.textStyle) } ?? Text(""))
                .foregroundStyle(theme.secondaryStyle)
        }
    }
}

/// 5.1: the archive's row at the top of the list: its box, «Archivados» and how many archived chats have news (grey
/// when they are all muted).
@available(iOS 17.0, *)
struct TGArchiveRow: View {
    let store: TGStore
    let summary: TGArchiveSummary
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if modern {
            content // The list applies the same separator as every other modern row.
        } else {
            let look = theme.presentation
            let start = min(theme.emLength(0.7), 16) + (look.listAvatars ? theme.listAvatar(modern: false) + min(theme.emLength(0.6), 12) : 0)
            content.tgChatSeparator(theme, inset: look.separatorInset > 0 ? look.separatorInset : start)
        }
    }

    private var content: some View {
        let look = theme.presentation
        // The same photo size, paddings and height as a chat's row in each design, so nothing jumps under it.
        let side = theme.listAvatar(modern: modern)
        return HStack(spacing: modern ? (TGTheme.telegramAvatarGap * look.listScale).rounded() : min(theme.emLength(0.6), 12)) {
            if look.listAvatars {
                Image(systemName: "archivebox.fill")
                    .font(.system(size: side * 0.4, weight: .semibold))
                    .foregroundStyle(theme.background)
                    .frame(width: side, height: side)
                    .background(theme.muted, in: Circle())
                    .accessibilityHidden(true)
            }
            Text(store.t("Archivados"))
                .font(modern ? theme.font(.body, bold: true) : theme.ems(1, bold: true))
                .foregroundStyle(theme.titleStyle)
                .frame(maxWidth: .infinity, alignment: .leading)
            if summary.chats > 0 {
                Text(summary.chats > 999 ? "999+" : String(summary.chats))
                    .font(modern ? theme.font(.caption, bold: true) : theme.ems(0.85, bold: true))
                    .foregroundStyle(theme.background)
                    .padding(.horizontal, modern ? 7 : theme.emLength(0.4))
                    .frame(minWidth: modern ? 22 : nil, minHeight: modern ? 22 : nil)
                    .background {
                        let fill = summary.unmuted ? (modern ? theme.modernBadge : theme.badge) : theme.muted
                        let paint = summary.unmuted ? (modern ? theme.modernBadgeStyle : theme.badgeStyle) : AnyShapeStyle(fill)
                        if modern { Capsule().fill(paint) } else { Rectangle().fill(paint) }
                    }
                    .contentTransition(.numericText())
                    .accessibilityLabel(summary.chats == 1 ? store.t("1 chat")
                                        : store.t("%d chats").replacingOccurrences(of: "%d", with: String(summary.chats)))
            }
        }
        .padding(.horizontal, modern ? 0 : min(theme.emLength(0.7), 16))
        .padding(.vertical, theme.listPadding(modern: modern) + (modern ? 2 : 0))
        // 5.1.1 (2): in Moderno as tall as a chat's row (Telegram's 56 pt at 100 %), with its photo.
        .frame(minHeight: max(look.rowHeight, theme.listRowHeight(modern: modern)))
        .contentShape(Rectangle())
        .animation(theme.spring, value: summary)
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isButton)
    }
}

@available(iOS 17.0, *)
extension TGTheme {
    /// 5.1: Telegram's green for secret chats, made readable on this theme: darkened over a light background and
    /// lightened over a dark one until it reaches 4.5:1, so it holds in every palette.
    var secretGreen: Color { TGReadable.color(red: 0.20, green: 0.66, blue: 0.33, on: background) }
}

/// 5.1: a colour nudged toward black or white until it reads on a background (WCAG contrast 4.5:1).
@available(iOS 17.0, *)
enum TGReadable {
    private static func luminance(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat) -> CGFloat {
        func linear(_ c: CGFloat) -> CGFloat { c <= 0.03928 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4) }
        return 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
    }

    static func color(red: CGFloat, green: CGFloat, blue: CGFloat, on background: Color) -> Color {
        var br: CGFloat = 0, bg: CGFloat = 0, bb: CGFloat = 0, ba: CGFloat = 0
        UIColor(background).getRed(&br, green: &bg, blue: &bb, alpha: &ba)
        let back = luminance(br, bg, bb)
        let target: CGFloat = back > 0.5 ? 0 : 1
        var (r, g, b) = (red, green, blue)
        for step in 1...10 {
            let front = luminance(r, g, b)
            if (max(front, back) + 0.05) / (min(front, back) + 0.05) >= 4.5 { break }
            let t = CGFloat(step) / 10
            (r, g, b) = (red + (target - red) * t, green + (target - green) * t, blue + (target - blue) * t)
        }
        return Color(red: r, green: g, blue: b)
    }
}

/// 5.1: what VoiceOver says for a row's counter: «3 unread messages», not a bare «3».
func tgUnreadLabel(_ chat: TGChat, _ t: (String) -> String) -> String {
    chat.unread > 1 ? t("%d unread messages").replacingOccurrences(of: "%d", with: String(chat.unread)) : t("1 unread message")
}

/// 5.1: Telegram's marks after a name: the verified seal, and SCAM or FAKE in red.
@available(iOS 17.0, *)
struct TGNameMarks: View {
    let store: TGStore
    let chat: TGChat
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        // Clásico's name row has no spacing of its own (Moderno's has 4): each mark brings its gap.
        if chat.verified {
            Image(systemName: "checkmark.seal.fill")
                .font(modern ? .caption : theme.ems(0.8))
                .foregroundStyle(modern ? theme.modernBadge : theme.strong)
                .padding(.leading, modern ? 0 : theme.emLength(0.3))
                .accessibilityLabel(store.t("Verified"))
        }
        if chat.scam || chat.fake {
            let word = store.t(chat.scam ? "Scam" : "Fake")
            Text(word.uppercased())
                .font(modern ? .caption2.weight(.semibold) : theme.ems(0.65, bold: true))
                .foregroundStyle(theme.danger)
                .padding(.horizontal, 3)
                .overlay {
                    if modern { RoundedRectangle(cornerRadius: 4).stroke(theme.danger, lineWidth: 1) }
                    else { Rectangle().stroke(theme.danger, lineWidth: 1) }
                }
                .padding(.leading, modern ? 0 : theme.emLength(0.3))
                .fixedSize()
                .accessibilityLabel(word)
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
    /// 5.1: what is under the row (lit rows), for the dot's ring.
    var ring: Color? = nil
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let colors = chat.avatarColors(peerColors: theme.presentation.peerColors)
        let initials = ZStack {
            LinearGradient(colors: [Color(hex: colors.0), Color(hex: colors.1)], startPoint: .top, endPoint: .bottom)
            if chat.isSelf { TGSavedMessagesMark(size: size) }
            else { Text(chat.initials).font(.system(size: size * 0.36, weight: .semibold)).foregroundStyle(.white) }
        }
        .clipShape(Circle())
        Group {
            if !chat.isSelf, let photo = chat.photo, let account = store.account {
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
                TGOnlineDot(size: size, ring: ring ?? theme.background)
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
        cache.totalCostLimit = ProcessInfo.processInfo.physicalMemory <= 4_294_967_296 ? 24 * 1024 * 1024 : 48 * 1024 * 1024
        return cache
    }()
    struct Request: Hashable, Sendable {
        let url: URL
        let side: CGFloat
        let scale: CGFloat
    }
    private static let loading = TGImageRequests<Request, UIImage>()

    /// The picture's path and query without the server's port and token, which change when iOS restarts the
    /// local server: the pictures already shown stay on screen instead of loading again.
    static func key(_ url: URL, side: CGFloat, scale: CGFloat = 1) -> NSString {
        var parts = URLComponents(url: url, resolvingAgainstBaseURL: false)
        let kept = parts?.queryItems?.filter { $0.name != "t" }
        parts?.queryItems = kept
        let place = (parts?.path ?? url.path) + "?" + (parts?.percentEncodedQuery ?? "")
        return "\(place)#\(Int((side * scale).rounded()))" as NSString
    }

    static func cached(_ url: URL, side: CGFloat, scale: CGFloat) -> UIImage? { pictures.object(forKey: key(url, side: side, scale: scale)) }
    static func cached(_ key: NSString) -> UIImage? { pictures.object(forKey: key) }

    /// The picture, from memory or loaded once however many rows ask for it at the same time; nil when it fails.
    static func load(_ url: URL, side: CGFloat, scale: CGFloat) async -> UIImage? {
        let name = key(url, side: side, scale: scale)
        if let image = pictures.object(forKey: name) { return image }
        let pixels = side * scale
        let image = await loading.value(for: Request(url: url, side: side, scale: scale)) {
            guard let (data, response) = try? await URLSession.shared.data(from: url),
                  ((response as? HTTPURLResponse)?.statusCode ?? 200) < 400,
                  !Task.isCancelled, let image = UIImage(data: data) else { return nil }
            // Scaled and decoded here, off the main thread, so drawing it while scrolling costs nothing.
            let smallest = min(image.size.width * image.scale, image.size.height * image.scale)
            guard smallest > pixels, pixels > 0 else { return await image.byPreparingForDisplay() ?? image }
            let ratio = pixels / smallest
            let size = CGSize(width: (image.size.width * image.scale * ratio).rounded(),
                              height: (image.size.height * image.scale * ratio).rounded())
            return await image.byPreparingThumbnail(ofSize: size) ?? image
        }
        if let image { pictures.setObject(image, forKey: name, cost: image.cgImage.map { $0.bytesPerRow * $0.height } ?? 0) }
        return image
    }
}

/// 4.2: a list picture through `TGPictureCache`, with `placeholder` (the initials) only while it is not loaded yet.
@available(iOS 17.0, *)
struct TGCachedImage<Placeholder: View>: View {
    let url: URL
    let side: CGFloat
    /// 5.0: fitted inside its box instead of filling it.
    var fit = false
    /// 5.0: a picture that was not in memory fades in (one that was shows at once).
    var fade: Animation?
    @ViewBuilder let placeholder: () -> Placeholder
    /// A picture that had to be loaded (its arrival redraws the row, to fade it in).
    @State private var loaded: TGHeldPicture?
    /// 5.1: the picture shown, held without redrawing anything: a picture only in the shared cache went back to the
    /// initials for good once the cache let it go (a memory warning, the background, hundreds of photos).
    @State private var held = TGPictureHolder()
    @Environment(\.displayScale) private var scale
    @Environment(\.tgTheme) private var theme

    var body: some View {
        // 5.1: the address is read once per redraw (it was parsed twice), and a picture already in memory is drawn
        // from there without writing it into the state as well (one more redraw of every row scrolling in).
        let key = TGPictureCache.key(url, side: side, scale: scale)
        let image = loaded?.image(for: key) ?? held.picture?.image(for: key) ?? TGPictureCache.cached(key)
        Group {
            if let image {
                if fit { Image(uiImage: image).resizable().scaledToFit() } else { Image(uiImage: image).resizable().scaledToFill() }
            } else {
                placeholder()
            }
        }
        // The memory key survives a local server restart. A failed transfer,
        // however, has to start again against the current port and token.
        .task(id: TGPictureCache.Request(url: url, side: side, scale: scale)) {
            if let cached = TGPictureCache.cached(key) {
                held.picture = TGHeldPicture(key: key, image: cached)
                return
            }
            guard let image = await TGPictureCache.load(url, side: side, scale: scale), !Task.isCancelled else { return }
            held.picture = TGHeldPicture(key: key, image: image)
            // A picture that was not in memory fades in briefly over the initials (at once with Reduce Motion).
            withAnimation(theme.reduceMotion ? nil : fade ?? .easeOut(duration: 0.18)) { loaded = TGHeldPicture(key: key, image: image) }
        }
    }
}

/// Saved Messages uses one blue gradient and a central white bookmark in every account.
struct TGSavedMessagesMark: View {
    let size: CGFloat

    var body: some View {
        Image(systemName: "bookmark.fill")
            .resizable().frame(width: size * 0.36, height: size * 0.44)
            .foregroundStyle(.white)
    }
}

/// A picture and the address it is for (a row reused for another chat never shows the last one's photo).
struct TGHeldPicture {
    let key: NSString
    let image: UIImage

    func image(for key: NSString) -> UIImage? { self.key == key ? image : nil }
}

/// Holds a row's picture outside SwiftUI's state changes.
final class TGPictureHolder {
    var picture: TGHeldPicture?
}

/// 4.0.1: «en línea» on a chat's photo: a green dot ringed with the list's background, as Telegram draws it.
struct TGOnlineDot: View {
    let size: CGFloat
    let ring: Color

    static func diameter(_ size: CGFloat) -> CGFloat { max(8, size * 0.3) }

    var body: some View {
        let side = Self.diameter(size)
        Circle().fill(Color(red: 0.2, green: 0.78, blue: 0.35))
            .frame(width: side, height: side)
            .overlay(Circle().strokeBorder(ring, lineWidth: max(2, side * 0.14)))
    }
}

/// 4.0.1: «Etiquetas de carpetas»: the folders a chat is in, each in its colour (none: the muted one), under the row.
/// Classic writes them as terminal tags («[Trabajo]»); Modern as Telegram's small rounded labels.
@available(iOS 17.0, *)
struct TGFolderTags: View {
    let store: TGStore
    let tags: [TGFolder]
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    /// TGInlineLabel otherwise decodes at the app's *body* size. A loaded glyph would
    /// replace a tiny placeholder with an 18 pt attachment, changing the row height.
    private var points: CGFloat { modern ? (11 * theme.listText).rounded() : theme.em * 0.75 }

    var body: some View {
        HStack(spacing: theme.emLength(0.35)) {
            ForEach(tags) { folder in
                let color = folder.color.map { TGFolder.tagColor($0) } ?? theme.muted
                if modern {
                    // 5.1.1 (2): the labels follow the row's text, so they fit any «Tamaño de los chats».
                    TGInlineLabel(store: store, text: folder.tag, emoji: folder.emoji, glyphSize: points)
                        .font(.system(size: points, weight: .semibold)).foregroundStyle(color).lineLimit(1)
                        .padding(.horizontal, 5 * theme.listText).padding(.vertical, 1.5 * theme.listText)
                        .background(color.opacity(0.14), in: RoundedRectangle(cornerRadius: 4, style: .continuous))
                } else {
                    HStack(spacing: 0) {
                        Text("[")
                        TGInlineLabel(store: store, text: folder.tag, emoji: folder.emoji, glyphSize: points)
                        Text("]")
                    }
                    .font(theme.ems(0.75)).foregroundStyle(color).lineLimit(1)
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
    let active: Bool
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if unread > 0 {
            Text(verbatim: String(unread))
                .font(modern ? theme.ems(14.0 / 17.0) : theme.ems(0.8))
                .monospacedDigit().lineLimit(1).fixedSize()
                .foregroundStyle(active ? theme.accentInk : theme.text)
                .padding(.horizontal, 4)
                .frame(minWidth: 18, minHeight: 18)
                .background(active ? theme.modernBadge : theme.text.opacity(0.23), in: Capsule())
                .contentTransition(.numericText())
        }
    }
}

@available(iOS 17.0, *)
extension TGFolder {
    /// Membership already reflects the folder's exclude-muted and explicit-include rules.
    /// A muted unread chat still counts. Only the badge's tint depends on notification state.
    func unreadChats(in list: [TGChat]) -> (total: Int, unmuted: Bool) {
        var count = 0, active = false
        for row in list where row.hasUnread && chats.contains(row.id) {
            count += 1
            if !row.muted { active = true }
        }
        return (count, active)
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
                    .foregroundStyle(chat.out ? theme.strong : chat.peerStyle.nameColor(dark: theme.dark, enabled: theme.presentation.peerColors) ?? theme.strong).lineLimit(1)
                Text(TGChatTime.clock(chat.date)).font(theme.ems(0.82)).foregroundStyle(theme.muted)
            }
            TGInlineLabel(store: store, text: chat.preview, emoji: chat.previewEmoji).font(theme.ems(1)).foregroundStyle(theme.textStyle).tgMessageText(theme)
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
        // 5.1: the chat as it is now (read, pinned or muted meanwhile), not as it was when the menu opened.
        let chat = chats.chat(request.chat.id) ?? request.chat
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
            if !muting && !request.muting {
                Button { open(.chat(chat)); dismiss() } label: { TGReadOnlyChatPeek(store: store, chat: chat, classic: true) }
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
                    let tools = store.chatTools(chat) { started in navigate(.chat(started)) }
                    ForEach(theme.menuOrder(.chat).visible, id: \.self) { id in
                        chatOption(id, chat: chat, tools: tools)
                    }
                    TGSheetItem(store.t("Cancelar")) { dismiss() }
                }
            }
            .transition(.opacity)
    }

    @ViewBuilder private func chatOption(_ id: String, chat: TGChat, tools: [TGChatTool]) -> some View {
        switch id {
        case "select":
            if let select {
                TGSheetItem(store.t("Select")) { select(chat.id); dismiss() }
            }
        case "preview":
            // 4.3: Web's «Vista previa»: the chat opens without marking it as read.
            TGSheetItem(store.t("Preview")) {
                store.conversation.previewNext = chat.id
                open(.chat(chat)); dismiss()
            }
        case "scheduled":
            // 4.3: the chat's messages for later, over the chat once it is open.
            if chat.kind != "secret" {
                TGSheetItem(store.t(chat.isSelf ? "Reminders" : "Scheduled messages")) {
                    store.conversation.scheduledNext = chat.id
                    open(.chat(chat)); dismiss()
                }
            }
        case "folder":
            if let action {
                TGSheetItem(store.t("Add to folder")) { action(chats.request(.folders, peers: [chat.id])); dismiss() }
            }
        case "tv":
            if let action, chat.kind != "secret" {
                TGSheetItem(store.t("Mostrar en Apple TV")) { action(chats.request(.television(chat, nil), peers: [chat.id])); dismiss() }
            }
        case "tv_disconnect":
            if action != nil {
                TGSheetItem(store.t("Desconectar Apple TV")) {
                    let request = chats.request(.television(chat, nil), peers: [chat.id])
                    finish { await chats.disconnectTV(request) }
                }
            }
        case "read":
            TGSheetItem(store.t(chat.hasUnread ? "Marcar como leido" : "Marcar como no leido")) {
                finish { chat.hasUnread ? await chats.markRead(chat) : await chats.markUnread(chat) }
            }
        case "pin":
            TGSheetItem(store.t(chat.pinned ? "Desfijar" : "Fijar")) { finish { await chats.pin(chat, !chat.pinned) } }
        case "mute":
            TGSheetItem(store.t(chat.muted ? "Activar sonido" : "Silenciar")) {
                if chat.muted { finish { await chats.mute(chat, false) } } else { withAnimation(theme.spring) { muting = true } }
            }
        case "archive":
            TGSheetItem(store.t(chat.archived ? "Desarchivar" : "Archivar")) { finish { await chats.archive(chat, !chat.archived) } }
        case "move_up", "move_down":
            if chat.pinned && !searching {
                let pinned = chats.rows(archive: chat.archived).prefix { $0.pinned }
                if id == "move_up" && pinned.first?.id != chat.id {
                    TGSheetItem(store.t("Move pin up")) { finish { await chats.movePin(chat, by: -1) } }
                }
                if id == "move_down" && pinned.last?.id != chat.id {
                    TGSheetItem(store.t("Move pin down")) { finish { await chats.movePin(chat, by: 1) } }
                }
            }
        case "clear", "delete":
            if let item = store.endings(chat).first(where: { $0.ending.clear == (id == "clear") }) {
                TGSheetItem(item.label, danger: true) { withAnimation(theme.spring) { ending = item.ending } }
            }
        default:
            if let tool = tools.first(where: { $0.menuID == id }) {
                TGSheetItem(tool.title(modern: false)) { finish { await tool.work() } }
            }
        }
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
        // 5.1: the keyboard rises with the sheet; a second try after the sheet's animation covers the few cases in
        // which the first one does not take (it used to wait those 450 ms every time).
        .onAppear { focused = true }
        .task {
            try? await Task.sleep(nanoseconds: 450_000_000)
            if !focused { focused = true }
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
    /// 5.1: the finger is on it: it gives a little, as a button does.
    @GestureState private var touching = false
    /// The top corners sit below the list's bar, search field and folders (three lines of the theme's text).
    private var headerClearance: CGFloat { theme.emLength(9) + 24 }

    private let size: CGFloat = 56, margin: CGFloat = 18

    var body: some View {
        GeometryReader { proxy in
            let point = place(corner, in: proxy.size)
            Group {
                if theme.presentation.controls == "icons" {
                    Image(systemName: "square.and.pencil").font(.system(size: 22)).foregroundStyle(theme.accentFill(theme.strong))
                } else {
                    Text("✎").font(theme.ems(1.5)).foregroundStyle(theme.accentFill(theme.strong))
                }
            }
            .frame(width: size, height: size)
            .background(theme.panel, in: theme.buttonShape)
            .overlay(theme.buttonShape.stroke(theme.text, lineWidth: 1))
            .shadow(color: .black.opacity(lifted ? 0.4 : 0.25), radius: lifted ? 16 : 8, y: lifted ? 8 : 4)
            .scaleEffect(lifted ? 1.12 : touching ? 0.92 : 1)
            .position(x: point.x + drag.width, y: point.y + drag.height)
            .onTapGesture { TGHaptics.tap(); action() }
            .gesture(
                DragGesture(minimumDistance: theme.presentation.gestures.drag(6))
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
            .simultaneousGesture(DragGesture(minimumDistance: 0).updating($touching) { _, state, _ in state = true })
            .animation(theme.spring, value: lifted)
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.12), value: touching)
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
        let y = corner < 2 ? headerClearance + size / 2 : area.height - margin - size / 2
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
/// 5.1: all three in the app's language, the hour as the device shows it (12 or 24 hours).
enum TGChatTime {
    nonisolated(unsafe) static var locale = Locale.current { didSet { formatters = nil } }

    private struct Formatters {
        let clock: DateFormatter, preciseClock: DateFormatter, weekday: DateFormatter, date: DateFormatter
    }

    /// 5.0: one formatter for every row (making one per row on every redraw of the list cost more than the row).
    nonisolated(unsafe) private static var formatters: Formatters?

    /// The clock, the time zone or the 12/24-hour choice changed (midnight passing too): made again on next use.
    static func reset() { formatters = nil }

    private static var current: Formatters {
        if let formatters { return formatters }
        let twelve = (DateFormatter.dateFormat(fromTemplate: "j", options: 0, locale: .current) ?? "").contains("a")
        func make(_ template: String) -> DateFormatter {
            let formatter = DateFormatter()
            formatter.locale = locale
            formatter.timeZone = .current
            formatter.setLocalizedDateFormatFromTemplate(template)
            return formatter
        }
        let made = Formatters(clock: make(twelve ? "hmm" : "HHmm"), preciseClock: make(twelve ? "hmmss" : "HHmmss"),
                              weekday: make("EEE"), date: make("ddMMyy"))
        formatters = made
        return made
    }

    static func short(_ seconds: Double?, showSeconds: Bool = false) -> String {
        guard let seconds, seconds > 0 else { return "" }
        let date = Date(timeIntervalSince1970: seconds)
        let calendar = Calendar.current
        if calendar.isDateInToday(date) { return (showSeconds ? current.preciseClock : current.clock).string(from: date) }
        // 5.1: counted in days of the calendar: a message of almost a week ago showed today's weekday.
        let days = calendar.dateComponents([.day], from: calendar.startOfDay(for: date), to: calendar.startOfDay(for: Date())).day ?? 7
        if (1...6).contains(days) { return current.weekday.string(from: date) }
        return current.date.string(from: date)
    }

    static func clock(_ seconds: Double?) -> String {
        guard let seconds, seconds > 0 else { return "" }
        return current.clock.string(from: Date(timeIntervalSince1970: seconds))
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

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(store.t("Selected") + " · " + count)
                .font(theme.font(.subheadline, bold: true))
                .contentTransition(.numericText())
                .animation(theme.spring, value: chats.selection.count)
            ViewThatFits(in: .horizontal) {
                HStack { commands }
                VStack(alignment: .leading) { commands }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(8)
        .background(theme.barStyle)
    }

    /// 5.1: «1 chat», «3 chats», in the app's language.
    private var count: String {
        let count = chats.selection.count
        return count == 1 ? store.t("1 chat") : store.t("%d chats").replacingOccurrences(of: "%d", with: String(count))
    }

    @ViewBuilder private var commands: some View {
        if theme.menuOrder(.chatSelection).visible.contains("select_all") {
            command("Select all") { chats.selection = Set(visible.map(\.id)) }
        }
        command("Desmarcar todos") { chats.selection.removeAll() }
        command("Actions") { chats.present(chats.request(.selection(visible: visible.map(\.id)), peers: chats.selection.sorted())) }
    }

    @ViewBuilder private func command(_ key: String, _ action: @escaping () -> Void) -> some View {
        if modern { Button(store.t(key), action: action).buttonStyle(.bordered) }
        else { TGButton(store.t(key), action: action) }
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
            let batchMenu = theme.menuOrder(.chatSelection)
            if batchMenu.custom {
                ForEach(batchMenu.visible, id: \.self) { id in
                    if id == "select_all", case let .selection(visible) = request.kind {
                        option(store.t("Select all")) { chats.selection = Set(visible); dismiss() }
                    } else if let action = tgChatBatchOptions.first(where: { id == $0.0 || id == "un" + $0.0 }) {
                        let on = id == action.0
                        option(store.t(on ? action.1 : action.2)) { batch(action.0, on) }
                    } else if id == "folder" {
                        option(store.t("Add to folder")) { choosingFolder = true }
                    } else if id == "delete" {
                        option(store.t("Delete chat"), danger: true) { confirmingDelete = true }
                    }
                }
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
        }
        if busy { ProgressView() }
    }

    @ViewBuilder private func option(_ title: String, danger: Bool = false, action: @escaping () -> Void) -> some View {
        if modern { Button(title, role: danger ? .destructive : nil, action: action) }
        else { TGSheetItem(title, danger: danger, action: action) }
    }

    /// 5.1: the folders the list already knows show at once; Telegram's copy replaces them when it comes (a spinner
    /// showed every time until then).
    private func loadFolders() async {
        loadingFailed = false
        problem = nil
        if folders == nil, !chats.folders.isEmpty { folders = chats.folders }
        let known = folders != nil
        if let fresh = await chats.loadMembership(request, quiet: known) {
            if fresh != folders { folders = fresh }
        } else if !known {
            loadingFailed = true
            problem = store.toast
        }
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
    /// The revision the lists above belong to.
    private var filled: Int?

    var isEmpty: Bool { queries.isEmpty && frequent.isEmpty }

    /// 5.1: what was shown stays until the new answer is here (it was emptied first, and the section blinked each
    /// time the field was focused); only another account or a lock empties it at once.
    func load(_ store: TGStore, scope: String, active: Bool) async {
        version += 1
        let request = version, revision = store.revision
        if filled != revision {
            if !queries.isEmpty { queries = [] }
            if !frequent.isEmpty { frequent = [] }
        }
        let shown = active ? revision : nil
        if self.revision != shown { self.revision = shown }
        guard active, !store.locked, let account = store.account else { return }
        let recent = try? await store.client.recentSearches(account: .string(account), scope: .string(scope))
        guard !Task.isCancelled, store.revision == revision, request == version else { return }
        filled = revision
        let words = recent?.array?.compactMap(\.string) ?? []
        if words != queries { queries = words }
        if scope == "chats" {
            let peers = try? await store.client.frequentPeers(account: .string(account))
            guard !Task.isCancelled, store.revision == revision, request == version else { return }
            let list = TGChat.list(peers)
            if list != frequent { frequent = list }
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

/// 5.1: how the recent searches are drawn: as the list they sit in (Clásico's plain rows and fonts, Moderno's rows
/// on its colour), or as the system's rows (the forward sheet).
enum TGHistoryDesign {
    case system, classic
    case modern(Color)
}

@available(iOS 17.0, *)
struct TGChatSearchHistory: View {
    @ObservedObject var store: TGStore
    @ObservedObject var history: TGChatHistory
    let scope: String
    let choose: (String) -> Void
    var open: ((TGChat) -> Void)? = nil
    var design: TGHistoryDesign = .system
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if history.revision == store.revision, !history.queries.isEmpty {
            switch design {
            case .system:
                Section(store.t("Búsquedas recientes")) {
                    ForEach(history.queries, id: \.self) { query in Button(query) { choose(query) } }
                    Button(store.t("Borrar búsquedas recientes")) { history.clear(store, scope: scope) }
                }
            case .classic:
                TGSectionTitle(store.t("Búsquedas recientes")).plainRow(theme)
                ForEach(history.queries, id: \.self) { query in
                    classicItem(query, color: theme.text) { choose(query) }
                }
                classicItem(store.t("Borrar búsquedas recientes"), color: theme.muted) { history.clear(store, scope: scope) }
            case .modern(let fill):
                Section {
                    ForEach(history.queries, id: \.self) { query in
                        modernItem(query, color: theme.text, fill: fill) { choose(query) }
                    }
                    modernItem(store.t("Borrar búsquedas recientes"), color: theme.strong, fill: fill) {
                        history.clear(store, scope: scope)
                    }
                } header: {
                    Text(store.t("Búsquedas recientes")).font(theme.font(.footnote, bold: true)).foregroundStyle(theme.muted)
                }
            }
        }
        if history.revision == store.revision, let open, !history.frequent.isEmpty {
            switch design {
            case .system:
                Section(store.t("Chats frecuentes")) {
                    ForEach(history.frequent) { peer in Button(peer.name) { open(store.chats.chat(peer.id) ?? peer) } }
                }
            case .classic:
                TGSectionTitle(store.t("Chats frecuentes")).plainRow(theme)
                ForEach(history.frequent) { peer in
                    let chat = store.chats.chat(peer.id) ?? peer
                    Button { open(chat) } label: {
                        TGChatRow(store: store, looks: store.rowLooks, chat: chat, typing: false, compact: true)
                    }
                    .buttonStyle(TGItemPressStyle())
                    .plainRow(theme)
                }
            case .modern(let fill):
                Section {
                    ForEach(history.frequent) { peer in
                        let chat = store.chats.chat(peer.id) ?? peer
                        Button { open(chat) } label: {
                            TGModernChatRow(store: store, looks: store.rowLooks, chat: chat, typing: false, compact: true)
                        }
                        .buttonStyle(TGModernRowButtonStyle())
                        .listRowBackground(fill)
                    }
                } header: {
                    Text(store.t("Chats frecuentes")).font(theme.font(.footnote, bold: true)).foregroundStyle(theme.muted)
                }
            }
        }
    }

    private func classicItem(_ text: String, color: Color, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(text).font(theme.ems(1)).foregroundStyle(color).lineLimit(1)
                .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                .padding(.horizontal, theme.emLength(0.7))
                .contentShape(Rectangle())
        }
        .buttonStyle(TGItemPressStyle())
        .plainRow(theme)
    }

    private func modernItem(_ text: String, color: Color, fill: Color, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Text(text).font(theme.font(.body)).foregroundStyle(color).lineLimit(1)
                .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .listRowBackground(fill)
        .listRowSeparatorTint(theme.separator)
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
        // 5.0: half the screen at most, as an iOS menu: dragging it no longer took it over the whole screen, where
        // nothing was left outside it to tap and close it. Its items scroll inside.
        .presentationDetents([.medium])
        .presentationDragIndicator(.hidden)
        .presentationContentInteraction(.scrolls)
        .presentationBackground(theme.fill(theme.panel))
        .presentationCornerRadius(theme.menuRadius)
    }
}

/// 5.1: the highlight of a row under the finger belongs to that row. Kept for the whole list, every touch (the
/// start of every scroll included) redrew the list and all its rows twice.
@available(iOS 17.0, *)
private struct TGRowPress: ViewModifier {
    @Environment(\.tgTheme) private var theme
    let selected: Bool
    let color: Color
    let editing: Bool
    let tap: () -> Void
    let hold: () -> Void
    @State private var pressed = false
    @State private var waiting: Task<Void, Never>?

    func body(content: Content) -> some View {
        content
            .background(pressed || selected ? color : .clear)
            .contentShape(Rectangle())
            .onTapGesture(perform: tap)
            .onLongPressGesture(minimumDuration: theme.presentation.gestures.hold(0.45), perform: hold) { pressing in
                // 5.1: lit after a moment, as UIKit's cells: lit at the first touch, every row a scroll started on
                // flashed under the finger.
                waiting?.cancel()
                waiting = nil
                if pressing && !editing {
                    waiting = Task { @MainActor in
                        try? await Task.sleep(for: .milliseconds(90))
                        if !Task.isCancelled, !pressed { pressed = true }
                    }
                } else if pressed {
                    pressed = false
                }
            }
            .onDisappear {
                waiting?.cancel()
                waiting = nil
                if pressed { pressed = false }
            }
    }
}

/// 5.1: the top of a list, where another folder starts.
@available(iOS 17.0, *)
enum TGListTop {
    static let id = "tg-list-top"

    @MainActor static func scroll(_ reader: ScrollViewProxy) {
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) { reader.scrollTo(id, anchor: .top) }
    }
}

/// 5.1: the preview keeps room for all its lines (`lines` nil: as many as it needs, for the largest text sizes).
@available(iOS 17.0, *)
struct TGPreviewLines: ViewModifier {
    let lines: Int?

    func body(content: Content) -> some View {
        if let lines { content.lineLimit(lines, reservesSpace: true) } else { content.lineLimit(nil) }
    }
}

/// 5.1: a right click with a mouse or a trackpad on an iPad (a Mac has its own path, `tgSecondaryClick`). Only that
/// click reaches the view under the row: fingers and the primary button pass through to the row as before.
@available(iOS 17.0, *)
struct TGPointerSecondaryClick: ViewModifier {
    let action: () -> Void

    func body(content: Content) -> some View {
        if TGSecondaryClicks.enabled {
            content
        } else {
            content.background(TGSecondaryClickView(action: action))
        }
    }
}

@available(iOS 17.0, *)
private struct TGSecondaryClickView: UIViewRepresentable {
    let action: () -> Void

    func makeUIView(context: Context) -> Target {
        let view = Target()
        view.backgroundColor = .clear
        let click = UITapGestureRecognizer(target: view, action: #selector(Target.clicked))
        click.buttonMaskRequired = .secondary
        click.cancelsTouchesInView = false
        view.addGestureRecognizer(click)
        view.action = action
        return view
    }

    func updateUIView(_ view: Target, context: Context) { view.action = action }

    final class Target: UIView {
        var action: (() -> Void)?

        @objc func clicked() { action?() }

        override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
            guard let event, event.buttonMask.contains(.secondary) else { return nil }
            return super.hitTest(point, with: event)
        }
    }
}

/// 5.1: runs `appeared` when the screen it is in has finished appearing (a back swipe given up does not count).
@available(iOS 17.0, *)
struct TGAppearWatch: UIViewControllerRepresentable {
    let appeared: () -> Void

    final class Watch: UIViewController {
        var appeared: () -> Void = {}

        override func viewDidAppear(_ animated: Bool) {
            super.viewDidAppear(animated)
            appeared()
        }
    }

    func makeUIViewController(context: Context) -> Watch {
        let watch = Watch()
        watch.view.isUserInteractionEnabled = false
        watch.appeared = appeared
        return watch
    }

    func updateUIViewController(_ watch: Watch, context: Context) { watch.appeared = appeared }
}

/// 5.1: an action waiting for a sheet to finish closing.
struct TGAfterMenu {
    let run: @MainActor () -> Void
}

/// 5.1: what the home shows from the whole list (a chat's action sheet, a reset when the account changes), in a
/// layer of its own: it alone redraws when the list changes.
@available(iOS 17.0, *)
struct TGHomeListLayer: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let modern: Bool
    /// 5.1: a chat deleted or left here: the screens showing it beside the list close.
    var removed: (Int64) -> Void = { _ in }
    let reset: () -> Void

    func body(content: Content) -> some View {
        content
            .sheet(item: $chats.actionSheet) { request in
                TGChatActionSheet(store: store, chats: chats, request: request, modern: modern)
            }
            .onChange(of: chats.account) { reset() }
            .onChange(of: chats.removed) { if let gone = chats.removed { removed(gone.peer) } }
    }
}

/// 5.1: the list while its first rows are on their way (after choosing an account, at launch, when the lock opens):
/// grey rows shaped like chats from the first frame, instead of an almost empty screen with «Cargando...» in small
/// grey letters. They breathe slowly, and stand still with Reduce Motion. VoiceOver reads «Cargando...».
@available(iOS 17.0, *)
struct TGChatListSkeleton: View {
    let label: String
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var dim = false

    /// The widths of the name and preview bars, so the rows do not all look the same.
    private static let widths: [(CGFloat, CGFloat)] = [(0.42, 0.78), (0.30, 0.62), (0.52, 0.70), (0.36, 0.84),
                                                        (0.46, 0.58), (0.28, 0.74), (0.40, 0.66), (0.34, 0.80)]

    private func length(_ ems: CGFloat, cap: CGFloat) -> CGFloat { min(theme.emLength(ems), cap) }

    private var avatar: CGFloat {
        theme.listAvatar(modern: modern)
    }

    private var bar: CGFloat { modern ? 11 : min(theme.emLength(0.7), 14) }

    var body: some View {
        let look = theme.presentation
        let fill = theme.muted.opacity(theme.dark ? 0.22 : 0.16)
        VStack(spacing: 0) {
            ForEach(Self.widths.indices, id: \.self) { index in
                let width = Self.widths[index]
                HStack(spacing: modern ? 12 : length(0.6, cap: 12)) {
                    if look.listAvatars {
                        Circle().fill(fill).frame(width: avatar, height: avatar)
                    }
                    GeometryReader { space in
                        VStack(alignment: .leading, spacing: bar * 0.8) {
                            Capsule().fill(fill).frame(width: space.size.width * width.0, height: bar)
                            if look.listPreviewLines > 1 {
                                Capsule().fill(fill).frame(width: space.size.width * width.1, height: bar)
                            }
                        }
                        .frame(maxHeight: .infinity, alignment: .center)
                    }
                    .frame(height: look.listPreviewLines > 1 ? bar * 2.8 : bar)
                }
                .padding(.horizontal, modern ? 14 : length(0.7, cap: 16))
                .padding(.vertical, theme.listPadding(modern: modern) + (modern ? 4 : 0))
                .frame(minHeight: look.rowHeight, alignment: .center)
            }
        }
        .frame(maxWidth: .infinity, alignment: .top)
        .opacity(dim ? 0.55 : 1)
        .onAppear {
            guard !theme.reduceMotion else { return }
            withAnimation(.easeInOut(duration: 0.9).repeatForever(autoreverses: true)) { dim = true }
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(label)
        .accessibilityAddTraits(.updatesFrequently)
    }
}
