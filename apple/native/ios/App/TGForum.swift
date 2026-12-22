// 4.0 phase 3e: a group with topics on iOS, as forums.js: the list of its topics (openForumList,
// forumListView: search, «Cargar más», «Crear tema») and each topic's menu (forumTopicMenu: rename,
// close, hide, pin, delete). A topic's messages are TGConversation's (`open(_:topic:)`), drawn by
// the chat screens. As native/android/App/TGForum.kt and TGForumViews.kt.
import SwiftUI

@available(iOS 17.0, *)
@MainActor
public final class TGForums: ObservableObject {
    unowned let store: TGStore

    /// Chats the core answered «forum» for though their row did not say so (a group in common, a search).
    @Published public private(set) var known: Set<Int64> = []
    /// The forum whose topics are on screen, and those topics (nil until they arrive).
    @Published public private(set) var peer: Int64?
    @Published public private(set) var topics: [TGForumTopic]?
    @Published public private(set) var more = false
    @Published public private(set) var canCreate = false
    @Published public private(set) var busy = false
    @Published public private(set) var failed: String?
    /// The search, as it was last asked.
    @Published public private(set) var query = ""

    private var account: String?
    /// Only changes delivered while a particular request was in flight
    /// override that reply. The next request can return newer server values.
    private final class Updates {
        var drafts: [Int64: (String, Bool)] = [:]
        var votes: [Int64: Int] = [:]
        var mentions: [Int64: Int] = [:]
        var reactions: [Int64: Int] = [:]

        func apply(_ row: TGForumTopic) -> TGForumTopic {
            var topic = row
            if let draft = drafts[row.id] { (topic.draft, topic.hasDraft) = draft }
            if let count = mentions[row.id] { topic.mentions = count }
            if let count = votes[row.id] { topic.pollVotes = count }
            if let count = reactions[row.id] { topic.reactions = count }
            return topic
        }

        func rows(_ page: JSONValue) -> [TGForumTopic] {
            TGForumTopic.list(page["topics"]).map(apply)
        }
    }

    private var reads: [Updates] = []
    private func read(_ operation: () async throws -> JSONValue) async rethrows -> (JSONValue, Updates) {
        let changes = Updates()
        reads.append(changes)
        defer { reads.removeAll { $0 === changes } }
        return (try await operation(), changes)
    }

    func reactionCount(_ count: Int, for forum: Int64, topic: Int64) {
        guard peer == forum, account != nil, account == store.account, !store.locked else { return }
        let count = max(0, count)
        for read in reads { read.reactions[topic] = count }
        guard let index = topics?.firstIndex(where: { $0.id == topic }), topics?[index].reactions != count else { return }
        topics?[index].reactions = count
    }

    func draftChanged(_ event: TGEvent) {
        guard !store.locked, let account, account == store.account, event.account == nil || event.account == account,
              event.data["account"] == nil || event.data["account"]?.string == account,
              let peer, event.data["peer"]?.int == peer, let root = event.data["thread_root"]?.int, root > 0,
              let record = event.data["record"], record["text"]?.string != nil else { return }
        var topic = TGForumTopic(id: root, title: "")
        topic.updateDraft(record)
        for read in reads { read.drafts[root] = (topic.draft, topic.hasDraft) }
        guard let index = topics?.firstIndex(where: { $0.id == root }), var current = topics?[index],
              current.draft != topic.draft || current.hasDraft != topic.hasDraft else { return }
        current.draft = topic.draft
        current.hasDraft = topic.hasDraft
        topics?[index] = current
    }

    func pollVoteCount(_ count: Int, for forum: Int64, topic: Int64) {
        guard peer == forum, account != nil, account == store.account, !store.locked else { return }
        let count = max(0, count)
        for read in reads { read.votes[topic] = count }
        guard let index = topics?.firstIndex(where: { $0.id == topic }), topics?[index].pollVotes != count else { return }
        topics?[index].pollVotes = count
    }

    func mentionCount(_ count: Int, for forum: Int64, topic: Int64) {
        guard peer == forum, account != nil, account == store.account, !store.locked else { return }
        let count = max(0, count)
        for read in reads { read.mentions[topic] = count }
        guard let index = topics?.firstIndex(where: { $0.id == topic }), topics?[index].mentions != count else { return }
        topics?[index].mentions = count
    }

