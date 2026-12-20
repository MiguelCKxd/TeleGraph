// 4.0 phase 3m: members and administration of groups and channels, as app.js's manageCommunity (the group's
// or channel's «Ajustes»), inviteCommunityMembers, discussionGroups, communityMembers (the members, by tab,
// searched and 50 at a time) and communityMember (what an administrator may do with one of them). As
// native/android/App/TGCommunity.kt; TGCommunityViews.swift draws it.
import Foundation

/// A group or channel as its profile gives it (Core.api_profile): what the account may change there and how
/// it is set now.
public struct TGCommunityInfo: Hashable, Sendable {
    public var id: Int64
    public var name = "", kind = "", about = "", username = ""
    public var editInfo = false, changeUsername = false, setTTL = false, ban = false, manageReactions = false
    public var invite = false, viewMembers = false, addAdmins = false, creator = false, addMembers = false
    public var linkDiscussion = false
    /// A supergroup or a channel (Telegram's Channel); a basic group is not.
    public var channel = false
    public var forum = false, photo = false
    public var ttl = 0, slowmode = 0
    public var reactions = "all"

    public var group: Bool { kind == "group" }

    /// «Ajustes» shows (app.js profileView's canManage).
    public var manages: Bool {
        editInfo || ban || setTTL || manageReactions || changeUsername || invite || addMembers || linkDiscussion
    }

    /// A member's row opens what an administrator may do with them; else their profile.
    public var managesMembers: Bool { addAdmins || ban }

    /// The tabs of «Members»: restricted and removed ones only where the account may ban.
    public var memberTabs: [(String, String)] {
        [("members", "Members"), ("admins", "Administrators")]
            + (channel && ban ? [("restricted", "Restricted"), ("removed", "Removed")] : [])
    }

    init?(_ value: JSONValue?) {
        guard let value, let id = value["id"]?.int else { return nil }
        let kind = value["kind"]?.string ?? ""
        guard kind == "group" || kind == "channel" else { return nil }
        self.id = id
        self.kind = kind
        let rights = value["rights"]
        func right(_ key: String) -> Bool { rights?[key]?.bool ?? false }
        func flag(_ key: String) -> Bool { value[key]?.bool ?? false }
        name = value["name"]?.string ?? ""
        about = value["about"]?.string ?? ""
        username = value["usernames"]?.array?.first?.string ?? ""
        editInfo = right("can_edit_info")
        changeUsername = right("can_change_username")
        setTTL = right("can_set_ttl")
        ban = right("can_ban")
        manageReactions = right("can_manage_reactions")
        invite = right("can_invite")
        viewMembers = right("can_view_members")
        addAdmins = flag("add_admins")
        creator = flag("creator")
        addMembers = flag("can_add_members")
        linkDiscussion = flag("can_link_discussion")
        channel = flag("is_channel")
        forum = flag("forum")
        photo = flag("has_photo")
        ttl = Int(value["ttl"]?.int ?? 0)
        slowmode = Int(value["slowmode"]?.int ?? 0)
        reactions = value["reactions"]?.string ?? "all"
    }
}

/// A member in the list (Core.api_members).
public struct TGMember: Identifiable, Hashable, Sendable {
    public let id: Int64
    public let name: String
    public var role = "", rank = "", status = ""

    init?(_ value: JSONValue) {
        guard let id = value["id"]?.int else { return nil }
        self.id = id
        name = value["name"]?.string ?? String(id)
        role = value["role"]?.string ?? ""
        rank = value["rank"]?.string ?? ""
        status = value["status"]?.string ?? ""
    }

    /// «Administrator · Android · en línea» (communityMembers' row).
    func line(_ t: (String) -> String) -> String {
        [role.isEmpty ? "" : t(role), rank, status].filter { !$0.isEmpty }.joined(separator: " · ")
    }

    var chat: TGChat {
        var chat = TGChat(id: id, name: name)
        chat.kind = "user"
        return chat
    }

    static func list(_ value: JSONValue?) -> [TGMember] { value?.array?.compactMap { TGMember($0) } ?? [] }
}

/// A right or a permission of a form: on or off, and whether the account may give it.
public struct TGRight: Identifiable, Hashable, Sendable {
    public let key: String
    public let label: String
    public let on: Bool
    public var grantable = true
    public var id: String { key }

