// 4.0 phase 2a: the chat list of the native interface on iOS, fed by `chats`, `folders`, `archived`
// and the `chats` / `chat` / `chat_patch` / `typing` events, as app.js's EVENTS and drawChatList() do
// (and native/android/App/TGChats.kt on Android). The screens read it; only it calls the core.
import Combine
import Foundation
import SwiftUI

/// Telegram identifiers are decimal strings, including those too large for JSON doubles.
public struct TGEmojiStatus: Hashable, Sendable {
    let id: String
    let until: Double?

    init?(_ value: JSONValue?, event: Bool = false) {
        guard let id = value?[event ? "status" : "emoji_status"]?.string,
              let number = Int64(id), number > 0 else { return nil }
        self.id = id
        until = value?[event ? "until" : "emoji_status_until"]?.double
    }
}

/// A peer's name/reply accent and profile background are two independent Telegram palettes.
/// Documents travel as decimal strings. They cannot be round-tripped through a JSON double.
public struct TGPeerStyle: Hashable, Sendable {
    public var color: Int?
    public var icon: String?
    public var profileColor: Int?
    public var profileIcon: String?
    public var light: [String] = []
    public var dark: [String] = []
    public var profileLight: [String] = []
    public var profileDark: [String] = []

    var isEmpty: Bool {
        color == nil && icon == nil && profileColor == nil && profileIcon == nil
            && light.isEmpty && dark.isEmpty && profileLight.isEmpty && profileDark.isEmpty
    }
}

extension TGPeerStyle {
    init(_ value: JSONValue?) {
        func id(_ key: String) -> Int? {
            guard let n = value?[key]?.double, n >= 0 else { return nil }
            return Int(exactly: n)
        }
        func document(_ key: String) -> String? {
            guard let text = value?[key]?.string, let number = Int64(text), number > 0 else { return nil }
            return text
        }
        func colors(_ key: String) -> [String] {
            value?[key]?.array?.prefix(3).compactMap(\.string).filter {
                $0.count == 7 && $0.first == "#" && $0.dropFirst().allSatisfy(\.isHexDigit)
            } ?? []
        }
        self.init(color: id("color"), icon: document("icon"), profileColor: id("profile_color"),
                  profileIcon: document("profile_icon"), light: colors("light"), dark: colors("dark"),
                  profileLight: colors("profile_light"), profileDark: colors("profile_dark"))
    }
}

/// Palettes received after the first page apply in place, without reopening the conversation.
struct TGPeerPalette {
    private var names: [Int: TGPeerStyle] = [:]
    private var profiles: [Int: TGPeerStyle] = [:]

    init(_ value: JSONValue? = nil) {
        for entry in value?["styles"]?.array ?? [] {
            let style = TGPeerStyle(entry)
            if let id = style.color { names[id] = style }
        }
        for entry in value?["profiles"]?.array ?? [] {
            let style = TGPeerStyle(entry)
            if let id = style.profileColor { profiles[id] = style }
        }
    }

    func apply(_ original: TGPeerStyle) -> TGPeerStyle {
        var style = original
        if let id = style.color, let name = names[id] {
            style.light = name.light
            style.dark = name.dark
        }
        if let id = style.profileColor, let profile = profiles[id] {
            style.profileLight = profile.profileLight
            style.profileDark = profile.profileDark
        }
        return style
    }

    func apply(_ original: TGChat) -> TGChat {
        var chat = original
        chat.peerStyle = apply(original.peerStyle)
        return chat
    }
}

/// One row of the list: the fields of `Core.chat_json` the native screens show.
public struct TGChat: Identifiable, Hashable, Sendable {
    public var id: Int64
    public var name: String
    public var unread = 0
    public var pinned = false
    public var kind = ""
    public var muted = false
    public var archived = false
    public var forum = false
    public var color: Int?
    public var peerStyle = TGPeerStyle()
    public var photo: String?
    public var online = false
    /// 4.3: Telegram offers «Send when online» here: a person offline whose last seen shows (not a bot, not you).
    public var sendWhenOnline = false
    public var unreadMark = false
    public var emojiStatus: TGEmojiStatus?
    public var nameEmoji: [TGDraftEmoji] = []
    public var draftEmoji: [TGDraftEmoji] = []
    public var previewEmoji: [TGDraftEmoji] = []
    public var preview = ""
    public var out = false
    /// Seconds since 1970 of the last message, or nil.
    public var date: Double?
    /// pending, failed, sent, read or "" (the ticks of the last own message).
    public var status = ""
    public var isSelf = false
    public var draft = ""
    /// The folder whose pins this row follows (folder tab without local pins), else nil.
    public var pinFolder: Int64?
    /// «Eliminar» and «Eliminar para todos» on received messages (app.js deleteChoices).
    public var deleteLocal = true
    public var deleteReceived = false
    /// Phase 3j: a channel with a discussion group, or a group with a channel (app.js «Debate vinculado»).
    public var hasLink = false

