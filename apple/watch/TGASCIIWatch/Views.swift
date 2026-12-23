import AVFoundation
import SwiftUI
import ImageIO

// At most six 25-message pages in a live chat. Dropping the newest
// rows while paging up freezes the window until the user requests the most recent messages.
private enum WatchHistory {
    static let limit = 150

    static func page(_ rows: [MessageItem], before: Int64? = nil) -> [MessageItem] {
        var seen = Set<Int64>()
        return rows.filter { item in
            !item.expired && (before.map { item.id < $0 } ?? true) && seen.insert(item.id).inserted
        }
    }

    static func latest(_ fresh: [MessageItem], after current: [MessageItem]) -> [MessageItem] {
        guard let first = fresh.first else { return [] }
        // No overlap after a long disconnect. Older rows must be fetched
        // from the new boundary, otherwise there is a silent hole.
        guard let last = current.last, first.id <= last.id else { return fresh }
        return current.filter { !$0.expired && $0.id < first.id } + fresh
    }
}

private struct PortraitRequest: Equatable {
    let uid: Int64
    let active: Bool
    let reachable: Bool
}

private func watchThumbnail(_ data: Data, pixels: Int) -> UIImage? {
    guard !data.isEmpty, data.count <= 40_000,
          let source = CGImageSourceCreateWithData(data as CFData, nil) else { return nil }
    let options = [kCGImageSourceCreateThumbnailFromImageAlways: true,
                   kCGImageSourceCreateThumbnailWithTransform: true,
                   kCGImageSourceThumbnailMaxPixelSize: pixels] as CFDictionary
    guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options) else { return nil }
    return UIImage(cgImage: image)
}


struct ChatListView: View {
    let openChat: (ChatItem) -> Void
    @EnvironmentObject var phone: Phone
    @EnvironmentObject var engine: Engine
    @EnvironmentObject var appearance: Appearance
    @State private var chats: [ChatItem] = []
    @State private var problem: String?
    @State private var loading = true
    /// 5.1: only the latest request writes the list; an older, slower answer arriving after it no longer puts back stale chats.
    @State private var generation = 0

    var body: some View {
        List {
            WatchLogo()
                .listRowBackground(Color.clear)
            NavigationLink { WatchNewsView(openChat: openChat) } label: {
                Label(L("Noticias", "News"), systemImage: "newspaper")
            }
            NavigationLink { WatchStoriesView() } label: {
                Label(L("Historias", "Stories"), systemImage: "circle.dashed.inset.filled")
            }
            if let problem {
                Text(problem).font(Theme.mono(13)).foregroundStyle(Theme.muted)
                Button("↻") { Task { await load() } }.font(Theme.mono(15))
                    .accessibilityLabel(L("Reintentar", "Retry"))
            } else if loading && chats.isEmpty {
                ProgressView()
            }
            ForEach(chats) { chat in
                NavigationLink(value: chat) {
                    VStack(alignment: .leading, spacing: 2) {
                        HStack {
                            Text(chat.name).font(Theme.mono(14, bold: true)).foregroundStyle(Theme.strong).lineLimit(1)
                            if let label = chat.unreadLabel {
                                Spacer(minLength: 2)
                                Text(label).font(Theme.mono(11, bold: true)).lineLimit(1)
                                    .minimumScaleFactor(0.75).layoutPriority(1)
                                    .foregroundStyle(Theme.accentPaint?.foreground ?? Theme.background)
                                    .padding(.horizontal, 4)
                                    .background {
                                        if let paint = Theme.accentPaint { paint.style } else { Theme.text }
                                    }
                            }
                        }
                        if !chat.badges.caption.isEmpty {
                            Text(chat.badges.caption).font(Theme.mono(11, bold: true))
                                .lineLimit(nil).fixedSize(horizontal: false, vertical: true)
                                .foregroundStyle(Theme.strong).privacySensitive()
                        }
                        if let audience = chat.audience {
                            Text(audience).font(Theme.mono(10)).foregroundStyle(Theme.muted).privacySensitive()
                        }
                        if !chat.preview.isEmpty {
                            Text(chat.preview).font(Theme.mono(11)).foregroundStyle(Theme.muted).lineLimit(2)
                                .privacySensitive()  // 5.1: hidden with the wrist down (Always On)
                        }
                    }
                    // 5.1: VoiceOver says what the number is.
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel([chat.name, chat.audience ?? "", chat.spokenUnread, chat.badges.spoken, chat.preview]
                        .filter { !$0.isEmpty }.joined(separator: ", "))
                }
                .swipeActions(edge: .leading, allowsFullSwipe: false) {
                    if chat.bot_has_main_app == true { WatchBotButton(chat: chat) }
                }
                .swipeActions {
                    if chat.pinned == true && chat.kind != "secret" {
                        Button { Task { await move(chat, -1) } } label: {
                            Label(L("Subir", "Move up"), systemImage: "arrow.up")
                        }
                        Button { Task { await move(chat, 1) } } label: {
                            Label(L("Bajar", "Move down"), systemImage: "arrow.down")
                        }
                    }
                }
                .listRowBackground(Theme.panel)
            }
        }
        .navigationTitle(appearance.look.name ?? "TeleGraph")
        .navigationDestination(for: ChatItem.self) { chat in
            if chat.forum == true { WatchTopicsView(chat: chat, openChat: openChat) } else { ChatView(chat: chat, openChat: openChat) }
        }
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                NavigationLink { SettingsView() } label: { SettingsGlyph() }
            }
        }
        .task {
            // 3.6: the last list at once; the fresh one replaces it when it arrives.
            if chats.isEmpty { chats = WatchCache.chats(own: engine.own) ?? [] }
            if engine.own {
                await engine.refresh()  // the watch's own account must be checked first
                await load()
            } else {
                // Through the iPhone: ask for its setting and for the chats at the same time
                // (a changed setting reloads the list through onChange(of: engine.own)).
                async let setting: Void = engine.refresh()
                await load()
                await setting
            }
        }
        .refreshable { await load() }
        .onChange(of: phone.reachable) { _, reachable in
            if reachable && !engine.own && !loading { Task { await load() } }
        }
        .onChange(of: engine.own) { _, own in
            chats = WatchCache.chats(own: own) ?? []
            problem = nil
            Task { await load() }
        }
        .onChange(of: engine.linked) { _, _ in
            guard engine.own else { return }
            chats = WatchCache.chats(own: true) ?? []
            problem = nil
            Task { await load() }
        }
    }

    private func move(_ chat: ChatItem, _ direction: Int) async {
        do {
            _ = try await engine.request(chat.request("move_pin", parameters: ["direction": direction]), as: [String: Bool].self)
            await load()
        } catch {
            problem = error.localizedDescription
        }
    }

    func load() async {
        generation += 1
        let current = generation
        loading = true
        defer { if current == generation { loading = false } }
        let own = engine.own
        do {
            let fresh = try await engine.request(["op": "chats"], as: [ChatItem].self)
            guard current == generation, own == engine.own, !Task.isCancelled else { return }
            problem = nil
            // 5.1: an unchanged list is neither drawn nor written again (it comes back on every return and reconnection).
            if fresh != chats {
                chats = fresh
                WatchCache.save(chats: fresh, own: own)
            }
            Task { await Appearance.shared.refresh() }  // the list does not wait for the look
        } catch {
            guard current == generation, !PhoneError.isCancellation(error) else { return }
            if PhoneError.isLocked(error) { chats = [] }
            problem = error.localizedDescription
        }
    }
}

/// The gear of the list's corner button. 5.1: from watchOS 26 the button is filled with the accent colour, and
/// the gear, drawn in that same colour, could not be seen; it takes the theme's background there.
private struct SettingsGlyph: View {
    var body: some View {
        if #available(watchOS 26.0, *) {
            Image(systemName: "gearshape").foregroundStyle(Theme.background)
                .accessibilityLabel(L("Ajustes", "Settings"))
        } else {
            Image(systemName: "gearshape").accessibilityLabel(L("Ajustes", "Settings"))
        }
    }
}

struct WatchDiscussionLink: View {
    @EnvironmentObject private var engine: Engine
    let chat: ChatItem
    let openChat: (ChatItem) -> Void
    @State private var loading = false
    @State private var problem: String?

    var body: some View {
        Button(L("Grupo de debate vinculado", "Linked discussion group")) { loading = true }
            .disabled(loading)
            .task(id: loading) {
                guard loading else { return }
                defer { loading = false }
                do {
                    let result = try await engine.request(chat.request("linked_discussion"), as: WatchLinkedChat.self)
                    guard !Task.isCancelled else { return }
                    if let destination = result.chat {
                        problem = nil
                        openChat(destination)
                    } else { problem = L("Sin resultados.", "No results.") }
                } catch { if !Task.isCancelled { problem = error.localizedDescription } }
            }
        if let problem { Text(problem).font(.caption2) }
    }
}

struct WatchTopicsView: View {
    @EnvironmentObject private var engine: Engine
    let chat: ChatItem
    let openChat: (ChatItem) -> Void
    @State private var topics: [WatchTopic] = []
    @State private var cursor: WatchTopicCursor?
    @State private var loading = false
    @State private var problem: String?