    init(key: String, label: String, on: Bool, grantable: Bool = true) {
        self.key = key
        self.label = label
        self.on = on
        self.grantable = grantable
    }

    /// `[key, label, on, grantable?]` rows, as the core sends them.
    static func list(_ value: JSONValue?) -> [TGRight] {
        (value?.array ?? []).compactMap { row in
            guard let parts = row.array, let key = parts.first?.string else { return nil }
            return TGRight(key: key, label: parts.count > 1 ? parts[1].string ?? key : key, on: parts.count > 2 ? parts[2].bool ?? false : false,
                           grantable: parts.count > 3 ? parts[3].bool ?? true : true)
        }
    }

    /// Only what the form changed, as the core takes it (`{key: on}`).
    static func changes(_ rows: [TGRight], _ chosen: [String: Bool]) -> [String: JSONValue] {
        var found: [String: JSONValue] = [:]
        for row in rows {
            if let value = chosen[row.key], value != row.on { found[row.key] = .bool(value) }
        }
        return found
    }
}

/// One member as Core.api_member gives it: their role, what the account may do with them and their rights.
public struct TGMemberDetails: Hashable, Sendable {
    public var role = "", rank = ""
    public var canAdmin = false, canBan = false
    /// In a basic group: administrator or not, and only «Remove member».
    public var basic = false
    public var canRestrict = false
    public var adminRights: [TGRight] = []
    public var permissions: [TGRight] = []
    /// Until when a restriction or a ban lasts (seconds since 1970); nil for ever.
    public var until: Int64?

    public var removed: Bool { role == "Removed" }

    /// The rights of «Administrator permissions»: in a basic group, only being one.
    func adminRows(_ t: (String) -> String) -> [TGRight] {
        basic ? [TGRight(key: "administrator", label: t("Administrator"), on: role == "Administrator")] : adminRights
    }

    init?(_ value: JSONValue?) {
        guard let value, value.object != nil else { return nil }
        role = value["role"]?.string ?? ""
        rank = value["rank"]?.string ?? ""
        canAdmin = value["can_admin"]?.bool ?? false
        canBan = value["can_ban"]?.bool ?? false
        basic = value["basic"]?.bool ?? false
        canRestrict = value["can_restrict"]?.bool ?? false
        adminRights = TGRight.list(value["admin_rights"])
        permissions = TGRight.list(value["permissions"])
        until = value["until"]?.int
    }
}

/// A group a channel's discussion may be (Core.api_discussion_groups).
public struct TGDiscussionGroup: Hashable, Sendable {
    public let id: Int64
    public let name: String
    public let basic: Bool
}

/// The channel's linked discussion group (Telegram's own id, `linked`) and the groups it may be.
public struct TGLinkedChats: Hashable, Sendable {
    public let linked: Int64?
    public let groups: [TGDiscussionGroup]

    /// The linked group as a chat id (app.js: -1000000000000 - linked).
    public var existing: Int64? { linked.map { -1_000_000_000_000 - $0 } }
    /// The groups it could be instead.
    public var others: [TGDiscussionGroup] { groups.filter { $0.id != existing } }
}

/// «Ajustes»'s choices (manageCommunity), by the text they show.
public enum TGCommunityAction: String, Sendable {
    case forumOn = "Activar temas", forumOff = "Desactivar temas", title = "Edit title", about = "Description"
    case photo = "Change photo", removePhoto = "Remove photo", username = "Change username", ttl = "Auto-delete messages"
    case permissions = "Permissions", slowmode = "Slow mode", reactions = "Reactions", add = "Add members"
    case invite = "Invite link", linked = "Manage linked chats"
}

/// What a member's sheet offers (communityMember).
public enum TGMemberAction: String, Sendable {
    case profile = "Contact card", admin = "Administrator permissions", restrict = "Apply member permissions"
    case unrestrict = "Remove restrictions", remove = "Remove member", ban = "Ban member", unban = "Unban member"

    var danger: Bool { self == .remove || self == .ban }
}

/// One choice of a sheet of choices: what it says and the value it sets.
public struct TGCommunityChoice: Hashable, Sendable {
    public let value: JSONValue
    public let label: String
    public var chosen = false
}

