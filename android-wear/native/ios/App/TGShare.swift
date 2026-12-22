// 4.0 phase 3c: choosing the chat that receives something, as app.js's forward view
// (chooseForwardTarget, forwardTo): messages being forwarded or contact cards being shared, with
// the topic of a forum (forums.js chooseForumTarget). The model and the sheet of both designs.
// As native/android/App/TGShare.kt and TGShareViews.kt.
import SwiftUI

/// What goes to the chosen chat (app.js state.forwarding).
public enum TGShareRequest: Identifiable, Hashable, Sendable {
    /// Messages of `peer`, by their ids.
    case messages(peer: Int64, ids: [Int64])
    /// The contact cards of these people.
    case contacts([Int64])
    /// Phase 3q: someone's story (stories.js «Share»).
    case story(peer: Int64, id: Int64)

    var isStory: Bool { if case .story = self { true } else { false } }

    public var id: String {
        switch self {
        case .messages(let peer, let ids): "m\(peer):" + ids.map(String.init).joined(separator: ",")
        case .contacts(let people): "c" + people.map(String.init).joined(separator: ",")
        case .story(let peer, let id): "s\(peer):\(id)"
        }
    }
}

/// A forum's topic, as the core's `forum_topics` and `forum_open` describe it (forum_topics.py _topic_row).
public struct TGForumTopic: Identifiable, Hashable, Sendable {
    public var id: Int64
    public var title: String
    public var closed = false, hidden = false, pinned = false
    public var unread = 0
    public var reactions = 0
    public var pollVotes = 0
    public var mentions = 0
    public var draft = ""
    public var hasDraft = false
    /// Its colour (0xRRGGBB) and, when it has one, the custom emoji it shows instead of «#».
    public var iconColor: Int?
    public var iconEmoji: String?
    /// What this account may do with it.
    public var canSend = true, canEdit = false, canHide = false, canPin = false, canDelete = false

    public init(id: Int64, title: String) {
        self.id = id
        self.title = title
    }

    init?(_ value: JSONValue?) {
        guard let id = value?["id"]?.int else { return nil }
        self.id = id
        func flag(_ key: String) -> Bool { value?[key]?.bool ?? false }
        title = value?["title"]?.string ?? ""
        closed = flag("closed")
        hidden = flag("hidden")
        pinned = flag("pinned")
        unread = Int(value?["unread_count"]?.int ?? 0)
        reactions = max(0, Int(value?["reactions"]?.int ?? 0))
        mentions = max(0, Int(value?["mentions"]?.int ?? 0))
        pollVotes = max(0, Int(value?["poll_votes"]?.int ?? 0))
        draft = value?["draft"]?.string ?? ""
        hasDraft = flag("has_draft") || !draft.isEmpty
        iconColor = value?["icon_color"]?.int.map { Int($0) }
        iconEmoji = value?["icon_document"]?.string ?? value?["icon_emoji_id"]?.string ?? value?["icon_emoji_id"]?.int.map(String.init)
        canSend = value?["can_send"]?.bool ?? true
        canEdit = flag("can_edit")
        canHide = flag("can_hide")
        canPin = flag("can_pin")
        canDelete = flag("can_delete")
    }

    /// A draft may contain only an attachment, a reply, or material that the
    /// local composer cannot represent. Missing text is not an explicit clear.
    mutating func updateDraft(_ record: JSONValue) {
        guard let text = record["text"]?.string else { return }
        draft = String(text.split(whereSeparator: { $0.isWhitespace }).joined(separator: " ").prefix(120))
        hasDraft = !draft.isEmpty || record["has_draft"]?.bool == true || record["unsupported"]?.bool == true
            || (record["reply"]?.int ?? 0) > 0 || record["files"]?.array?.isEmpty == false
    }

    static func list(_ value: JSONValue?) -> [TGForumTopic] { value?.array?.compactMap { TGForumTopic($0) } ?? [] }

    /// «Tema cerrado · Oculto», by the catalogue's keys; empty for an ordinary topic.
    public var statusKeys: [String] { [closed ? "Tema cerrado" : nil, hidden ? "Oculto" : nil].compactMap { $0 } }
}

