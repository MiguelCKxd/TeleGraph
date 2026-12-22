// Saved Messages is always one conversation. These views never open the original
// peer, advance its read marker, or derive an author's identity from a forward.
import SwiftUI
import Combine

@available(iOS 17.0, *)
@MainActor
private struct TGSavedSession {
    let store: TGStore
    let owner: String
    let revision: Int
    let api: TGClient
    var account: JSONValue { .string(owner) }
    var current: Bool { store.account == owner && store.revision == revision && !store.locked }

    init?(_ store: TGStore) {
        guard let owner = store.account, !store.locked else { return nil }
        self.store = store
        self.owner = owner
        self.revision = store.revision
        api = store.client.bound(to: owner)
    }

    func report(_ error: Error) {
        guard current, !Task.isCancelled else { return }
        store.toast = store.failureText(error) ?? store.t("Error")
    }
}

/// Shared media is a local navigation destination, separate from the router.
/// Wait until it is gone before closing the profile or pushing a different chat.
@available(iOS 17.0, *)
@MainActor
struct TGProfileMessageJump {
    let chat: TGChat
    let message: Int64
    let topic: Int64?
    let revision: Int

    func open(store: TGStore, fromChat: Int64?, dismiss: DismissAction, navigate: @escaping (TGRoute) -> Void) {
        guard store.revision == revision, let session = TGSavedSession(store) else { return }
        // The shared-media calendar can point into a different thread of the same forum.
        // Match both IDs before reusing a conversation. Saved Messages has no topic.
        let reuse = fromChat == chat.id && store.conversation.peer == chat.id && store.conversation.topic?.id == topic
        if fromChat != nil { dismiss() }
        Task {
            if !reuse {
                if fromChat != nil { try? await Task.sleep(for: .milliseconds(450)) }
                guard session.current, !Task.isCancelled else { return }
                if let topic {
                    do {
                        let data = try await session.api.forumTopicInfo(peer: .number(Double(chat.id)),
                                topicId: .number(Double(topic)), account: session.account)
                        guard session.current, !Task.isCancelled, let target = TGForumTopic(data), target.id == topic
                        else { return }
                        navigate(.topic(chat, target))
                    } catch { session.report(error); return }
                } else { navigate(.chat(chat)) }
            }
            if session.current { await store.conversation.jumpWhenOpen(chat.id, message, topicID: topic) }
        }
    }
}

@available(iOS 17.0, *)
struct TGSavedSource: Identifiable, Hashable {
    let id: Int64
    let name: String
    let preview: String
    let date: Double?
    let pinned: Bool
    let notes: Bool
    let hidden: Bool

    init?(_ row: JSONValue) {
        guard let id = row["id"]?.int else { return nil }
        self.id = id
        name = row["name"]?.string ?? ""
        preview = row["preview"]?.string ?? ""
        date = row["date"]?.double
        pinned = row["pinned"]?.bool == true
        notes = row["self"]?.bool == true
        hidden = row["anonymous"]?.bool == true
    }

    @MainActor func title(_ store: TGStore) -> String {
        if hidden { return store.t("Hidden Author") }
        if notes { return store.t("My Notes") }
        return name
    }
}

@available(iOS 17.0, *)
private struct TGSavedDestination: Identifiable {
    let source: TGSavedSource?
    var id: Int64 { source?.id ?? 0 }
}

@available(iOS 17.0, *)
@MainActor @Observable
final class TGSavedMode {
    private(set) var chats = false
    private(set) var preferred = false
    private(set) var saving = false
    fileprivate var history: TGSavedDestination?
    private var context: String?
    private var choice = 0

    func bind(_ store: TGStore, key: String?) async {
        guard key != context else { return }
        choice &+= 1
        context = key
        chats = false
        preferred = false
        saving = false
        history = nil
        guard let key, let session = TGSavedSession(store) else { return }
        let initial = choice
        do {
            let value = try await session.api.savedView(account: session.account).bool == true
            guard session.current, key == context, !Task.isCancelled, !saving else { return }
            preferred = value
            // A title tap or an incoming jump takes precedence over a delayed preference.
            if choice == initial && !store.conversation.finding && store.conversation.focus == nil {
                chats = value
            }
        } catch { session.report(error) }
    }

