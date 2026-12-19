import AVFoundation
import SwiftUI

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
                            if chat.unread > 0 {
                                Spacer(minLength: 2)
                                Text("\(chat.unread)").font(Theme.mono(11, bold: true))
                                    .foregroundStyle(Theme.background).padding(.horizontal, 4).background(Theme.text)
                            }
                        }
                        if !chat.preview.isEmpty {
                            Text(chat.preview).font(Theme.mono(11)).foregroundStyle(Theme.muted).lineLimit(2)
                                .privacySensitive()  // 5.1: hidden with the wrist down (Always On)
                        }
                    }
                    // 5.1: VoiceOver says what the number is.
                    .accessibilityElement(children: .ignore)
                    .accessibilityLabel([chat.name, chat.unread > 0 ? "\(chat.unread) " + L("sin leer", "unread") : "", chat.preview]
                        .filter { !$0.isEmpty }.joined(separator: ", "))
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
        .onChange(of: phone.reachable) { _, reachable in if reachable && !engine.own { Task { await load() } } }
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
            guard current == generation, own == engine.own else { return }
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
            ForEach(topics) { topic in
                NavigationLink { ChatView(chat: chat, topic: topic, openChat: openChat) } label: {
                    VStack(alignment: .leading) {
                        Text(topic.title)
                        if topic.unread_count > 0 { Text("\(topic.unread_count) " + L("sin leer", "unread")).font(.caption2) }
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
                let known = Set(topics.map(\.id))
                topics = page.topics.filter { !known.contains($0.id) } + topics.map { fresh[$0.id] ?? $0 }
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

struct ChatView: View {
    @Environment(\.locale) private var locale
    @EnvironmentObject var phone: Phone
    @EnvironmentObject var engine: Engine
    let chat: ChatItem
    var topic: WatchTopic? = nil
    let openChat: (ChatItem) -> Void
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
    @State private var translating = false
    @State private var secretInfo: SecretInfoItem?
    @State private var showingSecret = false
    @State private var loaded = false
    @State private var loadingOlder = false
    @State private var noOlder = false
    @State private var recordingVoice = false
    /// 5.1: the chat opened at its latest message once; coming back to it (from the contact card, after lowering
    /// the wrist) keeps the place being read.
    @State private var opened = false
    /// 5.1: only the latest request writes the messages (a slow refresh used to put back the list without the one just sent).
    @State private var generation = 0
    /// 5.1: what is being sent shows at once at the end, as in Telegram, until the chat has it.
    @State private var pending: [PendingMessage] = []
    private let quick = ["👍", "❤️", "😂", "OK", "¿?"]
    private var isSecret: Bool { chat.kind == "secret" || chat.id < -2_000_000_000_000 }

    var body: some View {
        ScrollViewReader { proxy in
            List {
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
                        HStack {
                            ForEach([0, 30, 60, 3600], id: \.self) { sec in
                                Button(sec == 0 ? "Off" : (sec < 60 ? "\(sec)s" : (sec < 3600 ? "1m" : "1h"))) {
                                    Task { await setSecretTTL(sec) }
                                }.font(Theme.mono(10))
                            }
                        }
                    }
                    .listRowBackground(Theme.panel)
                }
                if loaded && !messages.isEmpty && !noOlder && !isSecret && topic == nil {
                    Button(loadingOlder ? L("Cargando...", "Loading...") : L("Mensajes anteriores", "Earlier messages")) {
                        Task { await loadOlder() }
                    }
                    .font(Theme.mono(11)).disabled(loadingOlder)
                }
                if !loaded && problem == nil {
                    HStack(spacing: 6) {
                        ProgressView()
                        Text(L("Cargando...", "Loading...")).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                    }
                    .listRowBackground(Color.clear)
                } else if loaded && messages.isEmpty && problem == nil {
                    Text(L("No hay mensajes.", "No messages yet.")).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                }
                ForEach(Array(messages.enumerated()), id: \.element.id) { index, message in
                    let group = chat.kind == "group" && !message.out
                    let first = !group || !message.joins(index > 0 ? messages[index - 1] : nil)
                    let last = group && (index == messages.count - 1 || !messages[index + 1].joins(message))
                    HStack(alignment: .bottom, spacing: 4) {
                    if group {
                        if last {
                            senderAvatar(message)
                        } else { Color.clear.frame(width: 24, height: 1) }
                    }
                    VStack(alignment: .leading, spacing: 1) {
                        if first {
                            Text(message.sender).font(Theme.mono(10, bold: group)).foregroundStyle(Theme.muted)
                        }
                        if !appearance.look.bubbles { Text(message.time).font(Theme.mono(9)).foregroundStyle(Theme.muted) }
                        Text(translations[String(message.id)] ?? message.text)
                            .font(Theme.mono(13)).foregroundStyle(message.out ? Theme.strong : Theme.text)
                            .privacySensitive()  // 5.1: hidden with the wrist down (Always On)
                            // 5.1: VoiceOver opens the details too (the row's tap gesture is invisible to it).
                            .accessibilityAddTraits(.isButton)
                            .accessibilityAction { readDetails = nil; selectedMessage = message }
                        if appearance.look.bubbles {
                            Text(message.time + (message.out ? (message.read == true ? "  ✓✓" : "  ✓") : ""))
                                .font(Theme.mono(9)).foregroundStyle(Theme.muted)
                        }
                        if !isSecret {
                            if translations[String(message.id)] != nil {
                                Button(L("Mostrar original", "Show original")) {
                                    translations.removeValue(forKey: String(message.id))
                                }
                                .font(Theme.mono(10)).buttonStyle(.plain)
                            } else if message.translatable ?? !message.text.isEmpty {
                                Button(L("Traducir", "Translate")) { Task { await translate([message.id]) } }
                                    .font(Theme.mono(10)).buttonStyle(.plain).disabled(translating)
                            }
                        }
                    }
                    }
                    .contentShape(Rectangle())
                    .onTapGesture { readDetails = nil; selectedMessage = message }
                    .listRowBackground(appearance.look.bubbles ? Theme.panel : Color.clear)
                    .id(message.id)
                }
                ForEach(pending) { item in
                    VStack(alignment: .leading, spacing: 1) {
                        Text(item.text).font(Theme.mono(13)).foregroundStyle(Theme.strong.opacity(0.7)).privacySensitive()
                        Text(L("Enviando...", "Sending...")).font(Theme.mono(9)).foregroundStyle(Theme.muted)
                    }
                    .accessibilityElement(children: .combine)
                    .listRowBackground(appearance.look.bubbles ? Theme.panel : Color.clear)
                }
                if let problem {
                    Text(problem).font(Theme.mono(11)).foregroundStyle(Theme.muted)
                    Button(L("Reintentar", "Retry")) { Task { await load() } }.font(Theme.mono(11))
                }
                if !messages.isEmpty && !isSecret {
                    Button(L("Traducir mensajes", "Translate messages")) {
                        Task { await translate(messages.filter { $0.translatable ?? !$0.text.isEmpty }.map(\.id), chatMode: true) }
                    }.font(Theme.mono(11)).disabled(translating)
                    if !translations.isEmpty {
                        Button(L("Mostrar originales", "Show originals")) { translations.removeAll() }
                            .font(Theme.mono(11))
                    }
                }
                if topic?.can_send != false {
                    LazyVGrid(columns: [GridItem(), GridItem(), GridItem()]) {
                        ForEach(quick, id: \.self) { item in
                            Button(item) { send(item, typed: false) }.font(Theme.mono(14))
                        }
                    }
                    .listRowBackground(Color.clear)
                    TextField(L("Mensaje", "Message"), text: $draft)
                        .font(Theme.mono(13))
                        .onSubmit { send(draft, typed: true) }
                        .id("composer")
                        .onAppear { atBottom = true }
                        .onDisappear { atBottom = false }
                } else { Text(L("Este tema es de solo lectura.", "This topic is read-only.")) }
            }
            .navigationTitle(topic?.title ?? chat.name)
            .sheet(isPresented: $recordingVoice) { WatchVoiceView(chat: chat, topic: topic) }
            .sheet(item: $selectedMessage) { message in
                List {
                    if let edited = message.edited_at {
                        Text(L("Editado", "Edited") + " · " + dateString(edited))
                    }
                    if let read = readDetails?.read {
                        Text(L("Leído", "Read") + " · " + read)
                    } else if let time = readDetails?.timestamp ?? readDetails?.readers?.first?.date {
                        Text(L("Leído", "Read") + " · " + dateString(time))
                    }
                    Text(message.text)
                }
                .task(id: message.id) {
                    guard !isSecret, message.out else { return }
                    let details = try? await engine.request(chat.request("message_dates", parameters: ["id": message.id, "group": chat.kind == "group"]), as: WatchReadDetails.self)
                    if !Task.isCancelled && selectedMessage?.id == message.id { readDetails = details }
                }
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
        if messages.isEmpty, let cached = WatchCache.messages(chat, topic: topic, own: engine.own), !cached.isEmpty {
            messages = cached
            loaded = true
            try? await Task.sleep(nanoseconds: 50_000_000)
            withAnimation(nil) { proxy.scrollTo("composer", anchor: .bottom) }
        }
        await load()
        guard !Task.isCancelled else { return }  // lowered the wrist first: opens again when raised
        opened = true
        // After the list has laid out the messages: open at the latest one.
        try? await Task.sleep(nanoseconds: 200_000_000)
        withAnimation(nil) { proxy.scrollTo("composer", anchor: .bottom) }
    }

    /// New messages appear without leaving the chat; the end follows them only when it was on screen.
    private func refresh(_ proxy: ScrollViewProxy) async {
        let newest = messages.last?.id
        let follow = atBottom
        await load(quiet: true)
        if follow, messages.last?.id != newest {
            withAnimation { proxy.scrollTo("composer", anchor: .bottom) }
        }
    }

    private func dateString(_ timestamp: Double) -> String {
        Date(timeIntervalSince1970: timestamp).formatted(date: .abbreviated, time: .shortened)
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
        .task(id: uid) {
            guard uid != 0, requestedPortraits.insert(uid).inserted else { return }
            if let portrait = try? await engine.request(chat.request("avatar", parameters: ["peer": uid]), as: SenderPortrait.self),
               let data = portrait.image, let image = UIImage(data: data) { portraits[uid] = image }
        }
    }

    /// The latest page. Older pages already loaded stay above it; a quiet refresh keeps the
    /// current messages when the phone cannot answer for a moment.
    func load(quiet: Bool = false) async {
        if !quiet { problem = nil }
        generation += 1
        let current = generation
        let own = engine.own
        do {
            let latest = try await engine.request(chat.request("messages", topic: topic), as: [MessageItem].self)
            guard current == generation else { return }  // a newer request answers instead
            let oldest = latest.first?.id ?? Int64.max
            let merged = messages.filter { $0.id < oldest } + latest
            problem = nil
            // 5.1: an unchanged page is neither drawn nor written again (every 15 s while the chat is open).
            if merged != messages {
                messages = merged
                WatchCache.save(messages: merged, of: chat, topic: topic, own: own)
            }
        } catch {
            guard current == generation else { return }
            if PhoneError.isCancellation(error) { return }
            if PhoneError.isLocked(error) { messages = [] }
            if !quiet || messages.isEmpty { problem = error.localizedDescription }
        }
        loaded = true
    }

    func loadOlder() async {
        guard let first = messages.first, !loadingOlder, topic == nil else { return }
        loadingOlder = true
        defer { loadingOlder = false }
        do {
            let older = try await engine.request(chat.request("messages", parameters: ["before": first.id]), as: [MessageItem].self)
            let known = Set(messages.map(\.id))
            let added = older.filter { !known.contains($0.id) }
            noOlder = added.isEmpty
            if !added.isEmpty { messages = added + messages }
        } catch {
            if !PhoneError.isCancellation(error) { problem = error.localizedDescription }
        }
    }

    func translate(_ ids: [Int64], chatMode: Bool = false) async {
        guard !translating, !ids.isEmpty else { return }
        translating = true
        defer { translating = false }
        do {
            let language = locale.identifier
            let result = try await engine.request(chat.request("translate", parameters: [
                "ids": ids, "language": language, "chat": chatMode
            ]), as: [String: String].self)
            translations.merge(result) { _, new in new }
            problem = result.isEmpty ? L("No hay traducción disponible.", "No translation available.") : nil
        } catch {
            problem = error.localizedDescription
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
        let item = PendingMessage(text: text)
        pending.append(item)
        if typed && draft.trimmingCharacters(in: .whitespacesAndNewlines) == text { draft = "" }
        Task {
            defer { pending.removeAll { $0.id == item.id } }
            do {
                var request = chat.request("send", topic: topic)
                request["text"] = text
                _ = try await engine.request(request, as: [String: Bool].self)
                try? await Task.sleep(nanoseconds: 700_000_000)
                await load()
            } catch {
                if typed && draft.isEmpty { draft = text }
                problem = error.localizedDescription
            }
        }
    }
}

/// A message on its way: shown at the end of the chat until the chat has it.
struct PendingMessage: Identifiable {
    let id = UUID()
    let text: String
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
            var delivered = true
            if engine.own {
                var local = request
                local["path"] = file.url.path
                _ = try await engine.request(local, as: [String: Bool].self)
                try? FileManager.default.removeItem(at: file.url)
            } else {
                // The iPhone checks the account and the chat first; the audio goes as a file
                // transfer (too large for a WatchConnectivity message) and its outbox sends it.
                _ = try await Phone.shared.request(chat.request("voice_check", topic: topic), as: [String: Bool].self)
                delivered = try await Phone.shared.transfer(file.url, request: request)
            }
            sent = delivered ? L("Enviado.", "Sent.") : L("En cola", "Queued")
            try? await Task.sleep(nanoseconds: 900_000_000)
            dismiss()
        } catch {
            try? FileManager.default.removeItem(at: file.url)
            problem = error.localizedDescription
        }
    }
}