    var body: some View {
        List {
            if chat.has_link == true { WatchDiscussionLink(chat: chat, openChat: openChat) }
            if chat.account != nil, chat.protected != true {
                NavigationLink {
                    WatchTelegramPanel(chat: chat, topic: nil, initial: WatchTelegramAction(
                        page: chat.forum_as_messages == true ? "forum_timeline" : "forum_view", title: chat.name))
                } label: { Label(chat.name, systemImage: "bubble.left.and.bubble.right") }
            }
            ForEach(topics) { topic in
                NavigationLink {
                    ChatView(chat: chat, topic: topic, openChat: openChat, votesCleared: {
                        // Returning refreshes the first page. Keep later pages
                        // accurate too, without replacing them or losing scroll.
                        if let index = topics.firstIndex(where: { $0.id == topic.id }) {
                            topics[index].unread_poll_votes = 0
                            topics[index].poll_votes = 0
                        }
                    }, mentionsChanged: { count in
                        if let index = topics.firstIndex(where: { $0.id == topic.id }) {
                            topics[index].mentions = count
                            topics[index].unread_mentions = count
                        }
                    }, draftChanged: { present in
                        if let index = topics.firstIndex(where: { $0.id == topic.id }), topics[index].has_draft != present {
                            topics[index].has_draft = present
                        }
                    })
                } label: {
                    VStack(alignment: .leading) {
                        Text(topic.title)
                        if topic.has_draft == true {
                            Text(L("Borrador", "Draft")).font(.caption2).foregroundStyle(.orange).privacySensitive()
                        }
                        if topic.unread_count > 0 { Text("\(topic.unread_count) " + L("sin leer", "unread")).font(.caption2) }
                        if !topic.badges.caption.isEmpty {
                            Text(topic.badges.caption).font(.caption2)
                                .lineLimit(nil).fixedSize(horizontal: false, vertical: true)
                                .privacySensitive()
                                .accessibilityLabel(topic.badges.spoken)
                        }
                        if topic.closed { Text(L("Tema cerrado", "Closed topic")).font(.caption2) }
                    }
                }
            }
            // 5.1: a spinner only while there is nothing to show; a row coming and going at the end made the list jump.
            if loading && topics.isEmpty { ProgressView() }
            if let problem { Text(problem) }
            if topics.isEmpty && !loading && problem == nil { Text(L("No hay temas.", "No topics.")) }
            if cursor != nil || problem != nil {
                Button(loading && !topics.isEmpty ? L("Cargando...", "Loading...")
                       : cursor == nil ? L("Reintentar", "Retry") : L("Más temas", "More topics")) {
                    Task { await load(more: cursor != nil) }
                }
                .disabled(loading)
            }
        }
        .navigationTitle(chat.name)
        // 5.1: back from a topic, the first page is brought up to date in place; the pages already loaded and the
        // place in the list stay (they used to start again from the first page).
        .task { await load(update: !topics.isEmpty) }
        .refreshable { await load() }
    }

    private func load(more: Bool = false, update: Bool = false) async {
        guard !loading else { return }
        loading = true
        defer { loading = false }
        var request = chat.request("topics")
        if more, let cursor { request["cursor"] = cursor.request }
        do {
            let page = try await engine.request(request, as: WatchTopicPage.self)
            guard !Task.isCancelled else { return }
            if update {
                let fresh = Dictionary(page.topics.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
                var known = Set(topics.map(\.id))
                topics = page.topics.filter { known.insert($0.id).inserted } + topics.map { fresh[$0.id] ?? $0 }
                if cursor == nil { cursor = page.next_cursor }
            } else {
                var ids = Set(more ? topics.map(\.id) : [])
                topics = (more ? topics : []) + page.topics.filter { ids.insert($0.id).inserted }
                cursor = page.next_cursor
            }
            problem = nil
        } catch { if !Task.isCancelled && !PhoneError.isCancellation(error) { problem = error.localizedDescription } }
    }
}

private struct WatchContactFacts: Decodable {
    let mutual_contact: Bool?
    let saved_contact_at: Double?
    let first_message_at: Double?
}

private struct WatchContactCard: View {
    @EnvironmentObject var engine: Engine
    @Environment(\.locale) private var locale
    let chat: ChatItem
    @State private var facts: WatchContactFacts?
    @State private var error: String?

    private func day(_ stamp: Double) -> String {
        Date(timeIntervalSince1970: stamp).formatted(Date.FormatStyle(date: .long, time: .omitted).locale(locale))
    }

    var body: some View {
        List {
            if let facts {
                if let mutual = facts.mutual_contact {
                    Text(mutual ? L("Te tiene en sus contactos", "Has you in their contacts")
                                : L("No te tiene en sus contactos", "Does not have you in their contacts"))
                }
                if let saved = facts.saved_contact_at {
                    Text(L("Guardado en tus contactos", "Saved in your contacts") + " · " + day(saved))
                }
                if let first = facts.first_message_at {
                    Text(L("Primer mensaje conservado", "First retained message") + " · " + day(first))
                }
            } else if let error { Text(error) }
            else { ProgressView() }
        }
        .navigationTitle(chat.name)
        .task(id: chat) {
            facts = nil
            error = nil
            do {
                let fresh = try await engine.request(chat.request("contact_facts"), as: WatchContactFacts.self)
                if !Task.isCancelled { facts = fresh }
            } catch { if !Task.isCancelled { self.error = error.localizedDescription } }
        }
    }
}

/// Telegram takes one language code, not the locale variants used by the UI.
/// Match the shared watch_language mapping and the mobile catalogue exclusion.
enum WatchTranslationLanguage {
    static let codes: Set<String> = {
        var result: Set<String> = ["en", "es"]
        for key in WatchStrings.table.keys {
            let code = String(key.prefix { $0 != "-" })
            if !["de", "oc", "an"].contains(code) { result.insert(code) }
        }
        return result
    }()

    static func target(_ look: Look) -> String? {
        guard look.translation_mode == "auto" || look.translation_mode == "fixed",
              let code = look.translation_language, codes.contains(code) else { return nil }
        return code
    }

    static func options(_ locale: Locale) -> [(code: String, title: String)] {
        codes.map { (code: $0, title: locale.localizedString(forLanguageCode: $0) ?? $0) }
            .sorted { $0.title.compare($1.title, options: [.caseInsensitive], locale: locale) == .orderedAscending }
    }
}

private extension MessageItem {
    var canTranslate: Bool {
        id > 0 && protected != true && expires_at == nil && (translatable ?? !text.isEmpty)
    }
}

private struct TranslationScope: Equatable {
    let owner: String?
    let peer: Int64
    let topic: Int64?
    let own: Bool
    let accountChanges: Int
}

private struct TranslationPlan: Identifiable {
    let id = UUID()
    let scope: TranslationScope
    let source: [MessageItem]
    let chatMode: Bool
    var language: String?

    func matches(_ item: MessageItem, in current: [Int64: MessageItem]) -> Bool {
        guard let row = current[item.id] else { return false }
        return row.canTranslate && row.text == item.text && row.edited_at == item.edited_at
    }
}

private struct TranslationPicker: View {
    @Environment(\.locale) private var locale
    let select: (String) -> Void

    var body: some View {
        NavigationStack {
            List(WatchTranslationLanguage.options(locale), id: \.code) { option in
                Button(option.title) { select(option.code) }
            }.navigationTitle(L("Idioma de traducción", "Translation language"))
        }
    }
}

struct ChatView: View {
    @Environment(\.locale) private var locale
    @EnvironmentObject var phone: Phone
    @EnvironmentObject var engine: Engine
    let chat: ChatItem
    var topic: WatchTopic? = nil
    let openChat: (ChatItem) -> Void
    var votesCleared: (() -> Void)? = nil
    var mentionsChanged: ((Int) -> Void)? = nil
    var draftChanged: ((Bool) -> Void)? = nil
    @EnvironmentObject var appearance: Appearance
    @State private var messages: [MessageItem] = []
    @State private var selectedMessage: MessageItem?
    @State private var readDetails: WatchReadDetails?
    /// 5.1: decoded once when they arrive; decoding the bytes again on every redraw made the chat stutter.
    @State private var portraits: [Int64: UIImage] = [:]
    /// 5.1: whether the field at the end is on screen. A new message only scrolls down when it was: reading older
    /// messages, the chat used to jump to the end every time one arrived.
    @State private var atBottom = true
    @Environment(\.scenePhase) private var scenePhase
    @State private var requestedPortraits: Set<Int64> = []
    @State private var draft = ""
    @State private var problem: String?
    @State private var translations: [String: String] = [:]
    @State private var translationPrompt: TranslationPlan?
    @State private var translationJob: TranslationPlan?
    private var translating: Bool { translationJob != nil }
    private var translationScope: TranslationScope {
        TranslationScope(owner: chat.account, peer: chat.id, topic: topic?.id,
                         own: engine.own, accountChanges: engine.accountChanges)
    }
    @State private var secretInfo: SecretInfoItem?
    @State private var showingSecret = false
    @State private var changingTTL = false
    @State private var loaded = false
    @State private var loadingOlder = false
    @State private var noOlder = false
    @State private var readingEarlier = false
    @State private var recent: [MessageItem] = []
    @State private var returning = false
    @State private var recordingVoice = false
    /// 5.1: the chat opened at its latest message once; coming back to it (from the contact card, after lowering
    /// the wrist) keeps the place being read.
    @State private var opened = false
    /// 5.1: only the latest request writes the messages (a slow refresh used to put back the list without the one just sent).
    @State private var generation = 0
    /// 5.1: what is being sent shows at once at the end, as in Telegram, until the chat has it.
    @State private var pending: [PendingMessage] = []
    @State private var failedDrafts: [PendingMessage] = []
    private let quick = ["👍", "❤️", "😂", "OK", "¿?"]
    private var isSecret: Bool { chat.kind == "secret" || chat.id < -2_000_000_000_000 }