/// The sheet over the profile or the members.
@available(iOS 17.0, *)
struct TGCommunitySheet: Identifiable {
    enum Kind {
        /// «Ajustes»: its choices in order.
        case manage([TGCommunityAction])
        /// The title, the description or the username.
        case text(field: String, title: String, value: String, limit: Int)
        /// Auto-delete, slow mode or reactions.
        case choose(field: String, title: String, choices: [TGCommunityChoice])
        /// What members may do by default.
        case permissions([TGRight])
        /// «Add members»: the contacts, `limit` at once (one in a basic group).
        case invite([TGContact], limit: Int)
        /// A new invite link, to copy.
        case link(String)
        /// «Manage linked chats».
        case discussion(TGLinkedChats)
        /// A member's sheet, with what the account may do with them.
        case member(TGMember, TGMemberDetails, [TGMemberAction])
        /// «Administrator permissions» of a member, with their title.
        case admin(TGMember, TGMemberDetails)
        /// «Apply member permissions» (restrict) or «Ban member» (ban), each with how long.
        case restrict(TGMember, TGMemberDetails, action: String, durations: [TGCommunityChoice])
    }

    let id = UUID()
    let kind: Kind
}

/// A question before something that cannot be undone at once (confirmThen).
@available(iOS 17.0, *)
struct TGCommunityQuestion: Identifiable {
    let id = UUID()
    let text: String
    let danger: Bool
    let action: @MainActor () async -> Void
}

/// Somewhere to go from a sheet: a chat (the linked group, a forum just made) or a member's profile.
public enum TGCommunityOpen: Hashable, Sendable {
    case chat(TGChat)
    case profile(TGChat)
}

/// A group's or channel's management on one screen (its profile or its members): the sheet it shows and what
/// each choice does. `changed` runs after a change Telegram accepted (the profile or the list again).
@available(iOS 17.0, *)
@MainActor
final class TGCommunity: ObservableObject {
    let store: TGStore
    let peer: Int64
    private let account: String?
    @Published var sheet: TGCommunitySheet?
    @Published var question: TGCommunityQuestion?
    /// Where to go once the sheet has gone.
    @Published var open: TGCommunityOpen?
    /// «Change photo»: the system's photo picker.
    @Published var picking = false
    /// The group or channel as its profile last said.
    var info: TGCommunityInfo?
    var changed: @MainActor () async -> Void = {}
    private var busy = false
    /// What comes once the sheet up has gone (another sheet, a question, or work).
    private var next: (() -> Void)?

    init(store: TGStore, peer: Int64) {
        self.store = store
        self.peer = peer
        account = store.account
    }

    private var current: Bool { store.account == account && !store.locked }
    private var number: JSONValue { .number(Double(peer)) }
    private var owner: JSONValue? { account.map(JSONValue.string) }

    /// `wanted` once the sheet up (if any) has gone: SwiftUI shows one at a time.
    private func show(_ wanted: TGCommunitySheet.Kind) {
        let sheet = TGCommunitySheet(kind: wanted)
        if self.sheet == nil, question == nil {
            self.sheet = sheet
        } else {
            next = { [weak self] in self?.sheet = sheet }
            self.sheet = nil
        }
    }

    private func ask(_ text: String, danger: Bool, _ action: @escaping @MainActor () async -> Void) {
        let wanted = TGCommunityQuestion(text: text, danger: danger, action: action)
        if sheet == nil {
            question = wanted
        } else {
            next = { [weak self] in self?.question = wanted }
            sheet = nil
        }
    }

    private func go(_ place: TGCommunityOpen) {
        if sheet == nil {
            open = place
        } else {
            next = { [weak self] in self?.open = place }
            sheet = nil
        }
    }

    /// The sheet went: what was waiting for it comes now.
    func sheetGone() {
        let work = next
        next = nil
        work?()
    }

    /// A choice of a sheet: it goes, then `work` starts.
    func then(_ work: @escaping @MainActor () async -> Void) {
        next = { Task { await work() } }
        sheet = nil
    }

    /// One call to the core, or nil once it has said what failed.
    private func call(_ work: () async throws -> JSONValue) async -> JSONValue? {
        guard current else { return nil }
        do {
            let result = try await work()
            guard current else { return .none }
            return result
        } catch {
            if current {
                store.toast = store.failureText(error) ?? store.toast
                TGHaptics.error()
            }
            return nil
        }
    }