    public var hasUnread: Bool { unread > 0 || unreadMark }

    /// The first letter of the first and the last word, as app.js's initials().
    public var initials: String {
        let words = name.split(whereSeparator: \.isWhitespace)
        let text = (words.first?.first.map(String.init) ?? "") + (words.count > 1 ? words.last!.first.map(String.init) ?? "" : "")
        return text.isEmpty ? "?" : text.uppercased()
    }

    /// Which of the seven avatar gradients (TGChat.palette), as app.js's avatarBackground().
    public var paletteIndex: Int {
        if let color, TGChat.palette.indices.contains(color) { return color }
        let raw = id <= -1_000_000_000_000 ? -id - 1_000_000_000_000 : abs(id)
        return Int(raw % Int64(TGChat.palette.count))
    }

    public static let palette: [(String, String)] = [
        ("#ff845e", "#d45246"), ("#febb5b", "#f68136"), ("#b694f9", "#6c61df"), ("#9ad164", "#46ba43"),
        ("#5bcbe3", "#359ad4"), ("#5caffa", "#408acf"), ("#ff8aac", "#d95574"),
    ]

    public init(id: Int64, name: String, isSelf: Bool = false) {
        self.id = id
        self.name = name
        self.isSelf = isSelf
    }

    init?(_ value: JSONValue?) {
        guard let value, let id = value["id"]?.int else { return nil }
        self.id = id
        name = value["name"]?.string ?? ""
        unread = Int(value["unread"]?.int ?? 0)
        pinned = value["pinned"]?.bool ?? false
        kind = value["kind"]?.string ?? ""
        muted = value["muted"]?.bool ?? false
        archived = value["archived"]?.bool ?? false
        forum = value["forum"]?.bool ?? false
        color = value["color"]?.int.map { Int($0) }
        peerStyle = TGPeerStyle(value["peer_style"])
        photo = value["photo"]?.string
        online = value["online"]?.bool ?? false
        sendWhenOnline = value["send_when_online"]?.bool ?? false
        unreadMark = value["unread_mark"]?.bool ?? false
        preview = value["preview"]?.string ?? ""
        emojiStatus = TGEmojiStatus(value)
        nameEmoji = TGDraftEmoji.placed(value["name_emojis"], in: name)
        previewEmoji = TGDraftEmoji.placed(value["emojis"], in: preview)
        out = value["out"]?.bool ?? false
        date = value["date"]?.double
        status = value["status"]?.string ?? ""
        isSelf = value["self"]?.bool ?? false
        draft = value["draft"]?.string ?? ""
        draftEmoji = TGDraftEmoji.placed(value["draft_emojis"], in: draft)
        deleteLocal = value["delete_local"]?.bool ?? true
        deleteReceived = value["delete_received"]?.bool ?? false
        hasLink = value["has_link"]?.bool ?? false
    }

    static func list(_ value: JSONValue?) -> [TGChat] { value?.array?.compactMap { TGChat($0) } ?? [] }
}

/// A Telegram folder: the chats it shows and its own pinned order.
public struct TGFolder: Identifiable, Hashable, Sendable {
    public let id: Int64
    public let title: String
    public let chats: Set<Int64>
    public var pins: [Int64]
    /// The custom emoji in the title, drawn with their own design.
    public var emoji: [TGDraftEmoji] = []
    /// 4.0.1: the folder's tag colour, 0-6 (Telegram's peer colours), or nil when it has none.
    public var color: Int? = nil
    /// 4.0.2: «No colour» chosen in Telegram (-1): the folder shows no tag in the list.
    public var hidesTag = false
    /// 4.2: the folder's icon (Telegram's emoticon) and whether it is a shared folder (a chat folder link).
    public var icon = ""
    public var shared = false

    /// 4.0.1: the tag colours (red, orange, violet, green, cyan, blue, pink), as Telegram draws folder tags.
    public static let tagColors: [UInt32] = [0xE15052, 0xE0802B, 0xA05FF3, 0x27A910, 0x27ACCE, 0x3391D4, 0xDD4371]

    /// The tag's short name: the title without its emoji, cut to a few letters.
    public var tag: String {
        let name = title.unicodeScalars.filter { !$0.properties.isEmojiPresentation && $0.value != 0xFE0F }
        let text = String(String.UnicodeScalarView(name)).trimmingCharacters(in: .whitespaces)
        return text.count > 12 ? String(text.prefix(11)) + "…" : text
    }