    private var cursor: JSONValue?
    /// Later pages were added: a refresh keeps them after the first one.
    private var paged = false
    private var revision = 0

    init(store: TGStore) {
        self.store = store
    }

    private var api: TGClient { store.client }
    private static func number(_ value: Int64) -> JSONValue { .number(Double(value)) }
    private func message(_ error: Error) -> String? { store.failureText(error) }
    private func current(_ peer: Int64, _ token: Int) -> Bool {
        self.peer == peer && revision == token && account == store.account && !store.locked
    }

    func remember(_ peer: Int64) { known.insert(peer) }

    /// Whether `chat` opens as a list of topics.
    public func isForum(_ chat: TGChat) -> Bool { chat.forum || known.contains(chat.id) }

    /// Follows the store: another account, the lock or signing out empties everything.
    func follow() {
        guard peer != nil || !known.isEmpty else { return }
        if store.locked || store.stage != .ready || store.account != account {
            known = []
            clear()
        }
    }

    private func clear() {
        peer = nil
        reads.removeAll()
        topics = nil
        more = false
        canCreate = false
        busy = false
        failed = nil
        query = ""
        cursor = nil
        paged = false
        revision += 1
    }

    /// The forum's screen came: its topics, from the first page (the core then knows its list is open).
    public func show(_ peer: Int64) async {
        if self.peer == peer, topics != nil, account == store.account {
            // Back from one of its topics: what changed meanwhile, keeping the pages already here.
            await refresh()
            return
        }
        clear()
        self.peer = peer
        account = store.account
        await load(query: "", opening: true)
    }

    /// The first page for `query`; `opening` tells the core the list itself is on screen.
    public func load(query: String, opening: Bool = false) async {
        guard let peer else { return }
        revision += 1
        let token = revision
        // 5.1: the mark goes when this call ends, also when a newer one (a refresh, another search) took over;
        // it stayed on, and «Cargar más» stayed disabled, until the forum was opened again.
        begin()
        defer { end() }
        do {
            let (page, changes) = try await read {
                try await api.forumTopics(peer: Self.number(peer), query: .string(query.trimmingCharacters(in: .whitespaces)),
                                          account: account.map(JSONValue.string), openView: opening ? true : nil)
            }
            guard current(peer, token) else { return }
            adopt(page, changes: changes)
            self.query = query
            paged = false
            failed = nil
        } catch {
            guard current(peer, token) else { return }
            failed = message(error) ?? failed
            if topics == nil { topics = [] }
        }
    }

    private var calls = 0
    private func begin() { calls += 1; if !busy { busy = true } }
    private func end() { calls = max(0, calls - 1); if calls == 0, busy { busy = false } }

    private func adopt(_ page: JSONValue, changes: Updates) {
        topics = changes.rows(page)
        cursor = page["next_cursor"]
        more = !(cursor == nil || cursor == .null)
        canCreate = page["can_create"]?.bool ?? false
    }

    /// «Cargar más»: the next page, after the ones already here.
    public func loadMore() async {
        guard let peer, more, !busy, let cursor else { return }
        revision += 1
        let token = revision
        begin()
        defer { end() }
        do {
            let (page, changes) = try await read {
                try await api.forumTopics(peer: Self.number(peer), query: .string(query.trimmingCharacters(in: .whitespaces)),
                                          cursor: cursor, account: account.map(JSONValue.string))
            }
            guard current(peer, token) else { return }
            let seen = Set((topics ?? []).map(\.id))
            topics = (topics ?? []) + changes.rows(page).filter { !seen.contains($0.id) }
            self.cursor = page["next_cursor"]
            more = !(self.cursor == nil || self.cursor == .null)
            paged = true
        } catch {
            guard current(peer, token) else { return }
            store.toast = message(error) ?? store.toast
        }
    }