    // MARK: «Ajustes» (manageCommunity)

    /// Its choices, those the account may use, in app.js's order.
    func actions(_ info: TGCommunityInfo) -> [TGCommunityAction] {
        var found: [TGCommunityAction] = []
        if info.creator && info.group { found.append(info.forum ? .forumOff : .forumOn) }
        if info.editInfo {
            found += [.title, .about, .photo]
            if info.photo { found.append(.removePhoto) }
        }
        if info.changeUsername { found.append(.username) }
        if info.setTTL { found.append(.ttl) }
        if info.ban && info.group { found.append(.permissions) }
        if info.ban && info.group && info.channel { found.append(.slowmode) }
        if info.manageReactions { found.append(.reactions) }
        if info.addMembers { found.append(.add) }
        if info.invite { found.append(.invite) }
        if info.linkDiscussion { found.append(.linked) }
        return found
    }

    /// «Ajustes» from the profile.
    func manage(_ info: TGCommunityInfo) {
        self.info = info
        TGHaptics.tap()
        show(.manage(actions(info)))
    }

    /// One of «Ajustes»'s choices, once its sheet has gone.
    func choose(_ action: TGCommunityAction) async {
        guard let info else { return }
        let t = store.t
        switch action {
        case .forumOn, .forumOff:
            ask(t(info.forum ? "Volver a mostrar todos los mensajes juntos"
                  : "Organizar este grupo por temas. Un grupo básico se convertirá en supergrupo."), danger: false) {
                await self.toggleForum(!info.forum, migrate: !info.channel)
            }
        case .title: show(.text(field: "title", title: t("Edit title"), value: info.name, limit: 128))
        case .about: show(.text(field: "about", title: t("Description"), value: info.about, limit: 255))
        case .username: show(.text(field: "username", title: t("Change username"), value: info.username, limit: 32))
        case .photo: picking = true
        case .removePhoto: ask(t("Remove photo") + "?", danger: true) { _ = await self.change("photo") }
        case .ttl:
            show(.choose(field: "ttl", title: t("Auto-delete messages"), choices: [(0, "Off"), (86400, "1 day"), (604800, "1 week"),
                                                                                    (2678400, "1 month")].map { value, label in
                TGCommunityChoice(value: .number(Double(value)), label: t(label), chosen: info.ttl == value)
            }))
        case .slowmode:
            show(.choose(field: "slowmode", title: t("Slow mode"),
                         choices: [TGCommunityChoice(value: .number(0), label: t("Off"), chosen: info.slowmode == 0)]
                            + [10, 30, 60, 300, 900, 3600].map {
                                TGCommunityChoice(value: .number(Double($0)), label: seconds($0), chosen: info.slowmode == $0)
                            }))
        case .reactions:
            show(.choose(field: "reactions", title: t("Reactions"), choices: [("all", "All"), ("none", "Off")].map { value, label in
                TGCommunityChoice(value: .string(value), label: t(label), chosen: info.reactions == value)
            }))
        case .permissions: await permissions()
        case .add: await invite()
        case .invite: await inviteLink()
        case .linked: await discussion()
        }
    }

    /// «10 s», «3.600 s» (app.js: Intl's unit «second»).
    private func seconds(_ value: Int) -> String {
        let formatter = NumberFormatter()
        formatter.locale = TGJoined.locale(store.language)
        formatter.numberStyle = .decimal
        return (formatter.string(from: NSNumber(value: value)) ?? String(value)) + " s"
    }

    /// One setting of the group or channel (group_change); the answer, or nil once it said what failed.
    func change(_ field: String, value: JSONValue? = nil, key: String? = nil) async -> JSONValue? {
        guard !busy else { return nil }
        busy = true
        defer { busy = false }
        guard let result = await call({
            try await store.client.groupChange(peer: number, field: .string(field), value: value, key: key.map(JSONValue.string),
                                               account: owner)
        }) else { return nil }
        TGHaptics.success()
        await changed()
        return result
    }

    /// A text form's «Guardar»: done when Telegram took it.
    func save(_ field: String, _ text: String) async -> Bool { await change(field, value: .string(text)) != nil }

    /// A choice of auto-delete, slow mode or reactions.
    func set(_ field: String, _ value: JSONValue) async { _ = await change(field, value: value) }