    static func list(_ value: JSONValue?) -> [TGFolder] {
        value?.array?.compactMap { item in
            guard let id = item["id"]?.int else { return nil }
            return TGFolder(id: id, title: item["title"]?.string ?? "",
                            chats: Set(item["chats"]?.array?.compactMap(\.int) ?? []),
                            pins: item["pins"]?.array?.compactMap(\.int) ?? [],
                            emoji: TGDraftEmoji.placed(item["emojis"], in: item["title"]?.string ?? ""),
                            color: tagColor(id: id, raw: item["color"]?.int.map(Int.init)),
                            hidesTag: item["color"]?.int == -1, icon: item["icon"]?.string ?? "",
                            shared: item["shared"]?.bool ?? false)
        } ?? []
    }

    /// 4.2: only a colour chosen in Telegram is used; a folder without one (unset, as Telegram leaves it without
    /// Premium) has none here either and its tag is drawn in the theme's grey (Miguel: «se muestren con un gris»).
    static func tagColor(id: Int64, raw: Int?) -> Int? {
        guard let raw, (0..<tagColors.count).contains(raw) else { return nil }
        return raw
    }
}

/// A message found by the global search.
public struct TGFoundMessage: Identifiable, Hashable, Sendable {
    public let peer: Int64
    public let name: String
    public let text: String
    public let date: Double?
    public let emoji: [TGDraftEmoji]
    public let index: Int
    public var id: String { "\(peer)-\(index)" }
}

public struct TGSearchResults: Hashable, Sendable {
    public let query: String
    public let chats: [TGChat]
    public let messages: [TGFoundMessage]
}

/// A list operation is bound to the unlocked account and revision in which it was opened.
struct TGChatActionRequest: Identifiable {
    enum Kind {
        case selection(visible: [Int64])
        case folders
        case television(TGChat, TGForumTopic?)
    }
    let id = UUID()
    let kind: Kind
    let account: String
    let revision: Int
    let peers: [Int64]
}

@available(iOS 17.0, *)
@MainActor
public final class TGChatList: ObservableObject {
    unowned let store: TGStore

    /// The account these chats belong to; nil when nothing is loaded.
    @Published public private(set) var account: String?
    @Published public private(set) var chats: [TGChat] = [] { didSet { rowsRevision &+= 1 } }
    @Published public private(set) var loaded = false
    /// The archive, once opened (nil: not loaded).
    @Published public private(set) var archived: [TGChat]? { didSet { rowsRevision &+= 1 } }
    @Published public private(set) var folders: [TGFolder] = [] { didSet { rowsRevision &+= 1 } }
    /// The folder tab chosen (nil: all chats).
    @Published public var folder: Int64? { didSet { rowsRevision &+= 1 } }
    /// The peers where someone is typing. 5.0: published only when it starts or stops; each new event only
    /// moves the deadline, which no screen reads, so a busy group no longer redraws the list several times a second.
    @Published public private(set) var typing = Set<Int64>()
    /// Peer → until when someone is typing there.
    private var typingUntil: [Int64: Date] = [:]
    /// 4.0.1: peer → what is being done there (chat_activity.py's codes: typing, voice, photo…).
    @Published public private(set) var actions: [Int64: String] = [:]
    @Published public private(set) var query = "" { didSet { rowsRevision &+= 1 } }
    /// Telegram's answer for `query` (2 letters or more), nil while it is on its way.
    @Published public private(set) var global: TGSearchResults?
    @Published public private(set) var searching = false
    @Published public private(set) var localPins = false { didSet { rowsRevision &+= 1 } }

    @Published var selection = Set<Int64>()
    @Published var actionSheet: TGChatActionRequest?

    private var loading: Task<Void, Never>?
    private var searchTask: Task<Void, Never>?
    private var foldersAt = Date.distantPast

    init(store: TGStore) {
        self.store = store
    }

    private var api: TGClient { store.client }

    /// The account whose list should be shown now, or nil (signed out, locked, not ready).
    private var wanted: String? { store.home ? store.account : nil }
    /// 5.0: the list came from the saved chats while the core connected: asked again once it is ready.
    private var provisional = false

    private func current(_ account: String) -> Bool { wanted == account && self.account == account }

    /// Follows the store: loads the list of a new account, forgets it when locked or signed out.
    func follow() {
        let pins = store.settings["local_pins"]?.bool ?? false
        if localPins != pins { localPins = pins }
        guard let account = wanted else {
            if self.account != nil { clear() }
            return
        }
        if self.account == account, loaded || loading != nil {
            guard provisional, store.stage == .ready else { return }
            provisional = false
            loading?.cancel()
            loading = Task { [weak self] in
                await self?.load(account)
                self?.loading = nil
            }
            return
        }
        clear()
        self.account = account
        provisional = store.stage != .ready
        loading = Task { [weak self] in
            await self?.load(account)
            self?.loading = nil
        }
    }