    var body: some View {
        ScrollViewReader { proxy in
            List {
                if let audience = chat.audience {
                    Text(audience).font(Theme.mono(11)).foregroundStyle(Theme.muted).privacySensitive()
                }
                if chat.bot_has_main_app == true && topic == nil { WatchBotButton(chat: chat) }
                if chat.kind == "user" || isSecret {
                    NavigationLink(L("Tarjeta de contacto", "Contact card")) { WatchContactCard(chat: chat) }
                }
                if chat.has_link == true && topic == nil { WatchDiscussionLink(chat: chat, openChat: openChat) }
                if !isSecret && (topic == nil || topic?.can_send == true) {
                    Button("🎤 " + L("Mensaje de voz", "Voice message")) { recordingVoice = true }
                        .font(Theme.mono(11))
                }
                if isSecret {
                    Button("🔒 " + L("Clave y autodestrucción", "Encryption key & TTL")) {
                        Task { await loadSecretInfo() }
                    }
                    .font(Theme.mono(11, bold: true))
                } else if chat.kind == "user" {
                    Button("🔒 " + L("Iniciar chat secreto", "Start secret chat")) {
                        Task { await startSecret() }
                    }
                    .font(Theme.mono(11))
                }
                if showingSecret, let info = secretInfo {
                    VStack(alignment: .center, spacing: 3) {
                        Text((info.fingerprint_emojis ?? ["🔒"]).joined(separator: "  "))
                            .font(.system(size: 16))
                        if let hex = info.fingerprint_hex, !hex.isEmpty {
                            Text(hex).font(Theme.mono(9)).foregroundStyle(Theme.muted)
                        }
                        Text("Layer \(info.layer ?? 144) · TTL \(info.ttl ?? 0)s")
                            .font(Theme.mono(10)).foregroundStyle(Theme.muted)
                        LazyVGrid(columns: [GridItem(.adaptive(minimum: min(96, max(52, 36 * Theme.textScale * CGFloat(appearance.look.scale)))))]) {
                            ForEach([0, 30, 60, 3600], id: \.self) { sec in
                                Button {
                                    Task { await setSecretTTL(sec) }
                                } label: {
                                    Text(sec == 0 ? L("No", "Off") : (sec < 60 ? "\(sec)s" : (sec < 3600 ? "1m" : "1h")))
                                        .font(Theme.mono(10)).lineLimit(1).minimumScaleFactor(0.75)
                                        .frame(maxWidth: .infinity, minHeight: 40)
                                }.buttonStyle(.bordered)
                            }
                        }.disabled(changingTTL)
                    }
                    .listRowBackground(Theme.panel)
                }
                if loaded && !messages.isEmpty && !noOlder && !isSecret {
                    Button(loadingOlder ? L("Cargando...", "Loading...") : L("Mensajes anteriores", "Earlier messages")) {
                        Task {
                            let anchor = messages.first?.id
                            await loadOlder()
                            if let anchor, messages.first?.id != anchor, messages.contains(where: { $0.id == anchor }) {
                                withAnimation(nil) { proxy.scrollTo(anchor, anchor: .top) }
                            }
                        }
                    }
                    .font(Theme.mono(11)).disabled(loadingOlder)
                }
                if !loaded && problem == nil {
                    HStack(spacing: 6) {
                        ProgressView()
                        Text(L("Cargando...", "Loading...")).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                    }
                    .listRowBackground(Color.clear)
                } else if loaded && messages.isEmpty && problem == nil && pending.isEmpty {
                    if chat.kind == "user" && chat.id > 0 && topic == nil && chat.account != nil {
                        WatchGreeting(chat: chat) { await load(quiet: true) }
                            .id("greeting")
                    } else {
                        Text(L("No hay mensajes.", "No messages yet.")).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                    }
                }
                let snapshot = messages
                ForEach(Array(snapshot.enumerated()), id: \.element.id) { index, message in
                    let group = chat.kind == "group" && !message.out
                    let size = appearance.look.large_emoji != false && translations[String(message.id)] == nil
                        ? message.emojiSize : nil
                    let bubble = appearance.look.bubbles && size == nil && message.preview_kind != "sticker"
                    let paint = bubble ? appearance.look.gradients?[message.out ? "bubble_out" : "bubble_in"] : nil
                    let clock = message.clock(seconds: appearance.look.show_seconds)
                    let first = !group || !message.joins(index > 0 ? snapshot[index - 1] : nil)
                    let last = group && (index == snapshot.count - 1 || !snapshot[index + 1].joins(message))
                    HStack(alignment: .bottom, spacing: 4) {
                    if group {
                        if last {
                            senderAvatar(message)
                        } else { Color.clear.frame(width: 24, height: 1) }
                    }
                    VStack(alignment: .leading, spacing: 1) {
                        if first {
                            if group, let tag = message.member_tag, !tag.isEmpty {
                                Text(tag).font(Theme.mono(10, bold: true)).foregroundStyle(paint?.foreground ?? Theme.muted).privacySensitive()
                            }
                            Text(message.sender).font(Theme.mono(10, bold: group)).foregroundStyle(paint?.foreground ?? Theme.muted)
                        }
                        if !appearance.look.bubbles { Text(clock).font(Theme.mono(9)).foregroundStyle(Theme.muted) }
                        if let quote = message.reply_quote, !quote.isEmpty {
                            Text("❯ " + quote).font(Theme.mono(10)).foregroundStyle(paint?.foreground ?? Theme.muted).lineLimit(2).privacySensitive()
                        }
                        if !isSecret, message.protected != true, chat.protected != true, appearance.look.photo_previews != false, message.preview_kind != nil {
                            WatchMessagePreview(chat: chat, message: message).id(message.edited_at)
                        }
                        Text(translations[String(message.id)] ?? message.text)
                            .font(size.map { .system(size: $0) } ?? Theme.mono(13)).foregroundStyle(paint?.foreground ?? (message.out ? Theme.strong : Theme.text))
                            .privacySensitive()  // 5.1: hidden with the wrist down (Always On)
                            // 5.1: VoiceOver opens the details too (the row's tap gesture is invisible to it).
                            .accessibilityAddTraits(.isButton)
                            .accessibilityAction { readDetails = nil; selectedMessage = message }
                        if appearance.look.bubbles {
                            Text(clock + (message.out ? (message.read == true ? "  ✓✓" : "  ✓") : ""))
                                .font(Theme.mono(9)).foregroundStyle(paint?.foreground ?? Theme.muted)
                        }
                        if !isSecret, chat.account != nil {
                            if translations[String(message.id)] != nil {
                                Button(L("Mostrar original", "Show original")) {
                                    translations.removeValue(forKey: String(message.id))
                                }
                                .font(Theme.mono(10)).foregroundStyle(paint?.foreground ?? Theme.text).buttonStyle(.plain).disabled(translating)
                            } else if message.canTranslate {
                                Button(L("Traducir", "Translate")) { requestTranslation([message]) }
                                    .font(Theme.mono(10)).foregroundStyle(paint?.foreground ?? Theme.text).buttonStyle(.plain).disabled(translating)
                            }
                        }
                    }
                    }
                    .contentShape(Rectangle())
                    .onTapGesture { readDetails = nil; selectedMessage = message }
                    .listRowBackground(Theme.bubbleBackground(paint, visible: bubble))
                    .id(message.id)
                }
                if readingEarlier {
                    Button(L("Más recientes", "Recent")) {
                        Task {
                            returning = true
                            defer { returning = false }
                            await load(latestOnly: true)
                            if !readingEarlier { proxy.scrollTo("composer", anchor: .bottom) }
                        }
                    }.disabled(returning || loadingOlder)
                }
                ForEach(failedDrafts) { item in
                    VStack(alignment: .leading) {
                        Text(item.text).font(Theme.mono(13)).privacySensitive()
                        Button(L("Retomar borrador", "Resume draft")) {
                            guard draft.isEmpty else { return }
                            draft = item.text
                            failedDrafts.removeAll { $0.id == item.id }
                        }.disabled(!draft.isEmpty)
                    }
                }
                ForEach(pending) { item in
                    let paint = appearance.look.bubbles ? appearance.look.gradients?["bubble_out"] : nil
                    VStack(alignment: .leading, spacing: 1) {
                        Text(item.text).font(Theme.mono(13)).foregroundStyle(paint?.foreground ?? Theme.strong.opacity(0.7)).privacySensitive()
                        Text(L("Enviando...", "Sending...")).font(Theme.mono(9)).foregroundStyle(paint?.foreground ?? Theme.muted)
                    }
                    .accessibilityElement(children: .combine)
                    .listRowBackground(Theme.bubbleBackground(paint, visible: appearance.look.bubbles))
                }
                if let problem {
                    Text(problem).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                    Button(L("Reintentar", "Retry")) { Task { await load() } }.font(Theme.mono(11))
                }
                if !isSecret, chat.account != nil, messages.contains(where: \.canTranslate) {
                    Button(L("Traducir mensajes", "Translate messages")) {
                        requestTranslation(messages, chatMode: true)
                    }.font(Theme.mono(11)).disabled(translating)
                    if !translations.isEmpty {
                        Button(L("Mostrar originales", "Show originals")) { translations.removeAll() }
                            .font(Theme.mono(11)).disabled(translating)
                    }
                }
                if !isSecret {
                    WatchCloudActions(chat: chat, topic: topic, votesCleared: votesCleared, draftChanged: draftChanged)
                    if chat.account != nil {
                        WatchMentionButton(chat: chat, topic: topic, changed: mentionsChanged)
                        WatchTelegramTools(chat: chat, topic: topic)
                    }
                }
                if topic?.can_send != false {
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: max(44, 32 * Theme.textScale * CGFloat(appearance.look.scale))))]) {
                        ForEach(quick, id: \.self) { item in
                            Button { send(item, typed: false) } label: {
                                Text(item).font(Theme.mono(14)).lineLimit(1).minimumScaleFactor(0.65)
                                    .frame(maxWidth: .infinity, minHeight: 40)
                            }.buttonStyle(.bordered)
                        }
                    }
                    .listRowBackground(Color.clear)
                    TextField(L("Mensaje", "Message"), text: $draft)
                        .font(Theme.mono(13))
                        .privacySensitive()
                        .onSubmit { send(draft, typed: true) }
                        .id("composer")
                        .onAppear { atBottom = true }
                        .onDisappear { atBottom = false }
                } else {
                    Text(L("Este tema es de solo lectura.", "This topic is read-only."))
                        .id("composer")
                        .onAppear { atBottom = true }
                        .onDisappear { atBottom = false }
                }
            }
            .navigationTitle(topic?.title ?? chat.name)
            .sheet(item: $translationPrompt) { plan in
                TranslationPicker { language in
                    guard translationPrompt?.id == plan.id, plan.scope == translationScope else { return }
                    translationPrompt = nil
                    var job = plan
                    job.language = language
                    translationJob = job
                }
            }
            .task(id: translationJob?.id) {
                if let job = translationJob { await translate(job) }
            }
            .onChange(of: translationScope) { _, _ in
                translationPrompt = nil
                translationJob = nil
                translations.removeAll()
            }
            .sheet(isPresented: $recordingVoice) { WatchVoiceView(chat: chat, topic: topic) }
            .sheet(item: $selectedMessage) { message in
                NavigationStack {
                List {
                    if let edited = message.edited_at {
                        Text(L("Editado", "Edited") + " · " + dateString(edited))
                    }
                    if let read = readDetails?.read {
                        Text(L("Leído", "Read") + " · " + read)
                    } else if let time = readDetails?.timestamp ?? readDetails?.readers?.first?.date {
                        Text(L("Leído", "Read") + " · " + dateString(time))
                    }
                    if let quote = message.reply_quote { Text("❯ " + quote).font(.caption).privacySensitive() }
                    Text(message.text).privacySensitive()
                    if !isSecret, chat.account != nil, message.protected != true, chat.protected != true, !message.expired {
                        if message.gif == true || message.preview_kind == "gif" {
                            NavigationLink("GIF") {
                                WatchTelegramPanel(chat: chat, topic: topic, initial: WatchTelegramAction(
                                    page: "gif", title: "GIF", args: ["message_id": .number(message.id)]))
                            }
                        }
                        if let effect = message.effect_id, !effect.isEmpty {
                            let emoji = message.effect_emoji.flatMap { $0.isEmpty ? nil : $0 } ?? "✨"
                            NavigationLink(emoji) {
                                WatchTelegramPanel(chat: chat, topic: topic, initial: WatchTelegramAction(
                                    page: "effects", title: emoji, args: ["message_id": .number(message.id)]))
                            }
                        }
                    }
                    if !isSecret && message.editable == true && !message.expired && message.protected != true {
                        WatchMessageEditor(chat: chat, message: message) {
                            selectedMessage = nil
                            await load(quiet: true)
                        }
                    }
                }
                .task(id: message.id) {
                    guard !isSecret, message.out else { return }
                    let details = try? await engine.request(chat.request("message_dates", parameters: ["id": message.id, "group": chat.kind == "group"]), as: WatchReadDetails.self)
                    if !Task.isCancelled && selectedMessage?.id == message.id { readDetails = details }
                }
            }
            }
            .task(id: messages.compactMap(\.expires_at).min()) {
                guard let earliest = messages.compactMap(\.expires_at).min() else { return }
                let delay = earliest - Date().timeIntervalSince1970
                if delay > 0 { try? await Task.sleep(for: .seconds(min(delay, 31_536_000))) }
                guard !Task.isCancelled else { return }
                if selectedMessage?.expired == true { selectedMessage = nil }
                messages.removeAll { $0.expired }
            }
            // 5.1: the refresh runs only while the chat is on screen with the wrist raised. It used to read the phase
            // captured when the chat opened, so it never stopped; and coming back it refreshes at once.
            .task(id: scenePhase == .active) {
                guard scenePhase == .active else { return }
                if opened { await refresh(proxy) } else { await open(proxy) }
                while !Task.isCancelled {
                    // Every 15 s, or 30 s in Low Power Mode.
                    let seconds: UInt64 = ProcessInfo.processInfo.isLowPowerModeEnabled ? 30 : 15
                    try? await Task.sleep(nanoseconds: seconds * 1_000_000_000)
                    if Task.isCancelled { break }
                    await refresh(proxy)
                }
            }
            // 5.1: the iPhone back in reach brings what arrived meanwhile without waiting for the next round.
            .onChange(of: phone.reachable) { _, reachable in
                if reachable && opened && !engine.own && scenePhase == .active { Task { await refresh(proxy) } }
            }
            // Sending scrolls to the end, as in Telegram.
            .onChange(of: pending.count) { before, now in
                if now > before { withAnimation { proxy.scrollTo("composer", anchor: .bottom) } }
            }
        }
    }

    /// The first time: the last messages kept on the watch at once, then the fresh ones, opened at the latest.
    private func open(_ proxy: ScrollViewProxy) async {
        // 3.6: the last messages kept on the watch at once, then the fresh ones.
        var showedCache = false
        if messages.isEmpty, let cached = WatchCache.messages(chat, topic: topic, own: engine.own), !cached.isEmpty {
            messages = cached
            loaded = true
            try? await Task.sleep(nanoseconds: 50_000_000)
            guard !Task.isCancelled else { return }
            showedCache = true
            withAnimation(nil) { proxy.scrollTo("composer", anchor: .bottom) }
        }
        await load()
        guard !Task.isCancelled else { return }  // lowered the wrist first: opens again when raised
        opened = true
        // After the list has laid out the messages: open at the latest one.
        try? await Task.sleep(nanoseconds: 200_000_000)
        guard !Task.isCancelled else { return }
        if loaded && messages.isEmpty && problem == nil && chat.kind == "user" && chat.id > 0 && topic == nil && chat.account != nil {
            proxy.scrollTo("greeting", anchor: .top)
        } else if !showedCache || atBottom {
            withAnimation(nil) { proxy.scrollTo("composer", anchor: .bottom) }
        }
    }

    /// New messages appear without leaving the chat; the end follows them only when it was on screen.
    private func refresh(_ proxy: ScrollViewProxy) async {
        let newest = messages.last?.id
        let follow = atBottom
        await load(quiet: true)
        if !Task.isCancelled, follow, atBottom, !readingEarlier, messages.last?.id != newest {
            withAnimation { proxy.scrollTo("composer", anchor: .bottom) }
        }
    }

    private func dateString(_ timestamp: Double) -> String {
        Date(timeIntervalSince1970: timestamp).formatted(date: .abbreviated, time: appearance.look.show_seconds == true ? .standard : .shortened)
    }

    private func senderAvatar(_ message: MessageItem) -> some View {
        let uid = message.sender_id ?? 0
        let palette = [("#FF845E", "#D45246"), ("#FEBB5B", "#F68136"), ("#B694F9", "#6C61DF"),
                       ("#9AD164", "#46BA43"), ("#5BCBE3", "#359AD4"), ("#5CAFFA", "#408ACF"), ("#FF8AAC", "#D95574")]
        let bare = uid <= -1_000_000_000_000 ? uid.magnitude - 1_000_000_000_000 : uid.magnitude
        let index = message.color.flatMap { (0..<palette.count).contains($0) ? $0 : nil } ?? Int(bare % 7)
        let names = message.sender.split(separator: " ")
        let initials = [names.first?.first, names.count > 1 ? names.last?.first : nil].compactMap { $0 }.map(String.init).joined()
        return ZStack {
            Circle().fill(LinearGradient(colors: [Color(hex: palette[index].0), Color(hex: palette[index].1)],
                                         startPoint: .top, endPoint: .bottom))
            Text(initials.uppercased()).font(.system(size: 10, weight: .semibold)).foregroundStyle(.white)
            if let image = portraits[uid] {
                Image(uiImage: image).resizable().scaledToFill()
            }
        }
        .frame(width: 24, height: 24).clipShape(Circle()).accessibilityHidden(true)
        .task(id: PortraitRequest(uid: uid, active: scenePhase == .active, reachable: engine.own || phone.reachable)) {
            guard scenePhase == .active, engine.own || phone.reachable, uid != 0, portraits[uid] == nil,
                  requestedPortraits.insert(uid).inserted else { return }
            defer { requestedPortraits.remove(uid) }
            guard let portrait = try? await engine.request(chat.request("avatar", parameters: ["peer": uid]), as: SenderPortrait.self),
                  !Task.isCancelled, let data = portrait.image, messages.contains(where: { $0.sender_id == uid }),
                  let image = watchThumbnail(data, pixels: 72) else { return }
            portraits[uid] = image
        }
    }

    /// Drop images and translations which no longer belong to the displayed window.
    private func replaceRows(_ rows: [MessageItem]) {
        let visible = Set(rows.compactMap(\.sender_id))
        if portraits.keys.contains(where: { !visible.contains($0) }) {
            portraits = portraits.filter { visible.contains($0.key) }
        }
        if !translations.isEmpty {
            let before = Dictionary(messages.map { ($0.id, $0) }, uniquingKeysWith: { _, last in last })
            var kept: [String: String] = [:]
            for item in rows where item.canTranslate && before[item.id]?.text == item.text && before[item.id]?.edited_at == item.edited_at {
                kept[String(item.id)] = translations[String(item.id)]
            }
            translations = kept
        }
        if let selectedMessage, !rows.contains(where: { $0.id == selectedMessage.id }) { self.selectedMessage = nil }
        messages = rows
    }

    func load(quiet: Bool = false, latestOnly: Bool = false) async {
        guard !quiet || !returning else { return }
        if !quiet { problem = nil }
        generation += 1
        let current = generation
        let own = engine.own
        do {
            let latest = try await engine.request(chat.request("messages", topic: topic), as: [MessageItem].self)
            guard current == generation else { return }  // a newer request answers instead
            guard !Task.isCancelled, own == engine.own else { return }
            problem = nil
            let newest = WatchHistory.page(latest)
            if latestOnly || newest.isEmpty { readingEarlier = false; noOlder = false }
            let joined = WatchHistory.latest(newest, after: latestOnly || isSecret ? [] : messages)
            if !isSecret && !latestOnly && (!atBottom || loadingOlder) {
                if joined.count > WatchHistory.limit { readingEarlier = true }
                if quiet, let first = newest.first, let last = messages.last, first.id > last.id {
                    readingEarlier = true
                }
            }
            if readingEarlier {
                // Keep validating the account and refreshing the offline page.
                if newest != recent {
                    recent = newest
                    WatchCache.save(messages: newest, of: chat, topic: topic, own: own)
                }
                return
            }
            let merged = Array(joined.suffix(WatchHistory.limit))
            if merged != messages {
                if messages.first?.id != merged.first?.id { noOlder = false }
                replaceRows(merged)
                recent = newest
                WatchCache.save(messages: merged, of: chat, topic: topic, own: own)
            }
        } catch {
            guard current == generation else { return }
            if PhoneError.isCancellation(error) { return }
            if PhoneError.isLocked(error) { replaceRows([]); recent = []; readingEarlier = false }
            if !quiet || messages.isEmpty { problem = error.localizedDescription }
        }
        loaded = true
    }

    func loadOlder() async {
        guard let first = messages.first, !loadingOlder, !returning, !isSecret else { return }
        loadingOlder = true
        defer { loadingOlder = false }
        do {
            let older = try await engine.request(chat.request("messages", topic: topic, parameters: ["before": first.id]), as: [MessageItem].self)
            guard !Task.isCancelled, messages.first?.id == first.id else { return }
            let added = WatchHistory.page(older, before: first.id)
            noOlder = added.isEmpty
            if !added.isEmpty {
                let joined = added + messages
                if joined.count > WatchHistory.limit { readingEarlier = true }
                replaceRows(Array(joined.prefix(WatchHistory.limit)))
            }
        } catch {
            if !PhoneError.isCancellation(error) { problem = error.localizedDescription }
        }
    }

    private func requestTranslation(_ items: [MessageItem], chatMode: Bool = false) {
        guard !isSecret, chat.account != nil, !translating, translationPrompt == nil else { return }
        let source = items.filter(\.canTranslate)
        guard !source.isEmpty else { return }
        let plan = TranslationPlan(scope: translationScope, source: source, chatMode: chatMode,
                                   language: WatchTranslationLanguage.target(appearance.look))
        if plan.language == nil { translationPrompt = plan }
        else { translationJob = plan }
    }

    private func translate(_ job: TranslationPlan) async {
        defer { if translationJob?.id == job.id { translationJob = nil } }
        guard let language = job.language else { return }
        func current() -> Bool {
            !Task.isCancelled && translationJob?.id == job.id && job.scope == translationScope
        }
        func rows() -> [Int64: MessageItem] {
            Dictionary(messages.map { ($0.id, $0) }, uniquingKeysWith: { _, latest in latest })
        }
        var result: [String: String] = [:]
        do {
            // Both the linked and standalone bridges accept at most 25 IDs.
            for start in stride(from: 0, to: job.source.count, by: 25) {
                guard current() else { return }
                let page = job.source[start...].prefix(25)
                let existing = rows()
                let ids = page.filter { job.matches($0, in: existing) }.map(\.id)
                if ids.isEmpty { continue }
                let translated = try await engine.request(chat.request("translate", topic: topic, parameters: [
                    "ids": ids, "language": language, "chat": job.chatMode
                ]), as: [String: String].self)
                guard current() else { return }
                for id in ids {
                    if let text = translated[String(id)], !text.isEmpty { result[String(id)] = text }
                }
            }
            guard current() else { return }
            let existing = rows()
            for item in job.source where !job.matches(item, in: existing) { result[String(item.id)] = nil }
            translations.merge(result) { _, new in new }
            problem = result.isEmpty ? L("No hay traducción disponible.", "No translation available.") : nil
        } catch {
            if current() && !PhoneError.isCancellation(error) { problem = error.localizedDescription }
        }
    }

    func loadSecretInfo() async {
        do {
            secretInfo = try await engine.request(chat.request("secret_info"), as: SecretInfoItem.self)
            showingSecret.toggle()
        } catch {
            problem = error.localizedDescription
        }
    }

    func setSecretTTL(_ seconds: Int) async {
        guard !changingTTL else { return }
        changingTTL = true
        defer { changingTTL = false }
        do {
            secretInfo = try await engine.request(chat.request("secret_ttl", parameters: ["seconds": seconds]), as: SecretInfoItem.self)
            await load()
        } catch {
            problem = error.localizedDescription
        }
    }

    func startSecret() async {
        do {
            _ = try await engine.request(chat.request("secret_start"), as: ChatItem.self)
            problem = L("Chat secreto iniciado. Vuelve a la lista.", "Secret chat started. Go back to the list.")
        } catch {
            problem = error.localizedDescription
        }
    }

    /// `typed`: from the text field, which empties at once and gets the text back if it cannot be sent.
    func send(_ text: String, typed: Bool) {
        let text = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, topic?.can_send != false else { return }
        let textLimit = 4096
        guard text.unicodeScalars.count <= textLimit else {
            problem = L("Texto demasiado largo. Límite: ", "Text too long. Limit: ") + String(textLimit)
            return
        }
        let queueLimit = 5
        if pending.count >= queueLimit || (typed && failedDrafts.count + pending.filter({ $0.typed }).count >= queueLimit) {
            problem = L("Límite alcanzado", "Limit reached") + " (\(queueLimit))"
            return
        }
        let item = PendingMessage(text: text, typed: typed)
        pending.append(item)
        if typed && draft.trimmingCharacters(in: .whitespacesAndNewlines) == text { draft = "" }
        Task {
            defer { pending.removeAll { $0.id == item.id } }
            do {
                var request = chat.request("send", topic: topic)
                request["text"] = text
                let answer = try await engine.request(request, as: [String: Bool].self)
                guard answer["ok"] == true else { throw PhoneError.failed(L("No disponible", "Unavailable")) }
                try? await Task.sleep(nanoseconds: 700_000_000)
                await load(latestOnly: readingEarlier)
            } catch {
                if typed && !PhoneError.isCancellation(error) && !PhoneError.isLocked(error) {
                    if draft.isEmpty { draft = text }
                    else { failedDrafts.append(item) }
                }
                problem = error.localizedDescription
            }
        }
    }
}