    func display(_ value: Bool, store: TGStore, remember: Bool = false) {
        guard let session = TGSavedSession(store), !(remember && saving) else { return }
        choice &+= 1
        history = nil
        if value {
            store.conversation.flushDraft()
            store.conversation.clearSelection()
            store.conversation.endFinding()
            UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
        }
        chats = value
        guard remember else { return }
        saving = true
        let key = context
        Task {
            defer { if key == context { saving = false } }
            do {
                let saved = try await session.api.savedView(account: session.account, chats: .bool(value))
                guard key == context, session.current else { return }
                preferred = saved.bool == true
            } catch { session.report(error) }
        }
    }

    func search() { show(nil) }

    fileprivate func show(_ source: TGSavedSource?) {
        choice &+= 1
        history = TGSavedDestination(source: source)
    }
}

@available(iOS 17.0, *)
struct TGSavedShelf: ViewModifier {
    let store: TGStore
    let mode: TGSavedMode
    let peer: Int64?
    let modern: Bool
    let focusRevision: Int
    @Environment(\.tgTheme) private var theme
    @State private var update = 0
    private var key: String? { peer.map { "\(store.revision)/\($0)" } }

    func body(content: Content) -> some View {
        @Bindable var mode = mode
        let visible = peer != nil && mode.chats
        content
            .accessibilityHidden(visible)
            .allowsHitTesting(!visible)
            .overlay {
                if visible {
                    TGSavedSources(store: store, modern: modern, select: mode.show)
                        .id(key)
                        .background(theme.backdrop.ignoresSafeArea(edges: .bottom))
                }
            }
            .task(id: key) { await mode.bind(store, key: key) }
            .task(id: "\(key ?? "")-\(update)") {
                if let peer { await store.conversation.savedBook.load(store, me: peer) }
            }
            .onReceive(store.savedChanges.debounce(for: .milliseconds(300), scheduler: RunLoop.main)) {
                if peer != nil { update &+= 1 }
            }
            .onChange(of: focusRevision) {
                if peer != nil, store.conversation.peer == peer, store.conversation.focus != nil {
                    mode.display(false, store: store)
                }
            }
            .sheet(item: $mode.history) { destination in
                NavigationStack {
                    TGSavedHistory(store: store, peer: destination.source?.id, modern: modern) { me, id in
                        guard me == peer, store.conversation.peer == me, let session = TGSavedSession(store) else { return }
                        mode.display(false, store: store)
                        Task {
                            guard session.current else { return }
                            await store.conversation.jumpWhenOpen(me, id)
                        }
                    }
                    .navigationTitle(destination.source?.title(store) ?? store.t("Saved Messages"))
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(store.t("Cerrar")) { mode.history = nil }
                        }
                    }
                }
                .environment(\.tgTheme, theme)
                .tint(theme.controlStrong)
            }
    }
}

/// Each query owns its cursor. A canceled or stale page cannot write over a new
/// filter or release a newer request's busy flag. Retry uses the same cursor.
@available(iOS 17.0, *)
@MainActor @Observable
final class TGSavedPager<Row: Identifiable, Cursor: Hashable> {
    private(set) var rows: [Row] = []
    private(set) var next: Cursor?
    private(set) var retryFirst = true
    private(set) var failed = false
    private(set) var busy = false
    private(set) var loaded = false
    private var generation = 0
    private var seen = Set<Cursor>()

    func reset() {
        generation &+= 1
        rows = []
        next = nil
        loaded = false
        failed = false
        busy = false
        seen.removeAll()
    }

    func reorder(_ ids: [Row.ID]) {
        let rank = Dictionary(ids.enumerated().map { ($0.element, $0.offset) }, uniquingKeysWith: min)
        rows.sort { rank[$0.id, default: Int.max] < rank[$1.id, default: Int.max] }
    }