    /// Something changed in the forum (the core's `forum_topics`): the first page again, keeping the
    /// later ones that were loaded (forums.js refreshTopics).
    public func refresh() async {
        guard let peer, topics != nil else { return }
        revision += 1
        let token = revision
        guard let (page, changes) = try? await read({
            try await api.forumTopics(peer: Self.number(peer), query: .string(query.trimmingCharacters(in: .whitespaces)),
                                      account: account.map(JSONValue.string))
        }), current(peer, token) else { return }
        let fresh = changes.rows(page)
        let ids = Set(fresh.map(\.id))
        let next = page["next_cursor"]
        let older = paged && !(next == nil || next == .null) ? (topics ?? []).filter { !ids.contains($0.id) } : []
        if older.isEmpty {
            cursor = next
            more = !(next == nil || next == .null)
            paged = false
        }
        topics = fresh + older
        canCreate = page["can_create"]?.bool ?? canCreate
    }

    /// The core's `forum_topics` event for this forum, about one of its topics or all of them.
    func changed(_ peer: Int64, topic: Int64? = nil) {
        guard self.peer == peer else { return }
        Task {
            await refresh()
            if let topic { await recheck(peer, topic) }
        }
    }

    /// `id` changed and may be in a later page, which the refresh leaves as it was: that topic again,
    /// or gone when Telegram no longer has it.
    private func recheck(_ peer: Int64, _ id: Int64) async {
        guard self.peer == peer, topics?.contains(where: { $0.id == id }) == true else { return }
        let token = revision
        guard let (info, changes) = try? await read({
            try await api.forumTopicInfo(peer: Self.number(peer), topicId: Self.number(id), account: account.map(JSONValue.string))
        }), current(peer, token) else { return }
        if let fresh = TGForumTopic(info).map(changes.apply), fresh.id == id {
            topics = topics?.map { $0.id == id ? fresh : $0 }
        } else if info.isNull {
            topics = topics?.filter { $0.id != id }
        }
    }

    /// «Crear tema»: the new topic, or nil (and why as a notice).
    public func create(_ title: String) async -> TGForumTopic? {
        guard let peer else { return nil }
        do {
            let result = try await api.forumManage(peer: Self.number(peer), action: "create", title: .string(title),
                                                   account: account.map(JSONValue.string))
            TGHaptics.success()
            return TGForumTopic(result)
        } catch {
            store.toast = message(error) ?? store.toast
            TGHaptics.error()
            return nil
        }
    }

    /// A change to a topic (forums.js forumTopicMenu): `edit` with a title, closed or hidden; `pin`; `delete`.
    @discardableResult
    public func manage(_ topic: TGForumTopic, _ action: String, title: String? = nil, closed: Bool? = nil, hidden: Bool? = nil,
                       pinned: Bool? = nil, in peer: Int64? = nil) async -> Bool {
        guard let peer = peer ?? self.peer else { return false }
        do {
            _ = try await api.forumManage(peer: Self.number(peer), action: .string(action), topicId: Self.number(topic.id),
                                          title: title.map(JSONValue.string), closed: closed.map(JSONValue.bool),
                                          hidden: hidden.map(JSONValue.bool), pinned: pinned.map(JSONValue.bool),
                                          account: store.account.map(JSONValue.string))
            TGHaptics.success()
            adoptChange(topic.id, action, title: title, closed: closed, hidden: hidden, pinned: pinned, in: peer)
            return true
        } catch {
            store.toast = message(error) ?? store.toast
            TGHaptics.error()
            return false
        }
    }
}

@available(iOS 17.0, *)
extension TGForums {
    /// What was just changed, in the topics already here: the refresh only brings the first page
    /// again, and a topic of a later page would otherwise stay as it was (or stay after being deleted).
    func adoptChange(_ id: Int64, _ action: String, title: String?, closed: Bool?, hidden: Bool?, pinned: Bool?, in peer: Int64) {
        guard self.peer == peer, var rows = topics, let index = rows.firstIndex(where: { $0.id == id }) else { return }
        switch action {
        case "delete": rows.remove(at: index)
        case "pin": rows[index].pinned = pinned ?? rows[index].pinned
        default:
            if let title { rows[index].title = title }
            if let closed { rows[index].closed = closed }
            if let hidden { rows[index].hidden = hidden }
        }
        topics = rows
    }
}

// MARK: shared by both designs

/// What a topic's menu asks for before it acts.
enum TGTopicPrompt: Identifiable {
    case create
    case rename(TGForumTopic)
    case delete(TGForumTopic)

    var id: String {
        switch self {
        case .create: "create"
        case .rename(let topic): "rename\(topic.id)"
        case .delete(let topic): "delete\(topic.id)"
        }
    }
}

