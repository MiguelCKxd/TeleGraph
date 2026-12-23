import Foundation
import SwiftUI

struct TGWindowFrame: Hashable {
    var x: CGFloat, y: CGFloat, width: CGFloat, height: CGFloat
    var docked = false, minimized = false

    init(index: Int, size: CGSize, record: JSONValue? = nil) {
        width = CGFloat(record?["w"]?.int ?? 400)
        height = CGFloat(record?["h"]?.int ?? 560)
        x = CGFloat(record?["x"]?.int ?? Int64(max(8, size.width - width - CGFloat(24 + index * 28))))
        y = CGFloat(record?["y"]?.int ?? Int64(70 + 28 * index))
        docked = record?["docked"]?.bool == true
        minimized = record?["minimized"]?.bool == true
    }

    func fitted(in size: CGSize) -> Self {
        var frame = self
        frame.width = min(max(230, width), max(1, size.width))
        frame.height = min(max(200, height), max(1, size.height))
        frame.x = min(max(0, x), max(0, size.width - frame.width))
        frame.y = min(max(0, y), max(0, size.height - (minimized ? 44 : frame.height)))
        return frame
    }

    /// The drag preview, release and VoiceOver all keep the same top-left corner.
    func resized(by delta: CGSize, in size: CGSize) -> Self {
        var next = fitted(in: size)
        next.width = min(size.width - next.x, next.width + delta.width)
        next.height = min(size.height - next.y, next.height + delta.height)
        return next.fitted(in: size)
    }

    func record(_ chat: TGChat) -> JSONValue {
        ["peer": .number(Double(chat.id)), "name": .string(chat.name), "docked": .bool(docked), "minimized": .bool(minimized),
         "x": .number(x.rounded()), "y": .number(y.rounded()), "w": .number(width.rounded()), "h": .number(height.rounded())]
    }
}

/// A composer's server representation, shared with the main chat and with other windows.
private struct TGWindowDraft: Equatable {
    var text = ""
    var reply: Int64?
    var files: [TGAttachment] = []
    var quality = "sd"
    var captionAbove = false
    var formats: [TGDraftFormat] = []
    var custom: [TGDraftEmoji] = []

    init(_ raw: JSONValue? = nil) {
        text = raw?["text"]?.string ?? ""
        reply = raw?["reply"]?.int
        files = TGAttachment.list(raw?["files"])
        quality = raw?["photo_quality"]?.string ?? "sd"
        formats = TGDraftFormat.list(raw?["formats"], text: text)
        custom = TGDraftEmoji.list(raw?["custom"], text: text)
    }

    var keys: JSONValue { .array(files.map { .string($0.key) }) }
    var replyValue: JSONValue { reply.map { .number(Double($0)) } ?? .null }
    var spans: JSONValue { TGDraftFormat.spans(formats, in: text) }
    var emoji: JSONValue { TGDraftEmoji.spans(custom, in: text) }
}

@available(iOS 17.0, *)
@MainActor
final class TGWindowChat: ObservableObject, Identifiable {
    let store: TGStore
    let api: TGClient
    let account: String
    nonisolated let id: Int64
    let system: Bool
    @Published var frame: TGWindowFrame
    @Published private(set) var chat: TGChat
    @Published private(set) var messages: [TGMessage] = []
    @Published private(set) var topics: [TGForumTopic]?
    @Published private(set) var topic: TGForumTopic?
    @Published private(set) var moreTopics: JSONValue?
    @Published private(set) var loading = true
    @Published private(set) var sending = false
    @Published private(set) var failure: String?
    @Published private var draft = TGWindowDraft()
    @Published private(set) var unsupportedDraft = false
    private var protectionRevision = 0
    @Published private(set) var sendBlocked: String?
    private var sendingRevision = 0
    private var saved = TGWindowDraft()
    private var echoes: [TGWindowDraft] = []
    private var writer: Task<Bool, Never>?
    private var debounce: Task<Void, Never>?
    private var ready = false, active = true, registered = false, closing = false
    private var lastRegistration: Task<JSONValue, Error>?
    private var registrationNumber = 0
    private var finishedClose = false
    private var afterClose: [CheckedContinuation<Bool, Never>] = []
    private var generation = 0, chatRevision = 0
    /// Retain only the deltas that race the current snapshot. A full history
    /// event supersedes it, while a single edit or deletion must not discard it.
    private struct OpeningHistory {
        var changed: [Int64: TGMessage] = [:]
        var added = Set<Int64>()
        var deleted = Set<Int64>()
        var readThrough: Int64 = 0