@available(iOS 17.0, *)
@MainActor
public final class TGSharing: ObservableObject {
    unowned let store: TGStore

    /// The sheet shows while there is something to send.
    @Published public var request: TGShareRequest?
    /// The search of the chats, or of the topics once a forum was chosen.
    @Published public var query = ""
    /// The forum whose topic is being chosen, its topics and whether there are more.
    @Published public private(set) var forum: TGChat?
    @Published public private(set) var topics: [TGForumTopic]?
    @Published public private(set) var moreTopics = false
    @Published public private(set) var busy = false
    /// Why the last try failed: the app's short notice would stay under the sheet.
    @Published public private(set) var problem: String?

    private var account: String?
    private var cursor: JSONValue?
    private var topicQuery = ""
    /// 5.1: each page of topics asked for; only the newest answer is used. A search typed while a page loaded was
    /// dropped before (the load returned at once while busy), so the list stayed on the old search.
    private var topicAsk = 0
    /// A chat or topic is receiving it: nothing else is asked meanwhile.
    private var sending = false

    init(store: TGStore) {
        self.store = store
    }

    private var api: TGClient { store.client }
    private static func number(_ value: Int64) -> JSONValue { .number(Double(value)) }

    private func current(_ request: TGShareRequest) -> Bool {
        self.request == request && account == store.account && !store.locked
    }

    /// Opens the sheet for `request`.
    public func show(_ request: TGShareRequest) {
        clear()
        account = store.account
        self.request = request
    }

    /// The same once a menu that is closing has gone: two presentations cannot rise at once.
    public func showSoon(_ request: TGShareRequest) {
        Task {
            try? await Task.sleep(nanoseconds: 450_000_000)
            show(request)
        }
    }

    public func cancel() {
        request = nil
        clear()
    }

    private func clear() {
        query = ""
        forum = nil
        topics = nil
        moreTopics = false
        busy = false
        problem = nil
        cursor = nil
        topicQuery = ""
        sending = false
    }

    /// Follows the store: another account, the lock or signing out closes the sheet.
    func follow() {
        guard request != nil else { return }
        if store.locked || store.stage != .ready || store.account != account { cancel() }
    }

    /// The chats to choose from: the list's, then the archived ones already loaded, by the search.
    public func candidates(_ chats: TGChatList) -> [TGChat] {
        let needle = query.trimmingCharacters(in: .whitespaces).lowercased()
        let known = Set(chats.chats.map(\.id))
        let all = chats.chats + (chats.archived ?? []).filter { !known.contains($0.id) }
        return needle.isEmpty ? all : all.filter { $0.name.lowercased().contains(needle) || ($0.isSelf && store.t("Saved Messages").lowercased().contains(needle)) }
    }

    /// A chat was chosen: a forum asks for the topic first; anything else receives it now.
    public func choose(_ chat: TGChat) async {
        guard let request, !busy else { return }
        problem = nil
        // A story goes to the chat itself, not to one of its topics (story_share takes no topic).
        if chat.forum, !request.isStory {
            forum = chat
            query = ""
            topics = nil
            cursor = nil
            topicQuery = ""
            await loadTopics(reset: true)
            return
        }
        await send(request, to: chat.id, topic: nil)
    }

    public func choose(_ topic: TGForumTopic) async {
        guard let request, let forum, !busy else { return }
        await send(request, to: forum.id, topic: topic.id)
    }

    /// Back from the topics to the chats.
    public func leaveForum() {
        forum = nil
        topics = nil
        moreTopics = false
        query = ""
        problem = nil
    }

