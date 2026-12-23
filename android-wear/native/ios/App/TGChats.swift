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
    public var forumAsMessages = false
    public var protected = false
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
    public var previewID: Int64?
    public var previewRevision = ""
    public var previewKind = ""
    public var previewThumb = false
    public var previewFormats: [TGFormat] = []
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
    /// 5.1: who wrote the last message of a group («Ana: …»); nil in private chats and channels, for one's own
    /// message (`out`) and for service lines.
    public var author: String?
    /// 5.1: unread @-mentions of this account and unread reactions to its messages (the «@» and «♥» badges).
    public var mentions = 0
    public var senderID: Int64?
    public var senderName = ""
    public var canSendAs = false
    public var canAdmin = false
    public var canViewStats = false
    public var reactions = 0
    public var pollVotes = 0
    /// 5.1: Telegram's marks after the name.
    public var botHasMainApp = false
    public var verificationIcon: String?
    public var verified = false
    public var scam = false
    public var fake = false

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
        let raw = id <= -1_000_000_000_000 ? id.magnitude - 1_000_000_000_000 : id.magnitude
        return Int(raw % UInt64(TGChat.palette.count))
    }

    func avatarColors(peerColors: Bool) -> (String, String) {
        if isSelf { return ("#72d5fd", "#2a9ef1") }
        if peerColors { return Self.palette[paletteIndex] }
        var uncolored = self
        uncolored.color = nil
        return Self.palette[uncolored.paletteIndex]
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
        forumAsMessages = value["forum_as_messages"]?.bool == true
        protected = value["protected"]?.bool == true
        color = value["color"]?.int.map { Int($0) }
        peerStyle = TGPeerStyle(value["peer_style"])
        photo = value["photo"]?.string
        online = value["online"]?.bool ?? false
        sendWhenOnline = value["send_when_online"]?.bool ?? false
        unreadMark = value["unread_mark"]?.bool ?? false
        preview = value["preview"]?.string ?? ""
        emojiStatus = TGEmojiStatus(value)
        nameEmoji = TGDraftEmoji.placed(value["name_emojis"], in: name)
        previewID = value["preview_id"]?.int
        previewRevision = value["preview_revision"]?.string ?? ""
        previewKind = value["preview_media"]?.string ?? ""
        previewThumb = value["preview_thumb"]?.bool == true
        previewFormats = TGFormat.list(value["preview_formats"])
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
        author = value["author"]?.string.flatMap { $0.isEmpty ? nil : $0 }
        mentions = Int(value["mentions"]?.int ?? 0)
        if mentions < 0 { mentions = 0 }
        senderID = value["sender_id"]?.int
        senderName = value["sender_name"]?.string ?? ""
        canSendAs = value["can_send_as"]?.bool == true
        canAdmin = value["can_admin"]?.bool == true
        canViewStats = value["can_view_stats"]?.bool == true
        reactions = Int(value["reactions"]?.int ?? 0)
        pollVotes = max(0, Int(value["poll_votes"]?.int ?? 0))
        botHasMainApp = value["bot_has_main_app"]?.bool == true
        verificationIcon = value["bot_verification_icon"]?.string
        verified = value["verified"]?.bool ?? false
        scam = value["scam"]?.bool ?? false
        fake = value["fake"]?.bool ?? false
    }

    /// 5.1: the sender before a group's preview («Ana: …»), as Telegram's list (one's own already says «Tú: »).
    public var previewAuthor: String? { !out && !preview.isEmpty ? author : nil }

    static func list(_ value: JSONValue?) -> [TGChat] {
        // An overlapping page must never produce duplicate SwiftUI row identities.
        var seen = Set<Int64>()
        return value?.array?.compactMap { entry in
            guard let row = TGChat(entry), seen.insert(row.id).inserted else { return nil }
            return row
        } ?? []
    }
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
    // Telegram counts All chats in the order, but it isn't an editable folder.
    var allChatsIndex = 0
    var excludeRead = false
    var canShare = false
    var mutedAll = false
    var unreadCount: Int?

    /// 4.0.1: the tag colours (red, orange, violet, green, cyan, blue, pink), as Telegram draws folder tags.
    public static let tagColors: [UInt32] = [0xE15052, 0xE0802B, 0xA05FF3, 0x27A910, 0x27ACCE, 0x3391D4, 0xDD4371]

    /// Keep UTF-16 offsets intact for custom emojis. The row handles truncation at display time.
    public var tag: String { title }

    static func list(_ value: JSONValue?) -> [TGFolder] {
        var seen = Set<Int64>()
        return value?.array?.compactMap { item in
            guard let id = item["id"]?.int, id > 0, seen.insert(id).inserted else { return nil }
            return TGFolder(id: id, title: item["title"]?.string ?? "",
                            chats: Set(item["chats"]?.array?.compactMap(\.int) ?? []),
                            pins: item["pins"]?.array?.compactMap(\.int) ?? [],
                            emoji: TGDraftEmoji.placed(item["emojis"], in: item["title"]?.string ?? ""),
                            color: tagColor(id: id, raw: item["color"]?.int.map(Int.init)),
                            hidesTag: item["color"]?.int == -1, icon: item["icon"]?.string ?? "",
                            shared: item["shared"]?.bool ?? false,
                            allChatsIndex: Int(item["all_chats"]?.int ?? 0),
                            excludeRead: item["exclude_read"]?.bool ?? false,
                            canShare: item["can_share"]?.bool ?? false,
                            mutedAll: item["muted_all"]?.bool ?? false,
                            unreadCount: item["unread_count"]?.int.map(Int.init))
        } ?? []
    }

    /// Reconcile a local drag with an addition or deletion from any device. Only Premium
    /// may move zero, even indirectly by dragging an ordinary tab across it.
    static func tabIDs(_ folders: [TGFolder], draft: [Int64]? = nil, premium: Bool = false) -> [Int64] {
        var server = folders.map(\.id)
        server.insert(0, at: min(server.count, max(0, folders.first?.allChatsIndex ?? 0)))
        guard let draft else { return server }
        var remaining = Set(server)
        var result = draft.filter { ($0 != 0 || premium) && remaining.remove($0) != nil }
        for (index, id) in server.enumerated() where remaining.contains(id) {
            result.insert(id, at: index)
        }
        return result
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
    /// 5.1: the message itself, so its chat opens there and not at its end.
    public var message: Int64 = 0
    public var topicID: Int64?
    public var id: String { "\(peer)-\(index)" }
}