    /// A picture from the system's picker: sent to the core, then the group's photo.
    func picked(_ file: URL) async {
        guard current else { return }
        let answer: JSONValue
        do {
            answer = try await store.client.upload(file, name: file.lastPathComponent.isEmpty ? "photo.jpg" : file.lastPathComponent)
        } catch {
            if current { store.toast = store.failureText(error) ?? store.toast }
            return
        }
        guard let key = answer["result"]?["key"]?.string else {
            store.toast = store.t("Error")
            return
        }
        await photo(key)
    }

    /// A picture staged in the core under `key` becomes the group's photo; dropped when that fails.
    func photo(_ key: String) async {
        if await change("photo", key: key) == nil { _ = try? await store.client.discardFiles(keys: .array([.string(key)])) }
    }

    /// «Permissions»: what members may do by default.
    private func permissions() async {
        guard let rows = await call({ try await store.client.communityPermissions(peer: number) }) else { return }
        show(.permissions(TGRight.list(rows)))
    }

    /// «Guardar» of «Permissions»: only what changed; nothing changed closes it.
    func savePermissions(_ rows: [TGRight], _ chosen: [String: Bool]) async -> Bool {
        let changes = TGRight.changes(rows, chosen)
        if changes.isEmpty { return true }
        return await change("permissions", value: .object(changes)) != nil
    }

    /// «Add members»: the contacts, fifty at once in a supergroup or channel, one in a basic group.
    private func invite() async {
        guard let contacts = await call({ try await store.client.contacts() }) else { return }
        show(.invite((contacts.array ?? []).compactMap { TGContact($0) }, limit: info?.channel == true ? 50 : 1))
    }

    /// «Confirm» of «Add members»: says how many Telegram let in.
    func addMembers(_ people: [Int64]) async -> Bool {
        guard !people.isEmpty else {
            store.toast = store.t("Selecciona participantes en la lista.")
            return false
        }
        guard let result = await call({
            try await store.client.membersAdd(peer: number, users: .array(people.map { .number(Double($0)) }), account: owner)
        }) else { return false }
        let missing = Int(result["missing"]?.int ?? 0)
        store.toast = missing > 0 ? store.t("Add members") + " · \(people.count - missing)/\(people.count)" : store.t("Saved.")
        TGHaptics.success()
        await changed()
        return true
    }

    /// «Invite link»: a new one, to copy.
    private func inviteLink() async {
        if let link = await change("invite")?["link"]?.string, !link.isEmpty { show(.link(link)) }
    }

    /// «Activar temas» or «Desactivar temas»; the group (a supergroup now, maybe) opens.
    private func toggleForum(_ enabled: Bool, migrate: Bool) async {
        guard let result = await call({
            try await store.client.forumToggle(peer: number, enabled: .bool(enabled), migrate: .bool(migrate), account: owner)
        }) else { return }
        TGHaptics.success()
        await changed()
        if let chat = TGChat(result) { go(.chat(chat)) }
    }

    /// «Manage linked chats»: the channel's discussion group and the groups it could be.
    private func discussion() async {
        guard let result = await call({ try await store.client.discussionGroups(peer: number) }) else { return }
        let groups = (result["items"]?.array ?? []).compactMap { item -> TGDiscussionGroup? in
            guard let id = item["id"]?.int else { return nil }
            return TGDiscussionGroup(id: id, name: item["name"]?.string ?? "", basic: item["basic"]?.bool ?? false)
        }
        show(.discussion(TGLinkedChats(linked: result["linked"]?.int, groups: groups)))
    }

    /// «Open linked group».
    func openLinked(_ data: TGLinkedChats) {
        guard let id = data.existing else { return }
        var chat = TGChat(id: id, name: data.groups.first { $0.id == id }?.name ?? store.t("Link discussion group"))
        chat.kind = "group"
        go(.chat(chat))
    }

    /// «Unlink discussion group» or a group of the list, each after its question.
    func askLink(_ data: TGLinkedChats, _ group: TGDiscussionGroup?) {
        let t = store.t
        let text = group.map {
            $0.name + " · " + t($0.basic ? "Linking makes the discussion history visible to new members. A basic group must be upgraded first."
                                 : "Link this discussion group and make its history visible?")
        } ?? t("Unlink discussion group") + "?"
        ask(text, danger: group == nil) {
            _ = await self.saveMember {
                try await self.store.client.setDiscussion(peer: self.number, group: group.map { .number(Double($0.id)) },
                                                          expected: data.linked.map { .number(Double($0)) },
                                                          expose: .bool(group != nil), migrate: .bool(group?.basic == true),
                                                          account: self.owner)
            }
        }
    }