    func clear() {
        loading?.cancel()
        loading = nil
        provisional = false
        searchTask?.cancel()
        selection = []
        actionSheet = nil
        account = nil
        chats = []
        loaded = false
        archived = nil
        folders = []
        folder = nil
        typing = []
        typingUntil = [:]
        actions = [:]
        query = ""
        global = nil
        searching = false
    }

    func applyPeerPalette(_ palette: TGPeerPalette) {
        chats = chats.map(palette.apply)
        archived = archived?.map(palette.apply)
    }

    private func load(_ account: String) async {
        // 5.0: the folders the core already keeps come in the same update as the chats, so the folder bar is
        // there with the first rows instead of appearing after them and pushing them down. Telegram's copy follows.
        async let kept = try? api.folders(refresh: .bool(false), account: .string(account))
        let rows = try? await api.chats()
        let known = await kept
        guard current(account) else { return }
        if let rows, rows.array != nil {
            chats = TGChat.list(rows).map(store.peerPalette.apply)
            loaded = true
        }
        if folders.isEmpty, let known, known.array != nil { adoptFolders(TGFolder.list(known)) }
        await refreshFolders(account, refresh: true)
    }

    private func refreshFolders(_ account: String, refresh: Bool) async {
        foldersAt = Date()
        guard let value = try? await api.folders(refresh: .bool(refresh), account: .string(account)), current(account),
              value.array != nil else { return }
        adoptFolders(TGFolder.list(value))
    }

    private func adoptFolders(_ list: [TGFolder]) {
        if list != folders { folders = list }
        if let folder, !folders.contains(where: { $0.id == folder }) { self.folder = nil }
    }

    /// Pull to refresh: the list and the folders again.
    public func refresh() async {
        guard let account else { return }
        await load(account)
    }

    public func loadArchived() async {
        guard let account else { return }
        if let rows = try? await api.archived(), current(account), rows.array != nil { archived = TGChat.list(rows).map(store.peerPalette.apply) }
    }

    public func closeArchive() { archived = nil }

    /// The list's events. True when the event was one of them.
    @discardableResult
    func receive(_ event: TGEvent) -> Bool {
        guard ["chats", "chat", "chat_patch", "typing", "emoji_status", "folders"].contains(event.type) else { return false }
        guard let account, event.account == nil || event.account == account else { return true }
        switch event.type {
        case "folders":
            // 4.2: folders made, changed, deleted or reordered in another Telegram app, in Telegram's order.
            adoptFolders(event.data)
        case "chats":
            guard event.data.array != nil else { return true }
            chats = TGChat.list(event.data).map(store.peerPalette.apply)
            loaded = true
            if archived != nil { Task { await loadArchived() } }
            if !folders.isEmpty, Date().timeIntervalSince(foldersAt) > 4 {
                Task { await refreshFolders(account, refresh: false) }
            }
        case "emoji_status":
            guard let peer = event.data["peer"]?.int else { return true }
            let status = TGEmojiStatus(event.data, event: true)
            if let index = chats.firstIndex(where: { $0.id == peer }) { chats[index].emojiStatus = status }
            if let index = archived?.firstIndex(where: { $0.id == peer }) { archived?[index].emojiStatus = status }
        case "chat_patch":
            // A chat changed without moving (read receipts, pending messages).
            guard let chat = TGChat(event.data) else { return true }
            if let index = chats.firstIndex(where: { $0.id == chat.id }) { chats[index] = chat }
            if let index = archived?.firstIndex(where: { $0.id == chat.id }) { archived?[index] = chat }
        case "chat":
            // A chat with news: to the top (after the pinned ones), or out of the list if archived.
            guard let chat = TGChat(event.data) else { return true }
            let index = chats.firstIndex(where: { $0.id == chat.id })
            if let index { chats.remove(at: index) }
            let pinned = chats.filter(\.pinned).count
            if !chat.archived { chats.insert(chat, at: chat.pinned ? min(index ?? 0, chats.count) : pinned) }
        default:
            guard let peer = event.data["peer"]?.int else { return true }
            let active = !(event.data["status"]?.string ?? "").isEmpty
            if active {
                typingUntil[peer] = Date().addingTimeInterval(6)
                if !typing.contains(peer) { typing.insert(peer) }
                let action = event.data["action"]?.string ?? actions[peer] ?? "typing"
                if actions[peer] != action { actions[peer] = action }
                Task { [weak self] in
                    try? await Task.sleep(nanoseconds: 6_000_000_000)
                    guard let self, let deadline = self.typingUntil[peer], deadline <= Date() else { return }
                    self.typingUntil[peer] = nil
                    self.typing.remove(peer)
                }
            } else {
                typingUntil[peer] = nil
                if typing.contains(peer) { typing.remove(peer) }
            }
        }
        return true
    }

    // MARK: what the screen reads