    func load(first: Bool, using fetch: @MainActor (Cursor?) async throws -> ([Row], Cursor?)) async {
        guard first || (!busy && next != nil) else { return }
        generation &+= 1
        let current = generation
        retryFirst = first
        let cursor = first ? nil : next
        busy = true
        failed = false
        defer { if generation == current { busy = false } }
        do {
            let (page, after) = try await fetch(cursor)
            guard !Task.isCancelled, current == generation else { return }
            if first { seen.removeAll() }
            if let cursor { seen.insert(cursor) }
            var result = first ? [] : rows
            var ids = Set(result.map(\.id))
            for row in page where ids.insert(row.id).inserted { result.append(row) }
            rows = result
            next = after.flatMap { seen.contains($0) ? nil : $0 }
            loaded = true
        } catch {
            if current == generation && !Task.isCancelled && !(error is CancellationError) { failed = true }
        }
    }
}

@available(iOS 17.0, *)
private struct TGSavedSources: View {
    let store: TGStore
    let modern: Bool
    let select: (TGSavedSource?) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var page = TGSavedPager<TGSavedSource, String>()
    @State private var writing = false
    @State private var editing: EditMode = .inactive
    @State private var refresh = 0

    var body: some View {
        let pins = page.rows.filter(\.pinned)
        let others = page.rows.filter { !$0.pinned }
        VStack(spacing: 0) {
            HStack {
                Button { select(nil) } label: {
                    Label(store.t("Buscar"), systemImage: "magnifyingglass")
                        .foregroundStyle(theme.secondaryStyle)
                        .frame(maxWidth: .infinity, minHeight: 36)
                        .background(theme.panel, in: Capsule())
                }
                if pins.count > 1 {
                    Button(store.t(editing.isEditing ? "Done" : "Editar")) {
                        editing = editing.isEditing ? .inactive : .active
                    }
                    .disabled(writing)
                }
            }
            .font(modern ? theme.font(.body) : theme.ems(1))
            .padding(.horizontal, 12).padding(.vertical, 8)
            List {
                ForEach(pins) { source in
                    row(source, pins: pins)
                }
                .onMove { from, to in
                    var order = pins.map(\.id)
                    order.move(fromOffsets: from, toOffset: to)
                    orderPins(order)
                }
                .moveDisabled(writing || pins.count < 2)
                ForEach(others) { source in row(source, pins: pins) }
                if page.failed {
                    Button(store.t("Retry")) { Task { await load(first: page.retryFirst) } }
                        .listRowBackground(Color.clear)
                } else if let next = page.next {
                    ProgressView().id(next).frame(maxWidth: .infinity)
                        .listRowBackground(Color.clear)
                        .task(id: next) { await load(first: false) }
                }
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .environment(\.editMode, $editing)
            .overlay {
                if !page.failed, page.rows.isEmpty {
                    if page.loaded && page.next == nil {
                        ContentUnavailableView(store.t("Sin resultados."), systemImage: "bookmark")
                            .foregroundStyle(theme.secondaryStyle)
                    } else { ProgressView() }
                }
            }
            .refreshable { await load(first: true) }
        }
        .background(theme.backgroundStyle)
        .onReceive(store.savedChanges.debounce(for: .milliseconds(300), scheduler: RunLoop.main)) {
            if !writing { refresh &+= 1 }
        }
        .task(id: refresh) { await load(first: true) }
        .onChange(of: pins.count) { if pins.count < 2 { editing = .inactive } }
    }

    private func row(_ source: TGSavedSource, pins: [TGSavedSource]) -> some View {
        let name = source.title(store)
        let chat = store.chats.chat(source.id) ?? TGChat(id: source.id, name: name, isSelf: source.notes)
        return Button { select(source) } label: {
            HStack(spacing: 12) {
                if source.hidden {
                    Image(systemName: "person.fill.questionmark")
                        .font(.title2).foregroundStyle(theme.muted)
                        .frame(width: 46, height: 46).background(theme.panel, in: Circle())
                } else if modern {
                    TGModernChatAvatar(store: store, chat: chat, size: 46)
                } else {
                    TGChatAvatar(store: store, chat: chat, size: theme.emLength(2.6))
                }
                VStack(alignment: .leading, spacing: 4) {
                    HStack {
                        Text(name).lineLimit(1).font(modern ? theme.font(.body, bold: true) : theme.ems(1, bold: true))
                            .foregroundStyle(theme.titleStyle)
                        Spacer(minLength: 4)
                        if let date = source.date, date > 0 {
                            Text(TGChatTime.short(date))
                                .font(modern ? theme.font(.caption) : theme.ems(0.8)).foregroundStyle(theme.muted)
                                .lineLimit(1)
                        }
                    }
                    HStack {
                        Text(source.preview).lineLimit(1).font(modern ? theme.font(.subheadline) : theme.ems(0.95))
                            .foregroundStyle(theme.secondaryStyle)
                        Spacer(minLength: 4)
                        if source.pinned {
                            Image(systemName: "pin.fill").font(.caption).foregroundStyle(theme.muted)
                        }
                    }
                }
            }
            .contentShape(Rectangle()).padding(.vertical, 4)
        }
        .buttonStyle(.plain)
        .listRowBackground(source.pinned ? theme.panel : Color.clear)
        .contextMenu {
            pinAction(source)
            if let i = pins.firstIndex(where: { $0.id == source.id }) {
                if i > 0 {
                    Button { orderPins(TGChatList.shifted(pins.map(\.id), source.id, -1)) }
                        label: { Label(store.t("Move up"), systemImage: "arrow.up") }
                }
                if i + 1 < pins.count {
                    Button { orderPins(TGChatList.shifted(pins.map(\.id), source.id, 1)) }
                        label: { Label(store.t("Move down"), systemImage: "arrow.down") }
                }
            }
        }
        .swipeActions(edge: .leading, allowsFullSwipe: false) { pinAction(source) }
        .accessibilityIdentifier("saved.source.\(source.id)")
    }

    private func pinAction(_ source: TGSavedSource) -> some View {
        Button {
            write { session in
                try await session.api.savedPin(account: session.account, peer: .number(Double(source.id)), pinned: .bool(!source.pinned))
            }
        } label: {
            Label(store.t(source.pinned ? "Desfijar" : "Fijar"), systemImage: source.pinned ? "pin.slash" : "pin")
        }
        .tint(theme.controlStrong)
        .disabled(writing)
    }

    private func orderPins(_ order: [Int64]) {
        let current = page.rows.filter(\.pinned).map(\.id)
        guard !writing, current != order, Set(current) == Set(order), let session = TGSavedSession(store) else { return }
        page.reorder(order)
        write(rollback: { page.reorder(current) }, session: session) { session in
            try await session.api.savedOrder(account: session.account, peers: .array(order.map { .number(Double($0)) }))
        }
    }

    private func write(rollback: @escaping () -> Void = {}, session: TGSavedSession? = nil,
                       _ operation: @escaping @MainActor (TGSavedSession) async throws -> JSONValue) {
        guard let session = session ?? TGSavedSession(store), !writing else { return }
        writing = true
        Task {
            defer { writing = false }
            do { _ = try await operation(session) } catch { rollback(); session.report(error) }
            if session.current { await load(first: true) }
        }
    }

    private func load(first: Bool) async {
        guard let session = TGSavedSession(store) else { return }
        await page.load(first: first) { cursor in
            let result = try await session.api.savedDialogs(account: session.account, offset: cursor.map(JSONValue.string))
            guard session.current else { throw CancellationError() }
            let rows = result["dialogs"]?.array?.compactMap(TGSavedSource.init) ?? []
            return (rows, result["next"]?.string.flatMap { $0.isEmpty ? nil : $0 })
        }
    }
}

@available(iOS 17.0, *)
@MainActor @Observable
final class TGSavedTagBook {
    private(set) var titles: [String: String] = [:]
    private var generation = 0