        @MainActor func applying(to rows: [TGMessage]) -> [TGMessage] {
            if changed.isEmpty, deleted.isEmpty, readThrough == 0 { return rows }
            var result = rows.compactMap { row in deleted.contains(row.id) ? nil : changed[row.id] ?? row }
            if !added.isEmpty {
                result = TGConversation.merge(result, added.compactMap { changed[$0] })
            }
            if readThrough > 0 {
                for i in result.indices where result[i].out && result[i].id <= readThrough { result[i].read = true }
            }
            return Array(result.suffix(200))
        }
    }
    private var openingHistory: OpeningHistory?
    private var historyFailure: String?
    private var draftVersion = 0, writeSequence = 0
    private var afterSend: [CheckedContinuation<Void, Never>] = []
    var context: Bool { active && store.account == account && !store.locked && store.stage == .ready }
    var canWrite: Bool {
        context && ready && !loading && !sending && !closing && sendBlocked == nil && (topics == nil || topic?.canSend == true)
    }
    var text: String { draft.text }
    var reply: Int64? { draft.reply }
    var files: [TGAttachment] { draft.files }
    var quality: String { draft.quality }
    var captionAbove: Bool {
        get { draft.captionAbove }
        set { if canWrite { draft.captionAbove = newValue } }
    }
    var canSend: Bool { canWrite && (!text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || !files.isEmpty) }
    private var peer: JSONValue { .number(Double(id)) }
    private var owner: JSONValue { .string(account) }
    private var root: JSONValue? { topic.map { .number(Double($0.id)) } }

    init(store: TGStore, account: String, chat: TGChat, frame: TGWindowFrame, system: Bool = false) {
        self.store = store
        self.api = store.client.bound(to: account)
        self.account = account
        self.id = chat.id
        self.chat = chat
        self.frame = frame
        self.system = system
    }

    /// On teardown, wait for the registration request before unregistering the peer.
    private func register(scene: Bool, read: Bool) async throws -> JSONValue {
        registrationNumber += 1
        let sequence = registrationNumber, previous = lastRegistration
        defer { if sequence == registrationNumber { lastRegistration = nil } }
        let request = Task {
            if let previous { _ = try? await previous.value }
            guard context && !closing else { throw CancellationError() }
            if scene {
                registered = true
                return try await api.open(peer: peer, read: .bool(read), window: true, account: owner)
            }
            return try await api.windowOpen(peer: peer, account: owner, read: .bool(read))
        }
        lastRegistration = request
        return try await request.value
    }

    func open(read: Bool) async {
        guard context else { return }
        generation += 1
        let request = generation, draftAtStart = draftVersion, chatAtStart = chatRevision
        let sendingAtStart = sendingRevision
        openingHistory = OpeningHistory()
        defer { if generation == request { openingHistory = nil } }
        let protectionAtStart = protectionRevision
        loading = !ready
        failure = nil
        do {
            let result: JSONValue
            if system {
                // A scene has its own server registration. Its lifetime must never close a floating chat's.
                result = try await register(scene: true, read: read)
                guard context, generation == request else { return }
                registered = true
            } else {
                result = try await register(scene: false, read: read)
                guard context, generation == request else { return }
                if result["forum"]?.bool == true, !registered {
                    _ = try await register(scene: true, read: false)
                    guard context, generation == request else { return }
                    registered = true
                }
            }
            if sendingAtStart == sendingRevision { adoptSending(result) }
            if chatAtStart == chatRevision, let value = result["chat"], let chat = TGChat(value) { self.chat = chat }
            if result["forum"]?.bool == true || chat.forum {
                chat.forum = true
                if let topic { await choose(topic, refreshing: true) } else { await allTopics() }
                return
            }
            adopt(result, draftAtStart: draftAtStart, protectionAtStart: protectionAtStart)
        } catch { if context, generation == request { fail(error) } }
    }