    /// The forum's topics: the first page (again when the search changed), or the next one.
    public func loadTopics(reset: Bool = false) async {
        // «Cargar más» waits for the page loading; a new search goes through and replaces it.
        guard let request, let forum, !sending, reset || !busy else { return }
        topicAsk += 1
        let asked = topicAsk
        if reset {
            cursor = nil
            topicQuery = query.trimmingCharacters(in: .whitespaces)
        }
        busy = true
        defer { if topicAsk == asked { busy = false } }
        do {
            let result = try await api.forumTopics(peer: Self.number(forum.id), query: .string(topicQuery), cursor: cursor ?? .null,
                                                   account: account.map(JSONValue.string))
            guard current(request), self.forum == forum, topicAsk == asked else { return }
            let page = TGForumTopic.list(result["topics"]).filter(\.canSend)
            topics = reset ? page : (topics ?? []) + page.filter { new in !(topics ?? []).contains { $0.id == new.id } }
            cursor = result["next_cursor"]
            moreTopics = !(cursor == nil || cursor == .null)
        } catch {
            guard current(request), topicAsk == asked else { return }
            problem = store.failureText(error) ?? problem
            if topics == nil { topics = [] }
        }
    }

    private func send(_ request: TGShareRequest, to target: Int64, topic: Int64?) async {
        busy = true
        sending = true
        // A page of topics still on its way no longer clears `busy` while this sends.
        topicAsk += 1
        problem = nil
        let account = self.account.map(JSONValue.string)
        let topicValue = topic.map(Self.number) ?? .null
        do {
            let notice: String
            switch request {
            case .contacts(let people):
                _ = try await api.shareContacts(target: Self.number(target), people: .array(people.map(Self.number)),
                                                account: account, topicId: topicValue)
                notice = "Contact shared."
            case .story(let peer, let id):
                _ = try await api.storyShare(account: account ?? .null, peer: Self.number(peer), id: Self.number(id), target: Self.number(target))
                notice = "Story shared."
            case .messages(let peer, let ids):
                let result = ids.count == 1
                    ? try await api.forward(peer: Self.number(peer), id: Self.number(ids[0]), destination: Self.number(target),
                                            account: account, topicId: topicValue)
                    : try await api.forwardMany(peer: Self.number(peer), ids: .array(ids.sorted().map(Self.number)),
                                                destination: Self.number(target), account: account, topicId: topicValue)
                notice = result["queued"]?.bool == true ? "Accion guardada; se enviara al volver la conexion." : "Enviado."
            }
            guard current(request) else { return }
            self.request = nil
            clear()
            store.toast = store.t(notice)
            TGHaptics.success()
        } catch {
            guard current(request) else { return }
            busy = false
            sending = false
            problem = store.failureText(error) ?? problem
            TGHaptics.error()
        }
    }
}

// MARK: the sheet