/// 5.1: the archive's news, for its row at the top of the list: how many archived chats have something unread, and
/// whether any of them is unmuted (the count in colour; grey when they are all muted, as in Telegram).
public struct TGArchiveSummary: Equatable, Sendable {
    public var chats = 0
    public var unmuted = false
    /// How many chats the archive holds, when the core says it (nil: an older core, which only told the news).
    public var total: Int?

    init(chats: Int = 0, unmuted: Bool = false, total: Int? = nil) {
        self.chats = chats
        self.unmuted = unmuted
        self.total = total
    }

    init?(_ value: JSONValue?) {
        guard let value, value.object != nil else { return nil }
        chats = Int(value["chats"]?.int ?? 0)
        unmuted = value["unmuted"]?.bool ?? false
        total = value["total"]?.int.map { Int($0) }
    }

    /// The row shows while the archive holds chats, as in Telegram; without `total`, only while it has news.
    public var shown: Bool { (total ?? chats) > 0 }
}

/// 5.1: a chat gone from this device (each removal its own, so the same chat twice is seen twice).
public struct TGRemovedChat: Equatable, Sendable {
    public let peer: Int64
    public let serial: Int
}

public struct TGSearchResults: Hashable, Sendable {
    public let query: String
    public let chats: [TGChat]
    public let messages: [TGFoundMessage]
    /// 5.1: Telegram could not be asked (offline, an error): said as such, not as «no results».
    public var failed = false
    var next = ""
    var filter = TGGlobalFilter()

    /// Opaque cursors live on the current backend. A reconnect or a cache
    /// eviction can invalidate one. Restart only on this specific response,
    /// without looping on a rejected first page or losing the offline cursor.
    @MainActor static func page(_ cursor: String, request: (String) async throws -> JSONValue) async
        -> (response: JSONValue?, replace: Bool) {
        do { return (try await request(cursor), cursor.isEmpty) }
        catch TGClientError.core("Invalid search cursor.") where !cursor.isEmpty && !Task.isCancelled {
            return (try? await request(""), true)
        } catch { return (nil, cursor.isEmpty) }
    }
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

/// 5.1: the little the home screens need from the list, published only when it changes. Observing the whole list,
/// every message, read receipt or status redrew the home, its navigation stack and the chat open on top of it.
@available(iOS 17.0, *)
@MainActor
final class TGHomeSignals: ObservableObject {
    @Published private(set) var unread = 0
    /// Nothing typed in the search and nothing selected.
    @Published private(set) var quiet = true
    @Published private(set) var selecting = false
    @Published private(set) var account: String?

    func update(unread: Int, quiet: Bool, selecting: Bool, account: String?) {
        if self.unread != unread { self.unread = unread }
        if self.quiet != quiet { self.quiet = quiet }
        if self.selecting != selecting { self.selecting = selecting }
        if self.account != account { self.account = account }
    }
}

@available(iOS 17.0, *)
@MainActor
public final class TGChatList: ObservableObject {
    unowned let store: TGStore
    let signals = TGHomeSignals()

    /// 5.1: chats that left the list (deleted, left, archived elsewhere) leave the selection too.
    private func pruneSelection() {
        guard !selection.isEmpty else { return }
        let known = Set(chats.map(\.id)).union((archived ?? []).map(\.id))
        let kept = selection.intersection(known)
        if kept != selection { selection = kept }
    }

    /// 5.1: the archive's unread chats (the core's `archived_unread`), for the «Archivados» row.
    @Published public private(set) var archiveSummary = TGArchiveSummary()

    /// 5.1: a chat deleted or left from this device: the screens showing it close (beside the list, on an iPad).
    @Published public private(set) var removed: TGRemovedChat?

    /// 5.1: set by the main list while its top is out of sight. A chat with news then changes in place and takes its
    /// new place at the top when the list is back there, as in Telegram: moved at once, every row under the reader
    /// (and under the finger) slid by one.
    public var orderHeld = false {
        didSet { if oldValue && !orderHeld { releaseHeldNews() } }
    }
    private var heldNews: [Int64] = []
    /// Chats with news not in the list yet (new conversations), shown when the list is back at its top.
    private var heldNew: [Int64: TGChat] = [:]

    private func hold(_ chat: TGChat, new: Bool) {
        heldNews.removeAll { $0 == chat.id }
        heldNews.append(chat.id)
        if new { heldNew[chat.id] = chat }
    }

    private func releaseHeldNews() {
        guard !heldNews.isEmpty else { return }
        // A single linear partition, even after hundreds of updates during a fling.
        // Look up the current rows, so any edits or read receipts received while
        // scrolling win over the original notification that moved a chat.
        let moving = Set(heldNews)
        var promoted = heldNew
        var list: [TGChat] = []
        list.reserveCapacity(chats.count + heldNew.count)
        var pins = 0
        for row in chats {
            if row.pinned { pins += 1 }
            if moving.contains(row.id) {
                guard !row.pinned, !row.archived else {
                    promoted[row.id] = nil
                    list.append(row)
                    continue
                }
                if let fresh = heldNew[row.id], (fresh.date ?? 0) > (row.date ?? 0) { continue }
                promoted[row.id] = row
            } else {
                list.append(row)
            }
        }
        let newest = heldNews.reversed().compactMap { promoted.removeValue(forKey: $0) }
        list.insert(contentsOf: newest, at: pins)
        heldNews = []
        heldNew = [:]
        if list != chats { chats = list }
    }