    private func adopt(_ result: JSONValue, draftAtStart: Int, protectionAtStart: Int) {
        if protectionRevision == protectionAtStart { updateDraftProtection(result["draft"]) }
        if let openingHistory {
            messages = openingHistory.applying(to: TGMessage.list(result["messages"]))
        }
        if draftVersion == draftAtStart, draft == saved, let record = result["draft"], record.object != nil {
            saved = TGWindowDraft(record)
            draft = saved
        }
        ready = result["draft"]?.object != nil
        // Keep history errors arriving between the request and its cached reply.
        if !ready && failure == nil { failure = store.t("Error") }
        loading = false
    }

    private func fail(_ error: Error) { failure = store.failureText(error); loading = false }

    /// [refreshing]: the core said the topics changed; what is on screen stays until the new list replaces it.
    func allTopics(more: Bool = false, refreshing: Bool = false) async {
        guard context, !sending, !more || moreTopics != nil else { return }
        if topic != nil, !(await flush()) { return }
        generation += 1
        let request = generation
        openingHistory = nil
        // 5.1: every «forum_topics» event set this, inserting a spinner and dimming the topics each time.
        if !refreshing { loading = true }
        failure = nil
        do {
            let result = try await api.forumTopics(peer: peer, cursor: more ? moreTopics : nil, account: owner, openView: .bool(!more), windowPeer: peer)
            guard context, generation == request else { return }
            let rows = TGForumTopic.list(result["topics"])
            let existing = more ? topics ?? [] : []
            let ids = Set(existing.map(\.id))
            topics = existing + rows.filter { !ids.contains($0.id) }
            moreTopics = result["next_cursor"].flatMap { $0 == .null ? nil : $0 }
            topic = nil; ready = false; messages = []; draft = TGWindowDraft(); saved = draft; echoes = []
            updateDraftProtection(nil)
            loading = false
        } catch { if context, generation == request { fail(error) } }
    }

    func choose(_ next: TGForumTopic, refreshing: Bool = false) async {
        guard context, !sending else { return }
        if let topic, !refreshing, topic.id != next.id, !(await flush()) { return }
        generation += 1
        let request = generation
        let draftAtStart = draftVersion
        openingHistory = OpeningHistory()
        defer { if generation == request { openingHistory = nil } }
        let protectionAtStart = protectionRevision
        // 5.1: only a topic being opened shows the spinner, not a refresh of the one on screen (see allTopics).
        if !refreshing { loading = true }
        failure = nil
        do {
            let page = try await api.forumOpen(peer: peer, topicId: .number(Double(next.id)), account: owner, windowPeer: peer)
            guard context, generation == request else { return }
            let switched = topic?.id != next.id
            if switched {
                draft = TGWindowDraft(); saved = draft; messages = []; echoes = []
                // Events collected before switching belong to the previous topic.
                openingHistory = OpeningHistory()
            }
            topic = TGForumTopic(page["topic"]) ?? next
            adopt(page, draftAtStart: switched ? draftVersion : draftAtStart,
                  protectionAtStart: switched ? protectionRevision : protectionAtStart)
        } catch { if context, generation == request { fail(error) } }
    }

    /// Read a single confirmed target within this window's registration.
    /// Never replace the primary conversation's history with its context.
    var mentionCount: Int { topic?.mentions ?? chat.mentions }

    func readMention(_ action: String, exposed: Int64? = nil) async -> TGMessage? {
        guard context, !loading, !closing, topics == nil || topic != nil else { return nil }
        let query = generation
        do {
            let result = try await api.mentions(account: owner, peer: peer, action: .string(action),
                                                ids: exposed.map { .array([.number(Double($0))]) },
                                                topicId: root, windowPeer: peer, includeMessage: .bool(action == "next"))
            guard context, generation == query, !Task.isCancelled,
                  let count = result["count"]?.int, count >= 0 else { return nil }
            if topic != nil { topic?.mentions = Int(count) }
            else { chat.mentions = Int(count) }
            guard action == "next", count > 0 else { return nil }
            guard let item = TGMessage(result["message"]), item.id == result["id"]?.int else {
                failure = store.t("Sin resultados.")
                return nil
            }
            return item
        } catch {
            if context, generation == query, !Task.isCancelled { failure = store.failureText(error) }
            return nil
        }
    }

    func patch(_ data: JSONValue) {
        guard context, let next = TGChat(data), next.id == id else { return }
        chatRevision &+= 1
        chat = next
    }