/// «Reenviar a…» / «Share contact»: the search and the chats; a forum then shows its topics.
/// «+-- Title --+» with «> rows» in Clásico; a rounded sheet with photos in Moderno.
@available(iOS 17.0, *)
struct TGShareSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    @ObservedObject var sharing: TGSharing
    let request: TGShareRequest
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @FocusState private var focused: Bool
    @StateObject private var history = TGChatHistory()
    @State private var searchRevision: Int?

    private var showingHistory: Bool { focused && sharing.forum == nil && sharing.query.isEmpty }
    private func remember(_ value: String? = nil) {
        guard searchRevision == store.revision, sharing.forum == nil else { return }
        chats.rememberSearch(value ?? sharing.query, scope: "forward")
    }

    @ViewBuilder private var recent: some View {
        if showingHistory {
            TGChatSearchHistory(store: store, history: history, scope: "forward", choose: { value in
                sharing.query = value
                remember(value)
            })
        }
    }


    private var heading: String {
        if sharing.forum != nil { return store.t("Elegir tema") }
        if case .contacts = request { return store.t("Share contact") }
        if request.isStory { return store.t("Share") }
        return store.t("Reenviar a...")
    }

    private var prompt: String { store.t(sharing.forum == nil ? "Buscar" : "Buscar temas") }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        .task(id: showingHistory ? store.revision : nil) { await history.load(store, scope: "forward", active: showingHistory) }
        .onChange(of: focused) { _, active in
            if active { searchRevision = store.revision } else { remember(); searchRevision = nil }
        }
        .onChange(of: sharing.query) {
            guard sharing.forum != nil else { return }
            Task {
                // A pause, so each letter does not ask Telegram.
                let asked = sharing.query
                try? await Task.sleep(nanoseconds: 400_000_000)
                if asked == sharing.query { await sharing.loadTopics(reset: true) }
            }
        }
    }

    private func name(_ chat: TGChat) -> String { chat.isSelf ? store.t("Saved Messages") : chat.name }

    @ViewBuilder
    private var problemNote: some View {
        if let problem = sharing.problem {
            Text(problem)
                .font(modern ? theme.font(.footnote) : theme.ems(0.9))
                .foregroundStyle(theme.danger)
                .fixedSize(horizontal: false, vertical: true)
                .padding(.horizontal, modern ? 0 : theme.emLength(0.6))
                .padding(.vertical, modern ? 0 : theme.emLength(0.3))
        }
    }

    // MARK: Clásico

    private var classicBody: some View {
        TGSheet(title: heading) {
            HStack(spacing: 0) {
                TextField("", text: $sharing.query, prompt: TGPrompt(prompt, theme))
                    .focused($focused)
                    .submitLabel(.search)
                    .onSubmit { remember() }
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                if sharing.busy { TGSpinner(color: theme.strong) }
            }
            .tgField(focused: focused)
            .padding(.horizontal, theme.emLength(0.4))
            .padding(.bottom, theme.emLength(0.4))
            problemNote
            ScrollView {
                LazyVStack(spacing: 0) {
                    if sharing.forum != nil { classicTopics } else { classicChats }
                }
            }
            .frame(height: tgWindowHeight() * 0.5)
            .scrollDismissesKeyboard(.immediately)
            if sharing.forum != nil { TGSheetItem(store.t("Volver")) { sharing.leaveForum() } }
            TGSheetItem(store.t("Cancelar")) { sharing.cancel() }
        }
    }

    @ViewBuilder
    private var classicChats: some View {
        recent
        let rows = sharing.candidates(chats)
        if rows.isEmpty { TGEmpty(text: store.t(chats.loaded ? "Sin resultados." : "Cargando..."), busy: !chats.loaded).frame(minHeight: 100) }
        ForEach(rows) { chat in
            Button { remember(); Task { await sharing.choose(chat) } } label: {
                HStack(spacing: theme.emLength(0.6)) {
                    if theme.presentation.listAvatars { TGChatAvatar(store: store, chat: chat, size: theme.emLength(2)) }
                    TGInlineLabel(store: store, text: name(chat), emoji: chat.nameEmoji, status: chat.emojiStatus,
                                  prefix: Text(theme.decorated && !theme.presentation.listAvatars ? "> " : "").foregroundStyle(theme.muted))
                        .foregroundStyle(theme.controlStyle)
                        .font(theme.ems(1)).lineLimit(1)
                    Spacer(minLength: 0)
                    if chat.forum { Text("#").font(theme.ems(0.9)).foregroundStyle(theme.muted) }
                }
                .frame(maxWidth: .infinity, minHeight: max(theme.presentation.buttonHeight, 48), alignment: .leading)
                .padding(.horizontal, theme.emLength(0.6))
                .contentShape(Rectangle())
            }
            .buttonStyle(TGItemPressStyle())
            .tgSeparator(theme, style: "dashed", color: theme.line)
            .disabled(sharing.busy)
            .accessibilityLabel(name(chat))
        }
    }

    @ViewBuilder
    private var classicTopics: some View {
        if let topics = sharing.topics {
            if topics.isEmpty { TGEmpty(text: store.t("Sin resultados.")).frame(minHeight: 100) }
            ForEach(topics) { topic in
                HStack {
                    if topic.iconEmoji != nil { TGTopicIcon(store: store, topic: topic, size: 26, square: true) }
                    TGSheetItem(topic.title) { Task { await sharing.choose(topic) } }.disabled(sharing.busy)
                }
            }
            if sharing.moreTopics { TGSheetItem(store.t("Cargar más")) { Task { await sharing.loadTopics() } }.disabled(sharing.busy) }
        } else {
            TGEmpty(text: store.t("Cargando..."), busy: true).frame(minHeight: 100)
        }
    }

    // MARK: Moderno

    private var modernBody: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 10) {
                if sharing.forum != nil {
                    Button { sharing.leaveForum() } label: { Image(systemName: "chevron.backward") }
                        .foregroundStyle(theme.controlStrongStyle)
                        .accessibilityLabel(store.t("Volver"))
                }
                Text(heading).font(theme.font(.title3, bold: true)).foregroundStyle(theme.accentFill(theme.strong)).lineLimit(1)
                    .tgTextAlignment(theme, .sheet)
                if theme.presentation.placement(.sheet) == .auto { Spacer() }
                if sharing.busy { ProgressView() }
                Button(store.t("Cancelar")) { sharing.cancel() }.foregroundStyle(theme.controlStrongStyle)
            }
            HStack(spacing: 8) {
                Image(systemName: "magnifyingglass").foregroundStyle(theme.secondaryStyle)
                TextField("", text: $sharing.query, prompt: Text(prompt).foregroundStyle(theme.secondaryStyle))
                    .focused($focused)
                    .font(theme.font(.body)).foregroundStyle(theme.textStyle)
                    .textInputAutocapitalization(.never)
                    .autocorrectionDisabled()
                    .submitLabel(.search)
                    .onSubmit { remember() }
            }
            .padding(10)
            .tgModernField(theme)
            problemNote
            ScrollView {
                LazyVStack(spacing: 0) {
                    if sharing.forum != nil { modernTopics } else { modernChats }
                }
            }
            .scrollDismissesKeyboard(.immediately)
        }
        .padding(.horizontal, 20)
        .padding(.top, 20)
        .frame(maxHeight: .infinity, alignment: .top)
        .presentationDetents([.large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.panel))
        .presentationCornerRadius(theme.modernSheetRadius)
        .environment(\.tgTheme, theme)
        .preferredColorScheme(theme.dark ? .dark : .light)
    }

    private func modernRow<Lead: View>(_ text: String, chat: TGChat? = nil, disclosure: Bool = false, @ViewBuilder lead: () -> Lead,
                                       action: @escaping () -> Void) -> some View {
        Button(action: action) {
            HStack(spacing: 12) {
                lead()
                TGInlineLabel(store: store, text: text, emoji: chat?.nameEmoji ?? [], status: chat?.emojiStatus).font(theme.font(.body)).foregroundStyle(theme.titleStyle).lineLimit(1)
                Spacer(minLength: 0)
                if disclosure { Image(systemName: "chevron.forward").font(.footnote).foregroundStyle(theme.secondaryStyle) }
            }
            .padding(.vertical, 8)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(sharing.busy)
        .overlay(alignment: .bottom) { Rectangle().fill(theme.line).frame(height: 0.5) }
    }

    @ViewBuilder
    private var modernChats: some View {
        recent
        let rows = sharing.candidates(chats)
        if rows.isEmpty {
            Text(store.t(chats.loaded ? "Sin resultados." : "Cargando...")).font(theme.font(.subheadline)).foregroundStyle(theme.secondaryStyle)
                .frame(maxWidth: .infinity, minHeight: 100)
        }
        ForEach(rows) { chat in
            modernRow(name(chat), chat: chat, disclosure: chat.forum) {
                TGModernChatAvatar(store: store, chat: chat, size: 38)
            } action: { remember(); Task { await sharing.choose(chat) } }
        }
    }

    @ViewBuilder
    private var modernTopics: some View {
        if let topics = sharing.topics {
            if topics.isEmpty {
                Text(store.t("Sin resultados.")).font(theme.font(.subheadline)).foregroundStyle(theme.secondaryStyle)
                    .frame(maxWidth: .infinity, minHeight: 100)
            }
            ForEach(topics) { topic in
                modernRow(topic.title) {
                    TGTopicIcon(store: store, topic: topic, size: 38)
                } action: { Task { await sharing.choose(topic) } }
            }
            if sharing.moreTopics {
                Button(store.t("Cargar más")) { Task { await sharing.loadTopics() } }
                    .foregroundStyle(theme.controlStrongStyle).padding(.vertical, 12).disabled(sharing.busy)
            }
        } else {
            ProgressView().frame(maxWidth: .infinity, minHeight: 100)
        }
    }
}