    /// 5.1: the unread chats of each folder, counted once per change of the list (each tab counted them again at
    /// every redraw, folder by folder, over the whole list).
    private typealias FolderCount = (total: Int, unmuted: Bool)
    private var folderCounts: (revision: Int, counts: [Int64: FolderCount])?

    private func badge(in folder: TGFolder) -> FolderCount {
        if let memo = folderCounts, memo.revision == rowsRevision { return memo.counts[folder.id] ?? (0, false) }
        var counts: [Int64: FolderCount] = [:]
        for item in folders { counts[item.id] = item.unreadChats(in: chats) }
        folderCounts = (rowsRevision, counts)
        return counts[folder.id] ?? folder.unreadChats(in: chats)
    }

    public func unread(in folder: TGFolder) -> Int { badge(in: folder).total }
    func hasUnmutedUnread(in folder: TGFolder) -> Bool { badge(in: folder).unmuted }

    private func refreshSignals() {
        signals.update(unread: unreadChats, quiet: query.isEmpty && selection.isEmpty && !reorderingFolders, selecting: !selection.isEmpty,
                       account: account)
    }

    /// The account these chats belong to; nil when nothing is loaded.
    @Published public private(set) var account: String? { didSet { refreshSignals() } }
    @Published public private(set) var chats: [TGChat] = [] {
        didSet {
            rowsRevision &+= 1
            checkUnreadFilter()
            if !chats.elementsEqual(oldValue, by: { $0.id == $1.id }) {
                orderRevision &+= 1
                pruneSelection()
            }
            refreshSignals()
        }
    }
    @Published public private(set) var loaded = false
    /// The archive, once opened (nil: not loaded).
    @Published public private(set) var archived: [TGChat]? {
        didSet {
            rowsRevision &+= 1
            if !(archived ?? []).elementsEqual(oldValue ?? [], by: { $0.id == $1.id }) { orderRevision &+= 1 }
        }
    }
    /// 5.1: the archive could not be loaded: the screen offers to try again instead of spinning for ever.
    @Published public private(set) var archiveFailed = false
    /// 5.1: changes only when chats come, go or change places. The lists animate on it alone: keyed on the rows'
    /// ids (built again at every redraw), a new preview, badge or time sprang along with the move and a row whose
    /// swipe actions were open slid away under the finger.
    public private(set) var orderRevision = 0
    @Published public private(set) var folders: [TGFolder] = [] { didSet { rowsRevision &+= 1 } }
    @Published var showingUnread = false { didSet { rowsRevision &+= 1 } }
    @Published private var folderDraft: [Int64]? {
        didSet { if (folderDraft == nil) != (oldValue == nil) { refreshSignals() } }
    }
    @Published private var orderRequest: UUID?
    @Published var removingFolder = false
    var reorderingFolders: Bool { folderDraft != nil }
    var savingFolderOrder: Bool { orderRequest != nil || removingFolder }
    var canMoveAllChats: Bool { store.accounts.contains { $0.key == account && $0.premium } }
    var folderTabIDs: [Int64] { folderDraft ?? TGFolder.tabIDs(folders) }

    func beginFolderOrder() {
        guard !folders.isEmpty, !reorderingFolders else { return }
        selection = []
        folderDraft = TGFolder.tabIDs(folders)
    }

    func moveFolderTab(_ id: Int64, onto target: Int64) {
        guard var order = folderDraft, !savingFolderOrder, id != target,
              (id != 0 && target != 0) || canMoveAllChats,
              let from = order.firstIndex(of: id), let to = order.firstIndex(of: target) else { return }
        order.insert(order.remove(at: from), at: to)
        folderDraft = TGFolder.tabIDs(folders, draft: order, premium: canMoveAllChats)
    }

    /// The drag only changes the strip. A failure leaves the draft visible for another attempt.
    func saveFolderOrder() async {
        guard let account, current(account), let folderDraft, !savingFolderOrder else { return }
        let order = TGFolder.tabIDs(folders, draft: folderDraft, premium: canMoveAllChats)
        guard order != TGFolder.tabIDs(folders) else { self.folderDraft = nil; return }
        let request = UUID()
        orderRequest = request
        defer { if orderRequest == request { orderRequest = nil } }
        do {
            let reply = try await api.reorderFolders(order: .array(order.map { .number(Double($0)) }), account: .string(account))
            guard current(account), orderRequest == request else { return }
            guard reply.array != nil else { store.toast = store.t("Folder changed. Refresh and try again."); return }
            adoptFolders(reply)
            self.folderDraft = nil
        } catch {
            if current(account), orderRequest == request, let message = store.failureText(error) { store.toast = message }
        }
    }

    /// Show unread follows the active tab while it adds something to that folder's own rules.
    private func filtersUnread(in id: Int64?) -> Bool {
        guard showingUnread else { return false }
        let tab = folders.first { $0.id == id }
        guard tab?.excludeRead != true else { return false }
        return chats.contains { $0.hasUnread && (tab?.chats.contains($0.id) ?? true) }
    }

    private func checkUnreadFilter() {
        if showingUnread && !filtersUnread(in: folder) { showingUnread = false }
    }

    func showUnread(in id: Int64) {
        guard id == 0 || folders.contains(where: { $0.id == id }) else { return }
        folder = id == 0 ? nil : id
        showingUnread = true
        checkUnreadFilter()
    }