/// The topic's custom emoji or its coloured #.
@available(iOS 17.0, *)
struct TGTopicIcon: View {
    let store: TGStore
    let topic: TGForumTopic
    let size: CGFloat
    var square = false

    var body: some View {
        let hex = String(format: "#%06x", (topic.iconColor ?? 0x6fb9f0) & 0xffffff)
        if let id = topic.iconEmoji, !id.isEmpty && id != "0" {
            TGStickerImage(store: store, id: id, emoji: "#", side: size).accessibilityHidden(true)
        } else {
            fallback(hex)
        }
    }

    private func fallback(_ hex: String) -> some View {
        let colour = Color(hex: hex)
        // 5.1: black on Telegram's pale topic colours (yellow, light green), where white «#» could not be seen.
        return Text("#").font(.system(size: size * 0.55, weight: .bold, design: .monospaced))
            .foregroundStyle(TGTheme.gradientInk([hex]))
            .frame(width: size, height: size)
            .background(colour, in: square ? AnyShape(Rectangle()) : AnyShape(Circle()))
            .accessibilityHidden(true)
    }
}

@available(iOS 17.0, *)
extension TGForums {
    /// The choices of a topic's menu, in the web's order, with what each one does.
    func choices(for topic: TGForumTopic, chat: TGChat, open: @escaping () -> Void,
                 ask: @escaping (TGTopicPrompt) -> Void) -> [(text: String, symbol: String, danger: Bool, action: () -> Void)] {
        var items: [(String, String, Bool, () -> Void)] = [(store.t("Abrir tema"), "bubble.left", false, open)]
        let share = store.chats.request(.television(chat, topic), peers: [chat.id])
        items.append((store.t("Compartir con Apple TV"), "appletv", false, { self.store.chats.present(share) }))
        if topic.canEdit {
            items.append((store.t("Cambiar nombre"), "pencil", false, { ask(.rename(topic)) }))
            items.append((store.t(topic.closed ? "Reabrir tema" : "Cerrar tema"), topic.closed ? "lock.open" : "lock", false, {
                Task { await self.manage(topic, "edit", closed: !topic.closed) }
            }))
        }
        if topic.canHide {
            items.append((store.t(topic.hidden ? "Mostrar tema" : "Ocultar tema"), topic.hidden ? "eye" : "eye.slash", false, {
                Task { await self.manage(topic, "edit", hidden: !topic.hidden) }
            }))
        }
        if topic.canPin {
            items.append((store.t(topic.pinned ? "Desfijar" : "Fijar"), topic.pinned ? "pin.slash" : "pin", false, {
                Task { await self.manage(topic, "pin", pinned: !topic.pinned) }
            }))
        }
        if topic.canDelete { items.append((store.t("Eliminar tema"), "trash", true, { ask(.delete(topic)) })) }
        return items.map { (text: $0.0, symbol: $0.1, danger: $0.2, action: $0.3) }
    }
}

// MARK: Clásico

