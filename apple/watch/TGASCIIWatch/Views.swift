import SwiftUI

struct ChatListView: View {
    let openChat: (ChatItem) -> Void
    @EnvironmentObject var phone: Phone
    @EnvironmentObject var engine: Engine
    @EnvironmentObject var appearance: Appearance
    @State private var chats: [ChatItem] = []
    @State private var problem: String?
    @State private var loading = true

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
                        }
                    }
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
                NavigationLink { SettingsView() } label: { Image(systemName: "gearshape") }
            }
        }
        .task { await engine.refresh(); await load() }
        .refreshable { await load() }
        .onChange(of: phone.reachable) { _, reachable in if reachable && !engine.own { Task { await load() } } }
        .onChange(of: engine.own) { _, _ in
            chats = []
            problem = nil
            Task { await load() }
        }
        .onChange(of: engine.linked) { _, _ in
            guard engine.own else { return }
            chats = []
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
        loading = true
        defer { loading = false }
        do {
            chats = try await engine.request(["op": "chats"], as: [ChatItem].self)
            problem = nil
            await Appearance.shared.refresh()
        } catch {
            problem = error.localizedDescription
        }
    }
}

private struct ChatExportButton: View {
    let chat: ChatItem
    @EnvironmentObject private var engine: Engine
    @State private var waiting = false
    @State private var result: String?

    var body: some View {
        Button {
            guard !waiting else { return }
            waiting = true
            Task {
                defer { waiting = false }
                do {
                    guard let owner = chat.account, !owner.isEmpty else {
                        throw PhoneError.failed(L("Vuelve a abrir la lista de chats.", "Reopen the chat list."))
                    }
                    let own = engine.own
                    if own {
                        let _: [String: String] = try await engine.request(chat.request("export_owner"), as: [String: String].self)
                    }
                    guard engine.own == own else { throw PhoneError.unreachable }
                    let response = try await Phone.shared.request(chat.request("offer_chat_export", parameters: [
                        "mode": own ? "own" : "phone", "request_id": UUID().uuidString
                    ]), as: [String: Bool].self)
                    guard response["accepted"] == true else { throw PhoneError.unreachable }
                    result = L("Confirma la exportación en el iPhone.", "Confirm the export on your iPhone.")
                } catch { result = error.localizedDescription }
            }
        } label: {
            Label(L("Exportar chat completo en iPhone", "Export full chat on iPhone"), systemImage: "square.and.arrow.up")
        }
        .disabled(waiting)
        if let result { Text(result).font(Theme.mono(12)) }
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
            ChatExportButton(chat: chat)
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
            if loading { ProgressView() }
            if let problem { Text(problem) }
            if topics.isEmpty && !loading && problem == nil { Text(L("No hay temas.", "No topics.")) }
            if cursor != nil || problem != nil {
                Button(cursor == nil ? L("Reintentar", "Retry") : L("Más temas", "More topics")) { Task { await load(more: cursor != nil) } }
                    .disabled(loading)
            }
        }
        .navigationTitle(chat.name)
        .task { await load() }
        .refreshable { await load() }
    }

    private func load(more: Bool = false) async {
        guard !loading else { return }
        loading = true
        defer { loading = false }
        var request = chat.request("topics")
        if more, let cursor { request["cursor"] = cursor.request }
        do {
            let page = try await engine.request(request, as: WatchTopicPage.self)
            guard !Task.isCancelled else { return }
            var ids = Set(more ? topics.map(\.id) : [])
            topics = (more ? topics : []) + page.topics.filter { ids.insert($0.id).inserted }
            cursor = page.next_cursor
            problem = nil
        } catch { if !Task.isCancelled { problem = error.localizedDescription } }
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
    @State private var portraits: [Int64: Data] = [:]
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
    private let quick = ["👍", "❤️", "😂", "OK", "¿?"]
    private var isSecret: Bool { chat.kind == "secret" || chat.id < -2_000_000_000_000 }

    var body: some View {
        ScrollViewReader { proxy in
            List {
                if !isSecret { ChatExportButton(chat: chat) }
                if chat.has_link == true && topic == nil { WatchDiscussionLink(chat: chat, openChat: openChat) }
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
                            Button(item) { send(item) }.font(Theme.mono(14))
                        }
                    }
                    .listRowBackground(Color.clear)
                    TextField(L("Mensaje", "Message"), text: $draft)
                        .font(Theme.mono(13))
                        .onSubmit { send(draft) }
                        .id("composer")
                } else { Text(L("Este tema es de solo lectura.", "This topic is read-only.")) }
            }
            .navigationTitle(topic?.title ?? chat.name)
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
            .task {
                await load()
                // After the list has laid out the messages: open at the latest one.
                try? await Task.sleep(nanoseconds: 200_000_000)
                withAnimation(nil) { proxy.scrollTo("composer", anchor: .bottom) }
                // While the chat stays open, new messages appear without leaving it.
                while !Task.isCancelled {
                    try? await Task.sleep(nanoseconds: 15_000_000_000)
                    if Task.isCancelled { break }
                    let newest = messages.last?.id
                    await load(quiet: true)
                    if messages.last?.id != newest {
                        withAnimation { proxy.scrollTo("composer", anchor: .bottom) }
                    }
                }
            }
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
            if let bytes = portraits[uid], let image = UIImage(data: bytes) {
                Image(uiImage: image).resizable().scaledToFill()
            }
        }
        .frame(width: 24, height: 24).clipShape(Circle()).accessibilityHidden(true)
        .task(id: uid) {
            guard uid != 0, requestedPortraits.insert(uid).inserted else { return }
            if let portrait = try? await engine.request(chat.request("avatar", parameters: ["peer": uid]), as: SenderPortrait.self),
               let data = portrait.image { portraits[uid] = data }
        }
    }

    /// The latest page. Older pages already loaded stay above it; a quiet refresh keeps the
    /// current messages when the phone cannot answer for a moment.
    func load(quiet: Bool = false) async {
        if !quiet { problem = nil }
        do {
            let latest = try await engine.request(chat.request("messages", topic: topic), as: [MessageItem].self)
            let oldest = latest.first?.id ?? Int64.max
            messages = messages.filter { $0.id < oldest } + latest
            problem = nil
        } catch {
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
            messages = added + messages
        } catch {
            problem = error.localizedDescription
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

    func send(_ text: String) {
        let text = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, topic?.can_send != false else { return }
        Task {
            do {
                var request = chat.request("send", topic: topic)
                request["text"] = text
                _ = try await engine.request(request, as: [String: Bool].self)
                if draft.trimmingCharacters(in: .whitespacesAndNewlines) == text { draft = "" }
                try? await Task.sleep(nanoseconds: 700_000_000)
                await load()
            } catch {
                problem = error.localizedDescription
            }
        }
    }
}