    /// The folder tab chosen (nil: all chats).
    /// 5.1: another folder starts with nothing selected (as in Telegram): a selection kept from the last one acted on
    /// chats no longer in sight.
    @Published public var folder: Int64? {
        didSet {
            rowsRevision &+= 1
            if folder != oldValue, !selection.isEmpty { selection = [] }
            checkUnreadFilter()
        }
    }
    /// The peers where someone is typing. 5.0: published only when it starts or stops; each new event only
    /// moves the deadline, which no screen reads, so a busy group no longer redraws the list several times a second.
    @Published public private(set) var typing = Set<Int64>()
    /// Peer → until when someone is typing there.
    private var typingUntil: [Int64: Date] = [:]
    /// 4.0.1: peer → what is being done there (chat_activity.py's codes: typing, voice, photo…).
    @Published public private(set) var actions: [Int64: String] = [:]
    /// The archive can be covered by a chat while keyboard navigation stays active.
    @Published var archiveQuery = ""
    @Published public private(set) var query = "" { didSet { rowsRevision &+= 1; refreshSignals() } }
    /// Telegram's answer for `query` (2 letters or more), nil while it is on its way.
    @Published public private(set) var global: TGSearchResults?
    @Published private(set) var globalFilter = TGGlobalFilter()
    @Published private(set) var loadingGlobalPage = false
    private var seenCursors = Set<String>()
    @Published public private(set) var searching = false
    @Published public private(set) var localPins = false { didSet { rowsRevision &+= 1 } }

    @Published var selection = Set<Int64>() { didSet { refreshSignals() } }
    @Published var actionSheet: TGChatActionRequest?