/// `.topic-list`: «< Group [⋯]», the search with «[ Crear tema ]», and a row for each topic:
/// «(#) Name — Tema cerrado · Oculto ⌖ [3] [⋯]».
@available(iOS 17.0, *)
struct TGForumScreen: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let seed: TGChat
    @ObservedObject private var forums: TGForums
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgNavigate) private var navigate
    @State private var search = ""
    @State private var menu: TGForumTopic?
    @State private var prompt: TGTopicPrompt?
    @State private var then: (() -> Void)?
    @FocusState private var focused: Bool

    init(store: TGStore, chats: TGChatList, seed: TGChat) {
        self.store = store
        self.chats = chats
        self.seed = seed
        forums = store.forums
    }

    private var chat: TGChat { chats.chat(seed.id) ?? seed }
    private var mine: Bool { forums.peer == chat.id }

    var body: some View {
        ZStack {
            theme.backdrop.ignoresSafeArea()
            TGBackdrop(store: store)
            VStack(spacing: 0) {
                TGBar {
                    TGSymbolButton("<", label: store.t("Volver")) { dismiss() }
                    Button { navigate(.profile(chat)) } label: {
                        TGBarTitle(text: chat.name, sub: nil) { TGChatAvatar(store: store, chat: chat, size: theme.emLength(2.1)) }
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityHint(store.t("Profile"))
                    TGConnectionStatus(store: store) { Task { await chats.reconnect() } }
                }
                toolbar
                list
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .task { await forums.show(chat.id) }
        .onChange(of: search) { _, value in
            Task {
                // A pause, so each letter does not ask Telegram.
                try? await Task.sleep(nanoseconds: 250_000_000)
                if value == search, value != forums.query { await forums.load(query: value) }
            }
        }
        .sheet(item: $menu, onDismiss: run) { topic in
            TGSheet(title: topic.title) {
                ForEach(Array(forums.choices(for: topic, chat: chat, open: { open(topic) }, ask: { prompt = $0 }).enumerated()), id: \.offset) { _, choice in
                    TGSheetItem(choice.text, danger: choice.danger) {
                        then = choice.action
                        menu = nil
                    }
                }
                TGSheetItem(store.t("Cancelar")) { menu = nil }
            }
        }
        .sheet(item: $prompt) { what in
            TGTopicPromptSheet(store: store, forums: forums, prompt: what, modern: false, peer: chat.id,
                               close: { prompt = nil }, created: { open($0) })
        }
    }

    private func run() {
        let action = then
        then = nil
        action?()
    }

    private func open(_ topic: TGForumTopic) { navigate(.topic(chat, topic)) }

    private var toolbar: some View {
        HStack(spacing: theme.emLength(0.4)) {
            HStack(spacing: 0) {
                TextField("", text: $search, prompt: TGPrompt(store.t("Buscar temas"), theme))
                    .focused($focused)
                    .submitLabel(.search)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                if forums.busy { TGSpinner(color: theme.strong) }
            }
            .tgField(focused: focused)
            TGForumCloud(store: store, forums: forums, chat: chat)
            if mine && forums.canCreate { TGButton(store.t("Crear tema")) { prompt = .create } }
        }
        .padding(.horizontal, theme.emLength(0.6))
        .padding(.vertical, theme.emLength(0.5))
        .background(theme.barStyle)
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    private var list: some View {
        let rows = mine ? forums.topics : nil
        return ScrollView {
            LazyVStack(spacing: 0) {
                if let rows {
                    if rows.isEmpty { TGEmpty(text: forums.failed ?? store.t("Sin resultados.")).frame(minHeight: 120) }
                    ForEach(rows) { topic in row(topic) }
                    if forums.more { TGSheetItem(store.t("Cargar más")) { Task { await forums.loadMore() } }.disabled(forums.busy) }
                } else {
                    TGEmpty(text: store.t("Cargando..."), busy: true).frame(minHeight: 120)
                }
            }
        }
        .scrollDismissesKeyboard(.immediately)
        .refreshable { await forums.load(query: forums.query) }
    }

    private func row(_ topic: TGForumTopic) -> some View {
        let status = topic.statusKeys.map { store.t($0) }.joined(separator: " · ")
        return HStack(spacing: theme.emLength(0.6)) {
            Button { open(topic) } label: {
                HStack(spacing: theme.emLength(0.6)) {
                    TGTopicIcon(store: store, topic: topic, size: theme.emLength(1.9), square: true)
                    VStack(alignment: .leading, spacing: theme.emLength(0.1)) {
                        Text(topic.title).font(theme.ems(1, weight: theme.presentation.titleWeight)).foregroundStyle(theme.titleStyle).lineLimit(1)
                        if topic.hasDraft {
                            TGInlineLabel(store: store, text: topic.draft, emoji: [], prefix: Text(store.t("Draft") + (topic.draft.isEmpty ? "" : ": ")).foregroundStyle(theme.danger))
                                .font(theme.ems(0.82)).foregroundStyle(theme.secondaryStyle).lineLimit(1)
                        } else if !status.isEmpty { Text(status).font(theme.ems(0.82)).foregroundStyle(theme.muted).lineLimit(1) }
                    }
                    Spacer(minLength: 0)
                    if topic.pinned { Text("⌖").font(theme.ems(1)).foregroundStyle(theme.muted).accessibilityLabel(store.t("Fijar")) }
                    if topic.mentions > 0 { TGPollBadge(store: store, count: topic.mentions, mention: true) }
                    if topic.pollVotes > 0 { TGPollBadge(store: store, count: topic.pollVotes) }
                    if topic.unread > 0 {
                        Text(String(topic.unread)).font(theme.ems(0.85, bold: true)).foregroundStyle(theme.background)
                            .padding(.horizontal, theme.emLength(0.4))
                            .background(theme.strong)
                    }
                }
                .padding(.vertical, theme.emLength(0.6))
                .padding(.leading, theme.emLength(0.7))
                .contentShape(Rectangle())
            }
            .buttonStyle(TGItemPressStyle())
            TGSymbolButton("⋯", label: store.t("More options") + " · " + topic.title) { menu = topic }
                .padding(.trailing, theme.emLength(0.3))
        }
        .tgSeparator(theme)
        .accessibilityElement(children: .contain)
    }
}

// MARK: Moderno

/// The same as a system list: the topic's colour, its name and state, the pin and what is unread; a
/// context menu and swipes for what it allows, «+» to create one, and the system's search.
@available(iOS 17.0, *)
struct TGModernForumScreen: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let seed: TGChat
    @ObservedObject private var forums: TGForums
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate
    @State private var search = ""
    @State private var prompt: TGTopicPrompt?

    init(store: TGStore, chats: TGChatList, seed: TGChat) {
        self.store = store
        self.chats = chats
        self.seed = seed
        forums = store.forums
    }

    private var chat: TGChat { chats.chat(seed.id) ?? seed }
    private var mine: Bool { forums.peer == chat.id }

    var body: some View {
        let rows = mine ? forums.topics : nil
        List {
            if let rows {
                if rows.isEmpty {
                    Text(forums.failed ?? store.t("Sin resultados.")).foregroundStyle(theme.secondaryStyle)
                        .frame(maxWidth: .infinity, minHeight: 120)
                        .listRowBackground(Color.clear).listRowSeparator(.hidden)
                }
                ForEach(rows) { topic in row(topic) }
                if forums.more {
                    Button(store.t("Cargar más")) { Task { await forums.loadMore() } }
                        .foregroundStyle(theme.controlStrongStyle).disabled(forums.busy)
                        .listRowBackground(Color.clear)
                }
            } else {
                ProgressView().frame(maxWidth: .infinity, minHeight: 120)
                    .listRowBackground(Color.clear).listRowSeparator(.hidden)
            }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .background(theme.backdrop.ignoresSafeArea())
        .font(theme.font(.body))
        .tint(theme.controlStrong)
        .searchable(text: $search, placement: .navigationBarDrawer(displayMode: .always), prompt: store.t("Buscar temas"))
        .navigationBarTitleDisplayMode(.inline)
        .tgBarBackground(theme)
        .toolbar {
            ToolbarItem(placement: .principal) {
                Button { navigate(.profile(chat)) } label: {
                    HStack(spacing: 10) {
                        TGModernChatAvatar(store: store, chat: chat, size: 34)
                        Text(chat.name).font(theme.font(.subheadline)).fontWeight(TGTheme.weight(theme.presentation.titleWeight))
                            .foregroundStyle(theme.titleStyle).lineLimit(1)
                    }
                }
                .buttonStyle(.plain)
                .accessibilityHint(store.t("Profile"))
            }
            ToolbarItem(placement: .topBarTrailing) {
                TGForumCloud(store: store, forums: forums, chat: chat)
            }
            if mine && forums.canCreate {
                ToolbarItem(placement: .topBarTrailing) {
                    Button { prompt = .create } label: { Image(systemName: "plus").accessibilityLabel(store.t("Crear tema")) }
                }
            }
        }
        .refreshable { await forums.load(query: forums.query) }
        .task { await forums.show(chat.id) }
        .onChange(of: search) { _, value in
            Task {
                try? await Task.sleep(nanoseconds: 250_000_000)
                if value == search, value != forums.query { await forums.load(query: value) }
            }
        }
        .sheet(item: $prompt) { what in
            TGTopicPromptSheet(store: store, forums: forums, prompt: what, modern: true, peer: chat.id,
                               close: { prompt = nil }, created: { open($0) })
        }
    }

    private func open(_ topic: TGForumTopic) { navigate(.topic(chat, topic)) }

    private func row(_ topic: TGForumTopic) -> some View {
        let status = topic.statusKeys.map { store.t($0) }.joined(separator: " · ")
        let choices = forums.choices(for: topic, chat: chat, open: { open(topic) }, ask: { prompt = $0 })
        return Button { open(topic) } label: {
            HStack(spacing: 12) {
                TGTopicIcon(store: store, topic: topic, size: 40)
                VStack(alignment: .leading, spacing: 2) {
                    Text(topic.title).font(theme.font(.body, bold: true)).foregroundStyle(theme.titleStyle).lineLimit(1)
                    if topic.hasDraft {
                        TGInlineLabel(store: store, text: topic.draft, emoji: [], prefix: Text(store.t("Draft") + (topic.draft.isEmpty ? "" : ": ")).foregroundStyle(theme.danger))
                            .font(theme.font(.subheadline)).foregroundStyle(theme.secondaryStyle).lineLimit(1)
                    } else if !status.isEmpty { Text(status).font(theme.font(.subheadline)).foregroundStyle(theme.secondaryStyle).lineLimit(1) }
                }
                Spacer(minLength: 0)
                if topic.pinned { Image(systemName: "pin.fill").font(.footnote).foregroundStyle(theme.secondaryStyle) }
                if topic.mentions > 0 { TGPollBadge(store: store, count: topic.mentions, mention: true) }
                if topic.pollVotes > 0 { TGPollBadge(store: store, count: topic.pollVotes) }
                if topic.unread > 0 {
                    Text(String(topic.unread)).font(theme.font(.footnote, bold: true)).foregroundStyle(theme.background)
                        .padding(.horizontal, 8).padding(.vertical, 2)
                        .background(theme.strong, in: Capsule())
                }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .listRowBackground(Color.clear)
        .listRowSeparatorTint(theme.line)
        .contextMenu {
            ForEach(Array(choices.enumerated()), id: \.offset) { _, choice in
                Button(role: choice.danger ? .destructive : nil, action: choice.action) { Label(choice.text, systemImage: choice.symbol) }
            }
        }
        .swipeActions(edge: .trailing) {
            if topic.canDelete {
                Button(role: .destructive) { prompt = .delete(topic) } label: { Label(store.t("Eliminar tema"), systemImage: "trash") }
            }
            if topic.canPin {
                Button { Task { await forums.manage(topic, "pin", pinned: !topic.pinned) } } label: {
                    Label(store.t(topic.pinned ? "Desfijar" : "Fijar"), systemImage: topic.pinned ? "pin.slash" : "pin")
                }
                .tint(theme.strong)
            }
        }
    }
}

// MARK: the name of a topic, and deleting one

/// «Nombre del tema» for a new topic or to rename one, and the question before deleting one. What
/// fails shows here (the app's short notice would stay under the sheet).
@available(iOS 17.0, *)
struct TGTopicPromptSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var forums: TGForums
    let prompt: TGTopicPrompt
    let modern: Bool
    let peer: Int64
    let close: () -> Void
    let created: (TGForumTopic) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var title = ""
    @State private var busy = false
    @State private var problem: String?
    @FocusState private var focused: Bool

    private var heading: String {
        switch prompt {
        case .create: store.t("Crear tema")
        case .rename: store.t("Cambiar nombre")
        case .delete(let topic): store.t("Eliminar tema") + ": " + topic.title
        }
    }

    private var deleting: Bool { if case .delete = prompt { true } else { false } }
    private var ready: Bool { !busy && (deleting || !title.trimmingCharacters(in: .whitespaces).isEmpty) }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        .onAppear { if case .rename(let topic) = prompt { title = topic.title } }
        .task {
            guard !deleting else { return }
            try? await Task.sleep(nanoseconds: 450_000_000)
            focused = true
        }
    }

    private func submit() {
        guard ready else { return }
        busy = true
        problem = nil
        store.toast = nil
        store.status.held += 1
        Task {
            var done = false
            var made: TGForumTopic?
            let name = title.trimmingCharacters(in: .whitespaces)
            switch prompt {
            case .create:
                made = await forums.create(name)
                done = made != nil
            case .rename(let topic): done = await forums.manage(topic, "edit", title: name, in: peer)
            case .delete(let topic): done = await forums.manage(topic, "delete", in: peer)
            }
            busy = false
            if !done, let toast = store.toast {
                problem = toast
                store.toast = nil
            }
            store.status.held -= 1
            if done {
                close()
                if let made {
                    // Once this sheet has gone: the new topic opens.
                    try? await Task.sleep(nanoseconds: 450_000_000)
                    created(made)
                }
            }
        }
    }

    @ViewBuilder private var note: some View {
        if deleting {
            Text(store.t("Eliminar tema y todos sus mensajes")).font(modern ? theme.font(.subheadline) : theme.ems(0.9))
                .foregroundStyle(modern ? theme.secondary : theme.muted).fixedSize(horizontal: false, vertical: true)
        }
        if let problem {
            Text(problem).font(modern ? theme.font(.footnote) : theme.ems(0.9)).foregroundStyle(theme.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private var classicBody: some View {
        TGSheet(title: heading) {
            VStack(alignment: .leading, spacing: theme.emLength(0.6)) {
                if !deleting {
                    TGLabeledField(label: store.t("Nombre del tema")) {
                        TextField("", text: $title)
                            .tgField(focused: focused)
                            .focused($focused)
                            .submitLabel(.done)
                            .onSubmit(submit)
                            .disabled(busy)
                    }
                }
                note
                HStack(spacing: theme.emLength(0.4)) {
                    if busy { TGSpinner(color: theme.strong) }
                    TGButton(store.t(deleting ? "Confirm" : "Save"), primary: true, action: submit).disabled(!ready)
                    TGButton(store.t("Cancelar"), action: close)
                }
                .frame(maxWidth: .infinity)
            }
            .padding(.horizontal, theme.emLength(0.4))
        }
    }

    private var modernBody: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text(heading).accessibilityAddTraits(.isHeader).font(theme.font(.title3, bold: true)).foregroundStyle(theme.accentFill(theme.strong)).lineLimit(2)
                    .tgTextAlignment(theme, .sheet)
                if theme.presentation.placement(.sheet) == .auto { Spacer() }
                Button(store.t("Cancelar"), action: close).foregroundStyle(theme.controlStrongStyle)
            }
            if !deleting {
                TextField("", text: $title, prompt: Text(store.t("Nombre del tema")).foregroundStyle(theme.secondaryStyle))
                    .font(theme.font(.body)).foregroundStyle(theme.textStyle)
                    .padding(12)
                    .tgModernField(theme)
                    .focused($focused)
                    .submitLabel(.done)
                    .onSubmit(submit)
                    .disabled(busy)
            }
            note
            Button(action: submit) {
                if busy { ProgressView().tint(theme.background) } else { Text(store.t(deleting ? "Eliminar tema" : "Save")) }
            }
            .buttonStyle(TGModernPrimaryButtonStyle())
            .disabled(!ready)
        }
        .padding(20)
        .tgFittedDetent(deleting ? "forum-topic-delete" : "forum-topic", fallback: deleting ? 230 : 250)
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.panel))
        .presentationCornerRadius(theme.modernSheetRadius)
        .environment(\.tgTheme, theme)
        .preferredColorScheme(theme.dark ? .dark : .light)
    }
}

/// Keep the forum list mounted behind Telegram's combined history. Opening a
/// row always resolves its source topic, so replies never go to General by mistake.
@available(iOS 17.0, *)
private struct TGForumCloud: View {
    let store: TGStore
    let forums: TGForums
    let chat: TGChat
    @State private var entry: TGCloudEntry?
    @State private var opened: Int64?
    @State private var timeline = false

    var body: some View {
        Button { entry = .forum_view } label: {
            Image(systemName: TGCloudEntry.forum_view.icon).frame(minWidth: 42, minHeight: 42)
        }
        .accessibilityLabel(store.panelText("View as messages"))
        .onChange(of: chat.id, initial: true) { _, peer in
            guard opened != peer else { return }
            opened = peer
            if chat.forumAsMessages { entry = .forum_timeline }
        }
        .tgCloud(store, $entry, peer: chat.id, completed: { response in
            if let enabled = response["forum_as_messages"]?.bool {
                store.chats.forumMode(enabled, for: chat.id)
                timeline = enabled
            }
        })
        .onChange(of: entry) { old, value in
            guard value == nil, old == .forum_view, store.account != nil, !store.locked else { return }
            if timeline {
                timeline = false
                entry = .forum_timeline
            } else if forums.peer == chat.id { Task { await forums.load(query: forums.query) } }
        }
    }
}