    /// The rows of the main list or the archive: folder, folder pins and the search filter.
    /// 5.0: what `rows` answered last, and for what. A list's body asks for its rows several times per redraw
    /// (and once per pinned row); filtering and sorting them again each time was most of a redraw's cost.
    private var rowsRevision = 0
    private var rowsMemo: (archive: Bool, search: String?, revision: Int, rows: [TGChat])?

    public func rows(archive: Bool = false, search: String? = nil) -> [TGChat] {
        if let memo = rowsMemo, memo.archive == archive, memo.search == search, memo.revision == rowsRevision {
            return memo.rows
        }
        let rows = computeRows(archive: archive, search: search)
        rowsMemo = (archive, search, rowsRevision, rows)
        return rows
    }

    private func computeRows(archive: Bool, search: String?) -> [TGChat] {
        var source = archive ? archived ?? [] : chats
        if !archive, let folder = folders.first(where: { $0.id == self.folder }) {
            source = source.filter { folder.chats.contains($0.id) }
            if !localPins {
                let rank = Dictionary(folder.pins.enumerated().map { ($1, $0) }, uniquingKeysWith: { first, _ in first })
                source = source.enumerated().map { offset, chat in
                    var row = chat
                    row.pinFolder = folder.id
                    row.pinned = rank[chat.id] != nil
                    return (offset, row)
                }
                .sorted { ((rank[$0.1.id] ?? rank.count), $0.0) < ((rank[$1.1.id] ?? rank.count), $1.0) }
                .map(\.1)
            }
        }
        let needle = (search ?? query).trimmingCharacters(in: .whitespaces).lowercased()
        return needle.isEmpty ? source : source.filter { $0.name.lowercased().contains(needle) }
    }

    /// 4.0.1: the chats with something unread and the sound on, for the «Chats» tab.
    public var unreadChats: Int { chats.lazy.filter { $0.hasUnread && !$0.muted }.count }

    public func isTyping(_ peer: Int64) -> Bool { typing.contains(peer) && (typingUntil[peer] ?? .distantPast) > Date() }

    /// 4.0.1: what someone is doing in `peer` right now, as the list says it («escribiendo…»), or nil.
    public func activity(_ peer: Int64, _ t: (String) -> String) -> String? {
        guard isTyping(peer) else { return nil }
        return t(TGChatList.activityKey(actions[peer] ?? "typing"))
    }

    /// 4.0.1: the folders `peer` is in, as Telegram's folder tags show them: not the folder open, three at most.
    public func tags(_ peer: Int64) -> [TGFolder] {
        Array(folders.lazy.filter { $0.id != self.folder && !$0.hidesTag && $0.chats.contains(peer) && !$0.tag.isEmpty }.prefix(3))
    }

    /// The translation key of a chat_activity.py code.
    public static func activityKey(_ action: String) -> String {
        switch action {
        case "voice": return "recording a voice message…"
        case "round": return "recording a video message…"
        case "video": return "sending a video…"
        case "photo": return "sending a photo…"
        case "file": return "sending a file…"
        case "sticker": return "choosing a sticker…"
        case "game": return "playing a game…"
        case "location": return "sending a location…"
        case "contact": return "choosing a contact…"
        case "media": return "sending media…"
        default: return "typing…"
        }
    }

    public func chat(_ peer: Int64) -> TGChat? {
        chats.first { $0.id == peer } ?? archived?.first { $0.id == peer }
    }

    // MARK: what the screen asks

    /// The search field: filters the list at once and asks Telegram after a pause (2 letters or more).
    public func search(_ text: String) {
        query = text
        searchTask?.cancel()
        let needle = text.trimmingCharacters(in: .whitespaces).lowercased()
        guard needle.count >= 2 else {
            global = nil
            searching = false
            return
        }
        if global?.query == needle { return }
        global = nil
        searching = true
        guard let account else { return }
        searchTask = Task { [weak self] in
            try? await Task.sleep(nanoseconds: 600_000_000)
            guard !Task.isCancelled, let self else { return }
            let found = try? await self.api.searchGlobal(query: .string(needle))
            guard self.current(account), self.query.trimmingCharacters(in: .whitespaces).lowercased() == needle else { return }
            let messages = (found?["messages"]?.array ?? []).enumerated().compactMap { index, item -> TGFoundMessage? in
                guard let peer = item["peer"]?.int else { return nil }
                guard let message = TGMessage(item["message"]) else { return nil }
                return TGFoundMessage(peer: peer, name: item["name"]?.string ?? "", text: message.body,
                                      date: message.date, emoji: message.emoji, index: index)
            }
            self.searching = false
            self.global = TGSearchResults(query: needle, chats: TGChat.list(found?["chats"]), messages: messages)
        }
    }