/// A message on its way: shown at the end of the chat until the chat has it.
struct PendingMessage: Identifiable {
    let id = UUID()
    let text: String
    let typed: Bool
}

/// 3.6: the microphone for a voice message. Opus in CAF, as the iPhone app records (the iPhone
/// or the watch's own connection turns it into a Telegram voice message); AAC when this watch
/// cannot encode Opus (it then arrives as an audio file).
@MainActor final class VoiceRecorder: ObservableObject {
    @Published private(set) var recording = false
    @Published private(set) var seconds = 0.0
    private var recorder: AVAudioRecorder?
    private var ticker: Task<Void, Never>?
    private var cancelled = false

    func start() async throws {
        guard recorder == nil else { return }
        cancelled = false
        guard await AVAudioApplication.requestRecordPermission() else {
            throw PhoneError.failed(L("TeleGraph necesita el micrófono para grabar mensajes de voz.",
                                      "TG-ASCII needs access to the microphone to record voice messages.")
                .replacingOccurrences(of: "TG-ASCII", with: "TeleGraph"))
        }
        guard !cancelled else { return }
        let session = AVAudioSession.sharedInstance()
        try session.setCategory(.playAndRecord, mode: .default)
        try session.setActive(true)
        let folder = FileManager.default.temporaryDirectory
        var made: AVAudioRecorder?
        for (format, ext) in [(kAudioFormatOpus, "caf"), (kAudioFormatMPEG4AAC, "m4a")] {
            let url = folder.appendingPathComponent("voice-\(UUID().uuidString).\(ext)")
            let settings: [String: Any] = [AVFormatIDKey: format, AVSampleRateKey: 48000.0,
                                           AVNumberOfChannelsKey: 1, AVEncoderBitRateKey: 32000]
            if let candidate = try? AVAudioRecorder(url: url, settings: settings), candidate.record() {
                made = candidate
                break
            }
            try? FileManager.default.removeItem(at: url)
        }
        guard let made else {
            try? session.setActive(false)
            throw PhoneError.failed(L("No se pudo empezar a grabar.", "Could not start recording."))
        }
        recorder = made
        recording = true
        ticker = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: 500_000_000)
                guard let self, let current = self.recorder else { return }
                self.seconds = current.currentTime
            }
        }
    }

    /// The recording, kept for sending (the caller removes it).
    func stop() -> (url: URL, seconds: Double)? {
        guard let recorder else { return nil }
        let seconds = recorder.currentTime
        recorder.stop()
        finish()
        return (recorder.url, seconds)
    }

    func cancel() {
        cancelled = true
        guard let recorder else { return }
        recorder.stop()
        recorder.deleteRecording()
        finish()
    }

    private func finish() {
        ticker?.cancel()
        ticker = nil
        recorder = nil
        recording = false
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }
}