    /// Recheck the live row when the menu command runs, including protection
    /// changes since the menu opened. A calendar result may be outside the page.
    func copyText(for message: TGMessage, outsidePage: Bool) -> String? {
        guard context, !loading, !chat.protected, !message.protected, !message.body.isEmpty else { return nil }
        guard let live = messages.first(where: { $0.id == message.id }) else {
            return outsidePage ? message.body : nil
        }
        guard !live.protected, live.body == message.body else { return nil }
        return live.body
    }

    func thumbnail(for message: TGMessage) -> URL {
        var query = ["peer": String(id), "id": String(message.id), "thumb": "1"]
        if let time = message.editedAt, let version = Int64(exactly: time.rounded(.towardZero)) {
            query["v"] = String(version)
        }
        return api.resource("/media", query)
    }

    func edit(_ value: String) {
        guard canWrite, value != text else { return }
        draft.custom = TGDraftEmoji.follow(draft.custom, from: text, to: value)
        draft.formats = TGDraftFormat.follow(draft.formats, text: value)
        draft.text = value
        edited()
    }

    func reply(to message: Int64?) {
        guard canWrite else { return }
        draft.reply = message
        edited()
    }

    func quality(_ value: String) {
        guard canWrite else { return }
        draft.quality = value
        edited()
    }

    private func edited() {
        draftVersion += 1
        debounce?.cancel()
        debounce = Task { [weak self] in
            do { try await Task.sleep(for: .milliseconds(260)) } catch { return }
            _ = await self?.flush()
        }
    }

    /// Serialize saves and sends. A delayed save must never resurrect a draft after it was sent.
    @discardableResult
    func flush() async -> Bool {
        // A scene can lose focus after the draft-clear event but before the
        // send response. Only the sender may write during that interval.
        guard !sending else { return false }
        return await writeDraft()
    }

    private func writeDraft() async -> Bool {
        guard ready, draft != saved || writer != nil else { return true }
        writeSequence += 1
        let previous = writer, value = draft, thread = root, sequence = writeSequence
        let task = Task { @MainActor in
            _ = await previous?.value
            guard value != saved else { return true }
            guard store.account == account, thread == root else { return false }
            echoes.append(value)
            if echoes.count > 16 { echoes.removeFirst() }
            do {
                _ = try await api.draft(peer: peer, account: owner, text: .string(value.text), formats: value.spans,
                    custom: value.emoji, reply: value.replyValue, files: value.keys, threadRoot: thread,
                    windowPeer: registered ? peer : nil, photoQuality: .string(value.quality))
                if thread == root { saved = value }
                return true
            } catch {
                if let i = echoes.firstIndex(of: value) { echoes.remove(at: i) }
                if context { failure = store.failureText(error) }
                return false
            }
        }
        writer = task
        let ok = await task.value
        if sequence == writeSequence { writer = nil }
        return ok
    }

    func send() async {
        guard canSend else { return }
        sending = true
        defer {
            sending = false
            let waiting = afterSend
            afterSend.removeAll()
            for continuation in waiting { continuation.resume() }
        }
        debounce?.cancel()
        // The header can revoke permission while the draft is being saved.
        guard await writeDraft(), context, sendBlocked == nil else { return }
        let value = draft
        do {
            let result: JSONValue
            let above = value.captionAbove && value.quality != "original" && !value.files.isEmpty && value.files.allSatisfy(\.captionMedia)
            if let topic {
                guard topic.canSend else { return }
                let destination = JSONValue.number(Double(topic.id))
                if value.files.isEmpty {
                    result = try await api.send(peer: peer, text: .string(value.text), replyTo: value.replyValue, spans: value.spans,
                                               custom: value.emoji, account: owner, threadRoot: destination, topicId: destination)
                } else {
                    result = try await api.sendFiles(peer: peer, keys: value.keys, caption: .string(value.text), replyTo: value.replyValue,
                                                    account: owner, threadRoot: destination, spans: value.spans, custom: value.emoji,
                                                    topicId: destination, photoQuality: .string(value.quality), captionAbove: above ? true : nil)
                }
            } else {
                result = try await api.windowSend(peer: peer, account: owner, text: .string(value.text), keys: value.keys,
                                                 replyTo: value.replyValue, spans: value.spans, custom: value.emoji,
                                                 photoQuality: .string(value.quality), captionAbove: above ? true : nil)
            }
            // Forced teardown waits for send before its last flush. Clear this
            // model's accepted draft even if the scene has already detached.
            if result["forum"]?.bool == true {
                guard context else { return }
                ready = false; sending = false
                if let value = result["chat"], let found = TGChat(value) { chat = found }
                chat.forum = true
                if registered { await allTopics() } else { await open(read: true) }
            } else {
                draftVersion += 1; saved = TGWindowDraft(); draft = saved; failure = nil
            }
        } catch { if context { failure = store.failureText(error) } }
    }