    /// One action on a chat: its local change at once, the core's answer later; undone if it fails.
    @discardableResult
    private func act(_ change: () -> Void, _ work: @escaping () async throws -> JSONValue) async -> Bool {
        guard let account else { return false }
        change()
        do {
            let result = try await work()
            if current(account), result["queued"]?.bool == true {
                store.toast = store.t("Accion guardada; se enviara al volver la conexion.")
            }
            return true
        } catch {
            guard current(account) else { return false }
            store.toast = store.failureText(error) ?? store.toast
            TGHaptics.error()
            await load(account)
            if archived != nil { await loadArchived() }
            return false
        }
    }

    private func patch(_ peer: Int64, _ change: (inout TGChat) -> Void) {
        if let index = chats.firstIndex(where: { $0.id == peer }) { change(&chats[index]) }
        if let index = archived?.firstIndex(where: { $0.id == peer }) { change(&archived![index]) }
    }

    private static func peer(_ chat: TGChat) -> JSONValue { .number(Double(chat.id)) }

    public func markRead(_ chat: TGChat) async {
        await act({ patch(chat.id) { $0.unread = 0; $0.unreadMark = false } }) {
            try await self.api.markReadChat(peer: Self.peer(chat))
        }
    }

    public func markUnread(_ chat: TGChat) async {
        await act({ patch(chat.id) { $0.unreadMark = true } }) {
            try await self.api.markUnread(peer: Self.peer(chat), unread: true)
        }
    }

    /// nil: until turned back on; otherwise seconds (1 h, 8 h, 1 day, 7 days as Desktop).
    public func mute(_ chat: TGChat, _ muted: Bool, duration: Int? = nil) async {
        await act({ patch(chat.id) { $0.muted = muted } }) {
            try await self.api.muteChat(peer: Self.peer(chat), muted: .bool(muted),
                                        duration: muted ? duration.map { .number(Double($0)) } ?? .null : nil)
        }
    }

    public func archive(_ chat: TGChat, _ value: Bool) async {
        await act({
            if value {
                chats.removeAll { $0.id == chat.id }
                if archived != nil {
                    var moved = chat
                    moved.archived = true
                    archived!.removeAll { $0.id == chat.id }
                    archived!.insert(moved, at: 0)
                }
            } else {
                archived?.removeAll { $0.id == chat.id }
                chats.removeAll { $0.id == chat.id }
                var moved = chat
                moved.archived = false
                moved.pinned = false
                chats.insert(moved, at: chats.filter(\.pinned).count)
            }
        }) { try await self.api.archiveChat(peer: Self.peer(chat), archived: .bool(value)) }
    }

    public func pin(_ chat: TGChat, _ value: Bool) async {
        if let folder = chat.pinFolder {
            await act({
                if let index = folders.firstIndex(where: { $0.id == folder }) {
                    folders[index].pins.removeAll { $0 == chat.id }
                    if value { folders[index].pins.insert(chat.id, at: 0) }
                }
            }) {
                let answer = try await self.api.folderPin(folder: .number(Double(folder)), peer: Self.peer(chat),
                                                          account: .string(self.account ?? ""), pinned: .bool(value))
                self.adoptFolders(answer)
                return answer
            }
            return
        }
        await act({
            chats.removeAll { $0.id == chat.id }
            var moved = chat
            moved.pinned = value
            chats.insert(moved, at: value ? 0 : chats.filter(\.pinned).count)
        }) { try await self.api.pinChat(peer: Self.peer(chat), pinned: .bool(value)) }
    }

    /// Moves a pinned chat `steps` places (negative: up) among the pinned ones of the list or of
    /// its folder: the new order at once, then one `move_pin` / `folder_pin` per place.
    public func movePin(_ chat: TGChat, by steps: Int) async {
        guard steps != 0, chat.pinned else { return }
        let direction: JSONValue = .number(steps < 0 ? -1 : 1)
        let account = JSONValue.string(account ?? "")
        await act({
            if let folder = chat.pinFolder, let index = folders.firstIndex(where: { $0.id == folder }) {
                folders[index].pins = Self.shifted(folders[index].pins, chat.id, steps)
            } else if chat.archived {
                archived = archived.map { Self.reordered($0, chat.id, steps) }
            } else {
                chats = Self.reordered(chats, chat.id, steps)
            }
        }) {
            var answer = JSONValue.bool(true)
            for _ in 0..<abs(steps) {
                if let folder = chat.pinFolder {
                    answer = try await self.api.folderPin(folder: .number(Double(folder)), peer: Self.peer(chat),
                                                          account: account, direction: direction)
                    self.adoptFolders(answer)
                } else {
                    answer = try await self.api.movePin(peer: Self.peer(chat), direction: direction, account: account)
                }
            }
            if chat.archived { await self.loadArchived() }
            return answer
        }
    }