struct WatchVoiceView: View {
    let chat: ChatItem
    var topic: WatchTopic? = nil
    @EnvironmentObject private var engine: Engine
    @Environment(\.dismiss) private var dismiss
    @StateObject private var recorder = VoiceRecorder()
    @State private var problem: String?
    @State private var sending = false
    /// Sent, or queued for the iPhone (5.1: the screen no longer waits for ever when the iPhone is slow to take it).
    @State private var sent: String?

    private var clock: String {
        let total = Int(recorder.seconds)
        return String(format: "%d:%02d", total / 60, total % 60)
    }

    var body: some View {
        ScrollView {
            VStack(spacing: 8) {
                Text("🎤 " + L("Mensaje de voz", "Voice message")).font(Theme.mono(13, bold: true))
                if let sent {
                    Text(sent).font(Theme.mono(12))
                } else if let problem {
                    Text(problem).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                } else if recorder.recording {
                    Text(L("Grabando…", "Recording…")).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                    Text(clock).font(Theme.mono(18, bold: true))
                } else {
                    ProgressView()
                }
                if recorder.recording && !sending {
                    Button(L("Enviar", "Send")) { Task { await send() } }.font(Theme.mono(13, bold: true))
                }
                if sent == nil {
                    Button(L("Cancelar", "Cancel")) {
                        recorder.cancel()
                        dismiss()
                    }
                    .font(Theme.mono(12))
                    .disabled(sending)
                }
            }
        }
        .task {
            do { try await recorder.start() } catch { problem = error.localizedDescription }
        }
        .onDisappear { recorder.cancel() }
    }