    private func updateDraftProtection(_ record: JSONValue?) {
        let localOnly = record?["unsupported"]?.bool == true
        if unsupportedDraft != localOnly { unsupportedDraft = localOnly }
    }

    private func adoptSending(_ data: JSONValue) {
        guard let allowed = data["can_send"]?.bool else { return }
        sendingRevision &+= 1
        let reason: String? = allowed ? nil : (data["send_restriction"]?.string ?? "")
        if reason != sendBlocked { sendBlocked = reason }
    }

    func receive(_ event: TGEvent) {
        guard context, event.account == nil || event.account == account, event.data["peer"]?.int == id else { return }
        let data = event.data
        switch event.type {
        case "header":
            adoptSending(data)
        case "draft":
            guard data["thread_root"]?.int == topic?.id, data["account"]?.string == nil || data["account"]?.string == account,
                  let record = data["record"], record.object != nil else { return }
            protectionRevision &+= 1
            updateDraftProtection(record)
            guard record["text"]?.string != nil else { return }
            let value = TGWindowDraft(record)
            if let i = echoes.firstIndex(of: value) { echoes.remove(at: i); return }
            draftVersion += 1
            if !sending, draft == saved { draft = value }
            saved = value
        case "history" where topics == nil:
            if let historyFailure, failure == historyFailure { failure = nil }
            historyFailure = nil
            messages = TGMessage.list(data["messages"])
            openingHistory = nil
        case "message", "edit":
            guard let msg = TGMessage(data["message"]), topics == nil || topic != nil && msg.topicID == topic?.id else { return }
            if event.type == "message" {
                openingHistory?.deleted.remove(msg.id)
                openingHistory?.added.insert(msg.id)
            }
            openingHistory?.changed[msg.id] = msg
            if event.type == "edit" && !messages.contains(where: { $0.id == msg.id }) { return }
            messages = Array(TGConversation.merge(messages, [msg]).suffix(200))
        case "delete":
            let gone = Set(data["ids"]?.array?.compactMap(\.int) ?? [])
            if openingHistory != nil {
                openingHistory?.deleted.formUnion(gone)
                openingHistory?.added.subtract(gone)
                for id in gone { openingHistory?.changed.removeValue(forKey: id) }
            }
            messages.removeAll { gone.contains($0.id) }
            if let reply = draft.reply, gone.contains(reply) { self.reply(to: nil) }
        case "read":
            let last = data["max_id"]?.int ?? 0
            if last > (openingHistory?.readThrough ?? 0) { openingHistory?.readThrough = last }
            for i in messages.indices where messages[i].out && messages[i].id <= last { messages[i].read = true }
        case "history_error":
            historyFailure = data["error"]?.string
            failure = historyFailure
        case "forum_topics" where topics != nil:
            if let topic { Task { await choose(topic, refreshing: true) } }
            else { Task { await allTopics(refreshing: true) } }
        default: break
        }
    }

    func close(force: Bool = false) async -> Bool {
        if finishedClose { return true }
        if closing { return await withCheckedContinuation { afterClose.append($0) } }
        guard !sending || force else { return false }
        closing = true
        defer {
            closing = false
            let waiting = afterClose
            afterClose.removeAll()
            for continuation in waiting { continuation.resume(returning: finishedClose) }
        }
        if sending { await withCheckedContinuation { afterSend.append($0) } }
        debounce?.cancel()
        if !(await flush()) && !force { return false }
        active = false; generation += 1
        if let lastRegistration { _ = try? await lastRegistration.value }
        if registered { _ = try? await api.close(peer: peer, window: true, account: owner) }
        if !system { _ = try? await api.windowClose(peer: peer, account: owner) }
        finishedClose = true
        return true
    }

    private(set) var cleanup: Task<Void, Never>?
    func detach() {
        active = false; generation += 1
        cleanup = Task { _ = await close(force: true) }
    }
}