    /// 4.2: the folders as a call of the folder editor answered them.
    func adoptFolders(_ value: JSONValue) {
        guard value.array != nil else { return }
        folders = TGFolder.list(value)
        if let folder, !folders.contains(where: { $0.id == folder }) { self.folder = nil }
    }

    /// A chat by @username or phone (Nuevo chat); nil when the core cannot find it.
    public func resolve(_ value: String) async -> TGChat? {
        guard let account else { return nil }
        do {
            let chat = TGChat(try await api.resolve(value: .string(value.trimmingCharacters(in: .whitespaces))))
            return current(account) ? chat : nil
        } catch {
            if current(account) {
                store.toast = store.failureText(error) ?? store.toast
                TGHaptics.error()
            }
            return nil
        }
    }

    /// The person's own chat (Saved Messages).
    // MARK: phase 3j: clear, leave or delete a chat (app.js leaveItems), and its linked discussion

    /// What a chat's menu offers to end it: «Leave» a group or channel, «Cerrar chat secreto» a secret
    /// chat (phase 3k), «Delete chat» any other.
    public func leaveLabel(_ chat: TGChat) -> String {
        switch chat.kind {
        case "secret": return "Cerrar chat secreto"
        case "group", "channel": return "Leave"
        default: return "Delete chat"
        }
    }

    /// «Clear history»: its messages go (the row stays); the open chat empties at once.
    @discardableResult
    public func clearHistory(_ chat: TGChat) async -> Bool {
        let done = await act({}) { try await self.api.clearChat(peer: Self.peer(chat)) }
        if done { store.conversation.cleared(chat.id) }
        return done
    }

    /// «Leave» a group or channel, «Cerrar chat secreto» (its history goes too), or «Delete chat»: its row
    /// goes at once.
    @discardableResult
    public func leave(_ chat: TGChat) async -> Bool {
        let label = leaveLabel(chat)
        return await act({
            chats.removeAll { $0.id == chat.id }
            archived?.removeAll { $0.id == chat.id }
        }) {
            switch label {
            case "Leave": try await self.api.leaveChat(peer: Self.peer(chat))
            case "Cerrar chat secreto": try await self.api.secretDiscard(peer: Self.peer(chat), deleteHistory: .bool(true))
            default: try await self.api.deleteChat(peer: Self.peer(chat))
            }
        }
    }

    /// «Debate vinculado»: a channel's discussion group, or a group's channel; nil when it has none.
    public func linkedDiscussion(_ chat: TGChat) async -> TGChat? {
        guard let account else { return nil }
        let linked: JSONValue
        do {
            linked = try await api.linkedDiscussion(peer: Self.peer(chat), account: .string(account))
        } catch {
            if current(account) { store.toast = store.failureText(error) ?? store.toast }
            return nil
        }
        guard current(account), let id = linked["peer"]?.int, id != 0 else { return nil }
        if let known = self.chat(id) { return known }
        var found = TGChat(id: id, name: linked["title"]?.string ?? "")
        found.kind = linked["kind"]?.string ?? ""
        found.forum = linked["forum"]?.bool ?? false
        return found
    }

    public func savedMessages() async -> TGChat? {
        guard let account, let me = try? await api.savedMessages(), current(account), let id = me["id"]?.int else { return nil }
        return chat(id) ?? TGChat(id: id, name: store.t("Saved Messages"), isSelf: true)
    }

    public func reconnect() async { _ = try? await api.reconnect() }

    static func shifted(_ order: [Int64], _ peer: Int64, _ steps: Int) -> [Int64] {
        guard let index = order.firstIndex(of: peer) else { return order }
        var list = order
        list.remove(at: index)
        list.insert(peer, at: max(0, min(list.count, index + steps)))
        return list
    }

    /// `peer` moved among the pinned rows of `chats` (the pinned ones come first).
    static func reordered(_ chats: [TGChat], _ peer: Int64, _ steps: Int) -> [TGChat] {
        let pinned = chats.filter(\.pinned)
        let byID = Dictionary(pinned.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        return shifted(pinned.map(\.id), peer, steps).compactMap { byID[$0] } + chats.filter { !$0.pinned }
    }
}

@available(iOS 17.0, *)
extension TGChatList {
    func toggleSelection(_ peer: Int64) {
        if selection.contains(peer) { selection.remove(peer) } else { selection.insert(peer) }
    }

    /// Build the request before dismissing the originating menu; recheck it before presentation.
    func request(_ kind: TGChatActionRequest.Kind, peers: [Int64]) -> TGChatActionRequest? {
        guard let account, current(account), !peers.isEmpty else { return nil }
        return TGChatActionRequest(kind: kind, account: account, revision: store.revision, peers: peers)
    }

    func present(_ request: TGChatActionRequest?) {
        guard let request, valid(request) else { return }
        actionSheet = request
    }

    func valid(_ request: TGChatActionRequest) -> Bool {
        current(request.account) && store.revision == request.revision
    }