    private func send() async {
        sending = true
        defer { sending = false }
        guard let file = recorder.stop() else {
            problem = L("No se ha grabado nada.", "Nothing was recorded.")
            return
        }
        guard file.seconds >= 0.5 else {
            try? FileManager.default.removeItem(at: file.url)
            problem = L("La grabación es demasiado corta.", "The recording is too short.")
            return
        }
        let request = chat.request("voice", topic: topic, parameters: ["duration": file.seconds])
        do {
            let local = engine.own
            if local {
                var local = request
                local["path"] = file.url.path
                _ = try await engine.request(local, as: [String: Bool].self)
                try? FileManager.default.removeItem(at: file.url)
            } else {
                // The iPhone checks the account and the chat first; the audio goes as a file
                // transfer (too large for a WatchConnectivity message) and its outbox sends it.
                _ = try await engine.request(chat.request("voice_check", topic: topic), as: [String: Bool].self)
                _ = try await Phone.shared.transfer(file.url, request: request)
            }
            // WCSession transfer completion only confirms delivery to the phone.
            sent = local ? L("Enviado.", "Sent.") : L("En cola", "Queued")
            try? await Task.sleep(nanoseconds: 900_000_000)
            dismiss()
        } catch {
            try? FileManager.default.removeItem(at: file.url)
            problem = error.localizedDescription
        }
    }
}

/// A preview is requested only for a visible row, never saved in WatchCache.
private struct WatchMessagePreview: View {
    @EnvironmentObject var engine: Engine
    @Environment(\.scenePhase) private var phase
    let chat: ChatItem
    let message: MessageItem
    @State private var image: UIImage?

    var body: some View {
        VStack {
            if let image {
                Image(uiImage: image).resizable().scaledToFit()
                    .frame(maxWidth: .infinity, maxHeight: message.preview_kind == "sticker" ? 100 : 150)
                    .clipShape(RoundedRectangle(cornerRadius: message.preview_kind == "sticker" ? 0 : 9))
                    .privacySensitive()
            }
        }
        .task(id: phase == .active) {
            guard phase == .active, image == nil, !Task.isCancelled else { return }
            let request = chat.request("message_thumbnail", parameters: ["id": message.id])
            guard let answer = try? await engine.request(request, as: SenderPortrait.self),
                  let data = answer.image, !Task.isCancelled else { return }
            image = watchThumbnail(data, pixels: 360)
        }
    }
}

private struct WatchMessageEditor: View {
    @EnvironmentObject var engine: Engine
    let chat: ChatItem
    let message: MessageItem
    let saved: () async -> Void
    @State private var draft = ""
    @State private var editing = false
    @State private var busy = false
    @State private var error: String?

    private var original: String { message.edit_caption ?? message.text }

    var body: some View {
        if editing {
            TextField(L("Mensaje", "Message"), text: $draft).privacySensitive().disabled(busy)
            if let error { Text(error).font(.caption2) }
            Button(L("Guardar", "Save")) {
                let text = draft
                busy = true
                Task {
                    defer { busy = false }
                    do {
                        let request = chat.request("message_edit", parameters: ["id": message.id, "original": original, "text": text])
                        let answer = try await engine.request(request, as: [String: Bool].self)
                        if answer["ok"] == true { await saved() }
                    } catch { self.error = error.localizedDescription }
                }
            }
            .disabled(busy || draft == original || (message.edit_caption == nil && draft.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty))
            Button(L("Cancelar", "Cancel")) { editing = false }.disabled(busy)
        } else {
            Button(L("Editar", "Edit")) { draft = original; error = nil; editing = true }
        }
    }
}

/// Resolve the bot on the active account. Only a public t.me link may leave the watch.
private struct WatchBotButton: View {
    private struct Bot: Decodable { let username: String? }
    @EnvironmentObject private var engine: Engine
    @Environment(\.openURL) private var openURL
    @Environment(\.scenePhase) private var phase
    let chat: ChatItem
    @State private var busy = false
    @State private var failure: String?

    var body: some View {
        Button {
            guard !busy, chat.account != nil else { return }
            busy = true
            Task {
                defer { busy = false }
                do {
                    let result = try await engine.request(chat.request("bot_link"), as: Bot.self)
                    guard phase == .active, !Task.isCancelled else { return }
                    guard let user = result.username, user.range(of: "^[A-Za-z][A-Za-z0-9_]{0,31}$", options: .regularExpression) != nil,
                          let url = URL(string: "https://t.me/\(user)?startapp") else {
                        failure = L("No disponible", "Unavailable")
                        return
                    }
                    openURL(url)
                } catch {
                    if !PhoneError.isCancellation(error) { failure = error.localizedDescription }
                }
            }
        } label: {
            Label(L("Abrir en Telegram", "Open in Telegram"), systemImage: "arrow.up.right.square")
        }
        .disabled(busy || chat.account == nil)
        .alert(L("Miniaplicación", "Mini app"), isPresented: Binding(get: { failure != nil }, set: { if !$0 { failure = nil } })) {
            Button(L("Cerrar", "Close")) { failure = nil }
        } message: { Text(failure ?? "") }
    }
}

private struct WatchGreeting: View {
    private struct Intro: Decodable {
        let title, description, emoji, token: String?
        let image: Data?
    }
    @EnvironmentObject private var engine: Engine
    @EnvironmentObject private var appearance: Appearance
    @Environment(\.scenePhase) private var phase
    let chat: ChatItem
    let refresh: () async -> Void
    @State private var intro: Intro?
    @State private var art: UIImage?
    @State private var sending = false
    @State private var problem: String?
    @State private var attempt = 0

    var body: some View {
        VStack(spacing: 4) {
            if let intro {
                let title = intro.title ?? ""
                Text(title.isEmpty ? L("No hay mensajes.", "No messages yet.") : title).font(.headline)
                if let description = intro.description, !description.isEmpty {
                    Text(description).font(.caption)
                } else if intro.token != nil {
                    Text(L("Envía un mensaje o toca el sticker", "Send a message or tap the sticker")).font(.caption)
                }
                if let token = intro.token {
                    Button { send(token) } label: { sticker(intro) }
                        .buttonStyle(.plain)
                        .accessibilityLabel(L("Enviar", "Send") + " " + (intro.emoji ?? "👋"))
                        .disabled(sending || phase != .active)
                } else if intro.emoji != nil { sticker(intro) }
            } else if let problem {
                Text(problem).font(.caption)
                Button(L("Reintentar", "Retry")) { self.problem = nil; attempt += 1 }
            } else {
                ProgressView()
            }
        }
        .multilineTextAlignment(.center)
        .frame(maxWidth: .infinity)
        .privacySensitive()
        .task(id: phase == .active ? attempt : -1) {
            guard phase == .active, intro == nil, !sending, problem == nil else { return }
            do {
                let request = chat.request("greeting", parameters: ["thumbnail": appearance.look.photo_previews != false])
                let data = try await engine.request(request, as: Intro.self)
                guard !Task.isCancelled else { return }
                art = data.image.flatMap { UIImage(data: $0) }
                intro = data
            } catch {
                if !Task.isCancelled && !PhoneError.isCancellation(error) { problem = error.localizedDescription }
            }
        }
    }

    @ViewBuilder private func sticker(_ greeting: Intro) -> some View {
        if let art {
            Image(uiImage: art).resizable().scaledToFit().frame(maxHeight: 92)
        } else if let emoji = greeting.emoji {
            Text(emoji).font(.system(size: 48))
        }
    }

    private func send(_ token: String) {
        guard !sending, phase == .active, intro?.token == token else { return }
        sending = true
        Task {
            defer { sending = false }
            do {
                let request = chat.request("send_greeting", parameters: ["token": token])
                let result = try await engine.request(request, as: [String: Bool].self)
                if result["ok"] != true { problem = L("No disponible", "Unavailable") }
            } catch { problem = error.localizedDescription }
            // Never resend an ambiguous request. Recheck the history before offering a fresh greeting.
            intro = nil
            art = nil
            await refresh()
            attempt += 1
        }
    }
}