    // MARK: a member (communityMember)

    /// A member's row: what an administrator may do with them, or their profile.
    func member(_ member: TGMember, manages: Bool) async {
        TGHaptics.tap()
        guard manages else { return go(.profile(member.chat)) }
        guard let answer = await call({
            try await store.client.member(peer: number, user: .number(Double(member.id)), account: owner)
        }), let details = TGMemberDetails(answer) else { return }
        show(.member(member, details, memberActions(details)))
    }

    /// What the account may do with them, in app.js's order.
    func memberActions(_ details: TGMemberDetails) -> [TGMemberAction] {
        var found: [TGMemberAction] = [.profile]
        if details.canAdmin && !details.removed { found.append(.admin) }
        if details.canRestrict && !details.removed { found.append(.restrict) }
        if details.canBan && details.role == "Restricted" { found.append(.unrestrict) }
        if details.canBan && !details.removed { found.append(.remove) }
        if details.canBan && !details.basic && !details.removed { found.append(.ban) }
        if details.canBan && details.removed { found.append(.unban) }
        return found
    }

    /// One choice of a member's sheet, once it has gone.
    func act(_ member: TGMember, _ details: TGMemberDetails, _ action: TGMemberAction) {
        switch action {
        case .profile: go(.profile(member.chat))
        case .admin: show(.admin(member, details))
        case .restrict: show(.restrict(member, details, action: "restrict", durations: durations(details, "restrict")))
        case .ban: show(.restrict(member, details, action: "ban", durations: durations(details, "ban")))
        case .unrestrict, .remove, .unban:
            let verb = action == .remove ? "remove" : "unban"
            ask(store.t(action.rawValue) + ": " + member.name + "?", danger: action.danger) {
                _ = await self.saveMember {
                    try await self.store.client.memberRestrict(peer: self.number, user: .number(Double(member.id)),
                                                               action: .string(verb), account: self.owner)
                }
            }
        }
    }

    /// How long a restriction or a ban lasts: for ever, an hour, a day, a week, or until when it ends now.
    func durations(_ details: TGMemberDetails, _ action: String, now: Int64 = Int64(Date().timeIntervalSince1970)) -> [TGCommunityChoice] {
        let t = store.t
        var choices = [TGCommunityChoice(value: .string(""), label: t("Forever"), chosen: true),
                       TGCommunityChoice(value: .number(3600), label: t("For 1 hour")),
                       TGCommunityChoice(value: .number(86400), label: t("For 1 day")),
                       TGCommunityChoice(value: .number(604800), label: t("For 7 days"))]
        if action == "restrict", let until = details.until, until - now >= 60 {
            let formatter = DateFormatter()
            formatter.locale = TGJoined.locale(store.language)
            formatter.dateStyle = .medium
            formatter.timeStyle = .short
            choices[0].chosen = false
            choices.insert(TGCommunityChoice(value: .string("current"),
                                             label: formatter.string(from: Date(timeIntervalSince1970: TimeInterval(until))), chosen: true), at: 0)
        }
        return choices
    }

    /// «Guardar» of «Administrator permissions»: only what changed; nothing at all just closes it.
    func saveAdmin(_ member: TGMember, _ details: TGMemberDetails, _ chosen: [String: Bool], rank: String) async -> Bool {
        let changes = TGRight.changes(details.adminRows(store.t), chosen)
        let title = !details.basic && rank != details.rank ? rank : nil
        if changes.isEmpty && title == nil { return true }
        return await saveMember {
            try await self.store.client.memberAdmin(peer: self.number, user: .number(Double(member.id)), changes: .object(changes),
                                                    rank: title.map(JSONValue.string), account: self.owner)
        }
    }