    func loadMembership(_ request: TGChatActionRequest) async -> [TGFolder]? {
        guard valid(request) else { return nil }
        do {
            let value = try await api.folders(refresh: .bool(true), account: .string(request.account))
            guard valid(request), !Task.isCancelled else { return nil }
            adoptFolders(value)
            return TGFolder.list(value)
        } catch {
            if valid(request) { store.toast = store.failureText(error) ?? store.toast }
            return nil
        }
    }

    func applyFolder(_ folder: TGFolder, request: TGChatActionRequest) async -> Bool {
        guard valid(request), let first = request.peers.first else { return false }
        if request.peers.count > 1 { return await batch(request, action: "folder", value: .number(Double(folder.id))) }
        do {
            let updated = try await api.folderMembership(folder: .number(Double(folder.id)), peer: .number(Double(first)),
                                                         include: .bool(!folder.chats.contains(first)), account: .string(request.account))
            guard valid(request) else { return false }
            adoptFolders(updated)
            store.toast = store.t("Saved.")
            return true
        } catch {
            if valid(request) { store.toast = store.failureText(error) ?? store.toast }
            return false
        }
    }

    func batch(_ request: TGChatActionRequest, action: String, value: JSONValue) async -> Bool {
        guard valid(request) else { return false }
        var completed = 0
        do {
            // The core accepts at most 200 ids per request. Preserve the selection order across batches.
            for start in stride(from: 0, to: request.peers.count, by: 200) {
                guard valid(request) else { return false }
                let peers = request.peers[start..<min(start + 200, request.peers.count)]
                let answer = try await api.chatsBatch(peers: .array(peers.map { .number(Double($0)) }),
                                                      action: .string(action), value: value, account: .string(request.account))
                guard valid(request) else { return false }
                completed += Int(answer["done"]?.int ?? 0)
            }
            await load(request.account)
            if valid(request), archived != nil { await loadArchived() }
            guard valid(request) else { return false }
            store.toast = completed == request.peers.count ? store.t("Saved.") : "\(store.t("Listo")) · \(completed)/\(request.peers.count)"
            return true
        } catch {
            if valid(request) {
                store.toast = store.failureText(error) ?? store.toast
                await load(request.account)
                if valid(request), archived != nil { await loadArchived() }
            }
            return false
        }
    }

    func share(_ request: TGChatActionRequest, replies: Bool, card: Bool) async -> Bool {
        guard valid(request), case let .television(chat, topic) = request.kind, chat.kind != "secret" else { return false }
        do {
            _ = try await api.tvShare(peer: Self.peer(chat), account: .string(request.account),
                                      topicId: topic.map { .number(Double($0.id)) },
                                      allowReplies: .bool(chat.kind != "channel" && replies),
                                      includeContactCard: .bool(chat.kind == "user" && !chat.isSelf && card))
            return valid(request)
        } catch {
            if valid(request) { store.toast = store.failureText(error) ?? store.toast }
            return false
        }
    }

    func disconnectTV(_ request: TGChatActionRequest?) async {
        guard let request, valid(request) else { return }
        do { _ = try await api.bound(to: request.account).tvDisconnect() }
        catch { if valid(request) { store.toast = store.failureText(error) ?? store.toast } }
    }

    func rememberSearch(_ query: String, scope: String) {
        guard let account, !query.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty, current(account) else { return }
        let revision = store.revision
        Task {
            guard current(account), store.revision == revision else { return }
            _ = try? await api.recentSearches(account: .string(account), scope: .string(scope), query: .string(query))
        }
    }
}

/// 5.0.1: the open chat's own entry in the list and whether someone types there, published only when those
/// change. Observing the whole list, a new message or «typing» in any other chat drew the open chat again.
@available(iOS 17.0, *)
@MainActor
final class TGChatWatch: ObservableObject {
    @Published private(set) var chat: TGChat?
    @Published private(set) var typing = false
    private(set) var peer: Int64
    private weak var chats: TGChatList?
    private var watching: AnyCancellable?

    init(_ chats: TGChatList, peer: Int64) {
        self.chats = chats
        self.peer = peer
        chat = chats.chat(peer)
        typing = chats.isTyping(peer)
        // objectWillChange comes before the change: read the list once it is done.
        watching = chats.objectWillChange.sink { [weak self] _ in
            DispatchQueue.main.async { self?.refresh() }
        }
    }

    /// The same screen showing another chat (the side of a wide window).
    func follow(_ peer: Int64) {
        guard peer != self.peer else { return }
        self.peer = peer
        refresh()
    }

    private func refresh() {
        guard let chats else { return }
        let now = chats.chat(peer)
        if now != chat { chat = now }
        let typing = chats.isTyping(peer)
        if typing != self.typing { self.typing = typing }
    }
}