@available(iOS 17.0, *)
@MainActor
final class TGWindows: ObservableObject {
    unowned let store: TGStore
    @Published private(set) var items: [TGWindowChat] = []
    @Published private(set) var layout = "auto" { didSet { updateWide() } }
    @Published var listing = false
    /// 5.1.1: the size is not published, only what it decides (`wide`: one or two columns). The width changes on every
    /// frame of a window's resize on a Mac (and of Stage Manager or Split View on an iPad), and publishing it redrew
    /// the whole home, every row of the list included, on each of those frames. The size places new chat windows,
    /// so it is read when one opens.
    private(set) var viewportWidth: CGFloat = 380
    private var viewportHeight: CGFloat = 600
    var viewport: CGSize { CGSize(width: viewportWidth, height: viewportHeight) }
    /// Phase 4a: the list's width beside the chat (`side_width`): 0 by default, 1 hidden, else points.
    @Published private(set) var sideWidth: Double = 0
    private var restored: String?
    private var opening = Set<Int64>()
    private var persistence: Task<Void, Never>?
    private var sidePersistence: Task<Void, Never>?
    private var retiring: [Int64: Task<Void, Never>] = [:]
    init(store: TGStore) { self.store = store }

    /// How much the text grows (Dynamic Type). The web's px grow with the browser's zoom, which also narrows
    /// the window it measures: its widths (WIDE(), the list's beside the chat) grow with the text here.
    @Published private(set) var textScale: CGFloat = 1 { didSet { updateWide() } }

    /// Two columns (docked windows beside the home): changes only when the window crosses the width that decides it.
    @Published private(set) var wide = false

    private func updateWide() {
        let next = layout != "single" && viewportWidth / textScale >= (layout == "double" ? 560 : 760)
        if next != wide { wide = next }
    }

    func measure(_ size: CGSize) {
        guard size.width > 0, size.height > 0 else { return }
        viewportHeight = size.height
        if size.width != viewportWidth {
            viewportWidth = size.width
            updateWide()
        }
    }

    func measure(text size: DynamicTypeSize) {
        let traits = UITraitCollection(preferredContentSizeCategory: UIContentSizeCategory(size))
        let scale = max(1, UIFontMetrics(forTextStyle: .body).scaledValue(for: 17, compatibleWith: traits) / 17)
        if scale != textScale { textScale = scale }
    }

    /// «Vista» changed in Settings (api_appearance sends no event): docking and the list beside the chat
    /// follow it at once, and «Restablecer tamaños de paneles» puts the divider back.
    func adopt(_ look: JSONValue) {
        if let value = look["layout"]?.string, !value.isEmpty, value != layout { layout = value }
        if let value = look["side_width"]?.double, value != sideWidth { sideWidth = value }
    }

    /// Phase 4a: the divider was dragged (resizePanes): its place, for this account.
    func saveSide(width value: Double) {
        guard let owner = store.account, store.client.windowAccount == nil, !store.locked else { return }
        sideWidth = value
        let api = store.client.bound(to: owner), previous = sidePersistence
        // A retry of an older width must never land after a newer drag.
        sidePersistence = Task { [weak store] in
            await previous?.value
            guard store?.account == owner, store?.locked == false else { return }
            do { _ = try await api.appearance(values: ["side_width": .number(value)], account: .string(owner)) }
            catch {
                guard let store, store.account == owner, !store.locked else { return }
                store.toast = store.failureText(error)
            }
        }
    }

    func follow(_ appearance: JSONValue? = nil, reconnect: Bool = false) {
        let owner = !store.locked && store.stage == .ready ? store.account : nil
        if let restored, owner != restored { reset() }
        guard let owner, let appearance, appearance.object != nil else { return }
        if store.client.windowAccount != nil {
            if reconnect { for item in items { Task { await item.open(read: false) } } }
            return
        }
        layout = appearance["layout"]?.string ?? "auto"
        sideWidth = appearance["side_width"]?.double ?? 0
        if restored == owner {
            if reconnect { for item in items { Task { await item.open(read: false) } } }
            return
        }
        restored = owner
        for record in (appearance["windows"]?.array ?? []).prefix(8) {
            guard record["account"]?.string == owner, let peer = record["peer"]?.int,
                  !items.contains(where: { $0.id == peer }) else { continue }
            let chat = store.chats.chat(peer) ?? TGChat(id: peer, name: record["name"]?.string ?? String(peer))
            attach(chat, account: owner, frame: TGWindowFrame(index: items.count, size: viewport, record: record), read: false)
        }
    }