/// The topic editor is separate from quick replies. Dictation returning text
/// must never submit a message or replace a Telegram draft on its own.
private struct WatchCloudActions: View {
    let chat: ChatItem
    let topic: WatchTopic?
    let votesCleared: (() -> Void)?
    let draftChanged: ((Bool) -> Void)?
    @EnvironmentObject private var engine: Engine
    @State private var cleared = false
    @State private var showPoll = false
    @State private var confirm = false
    @State private var marking = false
    @State private var failure: String?

    private var count: Int {
        if let topic { return topic.badges.pollVotes ?? 0 }
        return chat.poll_votes ?? 0
    }

    var body: some View {
        if chat.account != nil, count > 0, !cleared {
            Button { if !confirm { showPoll = true } } label: {
                Label("\(count) " + L("Votos de encuestas pendientes", "Unread poll votes"), systemImage: "chart.bar")
                    .font(Theme.mono(12)).privacySensitive()
            }
            .disabled(marking)
            .simultaneousGesture(LongPressGesture().onEnded { _ in
                if !marking { confirm = true }
            })
            .accessibilityAction(named: Text(L("Marcar todos los votos como vistos", "Mark all poll votes as read"))) {
                confirm = true
            }
            .alert(L("Marcar todos los votos como vistos", "Mark all poll votes as read"), isPresented: $confirm) {
                Button(L("Marcar todos los votos como vistos", "Mark all poll votes as read")) {
                    Task { await markAll() }
                }
                Button(L("Cancelar", "Cancel"), role: .cancel) {}
            }
            .sheet(isPresented: $showPoll) {
                WatchPollSheet(chat: chat, topic: topic, count: count) {
                    showPoll = false
                    cleared = true
                    votesCleared?()
                }
            }
            if let failure { Text(failure).font(.caption2) }
        }
        if chat.account != nil, let topic, topic.can_send {
            NavigationLink {
                WatchTopicDraftEditor(chat: chat, topic: topic, draftChanged: draftChanged)
            } label: {
                Label(L("Editar borrador", "Edit draft"), systemImage: "square.and.pencil").font(Theme.mono(12))
            }
        }
    }

    @MainActor private func markAll() async {
        guard !marking else { return }
        marking = true
        failure = nil
        defer { marking = false }
        do {
            let request = chat.request("poll_votes", topic: topic, parameters: ["action": "all", "count": count])
            let page = try await engine.request(request, as: WatchPollPage.self)
            if !Task.isCancelled, page.count == 0 {
                cleared = true
                votesCleared?()
            }
        } catch {
            if !PhoneError.isCancellation(error) { failure = error.localizedDescription }
        }
    }
}

private struct WatchPollSheet: View {
    let chat: ChatItem
    let topic: WatchTopic?
    let count: Int
    let cleared: () -> Void
    @EnvironmentObject private var engine: Engine
    @State private var page: WatchPollPage?
    @State private var confirm = false
    @State private var busy = false
    @State private var failure: String?

    var body: some View {
        ScrollViewReader { reader in
            List {
                if let poll = page?.poll {
                    VStack(alignment: .leading, spacing: 5) {
                        if let date = poll.date {
                            Text(Date(timeIntervalSince1970: date), style: .date).font(.caption2)
                        }
                        Text(poll.question).font(.headline)
                        ForEach(poll.answers.indices, id: \.self) { index in
                            let answer = poll.answers[index]
                            HStack {
                                Text(answer.text)
                                Spacer()
                                if let votes = answer.votes { Text(votes.formatted()).monospacedDigit() }
                            }
                            .font(.caption)
                        }
                    }
                    .fixedSize(horizontal: false, vertical: true)
                    .privacySensitive()
                    .id("poll")
                }
                if busy { ProgressView() }
                if let failure { Text(failure).font(.caption2) }
                Button(page == nil ? L("Reintentar", "Retry") : L("Encuesta siguiente", "Next poll")) {
                    Task { await load() }
                }.disabled(busy)
                if page?.poll != nil {
                    Button(L("Marcar todos los votos como vistos", "Mark all poll votes as read")) {
                        confirm = true
                    }.disabled(busy)
                }
            }
            .onChange(of: page?.id) { _, _ in reader.scrollTo("poll", anchor: .top) }
            .task { if page == nil { await load() } }
            .alert(L("Marcar todos los votos como vistos", "Mark all poll votes as read"), isPresented: $confirm) {
                Button(L("Marcar todos los votos como vistos", "Mark all poll votes as read")) {
                    Task { await load(markAll: true) }
                }
                Button(L("Cancelar", "Cancel"), role: .cancel) {}
            }
        }
    }

    @MainActor private func load(markAll: Bool = false) async {
        guard !busy else { return }
        busy = true
        failure = nil
        defer { busy = false }
        do {
            let request = chat.request("poll_votes", topic: topic,
                                       parameters: ["action": markAll ? "all" : "next", "count": count])
            let result = try await engine.request(request, as: WatchPollPage.self)
            guard !Task.isCancelled else { return }
            if result.count == 0 { cleared(); return }
            guard !markAll, let id = result.id, id > 0, result.poll != nil else {
                failure = L("Sin resultados.", "No results.")
                return
            }
            page = result
            // No read receipt is sent until the user expressly accepts.
            confirm = result.last == true
        } catch {
            if PhoneError.isLocked(error) { page = nil }
            if !PhoneError.isCancellation(error) { failure = error.localizedDescription }
        }
    }
}

private struct WatchTopicDraftEditor: View {
    let chat: ChatItem
    let topic: WatchTopic
    let draftChanged: ((Bool) -> Void)?
    @EnvironmentObject private var engine: Engine
    @Environment(\.dismiss) private var dismiss
    @State private var original: String?
    @State private var text = ""
    @State private var busy = false
    @State private var confirmClear = false
    @State private var failure: String?
    @State private var protected = false

    var body: some View {
        List {
            if busy { ProgressView() }
            if protected {
                Text(L("Abre este borrador en Telegram para editarlo.", "Open this draft in Telegram to edit it."))
            } else if let original {
                TextField(L("Mensaje", "Message"), text: $text)
                    .font(Theme.mono(13)).privacySensitive().disabled(busy)
                if text.unicodeScalars.count > 4096 {
                    Text("\(text.unicodeScalars.count) / 4096").font(.caption).foregroundStyle(.red)
                }
                Button(L("Guardar", "Save")) { Task { await update(to: text) } }
                    .disabled(busy || text == original || text.isEmpty || text.unicodeScalars.count > 4096)
                if !original.isEmpty {
                    Button(L("Borrar borrador", "Clear draft"), role: .destructive) { confirmClear = true }
                        .disabled(busy)
                }
            }
            if let failure { Text(failure).font(.caption2) }
            if !busy && (failure != nil || protected) {
                Button(L("Reintentar", "Retry")) { Task { await update() } }
            }
        }
        .navigationTitle(L("Editar borrador", "Edit draft"))
        .alert(L("Borrar borrador", "Clear draft"), isPresented: $confirmClear) {
            Button(L("Borrar borrador", "Clear draft"), role: .destructive) { Task { await update(to: "") } }
            Button(L("Cancelar", "Cancel"), role: .cancel) {}
        }
        .task { if original == nil { await update() } }
    }

    @MainActor private func update(to value: String? = nil) async {
        guard !busy else { return }
        busy = true
        failure = nil
        defer { busy = false }
        var values: [String: Any] = ["action": "get"]
        if let value, let original {
            values = ["action": "set", "expected": original, "text": value]
        }
        do {
            let request = chat.request("topic_draft", topic: topic, parameters: values)
            let result = try await engine.request(request, as: WatchTopicDraft.self)
            guard !Task.isCancelled else { return }
            protected = result.protected == true
            if protected { draftChanged?(true) }
            if result.conflict == true {
                original = nil
                failure = L("El borrador cambió en otro dispositivo.", "Draft changed on another device.")
            } else if let remote = result.text, !protected {
                draftChanged?(!remote.isEmpty)
                if value == remote { dismiss() }
                else { original = remote; text = remote }
            } else { original = nil }
        } catch {
            if PhoneError.isLocked(error) { original = nil; text = "" }
            if !PhoneError.isCancellation(error) { failure = error.localizedDescription }
        }
    }
}

private struct WatchMentionButton: View {
    let chat: ChatItem
    let topic: WatchTopic?
    let changed: ((Int) -> Void)?
    @EnvironmentObject private var engine: Engine
    @State private var count: Int?
    @State private var show = false
    @State private var confirm = false
    @State private var busy = false
    @State private var error: String?
    private var remaining: Int {
        count ?? (topic == nil ? chat.mentions : topic?.badges.mentions) ?? 0
    }

    var body: some View {
        Group {
            if remaining > 0 || show {
                Button { if !confirm { show = true } } label: {
                    Label("\(remaining) " + L("Menciones", "Mentions"), systemImage: "at")
                        .font(Theme.mono(12)).privacySensitive()
                }
                .disabled(busy)
                .simultaneousGesture(LongPressGesture().onEnded { _ in if !busy { confirm = true } })
                .accessibilityAction(named: Text(L("Marcar todas las menciones como leídas", "Mark all mentions as read"))) {
                    confirm = true
                }
                .alert(L("Marcar todas las menciones como leídas", "Mark all mentions as read"), isPresented: $confirm) {
                    Button(L("Marcar todas las menciones como leídas", "Mark all mentions as read")) {
                        Task { await all() }
                    }
                    Button(L("Cancelar", "Cancel"), role: .cancel) {}
                }
                .sheet(isPresented: $show) {
                    WatchMentionReader(chat: chat, topic: topic, count: remaining, changed: update)
                }
                if let error { Text(error).font(.caption2) }
            }
        }
    }