    func reset() {
        generation &+= 1
        titles = [:]
    }

    func load(_ store: TGStore, me: Int64) async {
        guard let session = TGSavedSession(store) else { return }
        generation &+= 1
        let request = generation
        guard let reply = try? await session.api.savedTags(account: session.account),
              session.current, store.conversation.peer == me, !Task.isCancelled, request == generation else { return }
        titles = TGSavedCatalog(reply).titles
    }
}

@available(iOS 17.0, *)
private struct TGSavedTag: Identifiable {
    let value: String
    var title: String
    let count: Int64
    var id: String { value }

    init(_ value: String, title: String = "", count: Int64 = 0) {
        self.value = value
        self.title = title
        self.count = count
    }
}

@available(iOS 17.0, *)
private struct TGSavedCatalog {
    let premium: Bool
    var tags: [TGSavedTag]
    let defaults: [String]
    var titles: [String: String] { Dictionary(uniqueKeysWithValues: tags.map { ($0.id, $0.title) }) }

    init(_ reply: JSONValue) {
        premium = reply["premium"]?.bool == true
        var seen = Set<String>()
        tags = (reply["tags"]?.array ?? []).compactMap { item in
            guard let value = item["value"]?.string, !value.isEmpty, seen.insert(value).inserted else { return nil }
            return TGSavedTag(value, title: item["title"]?.string ?? "", count: item["count"]?.int ?? 0)
        }
        defaults = (reply["defaults"]?.array ?? []).compactMap(\.string)
    }