    private func attach(_ chat: TGChat, account: String, frame: TGWindowFrame, read: Bool, system: Bool = false) {
        let item = TGWindowChat(store: store, account: account, chat: chat, frame: frame, system: system)
        items.append(item)
        let previous = retiring.removeValue(forKey: chat.id)
        Task { await previous?.value; if item.context { await item.open(read: read) } }
    }

    func open(_ chat: TGChat) async {
        guard store.stage == .ready, !store.locked, let owner = store.account, opening.insert(chat.id).inserted else { return }
        let revision = store.revision
        // 5.1: kept when the session changed meanwhile (a reconnect), the chat stayed «opening» for good and its
        // floating window never opened again.
        defer { opening.remove(chat.id) }
        if let existing = items.first(where: { $0.id == chat.id }) {
            bringForward(existing)
            existing.frame.minimized = false
            persist()
            return
        }
        if let response = try? await store.client.bound(to: owner).systemWindow(peer: .number(Double(chat.id)), account: .string(owner)),
           response["opened"]?.bool == true { return }
        guard store.revision == revision, store.account == owner, !store.locked else { return }
        guard items.count < 8 else { listing = true; return }
        restored = owner
        attach(chat, account: owner, frame: TGWindowFrame(index: items.count, size: viewport).fitted(in: viewport), read: true)
        persist()
    }

    func openScene(peer: Int64, account: String) {
        guard store.client.windowAccount == account, store.account == account, store.stage == .ready, !store.locked else { return }
        guard items.first?.id != peer else { return }
        restored = account
        attach(store.chats.chat(peer) ?? TGChat(id: peer, name: String(peer)), account: account,
               frame: TGWindowFrame(index: 0, size: viewport), read: true, system: true)
    }

    func bringForward(_ item: TGWindowChat) {
        guard let index = items.firstIndex(where: { $0 === item }), index != items.count - 1 else { return }
        items.remove(at: index)
        items.append(item)
    }

    func change(_ item: TGWindowChat, _ frame: TGWindowFrame) {
        guard item.context else { return }
        item.frame = frame
        objectWillChange.send()
        persist()
    }

    func restore(_ item: TGWindowChat) {
        listing = false
        bringForward(item)
        var frame = item.frame
        frame.minimized = false
        change(item, frame)
    }

    func close(_ item: TGWindowChat) async {
        guard items.contains(where: { $0 === item }), await item.close() else { return }
        items.removeAll { $0 === item }
        persist()
    }

    private func persist() {
        guard let owner = store.account, store.client.windowAccount == nil, !store.locked, restored == owner else { return }
        let records = JSONValue.array(items.map { $0.frame.record($0.chat) })
        let api = store.client.bound(to: owner), previous = persistence
        // 5.1: held weakly, as in saveSide: the chain of saves can outlive the unowned store.
        persistence = Task { [weak store] in
            await previous?.value
            do { _ = try await api.appearance(values: ["windows": records], account: .string(owner)) }
            catch {
                guard let store, store.account == owner, !store.locked else { return }
                store.toast = store.failureText(error)
            }
        }
    }

    func receive(_ event: TGEvent) {
        if event.type == "appearance", event.account == nil || event.account == store.account {
            if let value = event.data["layout"]?.string { layout = value }
            if let value = event.data["side_width"]?.double { sideWidth = value }
        }
        if event.type == "chat_patch" || event.type == "chat" {
            guard event.account == nil || event.account == store.account, let peer = event.data["id"]?.int else { return }
            items.first(where: { $0.id == peer })?.patch(event.data)
            return
        }
        guard let peer = event.data["peer"]?.int else { return }
        items.first(where: { $0.id == peer })?.receive(event)
    }

    func flushDrafts() async { for item in items { _ = await item.flush() } }

    func closeScene() async {
        guard store.client.windowAccount != nil else { return }
        reset()
        let pending = Array(retiring.values)
        for task in pending { await task.value }
    }

    func reset() {
        for item in items {
            item.detach()
            retiring[item.id] = item.cleanup
        }
        items.removeAll()
        restored = nil; listing = false; opening.removeAll()
    }
}