    private func update(_ number: Int) {
        count = max(0, number)
        changed?(max(0, number))
    }

    @MainActor private func all() async {
        guard !busy else { return }
        busy = true
        error = nil
        defer { busy = false }
        do {
            let request = chat.request("mentions", topic: topic, parameters: ["action": "all", "count": remaining])
            let page = try await engine.request(request, as: WatchMentionPage.self)
            if !Task.isCancelled { update(page.count) }
        } catch {
            if !PhoneError.isCancellation(error) { self.error = error.localizedDescription }
        }
    }
}

private struct WatchMentionReader: View {
    let chat: ChatItem
    let topic: WatchTopic?
    let count: Int
    let changed: (Int) -> Void
    @EnvironmentObject private var engine: Engine
    @Environment(\.scenePhase) private var phase
    @State private var page: WatchMentionPage?
    @State private var left: Int?
    @State private var busy = false
    @State private var error: String?
    @State private var seen: Int64?
    @State private var confirm = false
    private var remaining: Int { left ?? count }

    var body: some View {
        ScrollViewReader { reader in
            List {
                if let id = page?.id, let text = page?.text, !text.isEmpty {
                    VStack(alignment: .leading, spacing: 5) {
                        if let when = page?.date { Text(Date(timeIntervalSince1970: when).formatted()).font(.caption2) }
                        Text(text).font(Theme.mono(14))
                    }
                    .privacySensitive()
                    .id(id)
                    // Only the visible foreground reader can acknowledge the
                    // item, never the chat list or an unplayed voice message.
                    .task(id: phase == .active && !confirm) {
                        guard phase == .active, !confirm, page?.needs_playback != true, seen != id else { return }
                        do { try await Task.sleep(for: .milliseconds(350)) } catch { return }
                        guard !Task.isCancelled, !busy, page?.id == id else { return }
                        await load("seen", id: id)
                    }
                }
                if let error { Text(error).font(.caption2) }
                if busy { ProgressView() }
                else if remaining > 0 {
                    Button(L("Siguiente mención", "Next mention")) { Task { await load("next") } }
                    Button(L("Marcar todas las menciones como leídas", "Mark all mentions as read")) { confirm = true }
                } else if page == nil {
                    Text(L("Sin resultados.", "No results."))
                }
            }
            .onChange(of: page?.id) { _, id in if let id { reader.scrollTo(id, anchor: .top) } }
            .task { if page == nil { await load("next") } }
            .alert(L("Marcar todas las menciones como leídas", "Mark all mentions as read"), isPresented: $confirm) {
                Button(L("Marcar todas las menciones como leídas", "Mark all mentions as read")) { Task { await load("all") } }
                Button(L("Cancelar", "Cancel"), role: .cancel) {}
            }
        }
    }

    @MainActor private func load(_ operation: String, id: Int64? = nil) async {
        guard !busy else { return }
        busy = true
        error = nil
        defer { busy = false }
        var body: [String: Any] = ["action": operation, "count": remaining]
        if let id { body["ids"] = [id] }
        do {
            let result = try await engine.request(chat.request("mentions", topic: topic, parameters: body),
                                                  as: WatchMentionPage.self)
            guard !Task.isCancelled else { return }
            left = max(0, result.count)
            changed(result.count)
            if operation == "next", result.count > 0 {
                guard let id = result.id, id > 0, let text = result.text, !text.isEmpty else {
                    error = L("Sin resultados.", "No results.")
                    return
                }
                page = result
            } else if let id { seen = id }
        } catch {
            if PhoneError.isLocked(error) { page = nil }
            if !PhoneError.isCancellation(error) { self.error = error.localizedDescription }
        }
    }
}

private struct WatchTelegramTools: View {
    let chat: ChatItem
    let topic: WatchTopic?

    var body: some View {
        link("calendar", L("Calendario multimedia", "Media calendar"), "calendar")
        if topic?.can_send != false {
            if chat.can_send_as == true || (chat.can_send_as == nil && chat.id <= -1_000_000_000_000) {
                let name = chat.sender_name ?? ""
                link("identity", L("Enviar como", "Send as") + (name.isEmpty ? "" : " · " + name), "person.crop.circle")
            }
            if chat.kind == "user", chat.id > 0, chat.is_self != true, topic == nil {
                link("shortcuts", L("Respuestas rápidas", "Quick replies"), "text.bubble")
            }
        }
    }

    private func link(_ page: String, _ label: String, _ icon: String) -> some View {
        NavigationLink {
            WatchTelegramPanel(chat: chat, topic: topic, initial: WatchTelegramAction(page: page, title: label))
        } label: {
            Label(label, systemImage: icon).font(Theme.mono(12)).privacySensitive()
        }
    }
}

private struct WatchTelegramPanel: View {
    let chat: ChatItem
    let topic: WatchTopic?
    let initial: WatchTelegramAction
    @EnvironmentObject private var engine: Engine
    @State private var result: WatchTelegramPage?
    @State private var history: [WatchTelegramPage] = []
    @State private var busy = false
    @State private var failure: String?
    @State private var confirm: WatchTelegramAction?
    @State private var notice: String?
    @State private var generation = 0

    var body: some View {
        ScrollViewReader { reader in
            List {
                if !history.isEmpty {
                    Button { result = history.popLast(); failure = nil; generation += 1 } label: {
                        Label(L("Volver", "Back"), systemImage: "chevron.backward")
                    }.disabled(busy).id("top")
                }
                if let notice { Text(notice).font(.caption) }
                if let info = result?.info, !info.isEmpty { Text(info).font(.caption) }
                if let month = result?.month { Text(month).font(.headline) }
                if let message = result?.open?.message {
                    if let date = message.date { Text(Date(timeIntervalSince1970: date).formatted()).font(.caption2) }
                    Text(message.text ?? L("Sin resultados.", "No results."))
                }
                if let failure { Text(failure).font(.caption) }
                if busy { ProgressView() }
                else if result == nil { Button(L("Reintentar", "Retry")) { run(initial) } }
                let buttons = result?.buttons ?? []
                ForEach(buttons.indices, id: \.self) { i in
                    let action = buttons[i]
                    if action.allowed(in: initial.page) {
                        Button(action.title) { run(action) }.disabled(busy)
                    }
                }
                let rows = result?.rows ?? []
                ForEach(rows.indices, id: \.self) { index in
                    let row = rows[index]
                    if let action = row.action, action.allowed(in: initial.page) {
                        Button { run(action) } label: { label(row) }.disabled(busy)
                    } else { label(row) }
                }
                if let action = result?.more, action.allowed(in: initial.page), !["quick_send", "gif_apply"].contains(action.page) {
                    Button(action.title) { run(action, more: true) }.disabled(busy)
                }
                if let result, buttons.isEmpty && rows.isEmpty && result.open == nil && result.info == nil && result.done != true {
                    Text(L("Sin resultados.", "No results."))
                }
            }
            .privacySensitive()
            .navigationTitle(result?.title ?? initial.title)
            .onChange(of: generation) { _, _ in
                if !history.isEmpty { reader.scrollTo("top", anchor: .top) }
            }
            .task { if result == nil { await load(initial) } }
            .alert(confirm?.title ?? "", isPresented: Binding(
                get: { confirm != nil }, set: { if !$0 { confirm = nil } }
            ), presenting: confirm) { action in
                Button(action.title) { Task { await load(action, confirmed: true) } }
                Button(L("Cancelar", "Cancel"), role: .cancel) {}
            } message: { action in Text(chat.name + "\n" + (action.confirm ?? "")) }
        }
    }

    private func label(_ row: WatchTelegramPage.Row) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text((row.selected == true ? "✓ " : "") + row.title).font(Theme.mono(14))
            if let detail = row.detail, !detail.isEmpty { Text(detail).font(.caption) }
        }
        .accessibilityAddTraits(row.selected == true ? .isSelected : [])
    }

    private func run(_ action: WatchTelegramAction, more: Bool = false) {
        guard !busy else { return }
        if !(action.confirm ?? "").isEmpty { confirm = action; return }
        Task { await load(action, more: more) }
    }

    @MainActor private func load(_ action: WatchTelegramAction, more: Bool = false, confirmed: Bool = false) async {
        guard !busy, action.allowed(in: initial.page), (action.confirm ?? "").isEmpty || confirmed else { return }
        busy = true
        failure = nil
        notice = nil
        defer { busy = false }
        do {
            let request = chat.request("telegram_panel", topic: topic,
                parameters: ["page": action.page, "args": (action.args ?? [:]).mapValues(\.raw), "confirmed": confirmed])
            let page = try await engine.request(request, as: WatchTelegramPage.self)
            guard !Task.isCancelled else { return }
            if let open = page.open, open.peer != chat.id || (action.page != "forum_open" && open.topic_id != topic?.id) || open.message == nil {
                failure = L("Sin resultados.", "No results.")
                return
            }
            notice = page.notice
            if page.done == true {
                result = history.popLast() ?? page
            } else if more {
                result?.rows?.append(contentsOf: page.rows ?? [])
                result?.more = page.more
            } else {
                if let result, action.replace != true { history.append(result) }
                result = page
            }
            if !more { generation += 1 }
        } catch {
            if PhoneError.isLocked(error) { result = nil; history.removeAll() }
            if !PhoneError.isCancellation(error) { failure = error.localizedDescription }
        }
    }
}