    /// «Confirm» of «Apply member permissions» or «Ban member»: what changed and for how long.
    func saveRestriction(_ member: TGMember, _ details: TGMemberDetails, action: String, _ chosen: [String: Bool],
                         duration: JSONValue, now: Int64 = Int64(Date().timeIntervalSince1970)) async -> Bool {
        let changes = TGRight.changes(action == "restrict" ? details.permissions : [], chosen)
        let seconds: JSONValue? = switch duration {
        case .string("current"): .number(Double(max(60, (details.until ?? now) - now)))
        case .string(""): nil
        default: duration
        }
        return await saveMember {
            try await self.store.client.memberRestrict(peer: self.number, user: .number(Double(member.id)),
                                                       changes: action == "restrict" ? .object(changes) : nil,
                                                       action: .string(action), duration: seconds, account: self.owner)
        }
    }

    private func saveMember(_ work: () async throws -> JSONValue) async -> Bool {
        guard !busy else { return false }
        busy = true
        defer { busy = false }
        guard await call(work) != nil else { return false }
        TGHaptics.success()
        await changed()
        return true
    }
}

/// The members of a group or channel (communityMembers): one tab at a time, searched (a moment after the
/// last letter) and 50 at a time.
@available(iOS 17.0, *)
@MainActor
final class TGMembers: ObservableObject {
    let store: TGStore
    let peer: Int64
    let tabs: [(String, String)]
    private let account: String?
    @Published private(set) var mode = "members"
    @Published var query = "" {
        didSet { if query != oldValue { reload() } }
    }
    /// Nil while the first page comes.
    @Published private(set) var items: [TGMember]?
    @Published private(set) var more = false
    @Published private(set) var loading = false
    /// What failed, with «Reintentar» under it.
    @Published private(set) var failed: String?
    private var next = 0
    private var generation = 0
    private var waiting: Task<Void, Never>?

    init(store: TGStore, peer: Int64, tabs: [(String, String)]) {
        self.store = store
        self.peer = peer
        self.tabs = tabs
        account = store.account
    }

    private var current: Bool { store.account == account && !store.locked }
    /// The administrators' tab is not searched.
    var searches: Bool { mode != "admins" }

    func select(_ mode: String) {
        guard mode != self.mode else { return }
        self.mode = mode
        reload(wait: 0, clear: true)
    }

    /// The first page again, a moment later (app.js: 220 ms after the last change).
    /// 5.1: the rows on screen stay until the new page replaces them, unless the tab changed (`clear`). Emptied on
    /// every letter typed, the whole list turned into a spinner and came back scrolled to the top.
    func reload(wait: UInt64 = 220, clear: Bool = false) {
        waiting?.cancel()
        generation += 1
        let mine = generation
        if clear { items = nil }
        more = false
        next = 0
        failed = nil
        loading = true
        waiting = Task {
            if wait > 0 { try? await Task.sleep(nanoseconds: wait * 1_000_000) }
            guard !Task.isCancelled else { return }
            await load(0, mine)
        }
    }

    /// The next page, when the end of the list shows (or «Más»).
    func loadMore() {
        guard !loading, more else { return }
        loading = true
        let mine = generation
        Task { await load(next, mine) }
    }

    /// «Reintentar»: the page that failed.
    func retry() {
        guard items != nil else { return reload(wait: 0) }
        failed = nil
        loading = true
        let mine = generation
        Task { await load(next, mine) }
    }

    private func load(_ offset: Int, _ mine: Int) async {
        do {
            let result = try await store.client.members(peer: .number(Double(peer)), offset: .number(Double(offset)),
                                                        query: .string(searches ? query.trimmingCharacters(in: .whitespaces) : ""),
                                                        admins: .bool(mode == "admins"), mode: .string(mode == "admins" ? "members" : mode))
            guard mine == generation, current else { return }
            let found = TGMember.list(result["items"])
            let after = Int(result["next"]?.int ?? Int64(offset))
            // 5.0.1: a member repeated across two offset pages (someone joined or left meanwhile) gave the List
            // duplicate identities.
            let shown = offset == 0 ? [] : items ?? []
            var seen = Set(shown.map(\.id))
            items = shown + found.filter { seen.insert($0.id).inserted }
            more = result["more"]?.bool == true && after > offset
            next = after
            loading = false
            failed = nil
        } catch {
            guard mine == generation, current, !Task.isCancelled else { return }
            if offset == 0 { items = [] }
            loading = false
            failed = store.failureText(error) ?? failed
        }
    }
}