    func choices(including selected: [String], withDefaults: Bool) -> [TGSavedTag] {
        var seen = Set(tags.map(\.id))
        let extra = (selected + (withDefaults ? defaults : [])).filter { !$0.isEmpty && seen.insert($0).inserted }
        return tags + extra.map { TGSavedTag($0) }
    }
}

@available(iOS 17.0, *)
private struct TGSavedFilter: Hashable {
    let peer: Int64?
    var query = ""
    var tags: [String] = []
}

@available(iOS 17.0, *)
struct TGSavedHistory: View {
    let store: TGStore
    let peer: Int64?
    let modern: Bool
    let open: (Int64, Int64) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var page = TGSavedPager<TGMessage, Int64>()
    @State private var me: Int64?
    @State private var catalog: TGSavedCatalog?
    @State private var tagFailure = false
    @State private var query = ""
    @State private var tags: [String] = []
    @State private var revision = 0
    @State private var edited: TGMessage?
    @State private var pendingRefresh = false
    @State private var premium = false
    @State private var applied: TGSavedFilter?
    private var filter: TGSavedFilter {
        TGSavedFilter(peer: peer, query: query.trimmingCharacters(in: .whitespacesAndNewlines), tags: tags)
    }

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 8) {
                if let me {
                    TGCloudLink(store: store, entry: .calendar, peer: me, compact: true, saved: peer, jump: { peer, id, _ in open(peer, id) })
                }
                Image(systemName: "magnifyingglass").foregroundStyle(theme.muted)
                TextField(store.t("Buscar"), text: $query)
                    .autocorrectionDisabled().textInputAutocapitalization(.never).submitLabel(.search)
                    .accessibilityIdentifier("saved.query")
                if !query.isEmpty {
                    Button { query = "" } label: { Image(systemName: "xmark.circle.fill") }
                        .accessibilityLabel(store.t("Eliminar"))
                }
            }
            .font(modern ? theme.font(.body) : theme.ems(1))
            .foregroundStyle(theme.textStyle).padding(.horizontal, 12).frame(minHeight: 40)
            .background(theme.panel, in: Capsule())
            .padding(.horizontal, 14).padding(.vertical, 8)
            filters
            results
        }
        .background(theme.backdrop.ignoresSafeArea(edges: .bottom))
        .task(id: filter) {
            let request = filter
            if applied != request {
                applied = request
                page.reset()
                if !request.query.isEmpty {
                    do { try await Task.sleep(for: .milliseconds(300)) } catch { return }
                }
            }
            await load(first: true, request)
        }
        .task(id: revision) {
            if revision != 0 { await load(first: true, filter) }
            await loadTags()
        }
        .onReceive(store.savedChanges.debounce(for: .milliseconds(300), scheduler: RunLoop.main)) {
            if edited == nil { revision &+= 1 } else { pendingRefresh = true }
        }
        .sheet(item: $edited, onDismiss: {
            if pendingRefresh { pendingRefresh = false; revision &+= 1 }
        }) { message in
            TGSavedTagEditor(store: store, message: message, me: me, modern: modern) {
                edited = nil
            } changed: { pendingRefresh = true }
            .environment(\.tgTheme, theme)
        }
    }

    @ViewBuilder private var filters: some View {
        if let catalog, catalog.premium, !catalog.tags.isEmpty || !tags.isEmpty {
            ScrollView(.horizontal) {
                HStack(spacing: 6) {
                    ForEach(catalog.choices(including: tags, withDefaults: false)) { tag in
                        let selected = tags.contains(tag.value)
                        Button {
                            if selected { tags.removeAll { $0 == tag.value } } else { tags.append(tag.value) }
                        } label: {
                            HStack(spacing: 4) {
                                TGReactionEmoji(store: store, value: tag.value, font: .body, side: 18)
                                if !tag.title.isEmpty { Text(tag.title) }
                                Text(String(tag.count)).monospacedDigit()
                                if selected { Image(systemName: "checkmark") }
                            }
                            .font(modern ? theme.font(.subheadline, bold: true) : theme.ems(0.9, bold: true))
                            .foregroundStyle(selected ? theme.background : theme.text)
                            .padding(.horizontal, 10).frame(minHeight: 34)
                            .background(selected ? theme.strong : theme.panel, in: Capsule())
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(selected ? .isSelected : [])
                        .accessibilityIdentifier("saved.filter.\(tag.value)")
                    }
                }
                .padding(.horizontal, 14).padding(.bottom, 6)
            }
            .scrollIndicators(.hidden)
        }
        if tagFailure {
            Button { Task { await loadTags() } } label: {
                Label(store.t("Retry"), systemImage: "tag")
            }
        }
    }

    private var results: some View {
        let titles = catalog?.titles ?? [:]
        return List {
            ForEach(page.rows) { message in
                HStack {
                    Button {
                        guard let me, filter == applied else { return }
                        open(me, message.id)
                    } label: {
                        TGSavedSummary(store: store, message: message, me: me, modern: modern, titles: titles)
                    }
                    .buttonStyle(.plain)
                    .accessibilityIdentifier("saved.message.\(message.id)")
                    if premium, !message.service {
                        Button { edited = message } label: {
                            Image(systemName: message.savedTags.isEmpty ? "tag" : "tag.fill")
                                .frame(width: 44, height: 44).contentShape(Rectangle())
                        }
                        .buttonStyle(.borderless)
                        .accessibilityLabel(store.t("Edit tags"))
                        .accessibilityIdentifier("saved.tags.\(message.id)")
                    }
                }
                .listRowBackground(Color.clear)
            }
            if page.failed {
                Button(store.t("Retry")) {
                    Task { await load(first: page.retryFirst, filter) }
                }
                .listRowBackground(Color.clear)
            } else if let next = page.next {
                ProgressView().frame(maxWidth: .infinity)
                    .listRowBackground(Color.clear)
                    .task(id: next) { await load(first: false, filter) }
            }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .scrollDismissesKeyboard(.immediately)
        .refreshable { await load(first: true, filter); await loadTags() }
        .overlay {
            if page.rows.isEmpty && !page.failed {
                if page.loaded && page.next == nil {
                    ContentUnavailableView(store.t("Sin resultados."), systemImage: "bookmark")
                        .foregroundStyle(theme.secondaryStyle)
                } else { ProgressView() }
            }
        }
    }

    private func load(first: Bool, _ request: TGSavedFilter) async {
        guard let session = TGSavedSession(store), request == applied else { return }
        await page.load(first: first) { offset in
            let result = try await session.api.savedHistory(account: session.account, peer: request.peer.map { .number(Double($0)) },
                                                           offset: offset.map { .number(Double($0)) }, query: .string(request.query),
                                                           tags: .array(request.tags.map(JSONValue.string)))
            guard !Task.isCancelled, session.current, request == filter else { throw CancellationError() }
            me = result["me"]?.int
            premium = result["premium"]?.bool == true
            let messages = result["messages"]?.array?.compactMap { TGMessage($0) } ?? []
            return (messages, result["next"]?.int.flatMap { $0 > 0 ? $0 : nil })
        }
    }

    private func loadTags() async {
        guard let session = TGSavedSession(store) else { return }
        do {
            let answer = try await session.api.savedTags(account: session.account, peer: peer.map { .number(Double($0)) })
            guard !Task.isCancelled, session.current else { return }
            catalog = TGSavedCatalog(answer)
            if catalog?.premium != true { tags = [] }
            tagFailure = false
        } catch { if session.current && !Task.isCancelled { tagFailure = true } }
    }
}

@available(iOS 17.0, *)
private struct TGSavedSummary: View {
    let store: TGStore
    let message: TGMessage
    let me: Int64?
    let modern: Bool
    let titles: [String: String]
    @Environment(\.tgTheme) private var theme
    private var preview: String {
        if message.body.isEmpty { return message.sharedTitle }
        guard message.formats.contains(where: { $0.style == "spoiler" }) else { return message.body }
        let parsed = TGParsedText()
        parsed.update(message.body, formats: message.formats, links: false)
        return parsed.blocks.map { block in
            block.runs.map { run in
                run.spoiler ? "[\(store.t("Spoiler"))]" : String(decoding: parsed.units[run.start..<run.end], as: UTF16.self)
            }.joined()
        }.joined(separator: "\n")
    }

    var body: some View {
        HStack(spacing: 10) {
            if message.visual, let me {
                TGSharedCell(store: store, peer: me, message: message, modern: modern)
                    .frame(width: 48, height: 48)
                    .clipShape(RoundedRectangle(cornerRadius: 9))
            }
            VStack(alignment: .leading, spacing: 4) {
                if let date = message.date {
                    Text(TGClock.day(date, store) + " · " + message.clock(store))
                        .font(modern ? theme.font(.caption) : theme.ems(0.85)).foregroundStyle(theme.muted)
                }
                Text(preview)
                    .lineLimit(4).multilineTextAlignment(.leading)
                    .font(modern ? theme.font(.body) : theme.ems(1)).foregroundStyle(theme.textStyle)
                if !message.savedTags.isEmpty {
                    TGSavedChips(store: store, values: message.savedTags, titles: titles, modern: modern)
                }
            }
            Spacer(minLength: 0)
        }
        .padding(.vertical, 4)
        .contentShape(Rectangle())
    }
}

@available(iOS 17.0, *)
struct TGSavedChips: View {
    let store: TGStore
    let values: [String]
    let titles: [String: String]
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        TGWrap(spacing: 4, lineSpacing: 4) {
            ForEach(values, id: \.self) { value in
                HStack(spacing: 4) {
                    TGReactionEmoji(store: store, value: value, font: .footnote, side: 17)
                    if let title = titles[value], !title.isEmpty {
                        Text(title).lineLimit(1)
                            .font(modern ? theme.font(.footnote, bold: true) : theme.ems(0.85, bold: true))
                    }
                }
                .foregroundStyle(theme.controlStrongStyle)
                .padding(.horizontal, 8).padding(.vertical, 4)
                .background(theme.panel, in: Capsule())
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGSavedTagEditor: View {
    let store: TGStore
    let message: TGMessage
    let me: Int64?
    let modern: Bool
    let close: () -> Void
    var changed: () -> Void = {}
    @Environment(\.tgTheme) private var theme
    @State private var catalog: TGSavedCatalog?
    @State private var selected: [String] = []
    @State private var picking = false
    @State private var renaming: TGSavedTag?
    @State private var title = ""
    @State private var writing = false
    @State private var failed: String?
    @State private var ready = false

    var body: some View {
        NavigationStack {
            List {
                if let failed {
                    Section {
                        Text(failed).foregroundStyle(theme.secondaryStyle)
                        Button(store.t("Retry")) { Task { await load() } }
                    }
                    .listRowBackground(theme.panel)
                }
                if let catalog {
                    if message.legacyReactions {
                        Text(store.t("Remove the old reactions before adding tags."))
                            .listRowBackground(theme.panel)
                    } else if !catalog.premium {
                        Text(store.t("Tags require Telegram Premium.")).listRowBackground(theme.panel)
                    } else {
                        Section {
                            Button { picking = true } label: { Label(store.t("Add tag"), systemImage: "plus.circle") }
                            ForEach(catalog.choices(including: selected, withDefaults: true)) { tag in
                                option(tag)
                            }
                        }
                        .listRowBackground(theme.panel)
                        .disabled(writing)
                    }
                } else if failed == nil { ProgressView().frame(maxWidth: .infinity).listRowBackground(Color.clear) }
            }
            .font(modern ? theme.font(.body) : theme.ems(1))
            .foregroundStyle(theme.textStyle)
            .scrollContentBackground(.hidden)
            .background(theme.backgroundStyle)
            .navigationTitle(store.t("Edit tags"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t("Done"), action: close).disabled(writing)
                }
            }
            .task {
                if !ready {
                    selected = message.savedTags
                    ready = true
                    await load()
                }
            }
            .interactiveDismissDisabled(writing)
            .sheet(isPresented: $picking) {
                TGStickerSheet(store: store, conversation: store.conversation, custom: true, reactTo: nil, modern: modern,
                               then: { work in picking = false; work() }, pickTitle: store.t("Add tag"),
                               pickEmoji: { id, alt in
                                   let value = id.isEmpty ? alt : id
                                   if !value.isEmpty && !selected.contains(value) { toggle(value) }
                               })
            }
            .alert(store.t("Edit tag name"), isPresented: Binding(get: { renaming != nil }, set: { if !$0 { renaming = nil } }),
                   presenting: renaming) { tag in
                TextField(store.t("Tag name"), text: $title)
                Button(store.t("Cancelar"), role: .cancel) {}
                Button(store.t("Guardar")) { rename(tag.value) }
                    .disabled(title.trimmingCharacters(in: .whitespacesAndNewlines).unicodeScalars.count > 12)
            }
        }
        .tint(theme.controlStrong)
    }

    private func option(_ tag: TGSavedTag) -> some View {
        let checked = selected.contains(tag.value)
        return HStack {
            Button { toggle(tag.value) } label: {
                HStack(spacing: 10) {
                    TGReactionEmoji(store: store, value: tag.value, font: .body, side: 24)
                    Text(tag.title).lineLimit(1)
                    if tag.count > 0 { Text(String(tag.count)).foregroundStyle(theme.secondaryStyle) }
                    Spacer(minLength: 0)
                    Image(systemName: checked ? "checkmark.circle.fill" : "circle")
                        .foregroundStyle(checked ? theme.controlStrong : theme.muted)
                }
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .accessibilityIdentifier("saved.option.\(tag.value)")
            .accessibilityAddTraits(checked ? .isSelected : [])
            .buttonStyle(.plain)
            Button {
                title = tag.title
                renaming = tag
            } label: { Image(systemName: "pencil").frame(width: 44, height: 44).contentShape(Rectangle()) }
                .accessibilityLabel(store.t("Edit tag name"))
                .accessibilityIdentifier("saved.rename.\(tag.value)")
                .buttonStyle(.borderless)
        }
    }

    private func load() async {
        guard let session = TGSavedSession(store) else { return }
        do {
            let answer = try await session.api.savedTags(account: session.account)
            guard session.current, !Task.isCancelled else { return }
            catalog = TGSavedCatalog(answer)
            failed = nil
        } catch { if session.current && !Task.isCancelled { failed = store.failureText(error) ?? store.t("Error") } }
    }

    private func toggle(_ value: String) {
        guard let session = TGSavedSession(store), !writing else { return }
        let enabled = !selected.contains(value)
        writing = true
        Task {
            defer { writing = false }
            do {
                let answer = try await session.api.savedTag(account: session.account, id: .number(Double(message.id)),
                                                            value: .string(value), enabled: .bool(enabled))
                guard session.current, let tags = answer["saved_tags"]?.array?.compactMap(\.string) else { return }
                selected = tags
                if let index = catalog?.tags.firstIndex(where: { $0.id == value }), let tag = catalog?.tags[index] {
                    let updated = TGSavedTag(value, title: tag.title, count: max(0, tag.count + (enabled ? 1 : -1)))
                    catalog?.tags[index] = updated
                } else if enabled { catalog?.tags.append(TGSavedTag(value, count: 1)) }
                store.conversation.applySavedTags(tags, id: message.id, me: me)
                failed = nil
                changed()
            } catch { if session.current { failed = store.failureText(error) ?? store.t("Error") } }
        }
    }

    private func rename(_ value: String) {
        guard let session = TGSavedSession(store), !writing else { return }
        let trimmed = title.trimmingCharacters(in: .whitespacesAndNewlines)
        writing = true
        Task {
            defer { writing = false }
            do {
                _ = try await session.api.savedTagTitle(account: session.account, value: .string(value), title: .string(trimmed))
                guard session.current else { return }
                if let index = catalog?.tags.firstIndex(where: { $0.id == value }) {
                    catalog?.tags[index].title = trimmed
                } else { catalog?.tags.append(TGSavedTag(value, title: trimmed)) }
                failed = nil
                changed()
            } catch { if session.current { failed = store.failureText(error) ?? store.t("Error") } }
        }
    }
}