    private var loading: Task<Void, Never>?
    private var searchTask: Task<Void, Never>?
    private var foldersAt = Date.distantPast
    private var folderVersion = 0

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
            startLoading(account)
            return
        }
        let restore = restoreFolder?.account == account ? restoreFolder : nil
        clear()
        restoreFolder = restore
        self.account = account
        provisional = store.stage != .ready
        startLoading(account)
    }

    /// 5.1: the load running now. A load it replaced may still be waiting for the core: it stops at its next answer
    /// instead of laying older rows over fresh ones, and it no longer forgets the new load when it ends.
    private var loadGeneration = 0

    private func startLoading(_ account: String) {
        loading?.cancel()
        loadGeneration &+= 1
        let generation = loadGeneration
        loading = Task { [weak self] in
            await self?.load(account, generation: generation)
            if let self, self.loadGeneration == generation { self.loading = nil }
        }
    }

    /// 5.1: the folder open when the lock closed the list, chosen again once the same account's folders are back.
    private var restoreFolder: (account: String, folder: Int64)?

    func clear() {
        if let account, let folder { restoreFolder = (account, folder) } else { restoreFolder = nil }
        loading?.cancel()
        loading = nil
        loadGeneration &+= 1
        folderVersion &+= 1
        foldersAt = .distantPast
        provisional = false
        searchTask?.cancel()
        selection = []
        actionSheet = nil
        account = nil
        chats = []
        loaded = false
        initialRows = [:]
        closeArchive()
        folders = []
        orderRequest = nil
        removingFolder = false
        folderDraft = nil
        showingUnread = false
        folder = nil
        typing = []
        typingUntil = [:]
        actions = [:]
        query = ""
        global = nil
        globalFilter = TGGlobalFilter()
        seenCursors.removeAll()
        loadingGlobalPage = false
        searching = false
        rowsMemo = [:]
        rowOffsets = nil
        heldNews = []
        heldNew = [:]
        orderHeld = false
        folderCounts = nil
        removed = nil
        archiveSummary = TGArchiveSummary()
    }

    func applyPeerPalette(_ palette: TGPeerPalette) {
        chats = chats.map(palette.apply)
        archived = archived?.map(palette.apply)
    }

    /// 5.1: how many live changes of the list have arrived, to tell a list fetched before them from one after.
    private var liveChanges = 0
    /// Patches arriving before the first full list, including moves to the archive.
    private var initialRows: [Int64: TGChat] = [:]

    private nonisolated static func readRows(_ data: JSONValue) async -> [TGChat] {
        await Task.detached(priority: .userInitiated) { TGChat.list(data) }.value
    }

    /// `generation`: the load `follow` started; nil for a refresh or a reload after an action.
    private func load(_ account: String, generation: Int? = nil) async {
        let token = generation ?? loadGeneration
        // Each child publishes its own result immediately. Waiting for the other
        // requests here must not delay the folder bar, the rows or the archive.
        async let rows: Void = loadRows(account, generation: token)
        async let tabs: Void = loadFolders(account, generation: token)
        let previous = archiveSummary
        if let summary = TGArchiveSummary(try? await api.archivedUnread()), !Task.isCancelled,
           current(account), token == loadGeneration, archiveSummary == previous, summary != archiveSummary {
            archiveSummary = summary
        }
        _ = await (rows, tabs)
    }

    private func loadRows(_ account: String, generation: Int) async {
        let mark = liveChanges
        guard let value = try? await api.chats(), value.array != nil, !Task.isCancelled,
              generation == loadGeneration, current(account), mark == liveChanges || !loaded else { return }
        let rows = await Self.readRows(value)
        // Asking for chats starts a Telegram refresh. Its full snapshot or a
        // later live row wins over this reply without triggering another refresh.
        guard !Task.isCancelled, generation == loadGeneration, current(account),
              mark == liveChanges || !loaded else { return }
        var list = rows.map(store.peerPalette.apply)
        if !loaded, !initialRows.isEmpty {
            // New arrivals stay in their live order, after the pins. A patch alone
            // keeps the snapshot position. Never resurrect a newly archived row.
            let moved = Set(chats.map(\.id))
            list = list.compactMap { row in
                guard !moved.contains(row.id) else { return nil }
                guard let update = initialRows[row.id] else { return row }
                return update.archived ? nil : store.peerPalette.apply(update)
            }
            list.insert(contentsOf: chats, at: list.prefix(while: \.pinned).count)
            initialRows = [:]
        }
        if list != chats { chats = list }
        if !loaded { loaded = true }
        restoreFolderIfKept()
    }

    private func loadFolders(_ account: String, generation: Int) async {
        let version = folderVersion
        if folders.isEmpty, let known = try? await api.folders(refresh: .bool(false), account: .string(account)),
           !Task.isCancelled, generation == loadGeneration, current(account), version == folderVersion {
            adoptFolders(known)
        }
        guard !Task.isCancelled, generation == loadGeneration, current(account), store.stage == .ready else { return }
        await refreshFolders(account, refresh: true)
    }

    private func refreshFolders(_ account: String, refresh: Bool) async {
        foldersAt = Date()
        let version = folderVersion
        guard let value = try? await api.folders(refresh: .bool(refresh), account: .string(account)), current(account),
              !Task.isCancelled, version == folderVersion, value.array != nil else { return }
        adoptFolders(TGFolder.list(value))
    }

    private func adoptFolders(_ list: [TGFolder]) {
        if list != folders {
            folderVersion &+= 1
            folders = list
            if let folderDraft {
                let updated = TGFolder.tabIDs(list, draft: folderDraft, premium: canMoveAllChats)
                if list.isEmpty { self.folderDraft = nil }
                else if updated != folderDraft { self.folderDraft = updated }
            }
            checkUnreadFilter()
        }
        if let folder, !folders.contains(where: { $0.id == folder }) { self.folder = nil }
        restoreFolderIfKept()
    }

    /// The folder of before the lock, once the list and its folders are back (and nothing else was chosen meanwhile).
    private func restoreFolderIfKept() {
        guard let restore = restoreFolder, loaded, !folders.isEmpty else { return }
        restoreFolder = nil
        guard restore.account == account, folder == nil, folders.contains(where: { $0.id == restore.folder }) else { return }
        var transaction = Transaction()
        transaction.disablesAnimations = true
        withTransaction(transaction) { folder = restore.folder }
    }

    /// Pull to refresh: the list and the folders again.
    public func refresh() async {
        guard let account else { return }
        await load(account)
    }

    private var archiveGeneration = 0

    public func loadArchived() async {
        guard let account, current(account), !Task.isCancelled else { return }
        archiveGeneration &+= 1
        let generation = archiveGeneration
        if archiveFailed { archiveFailed = false }
        let rows: JSONValue
        do { rows = try await api.archived() } catch {
            if current(account), !Task.isCancelled, generation == archiveGeneration, archived == nil { archiveFailed = true }
            return
        }
        guard current(account), !Task.isCancelled, generation == archiveGeneration else { return }
        guard rows.array != nil else {
            if archived == nil { archiveFailed = true }
            return
        }
        let parsed = await Self.readRows(rows)
        guard current(account), !Task.isCancelled, generation == archiveGeneration else { return }
        let list = parsed.map(store.peerPalette.apply)
        if list != archived { archived = list }
    }

    public func closeArchive() {
        archiveGeneration &+= 1
        archiveRefresh?.cancel()
        archiveRefresh = nil
        archived = nil
        archiveQuery = ""
        archiveFailed = false
    }

    /// 5.1: one archive request for a burst of `chats` events, not one per event.
    private var archiveRefresh: Task<Void, Never>?
    private func refreshArchive() {
        guard archiveRefresh == nil else { return }
        archiveRefresh = Task { [weak self] in
            try? await Task.sleep(for: .milliseconds(400))
            guard let self, !Task.isCancelled else { return }
            self.archiveRefresh = nil
            if self.archived != nil { await self.loadArchived() }
        }
    }

    /// The list's events. True when the event was one of them.
    @discardableResult
    func receive(_ event: TGEvent) async -> Bool {
        guard ["chats", "chat", "chat_patch", "typing", "emoji_status", "folders", "archived_unread"].contains(event.type)
        else { return false }
        guard let account, event.account == nil || event.account == account else { return true }
        if event.type == "chats" || event.type == "chat" || event.type == "chat_patch" { liveChanges &+= 1 }
        switch event.type {
        case "archived_unread":
            if let summary = TGArchiveSummary(event.data), summary != archiveSummary { archiveSummary = summary }
        case "folders":
            // 4.2: folders made, changed, deleted or reordered in another Telegram app, in Telegram's order.
            adoptFolders(event.data)
        case "chats":
            guard event.data.array != nil else { return true }
            // 5.1: the same list again (a reconnection, a burst of events) redraws nothing.
            let generation = loadGeneration
            let rows = await Self.readRows(event.data)
            guard !Task.isCancelled, current(account), generation == loadGeneration else { return true }
            initialRows = [:]
            let list = rows.map(store.peerPalette.apply)
            // The core's own order now (it has every move held so far).
            heldNews = []
            heldNew = [:]
            if list != chats { chats = list }
            if !loaded { loaded = true }
            restoreFolderIfKept()
            if archived != nil { refreshArchive() }
            if !folders.isEmpty, Date().timeIntervalSince(foldersAt) > 4 {
                foldersAt = Date()
                Task { await refreshFolders(account, refresh: false) }
            }
        case "emoji_status":
            guard let peer = event.data["peer"]?.int else { return true }
            let status = TGEmojiStatus(event.data, event: true)
            if let index = chats.firstIndex(where: { $0.id == peer }), chats[index].emojiStatus != status {
                chats[index].emojiStatus = status
            }
            if let index = archived?.firstIndex(where: { $0.id == peer }), archived?[index].emojiStatus != status {
                archived?[index].emojiStatus = status
            }
            heldNew[peer]?.emojiStatus = status
        case "chat_patch":
            // A chat changed without moving (read receipts, pending messages).
            guard let chat = TGChat(event.data).map(store.peerPalette.apply) else { return true }
            if !loaded { initialRows[chat.id] = chat }
            if heldNew[chat.id] != nil { heldNew[chat.id] = chat.archived ? nil : chat }
            if let index = chats.firstIndex(where: { $0.id == chat.id }), chats[index] != chat { chats[index] = chat }
            if let index = archived?.firstIndex(where: { $0.id == chat.id }), archived?[index] != chat { archived?[index] = chat }
        case "chat":
            // A chat with news: to the top (after the pinned ones), or out of the list if archived.
            guard let chat = TGChat(event.data).map(store.peerPalette.apply) else { return true }
            if !loaded { initialRows[chat.id] = chat }
            // Don't resurrect a hidden arrival when the user returns to the top.
            if chat.archived || chat.pinned { heldNew[chat.id] = nil }
            // 5.1: the archive follows too (it kept the old row, or a chat taken out of it). Changed on a copy, so the
            // lists publish once.
            if var box = archived {
                if let i = box.firstIndex(where: { $0.id == chat.id }) {
                    if !chat.archived { box.remove(at: i) }
                    else if (chat.date ?? 0) > (box[i].date ?? 0) && !chat.pinned {
                        box.remove(at: i)
                        box.insert(chat, at: box.lazy.filter(\.pinned).count)
                    } else { box[i] = chat }
                } else if chat.archived {
                    box.insert(chat, at: chat.pinned ? 0 : box.lazy.filter(\.pinned).count)
                }
                if box != archived { archived = box }
            }
            var list = chats
            let index = list.firstIndex(where: { $0.id == chat.id })
            // 5.1: only news moves a chat. Read, a draft saved or a name changed, it jumped to the top under the pinned
            // chats and back down at the next full list.
            if let index, !chat.archived, chat.pinned == list[index].pinned, (chat.date ?? 0) <= (list[index].date ?? 0) {
                if list[index] != chat { chats[index] = chat }
                return true
            }
            let pinned = list.lazy.filter(\.pinned).count
            // 5.1: while the list is read further down, its rows stay where they are (see `orderHeld`).
            if orderHeld, !chat.archived, !chat.pinned, index.map({ !list[$0].pinned && $0 != pinned }) ?? true {
                if let index {
                    if list[index] != chat { chats[index] = chat }
                    hold(chat, new: false)
                } else {
                    hold(chat, new: true)
                }
                return true
            }
            if let index { list.remove(at: index) }
            if !chat.archived {
                list.insert(chat, at: chat.pinned ? min(index ?? 0, list.count) : list.lazy.filter(\.pinned).count)
            }
            if list != chats { chats = list }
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
    /// 5.1: one answer per list: with the archive pushed over the main list both are drawn, and a single slot made
    /// each of them throw the other's answer away at every event.
    private var rowsMemo: [Bool: (search: String?, revision: Int, rows: [TGChat])] = [:]

    public func rows(archive: Bool = false, search: String? = nil) -> [TGChat] {
        if let memo = rowsMemo[archive], memo.search == search, memo.revision == rowsRevision {
            return memo.rows
        }
        let rows = computeRows(archive: archive, search: search, folder: folder)
        rowsMemo[archive] = (search, rowsRevision, rows)
        return rows
    }

    /// Adjacent pages use their own pins and filters without changing the open tab or its selection.
    func previewRows(in folder: Int64?, limit: Int) -> [TGChat] {
        guard limit > 0 else { return [] }
        let unread = filtersUnread(in: folder)
        let tab = folders.first { $0.id == folder }
        let pins = localPins ? [] : tab?.pins ?? []
        var missing = Set(pins)
        var pinned = [Int64: TGChat]()
        var rows = [TGChat]()
        rows.reserveCapacity(min(limit, tab?.chats.count ?? chats.count, chats.count))
        // A gesture needs one screen. Avoid copying and sorting every chat in
        // the folder, even when some later rows are pinned ahead of the others.
        for chat in chats {
            if unread && !chat.hasUnread || tab?.chats.contains(chat.id) == false { continue }
            var row = chat
            if !localPins, let tab {
                row.pinFolder = tab.id
                row.pinned = missing.remove(row.id) != nil
                if row.pinned { pinned[row.id] = row }
                else if rows.count < limit { rows.append(row) }
            } else {
                rows.append(row)
            }
            if missing.isEmpty && pinned.count + rows.count >= limit { break }
        }
        if pinned.isEmpty { return rows }
        return Array((pins.compactMap { pinned.removeValue(forKey: $0) } + rows).prefix(limit))
    }

    private func computeRows(archive: Bool, search: String?, folder id: Int64?) -> [TGChat] {
        var source = archive ? archived ?? [] : chats
        if !archive {
            // Reuse the swipe's stable linear partition. Sorting all rows and
            // copying the intermediate tuples blocked the hand-off to List.
            if id != nil { source = previewRows(in: id, limit: chats.count) }
            else if filtersUnread(in: id) { source = source.filter(\.hasUnread) }
        }
        let needle = (search ?? query).trimmingCharacters(in: .whitespaces)
        // 5.1: as the system's searches: case, accents and width do not count («jose» finds «José»).
        return needle.isEmpty ? source : source.filter { $0.name.localizedStandardContains(needle) }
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
        tags(peer, excluding: folder)
    }

    func tags(_ peer: Int64, excluding folder: Int64?) -> [TGFolder] {
        Array(folders.lazy.filter { $0.id != folder && !$0.hidesTag && $0.chats.contains(peer) && !$0.tag.isEmpty }.prefix(3))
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

    // News resolves the same channel for its avatar and style. Cache offsets,
    // never TGChat values, so non-structural updates are visible immediately.
    private enum RowPosition { case main(Int), archive(Int) }
    private var rowOffsets: (revision: Int, offsets: [Int64: RowPosition])?

    public func chat(_ peer: Int64) -> TGChat? {
        if rowOffsets?.revision != orderRevision {
            var offsets: [Int64: RowPosition] = [:]
            offsets.reserveCapacity(chats.count + (archived?.count ?? 0))
            for (i, row) in (archived ?? []).enumerated() { offsets[row.id] = .archive(i) }
            for (i, row) in chats.enumerated() { offsets[row.id] = .main(i) }
            rowOffsets = (orderRevision, offsets)
        }
        switch rowOffsets?.offsets[peer] {
        case .main(let index) where chats.indices.contains(index): return chats[index]
        case .archive(let index) where archived?.indices.contains(index) == true: return archived?[index]
        default: return nil
        }
    }

    /// 5.1: the chats Telegram found that the list above does not show already, each as the list knows it (photo,
    /// kind, colours) when it does.
    public func globalChats(_ found: TGSearchResults, shown: [TGChat]) -> [TGChat] {
        let local = Set(shown.map(\.id))
        return found.chats.filter { !local.contains($0.id) }.map { chat($0.id) ?? $0 }
    }

    /// 5.1: a message the global search found, as a row: its chat as the list knows it, the message as the preview.
    public func row(for item: TGFoundMessage) -> TGChat {
        guard var known = chat(item.peer) else { return TGChat(found: item) }
        known.preview = item.text
        known.previewEmoji = item.emoji
        known.previewID = nil
        known.previewRevision = ""
        known.previewThumb = false
        known.previewKind = ""
        known.previewFormats = []
        known.date = item.date
        known.draft = ""
        known.draftEmoji = []
        known.status = ""
        known.out = false
        known.unread = 0
        known.mentions = 0
        known.reactions = 0
        known.pollVotes = 0
        known.unreadMark = false
        known.pinned = false
        return known
    }

    // MARK: what the screen asks

    func filterGlobal(_ filter: TGGlobalFilter) {
        guard globalFilter != filter else { return }
        globalFilter = filter
        search(query)
    }

    private var needle: String { query.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() }

    /// Keep the previous answer dimmed while typing. The account, session,
    /// query, filter and cursor must all still match when a page arrives.
    public func search(_ text: String) {
        query = text
        searchTask?.cancel()
        loadingGlobalPage = false
        searching = false
        guard globalFilter.accepts(needle) else {
            global = nil
            seenCursors.removeAll()
            return
        }
        if global?.query == needle, global?.filter == globalFilter, global?.failed == false { return }
        requestGlobalPage(first: true)
    }

    func requestGlobalPage(first: Bool = false, retry: Bool = false) {
        guard !searching, !loadingGlobalPage, let account, current(account),
              !store.locked, globalFilter.accepts(needle) else { return }
        let fresh = first || (retry && global?.next.isEmpty != false)
        let cursor = fresh ? "" : global?.next ?? ""
        guard fresh || (!cursor.isEmpty && global?.query == needle && global?.filter == globalFilter) else { return }
        let revision = store.revision, term = needle, filter = globalFilter
        if fresh { searching = true } else { loadingGlobalPage = true }
        searchTask = Task { [weak self] in
            if fresh && !retry {
                do { try await Task.sleep(for: .milliseconds(500)) } catch { return }
            }
            guard !Task.isCancelled, let self else { return }
            defer { if !Task.isCancelled { self.searching = false; self.loadingGlobalPage = false } }
            let (found, replace) = await TGSearchResults.page(cursor) { offset in
                guard !Task.isCancelled, self.current(account), !self.store.locked, self.store.revision == revision,
                      self.needle == term, self.globalFilter == filter else { throw CancellationError() }
                return try await self.api.bound(to: account).globalPage(account: .string(account), query: .string(term),
                    offset: .string(offset), kind: .string(filter.kind), scope: .string(filter.scope),
                    minDate: .number(Double(filter.minDate)), maxDate: .number(Double(filter.maxDate)), archived: .bool(filter.archived))
            }
            guard !Task.isCancelled, self.current(account), !self.store.locked, self.store.revision == revision,
                  self.needle == term, self.globalFilter == filter else { return }
            guard let found, let rows = found["messages"]?.array else {
                if fresh { self.global = TGSearchResults(query: term, chats: [], messages: [], failed: true, filter: filter) }
                else {
                    if replace { self.global?.next = "" }
                    self.global?.failed = true
                }
                return
            }
            if replace { self.seenCursors.removeAll() } else { self.seenCursors.insert(cursor) }
            var messages = replace ? [] : self.global?.messages ?? []
            var ids = Set(messages.map { [$0.peer, $0.message] })
            for item in rows {
                guard let peer = item["peer"]?.int, let message = TGMessage(item["message"]),
                      ids.insert([peer, message.id]).inserted else { continue }
                let preview = message.body.isEmpty ? message.sharedTitle : message.body
                messages.append(TGFoundMessage(peer: peer, name: item["name"]?.string ?? "", text: preview,
                    date: message.date, emoji: message.emoji, index: messages.count, message: message.id, topicID: message.topicID))
            }
            var chats = replace ? [] : self.global?.chats ?? []
            var seen = Set(chats.map(\.id))
            chats += TGChat.list(found["chats"]).filter { seen.insert($0.id).inserted }
            let next = found["next"]?.string ?? ""
            self.global = TGSearchResults(query: term, chats: chats, messages: messages,
                                          next: self.seenCursors.contains(next) ? "" : next, filter: filter)
        }
    }

    /// One action on a chat: its local change at once, the core's answer later; undone if it fails.
    @discardableResult
    private func act(_ change: () -> Void, _ work: @escaping () async throws -> JSONValue) async -> Bool {
        guard let account, current(account), !Task.isCancelled else { return false }
        let generation = loadGeneration
        change()
        do {
            let result = try await work()
            guard current(account), generation == loadGeneration else { return false }
            if result["queued"]?.bool == true {
                store.toast = store.t("Accion guardada; se enviara al volver la conexion.")
            }
            return true
        } catch {
            guard current(account), generation == loadGeneration, !Task.isCancelled else { return false }
            store.toast = store.failureText(error) ?? store.toast
            TGHaptics.error()
            await load(account)
            if archived != nil { await loadArchived() }
            return false
        }
    }

    func forumMode(_ unified: Bool, for peer: Int64) {
        patch(peer) { $0.forumAsMessages = unified }
    }

    private func patch(_ peer: Int64, _ change: (inout TGChat) -> Void) {
        if let index = chats.firstIndex(where: { $0.id == peer }) { change(&chats[index]) }
        if let index = archived?.firstIndex(where: { $0.id == peer }) { change(&archived![index]) }
    }

    private static func peer(_ chat: TGChat) -> JSONValue { .number(Double(chat.id)) }

    func reactionCount(_ count: Int, for peer: Int64) {
        if chat(peer)?.reactions != count { patch(peer) { $0.reactions = count } }
    }

    func sender(_ id: Int64?, name: String, for peer: Int64) {
        patch(peer) {
            $0.senderID = id
            $0.senderName = name
        }
    }

    func mentionCount(_ count: Int, for peer: Int64) {
        if chat(peer)?.mentions != count { patch(peer) { $0.mentions = count } }
    }

    func pollVoteCount(_ count: Int, for peer: Int64) {
        if chat(peer)?.pollVotes != count { patch(peer) { $0.pollVotes = count } }
    }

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
            guard let owner = account, current(owner) else { return }
            folderVersion &+= 1
            let generation = loadGeneration, version = folderVersion
            await act({
                if let index = folders.firstIndex(where: { $0.id == folder }) {
                    folders[index].pins.removeAll { $0 == chat.id }
                    if value { folders[index].pins.insert(chat.id, at: 0) }
                }
            }) {
                let answer = try await self.api.folderPin(folder: .number(Double(folder)), peer: Self.peer(chat),
                                                          account: .string(owner), pinned: .bool(value))
                guard self.current(owner), generation == self.loadGeneration, version == self.folderVersion,
                      !Task.isCancelled else { return answer }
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
        guard let owner = account, current(owner) else { return }
        if chat.pinFolder != nil { folderVersion &+= 1 }
        let generation = loadGeneration, version = folderVersion, archive = archiveGeneration
        let account = JSONValue.string(owner)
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
            // 5.1: only the last answer is laid over the order: each step's answer put the pin back one place short
            // of where it was dropped, so a pin moved by several places bounced back and forth.
            for _ in 0..<abs(steps) {
                guard self.current(owner), generation == self.loadGeneration, !Task.isCancelled else { return answer }
                if let folder = chat.pinFolder {
                    answer = try await self.api.folderPin(folder: .number(Double(folder)), peer: Self.peer(chat),
                                                          account: account, direction: direction)
                } else {
                    answer = try await self.api.movePin(peer: Self.peer(chat), direction: direction, account: account)
                }
            }
            guard self.current(owner), generation == self.loadGeneration, !Task.isCancelled else { return answer }
            if chat.pinFolder != nil, version == self.folderVersion { self.adoptFolders(answer) }
            if chat.archived, archive == self.archiveGeneration, self.archived != nil { await self.loadArchived() }
            return answer
        }
    }

    /// 4.2: the folders as a call of the folder editor answered them.
    func adoptFolders(_ value: JSONValue) {
        guard value.array != nil else { return }
        // 5.1: the same folders again redraw nothing, and the folder of before the lock comes back here too.
        adoptFolders(TGFolder.list(value))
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
        let done = await act({
            chats.removeAll { $0.id == chat.id }
            archived?.removeAll { $0.id == chat.id }
        }) {
            switch label {
            case "Leave": try await self.api.leaveChat(peer: Self.peer(chat))
            case "Cerrar chat secreto": try await self.api.secretDiscard(peer: Self.peer(chat), deleteHistory: .bool(true))
            default: try await self.api.deleteChat(peer: Self.peer(chat))
            }
        }
        if done { removed = TGRemovedChat(peer: chat.id, serial: (removed?.serial ?? 0) &+ 1) }
        return done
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

    /// `quiet`: the sheet already shows the folders it knows; a failure only keeps them.
    func loadMembership(_ request: TGChatActionRequest, quiet: Bool = false) async -> [TGFolder]? {
        guard valid(request) else { return nil }
        do {
            let value = try await api.folders(refresh: .bool(true), account: .string(request.account))
            guard valid(request), !Task.isCancelled else { return nil }
            adoptFolders(value)
            return TGFolder.list(value)
        } catch {
            if valid(request), !quiet { store.toast = store.failureText(error) ?? store.toast }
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
    private var refreshQueued = false

    init(_ chats: TGChatList, peer: Int64) {
        self.chats = chats
        self.peer = peer
        chat = chats.chat(peer)
        typing = chats.isTyping(peer)
        // objectWillChange comes before the change: read the list once it is done.
        watching = chats.objectWillChange.sink { [weak self] _ in
            // All changes in this turn of the main queue have the same
            // final snapshot. Only the latest peer needs a lookup.
            guard let self, !self.refreshQueued else { return }
            self.refreshQueued = true
            DispatchQueue.main.async { [weak self] in
                guard let self else { return }
                self.refreshQueued = false
                self.refresh()
            }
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
