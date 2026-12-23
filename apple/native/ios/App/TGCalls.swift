// 4.0 phase 3s: «Llamadas», as app.js: the call history (callsView), the call on now and its controls
// (drawNativeCall), a group's or channel's voice chat (groupCallSheet, drawGroupCall) with its participants, and a
// conference invitation (conferenceInvitation). The core keeps the call itself (CallKit and the system's audio stay as
// they were); this follows its snapshots (`native_call`, `group_call` events) and asks for its pictures while there is
// video. TGCallsViews.swift draws it in both designs; as native/android/App/TGCalls.kt.
import SwiftUI
import UIKit

/// A call that is on: a private one (`native_call`) or a group's (`group_call`), as app.js keeps them.
struct TGCall: Equatable {
    var token: String
    var state: String
    var peer: Int64
    var name = ""
    var video = false, remoteVideo = false, screen = false, muted = false
    var emojis = ""
    var canPip = false, canShareScreen = false
    /// A group call's own: a conference, whether you may manage it, and whether you only watch it.
    var conference = false, canManage = false, viewOnly = false

    var active: Bool { state == "active" }

    /// app.js CALL_STATUS: what the state says.
    static let statuses = ["incoming": "Incoming call", "preparing": "Calling…", "ringing": "Ringing…",
                           "connecting": "Connecting…", "active": "Connected"]

    /// A call that is on; nil for none (no token, idle or over), as receiveCall.
    static func from(_ value: JSONValue?) -> TGCall? {
        guard let value, let token = value["token"]?.string, !token.isEmpty,
              let state = value["state"]?.string, state != "idle", state != "ended" else { return nil }
        func flag(_ key: String) -> Bool { value[key]?.bool ?? false }
        var call = TGCall(token: token, state: state, peer: value["peer"]?.int ?? 0)
        call.name = value["name"]?.string ?? ""
        call.video = flag("video")
        call.remoteVideo = flag("remote_video")
        call.screen = flag("screen")
        call.muted = flag("muted")
        call.emojis = value["emojis"]?.string ?? ""
        call.canPip = flag("can_pip")
        call.canShareScreen = flag("can_share_screen")
        call.conference = flag("conference")
        call.canManage = flag("can_manage")
        call.viewOnly = flag("view_only")
        return call
    }
}

/// Someone in a group call, or invited to it (group_call_details).
struct TGCallPerson: Identifiable, Equatable {
    let id: Int64
    var name = ""
    var isSelf = false, invitation = false, raisedHand = false, video = false, screen = false, muted = false
    var canSetVolume = false
    var volume = 100

    init?(_ value: JSONValue) {
        guard let id = value["id"]?.int else { return nil }
        self.id = id
        func flag(_ key: String) -> Bool { value[key]?.bool ?? false }
        name = value["name"]?.string ?? ""
        isSelf = flag("is_self")
        invitation = flag("invitation")
        raisedHand = flag("raised_hand")
        video = flag("video")
        screen = flag("screen")
        muted = flag("muted")
        canSetVolume = flag("can_set_volume")
        volume = min(200, max(0, Int(value["volume"]?.int ?? 100)))
    }

    /// What the web shows beside the name: invited, hand raised, camera, screen and microphone.
    var marks: String {
        [invitation ? "Invited" : "", raisedHand ? "✋" : "", video ? "▣" : "", screen ? "▭" : "", muted ? "🔇" : "🎙"]
            .filter { !$0.isEmpty }.joined(separator: " ")
    }
}

/// A group call's participants and settings (group_call_details).
struct TGGroupCallDetails: Equatable {
    var people: [TGCallPerson] = []
    var title = ""
    var recording = false

    init(_ value: JSONValue) {
        people = value["items"]?.array?.compactMap(TGCallPerson.init) ?? []
        title = value["control"]?["title"]?.string ?? ""
        recording = value["control"]?["recording"]?.bool ?? false
    }

    var joined: Int { people.filter { !$0.invitation }.count }
}

/// Whether a group or channel has a voice chat now, and what you may do there (group_call_info).
struct TGGroupCallInfo: Equatable {
    var callID: Int64?
    var active = false, admin = false, subscribed = false, rtmp = false
    var scheduled: Double?
    var title = ""
    var participants = 0

    init(_ value: JSONValue) {
        callID = value["call_id"]?.int
        active = value["active"]?.bool ?? false
        admin = value["admin"]?.bool ?? false
        subscribed = value["subscribed"]?.bool ?? false
        rtmp = value["rtmp"]?.bool ?? false
        scheduled = value["scheduled"]?.double
        title = value["title"]?.string ?? ""
        participants = Int(value["participants_count"]?.int ?? 0)
    }
}

/// A conference invitation: whether it can still be joined (conference_invitation).
struct TGConferenceInfo: Equatable {
    var joinable = false
    var state = ""
    var title = ""
    var count = 0
    var participants: [String] = []

    init(_ value: JSONValue) {
        joinable = value["joinable"]?.bool ?? false
        state = value["state"]?.string ?? ""
        title = value["title"]?.string ?? ""
        count = Int(value["count"]?.int ?? 0)
        participants = value["participants"]?.array?.compactMap(\.string) ?? []
    }
}

/// One call of the history (calls).
struct TGCallRecord: Identifiable, Equatable {
    let peer: Int64
    let message: Int64
    var name = ""
    var date: Double = 0
    var outgoing = false, video = false, missed = false, conference = false
    var duration: Int?
    var outcome = ""

    var id: String { "\(peer):\(message)" }

    init?(_ value: JSONValue) {
        guard let peer = value["peer"]?.int, let message = value["id"]?.int else { return nil }
        self.peer = peer
        self.message = message
        name = value["name"]?.string ?? ""
        date = value["date"]?.double ?? 0
        outgoing = value["outgoing"]?.bool ?? false
        video = value["video"]?.bool ?? false
        missed = value["missed"]?.bool ?? false
        conference = value["conference"]?.bool ?? false
        duration = value["duration"]?.int.map { Int($0) }
        outcome = value["outcome_label"]?.string ?? ""
    }
}

/// Consecutive calls only. A different local day, status, caller or conference
/// always starts a new row. Pagination projects the merged records in server order.
struct TGRecentCalls: Identifiable, Equatable {
    let first: TGCallRecord
    private(set) var records: [TGCallRecord]
    var id: String { first.id }

    private init(_ record: TGCallRecord) {
        first = record
        records = [record]
    }

    static func grouped(_ records: [TGCallRecord], calendar: Calendar = .current) -> [Self] {
        var result: [Self] = []
        for record in records {
            if let previous = result.last?.first, !record.conference, !previous.conference,
               record.peer == previous.peer, record.missed == previous.missed,
               record.date > 0, previous.date > 0,
               calendar.isDate(Date(timeIntervalSince1970: record.date),
                               inSameDayAs: Date(timeIntervalSince1970: previous.date)) {
                result[result.count - 1].records.append(record)
            } else {
                result.append(Self(record))
            }
        }
        return result
    }

    var directions: [String] {
        if first.conference { return ["Conference call"] }
        if first.missed { return ["Missed"] }
        let mixed = records.contains { $0.outgoing != first.outgoing }
        let newest = first.outgoing ? "Outgoing" : "Incoming"
        return mixed ? [newest, first.outgoing ? "Incoming" : "Outgoing"] : [newest]
    }
}

/// Whole-history deletion is never inferred from an empty set or an invalid ID.
enum TGCallRemoval: Equatable {
    case entireHistory
    case entries([TGCallRecord])

    var confirmation: String {
        switch self {
        case .entireHistory: "Delete the entire call history and its service messages?"
        case .entries: "Delete these call entries and their service messages?"
        }
    }

    struct Batch: Equatable {
        let peer: Int64
        let ids: [Int64]
    }

    func batches() -> [Batch] {
        guard case .entries(let records) = self else { return [] }
        var result: [Batch] = []
        let byPeer = Dictionary(grouping: records, by: \.peer)
        for peer in byPeer.keys.sorted() {
            var seen = Set<Int64>()
            let ids = (byPeer[peer] ?? []).map(\.message).filter { $0 > 0 && seen.insert($0).inserted }
            for start in stride(from: 0, to: ids.count, by: 100) {
                result.append(Batch(peer: peer, ids: Array(ids[start..<min(start + 100, ids.count)])))
            }
        }
        return result
    }
}

/// Only a local, account-bound handle can revoke this exact link. The handle
/// is never put into the pasteboard, QR payload or share sheet.
struct TGCallLink: Identifiable, Equatable {
    let url: URL
    let token: String
    var id: URL { url }

    init?(_ value: JSONValue) {
        guard let link = value["link"]?.string, link.utf8.count < 540,
              link.range(of: #"^https://t\.me/call/[a-zA-Z0-9_-]{1,512}\z"#, options: .regularExpression) != nil,
              let url = URL(string: link), let token = value["token"]?.string, !token.isEmpty else { return nil }
        self.url = url
        self.token = token
    }
}

/// A contact to invite into a group call.
struct TGCallContact: Identifiable, Equatable {
    let id: Int64
    let name: String
    let username: String
}

/// The sheets of the calls, over any screen.
enum TGCallSheet: Identifiable {
    /// A group's or channel's voice chat: join it, start it, its reminder, end it (groupCallSheet).
    case group(TGChat, TGGroupCallInfo)
    /// Someone in the call (groupParticipantMenu).
    case person(TGCallPerson)
    /// «Volume (%)» of someone in the call.
    case volume(TGCallPerson)
    /// «Add members»: the contacts to invite.
    case invite([TGCallContact])
    /// A conference invitation (conferenceInvitation).
    case conference(peer: Int64, message: Int64, TGConferenceInfo)

    var id: String {
        switch self {
        case .group(let chat, _): "group:\(chat.id)"
        case .person(let person): "person:\(person.id)"
        case .volume(let person): "volume:\(person.id)"
        case .invite: "invite"
        case .conference(let peer, let message, _): "conference:\(peer):\(message)"
        }
    }
}

/// «m:ss» or «h:mm:ss» (app.js clockTime).
func tgClockTime(_ seconds: Int) -> String {
    let value = max(0, seconds)
    let (hours, minutes, rest) = (value / 3600, value / 60 % 60, value % 60)
    return hours > 0 ? String(format: "%d:%02d:%02d", hours, minutes, rest) : String(format: "%d:%02d", minutes, rest)
}

/// The calls of the account: the one on now, a group's, their pictures and their sheets.
@available(iOS 17.0, *)
@MainActor
public final class TGCalls: ObservableObject {
    /// Calls can be made from this device (call_state `available`), and group calls (group_call_state).
    @Published private(set) var available = false
    @Published private(set) var groupAvailable = false
    // Even an event clearing an already empty slot supersedes a pending snapshot.
    private var callRevision = 0, groupRevision = 0
    @Published private(set) var call: TGCall? { didSet { callRevision &+= 1 } }
    @Published private(set) var group: TGCall? { didSet { groupRevision &+= 1 } }
    @Published private(set) var details: TGGroupCallDetails?
    /// «Minimize»: the group call goes into a bubble.
    /// 5.1: the cameras' loop kept fetching and decoding pictures nobody saw while the call was a bubble (and
    /// republishing them re-rendered every screen watching the calls); it now stops there and comes back with the call.
    @Published var minimised = false {
        didSet { if minimised != oldValue { watchGroupFrames() } }
    }
    /// The pictures of the call: the other person's (or the shown participant's) and your camera's.
    @Published private(set) var remote: UIImage?
    @Published private(set) var local: UIImage?
    /// A group call's cameras, in Telegram's order (`tiles`).
    @Published private(set) var tiles: [(String, UIImage)] = []
    @Published var sheet: TGCallSheet?
    @Published var question: TGSettingQuestion?
    /// 5.1: the question on show is «End call for everyone?» from inside the call (it goes when the call does).
    private var askingEndAll = false
    let store: TGStore
    private var owner: String?
    private var next: (@MainActor () async -> Void)?
    private var frames: Task<Void, Never>?
    private var groupFrames: Task<Void, Never>?
    private var refresher: Task<Void, Never>?
    /// 5.1: «Cancelar» while a group call was still joining did nothing (there was no token to leave yet), so the
    /// call opened anyway. Now the join is marked abandoned: the placeholder goes at once, and when the core answers
    /// the call it joined is left instead of shown.
    private var abandoned: Int?
    private var joins = 0

    init(store: TGStore) { self.store = store }

    private var api: TGClient { store.client }
    func t(_ key: String) -> String { store.t(key) }
    private func current(_ account: String?) -> Bool { store.account == account && !store.locked && store.stage == .ready }
    private static func number(_ value: Int64) -> JSONValue { .number(Double(value)) }

    /// Calls in Settings > Advanced features.
    var featureOn: Bool { store.settings["advanced_features"]?["calls"]?.bool != false }
    /// «Calls» in the list's menu (call_history).
    var historyOn: Bool { store.settings["advanced_features"]?["call_history"]?.bool != false }

    /// «Call» and «Video call» in a chat's menu: someone else, not a secret chat (chatTools `dial`).
    func dials(_ chat: TGChat) -> Bool { available && featureOn && chat.kind == "user" && !chat.isSelf }
    /// «Call» and «Video call» of a profile: someone else, not a bot (app.js profile `dial`).
    func dials(_ profile: TGProfile) -> Bool { available && featureOn && profile.person && !profile.bot }
    /// «Group call» in a group's or channel's menu (chatTools `community`).
    func gathers(_ chat: TGChat) -> Bool { groupAvailable && featureOn && (chat.kind == "group" || chat.kind == "channel") }

    // MARK: following the account

    /// The stage, the lock or the account changed: what belonged to another goes, and the core is asked again.
    func follow() {
        let now = store.stage == .ready && !store.locked ? store.account : nil
        if now != owner || now == nil { clear() }
        owner = now
        if now != nil { Task { await refresh() } }
    }

    private func clear() {
        frames?.cancel(); groupFrames?.cancel(); refresher?.cancel()
        call = nil; group = nil; details = nil; minimised = false
        remote = nil; local = nil; tiles = []
        sheet = nil; question = nil; next = nil
        available = false; groupAvailable = false
        abandoned = nil
    }

    /// refreshCallState: whether calls work here, and the calls on now.
    func refresh() async {
        guard let account = store.account, current(account) else { return }
        let revision = store.revision, callsAtStart = callRevision
        let client = api.bound(to: account)
        let state = try? await client.callState()
        guard current(account), store.revision == revision, !Task.isCancelled else { return }
        if let state {
            available = state["available"]?.bool ?? false
            if callsAtStart == callRevision { receiveCall(state["call"]) }
        }
        let groupsAtStart = groupRevision
        guard let groupState = try? await client.groupCallState(), current(account),
              store.revision == revision, !Task.isCancelled else { return }
        groupAvailable = groupState["available"]?.bool ?? false
        if groupsAtStart == groupRevision { receiveGroup(groupState["call"]) }
    }

    /// The core's events about calls; false for the others.
    func receive(_ event: TGEvent) -> Bool {
        let matches = owner != nil && current(owner) && (event.account == nil || event.account == owner)
        switch event.type {
        case "native_call": if matches { receiveCall(event.data) }
        case "group_call": if matches { receiveGroup(event.data) }
        default: return false
        }
        return true
    }

    // MARK: a private call

    func receiveCall(_ snapshot: JSONValue?) {
        let was = call
        call = TGCall.from(snapshot)
        if was != nil, call == nil, let error = snapshot?["error"]?.string, !error.isEmpty { store.toast = error }
        if call?.token != was?.token || call?.active != was?.active || call?.video != was?.video
            || call?.remoteVideo != was?.remoteVideo || call?.screen != was?.screen { watchFrames(was: was) }
    }

    /// «Call» or «Video call» to someone.
    func start(_ peer: Int64, video: Bool) async {
        let account = store.account
        do {
            let result = try await api.callAction(action: .string("start"), peer: Self.number(peer), video: .bool(video))
            if current(account) { receiveCall(result) }
        } catch { fail(error, account) }
    }

    /// One person starts a direct call. More than one starts one conference
    /// with the first person, then invites only the other chosen participants.
    func startSelected(_ peers: [Int64], video: Bool, account: String, revision: Int) async {
        var seen = Set<Int64>()
        let people = peers.filter { $0 > 0 && seen.insert($0).inserted }
        guard current(account), store.revision == revision, featureOn, let first = people.first,
              call == nil, group == nil else { return }
        if people.count == 1, available {
            await start(first, video: video)
            return
        }
        guard groupAvailable,
              let created = await groupAct("conference", peer: first, video: video),
              let token = created["token"]?.string, !token.isEmpty else { return }
        for person in people.dropFirst() {
            guard current(account), store.revision == revision, group?.token == token,
                  group?.conference == true, !Task.isCancelled else { return }
            _ = await groupAct("invite", user: person)
        }
    }

    /// The call's buttons (nativeCallAction): accept, end, mute, camera, screen.
    func act(_ action: String, video: Bool? = nil, value: Bool? = nil) async {
        let account = store.account
        guard let before = call else { return }
        do {
            let result = try await api.callAction(action: .string(action), token: .string(before.token),
                                                  video: video.map { .bool($0) }, value: value.map { .bool($0) })
            if current(account), call?.token == before.token { receiveCall(result) }
        } catch { fail(error, account) }
    }

    /// «Picture in Picture» (callPipButton): the system's floating window, when there is one.
    func pip(group: Bool) async {
        guard let token = (group ? self.group : call)?.token else { return }
        let account = store.account
        do {
            let opened = try await api.callPip(token: .string(token), group: .bool(group))
            if current(account), opened.bool == false { store.toast = t("Picture in Picture is unavailable.") }
        } catch { fail(error, account) }
    }

    private func watchFrames(was: TGCall?) {
        frames?.cancel()
        // 5.1: both pictures were dropped on every change, so turning a camera on or off blanked the other one too
        // (and «Moderno» fell back to the avatar until the next frame). Only what is really gone goes now: both for
        // another call or one no longer on, the other person's when their video stops, yours when your camera stops.
        guard let now = call, now.active, now.video || now.remoteVideo else {
            remote = nil
            local = nil
            return
        }
        if now.token != was?.token || was?.active != true {
            remote = nil
            local = nil
        } else {
            if !now.remoteVideo { remote = nil }
            if !now.video, !now.screen { local = nil }
        }
        frames = Task { [weak self] in
            while !Task.isCancelled {
                guard let self, self.call?.token == now.token, !self.store.locked else { return }
                if let value = try? await self.api.callFrames(token: .string(now.token)), !Task.isCancelled,
                   self.call?.token == now.token, !self.store.locked {
                    if let image = Self.image(value["remote"]) { self.remote = image }
                    if let image = Self.image(value["local"]) { self.local = image }
                }
                try? await Task.sleep(nanoseconds: 160_000_000)
            }
        }
    }

    private static func image(_ value: JSONValue?) -> UIImage? {
        guard let text = value?.string, let data = Data(base64Encoded: text) else { return nil }
        return UIImage(data: data)
    }

    // MARK: a group call

    func receiveGroup(_ snapshot: JSONValue?) {
        // 5.1: a join the user cancelled: what the core says about it is not shown (groupAct leaves it).
        if abandoned != nil, group == nil, TGCall.from(snapshot) != nil { return }
        let was = group
        group = TGCall.from(snapshot)
        if was != nil, group == nil, let error = snapshot?["error"]?.string, !error.isEmpty { store.toast = error }
        if group == nil || group?.token != was?.token { details = nil }
        if group == nil { minimised = false }
        // 5.1: the call's own sheets and question go with it: choosing in them after it ended only gave an error.
        if was != nil, group == nil {
            switch sheet {
            case .person?, .volume?, .invite?: sheet = nil
            default: break
            }
            if askingEndAll, question != nil { question = nil }
            askingEndAll = false
        }
        if group?.token != was?.token || group?.active != was?.active { followGroup() }
        else if group?.video != was?.video || group?.remoteVideo != was?.remoteVideo { watchGroupFrames() }
    }

    /// groupCallAction: joining one (a placeholder shows until the core answers), or the call's buttons.
    @discardableResult
    func groupAct(_ action: String, peer: Int64? = nil, video: Bool = false, value: JSONValue? = nil, user: Int64? = nil,
                  message: Int64? = nil) async -> JSONValue? {
        let account = store.account
        let before = group
        let joining = ["join", "create", "conference", "invitation"].contains(action) && peer != nil
        if joining { joins += 1 }
        let join = joins
        if joining, let peer {
            group = TGCall(token: "", state: "preparing", peer: peer)
            minimised = false
        }
        do {
            let result = try await api.groupCallAction(
                action: .string(action), peer: peer.map(Self.number), token: before.map { .string($0.token) },
                video: video ? .bool(true) : nil, value: value, user: user.map(Self.number), message: message.map(Self.number))
            guard current(account) else { return nil }
            if joining, abandoned == join {
                await leaveAbandoned(result, join, account)
                return nil
            }
            receiveGroup(result)
            return result
        } catch {
            if joining, abandoned == join {
                abandoned = nil
                // Nothing was joined, or the core says so on its own: what it has now.
                if current(account) { await refresh() }
                return nil
            }
            if current(account), group?.token.isEmpty == true { group = nil }
            fail(error, account)
            return nil
        }
    }

    /// The call a cancelled join ended up in: left at once, and the core's answer taken as it is.
    private func leaveAbandoned(_ result: JSONValue, _ join: Int, _ account: String?) async {
        guard let joined = TGCall.from(result) else {
            abandoned = nil
            receiveGroup(result)
            return
        }
        // Still marked abandoned while it is left, so the core's events about it do not bring it back meanwhile.
        let left = try? await api.groupCallAction(action: .string("leave"), token: .string(joined.token))
        if abandoned == join { abandoned = nil }
        guard current(account), group == nil else { return }
        if let left { receiveGroup(left) } else { await refresh() }
    }

    /// The «Cancelar» of a call still joining, or «Hang up».
    func leave() async {
        guard let now = group else { return }
        if now.token.isEmpty {
            // 5.1: still joining: the placeholder goes now, and the join's answer is left (see `abandoned`).
            abandoned = joins
            group = nil
            minimised = false
            details = nil
            return
        }
        // Refused (the call had already ended elsewhere): what the core has now, so a call that is gone does not
        // stay on screen, and one still on is not hidden.
        if await groupAct("leave") == nil { await refresh() }
    }

    private func followGroup() {
        refresher?.cancel()
        watchGroupFrames()
        guard let now = group, now.active else { return }
        refresher = Task { [weak self] in
            while !Task.isCancelled {
                await self?.refreshDetails()
                try? await Task.sleep(nanoseconds: 4_000_000_000)
                guard let self, self.group?.token == now.token else { return }
            }
        }
    }

    /// refreshGroupDetails: who is in the call, and its settings.
    func refreshDetails() async {
        guard let now = group, now.active, !now.token.isEmpty else { return }
        let account = store.account
        guard let value = try? await api.groupCallDetails(token: .string(now.token)), current(account),
              group?.token == now.token else { return }
        let fresh = TGGroupCallDetails(value)
        let hadVideo = details?.people.contains { $0.video || $0.screen } ?? false
        details = fresh
        if fresh.people.contains(where: { $0.video || $0.screen }) != hadVideo { watchGroupFrames() }
    }

    private func watchGroupFrames() {
        groupFrames?.cancel()
        // 5.1: a minimised call shows no pictures: nothing is fetched until it is opened again (see `minimised`).
        if minimised, group?.active == true { return }
        guard let now = group, now.active,
              now.video || now.remoteVideo || (details?.people.contains { $0.video || $0.screen } ?? false) else {
            if group?.active != true { tiles = [] }
            return
        }
        groupFrames = Task { [weak self] in
            while !Task.isCancelled {
                guard let self, self.group?.token == now.token, !self.store.locked else { return }
                if let value = try? await self.api.groupCallFrames(token: .string(now.token)), !Task.isCancelled,
                   self.group?.token == now.token, !self.store.locked {
                    if let order = value["tiles"]?.array?.compactMap(\.string) {
                        let cameras = value["cameras"]
                        let kept = Dictionary(self.tiles, uniquingKeysWith: { first, _ in first })
                        self.tiles = order.compactMap { ssrc in
                            (Self.image(cameras?[ssrc]) ?? kept[ssrc]).map { (ssrc, $0) }
                        }
                    }
                    if let image = Self.image(value["remote"]) { self.remote = image }
                    if let image = Self.image(value["local"]) { self.local = image }
                }
                try? await Task.sleep(nanoseconds: 200_000_000)
            }
        }
    }

    /// «Group call» of a chat's menu: its voice chat's sheet, or the call itself when you are in it.
    func openGroup(_ chat: TGChat) async {
        if let now = group, !now.token.isEmpty, now.peer == chat.id { minimised = false; return }
        let account = store.account
        do {
            let info = TGGroupCallInfo(try await api.groupCallInfo(peer: Self.number(chat.id)))
            if current(account) { sheet = .group(chat, info) }
        } catch { fail(error, account) }
    }

    /// The sheet's choices, in groupCallSheet's order.
    func groupChoices(_ chat: TGChat, _ info: TGGroupCallInfo) -> [TGSettingItem] {
        var items: [TGSettingItem] = []
        let manage: (String, Bool?) -> (@MainActor () async -> Void) = { action, value in
            { await self.manage(chat, info, action, value) }
        }
        if info.active, info.scheduled != nil {
            if info.admin {
                items.append(TGSettingItem(text: t("Start now"), work: manage("start", nil)))
                items.append(TGSettingItem(text: t("Cancelar"), danger: true, work: manage("cancel", nil)))
            } else {
                items.append(TGSettingItem(text: t(info.subscribed ? "Disable reminder" : "Remind me"),
                                           work: manage("subscribe", !info.subscribed)))
            }
        } else if info.active, !info.rtmp {
            items.append(TGSettingItem(text: t("Join call")) { await self.groupAct("join", peer: chat.id) })
            items.append(TGSettingItem(text: t("Video call")) { await self.groupAct("join", peer: chat.id, video: true) })
        } else if !info.active, info.admin {
            items.append(TGSettingItem(text: t("Start now")) { await self.groupAct("create", peer: chat.id) })
        }
        if info.active, info.admin, info.scheduled == nil {
            items.append(TGSettingItem(text: t("End call for everyone"), danger: true) { self.askEnd(chat, info) })
        }
        return items
    }

    /// The sheet's title: the call's name (groupCallSheet's first line).
    func groupTitle(_ chat: TGChat, _ info: TGGroupCallInfo) -> String { info.title.isEmpty ? chat.name : info.title }

    /// Under it: its participants, «No active call» or when it is scheduled.
    func groupNote(_ info: TGGroupCallInfo) -> String {
        var lines: [String] = []
        if info.active { lines.append(t("Participants") + ": \(info.participants)") }
        else if !info.admin { lines.append(t("No active call")) }
        if let scheduled = info.scheduled {
            lines.append(Date(timeIntervalSince1970: scheduled).formatted(
                Date.FormatStyle(date: .abbreviated, time: .shortened).locale(TGJoined.locale(store.language))))
        }
        return lines.joined(separator: " · ")
    }

    private func manage(_ chat: TGChat, _ info: TGGroupCallInfo, _ action: String, _ value: Bool?) async {
        guard let id = info.callID else { return }
        let account = store.account
        do {
            _ = try await api.groupCallManage(peer: Self.number(chat.id), callId: Self.number(id), action: .string(action),
                                              value: value.map { .bool($0) })
            if current(account) { store.toast = t("Saved.") }
        } catch { fail(error, account) }
    }

    private func askEnd(_ chat: TGChat, _ info: TGGroupCallInfo) {
        askingEndAll = false
        question = TGSettingQuestion(text: t("End call for everyone?"), danger: true) {
            await self.manage(chat, info, "end", nil)
        }
    }

    /// «End call for everyone» from inside the call.
    func askEndAll() {
        askingEndAll = true
        question = TGSettingQuestion(text: t("End call for everyone?"), danger: true) { await self.groupAct("end_all") }
    }

    /// «Raise hand» or «Lower hand» for yourself.
    func raiseHand(_ up: Bool) async {
        if await groupAct("raise_hand", value: .bool(up)) != nil { await refreshDetails() }
    }

    /// groupParticipantMenu's choices.
    func personChoices(_ person: TGCallPerson, profile: @escaping (TGChat) -> Void) -> [TGSettingItem] {
        guard let now = group else { return [] }
        var items: [TGSettingItem] = []
        if person.video { items.append(TGSettingItem(text: t("Show")) { await self.groupAct("view", user: person.id) }) }
        if person.screen {
            items.append(TGSettingItem(text: t("View screen")) { await self.groupAct("view", value: .bool(true), user: person.id) })
        }
        if person.canSetVolume, !person.isSelf, !person.invitation {
            items.append(TGSettingItem(text: t("Volume (%)")) { self.sheet = .volume(person) })
        }
        if now.canManage, !person.isSelf, !person.invitation {
            items.append(TGSettingItem(text: t(person.muted ? "Unmute microphone" : "Mute microphone")) {
                if await self.groupAct("mute_participant", value: .bool(!person.muted), user: person.id) != nil { await self.refreshDetails() }
            })
        }
        if now.canManage, person.raisedHand, !person.isSelf {
            items.append(TGSettingItem(text: t("Lower hand")) {
                if await self.groupAct("mute_participant", value: .bool(false), user: person.id) != nil { await self.refreshDetails() }
            })
        }
        if person.invitation {
            items.append(TGSettingItem(text: t("Send invitation again")) { await self.groupAct("invite", user: person.id) })
        }
        items.append(TGSettingItem(text: t("Profile")) {
            var chat = TGChat(id: person.id, name: person.name.isEmpty ? String(person.id) : person.name)
            chat.kind = "user"
            profile(self.store.chats.chat(person.id) ?? chat)
        })
        return items
    }

    /// «Volume (%)» saved for someone (0 to 200).
    func setVolume(_ person: TGCallPerson, _ value: Int) async {
        if await groupAct("participant_volume", value: .number(Double(min(200, max(0, value)))), user: person.id) != nil {
            await refreshDetails()
        }
    }

    /// «Add members»: the contacts, to pick one.
    func askInvite() async {
        let account = store.account
        do {
            let value = try await api.contacts()
            guard current(account) else { return }
            let people = (value.array ?? value["items"]?.array ?? []).compactMap { item -> TGCallContact? in
                guard let id = item["id"]?.int else { return nil }
                return TGCallContact(id: id, name: item["name"]?.string ?? String(id), username: item["username"]?.string ?? "")
            }
            sheet = .invite(people)
        } catch { fail(error, account) }
    }

    func invite(_ person: TGCallContact) async {
        if await groupAct("invite", user: person.id) != nil {
            store.toast = t("Invited") + ": " + person.name
            await refreshDetails()
        }
    }

    // MARK: a conference invitation

    /// A conference invitation of a chat, or of the history: join it while it can be.
    func openConference(peer: Int64, message: Int64) async {
        let account = store.account
        do {
            let info = TGConferenceInfo(try await api.conferenceInvitation(peer: Self.number(peer), message: Self.number(message)))
            if current(account) { sheet = .conference(peer: peer, message: message, info) }
        } catch { fail(error, account) }
    }

    /// The invitation's title: the call's own, or «Conference call» (app.js leaves «· Participants…»).
    func conferenceTitle(_ info: TGConferenceInfo) -> String {
        info.joinable && !info.title.isEmpty ? info.title : t("Conference call")
    }

    /// Under it: who is in it, or why it cannot be joined.
    func conferenceNote(_ info: TGConferenceInfo) -> String {
        guard info.joinable else { return t(info.state == "missed" ? "Perdida" : "This invitation is no longer available.") }
        return t("Participants") + ": \(info.count)" + (info.participants.isEmpty ? "" : " (" + info.participants.joined(separator: ", ") + ")")
    }

    func conferenceChoices(peer: Int64, message: Int64, _ info: TGConferenceInfo) -> [TGSettingItem] {
        guard info.joinable else { return [] }
        return [TGSettingItem(text: t("Join call")) { await self.groupAct("invitation", peer: peer, message: message) },
                TGSettingItem(text: t("Video call")) { await self.groupAct("invitation", peer: peer, video: true, message: message) }]
    }

    // MARK: the sheets

    /// A choice closes the sheet; its work starts once it has gone.
    func then(_ work: @escaping @MainActor () async -> Void) {
        next = work
        sheet = nil
    }

    func sheetGone() {
        guard let work = next else { return }
        next = nil
        Task { await work() }
    }

    func dismiss() {
        next = nil
        sheet = nil
    }

    private func fail(_ error: Error, _ account: String?) {
        guard current(account), let text = store.failureText(error) else { return }
        store.toast = text
    }

    /// The state in words, under the name (app.js CALL_STATUS).
    func status(_ now: TGCall, group: Bool) -> String {
        t(TGCall.statuses[now.state] ?? (group ? "Group call" : "Call"))
    }

    /// Who is called: the chat's name, as the list knows it.
    func name(_ now: TGCall) -> String {
        if !now.name.isEmpty { return now.name }
        return store.chats.chat(now.peer)?.name ?? String(now.peer)
    }
}

/// The history of calls (callsView): every call or only the missed ones, in pages.
@available(iOS 17.0, *)
@MainActor
final class TGCallHistory: ObservableObject {
    @Published private(set) var missed = false
    @Published private(set) var items: [TGCallRecord] = [] {
        didSet { groups = TGRecentCalls.grouped(items) }
    }
    private(set) var groups: [TGRecentCalls] = []
    @Published var choosing = false
    private var selectedCall: (people: [Int64], video: Bool)?

    func prepareCall(_ peers: [Int64], video: Bool) {
        guard current(), !peers.isEmpty else { return }
        selectedCall = (peers, video)
        choosing = false
    }

    /// The call starts after the sheet has left, never underneath the selector.
    func selectorClosed() {
        defer { selectedCall = nil }
        guard let account, let queued = selectedCall, current() else { return }
        Task { await store.calls.startSelected(queued.people, video: queued.video, account: account, revision: revision) }
    }

    @Published private(set) var deleting = false
    @Published private(set) var pendingLink = false
    @Published private(set) var link: TGCallLink?
    @Published private(set) var linkError = ""
    private let revision: Int
    @Published private(set) var loading = false
    @Published private(set) var more = false
    @Published private(set) var tried = false
    @Published private(set) var status = ""
    let store: TGStore
    private let account: String?
    private var next: JSONValue?
    private var serial = 0

    init(store: TGStore) {
        self.store = store
        account = store.account
        revision = store.revision
    }

    func current() -> Bool {
        account != nil && store.account == account && store.revision == revision && !store.locked && store.stage == .ready
    }
    func t(_ key: String) -> String { store.t(key) }

    func appear() async { if !tried { await load() } }

    /// «All» or «Missed»: that list from its newest call.
    func choose(missed value: Bool) async {
        guard value != missed, current(), !deleting else { return }
        missed = value
        items = []
        next = nil
        more = false
        tried = false
        loading = false
        await load()
    }

    /// The first page, or with [page] the next one («More»).
    func load(page: Bool = false) async {
        // A tab can reappear while its cancelled first request is still
        // unwinding. Only the latest first page may commit a result.
        guard current(), !Task.isCancelled, !loading || (!tried && !page), !deleting, !page || more else { return }
        serial += 1
        let asked = serial
        loading = true
        status = ""
        do {
            let value = try await store.client.calls(offset: page ? next : nil, missed: .bool(missed),
                                                      account: account.map(JSONValue.string))
            guard current(), asked == serial else { return }
            guard !Task.isCancelled else { loading = false; return }
            tried = true
            var seen = Dictionary((page ? items : []).map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
            var order = page ? items.map(\.id) : []
            for record in value["items"]?.array?.compactMap(TGCallRecord.init) ?? [] {
                if seen[record.id] == nil { order.append(record.id) }
                seen[record.id] = record
            }
            items = order.compactMap { seen[$0] }
            next = value["next"]
            more = value["more"]?.bool ?? false
            loading = false
        } catch {
            guard current(), asked == serial else { return }
            loading = false
            guard !Task.isCancelled, !(error is CancellationError) else { return }
            tried = true
            // Keep the last valid history during a transient failure.
            status = store.failureText(error) ?? ""
        }
    }

    /// Remove only the confirmed records; a page in flight cannot put them back.
    func remove(_ removal: TGCallRemoval, everyone: Bool) async {
        guard let account, current(), !deleting, store.calls.historyOn else { return }
        serial += 1
        deleting = true
        loading = false
        status = ""
        defer { deleting = false }
        do {
            switch removal {
            case .entireHistory:
                let success = try await store.client.callHistoryDelete(account: .string(account),
                                                                        clear: .bool(true), everyone: .bool(everyone))
                guard current() else { return }
                guard success.bool == true else { throw URLError(.badServerResponse) }
                items = []
                next = nil
                more = false
            case .entries:
                for batch in removal.batches() {
                    guard current(), !Task.isCancelled else { return }
                    let ids = batch.ids.map { JSONValue.number(Double($0)) }
                    let success = try await store.client.callHistoryDelete(account: .string(account),
                                                                            peer: .number(Double(batch.peer)), ids: .array(ids),
                                                                            everyone: .bool(everyone))
                    guard current() else { return }
                    guard success.bool == true else { throw URLError(.badServerResponse) }
                    let removed = Set(batch.ids)
                    items.removeAll { $0.peer == batch.peer && removed.contains($0.message) }
                }
            }
        } catch {
            guard current() else { return }
            let failure = store.failureText(error) ?? t("Error")
            deleting = false
            await load()
            if current() { store.toast = failure }
        }
    }

    func openLink(_ request: TGCallLink) async {
        guard let account, current(), !pendingLink, store.calls.featureOn, link == request else { return }
        guard store.calls.groupAvailable else { linkError = t("Calls are unavailable on this device."); return }
        pendingLink = true
        linkError = ""
        defer { pendingLink = false }
        do {
            let state = try await store.client.callLink(account: .string(account), action: .string("join"),
                                                        token: .string(request.token))
            guard current(), link == request else { return }
            guard TGCall.from(state) != nil else { throw URLError(.badServerResponse) }
            store.calls.receiveGroup(state)
            choosing = false
        } catch {
            if current() { linkError = store.failureText(error) ?? t("Error") }
        }
    }

    func updateLink(revoke: TGCallLink? = nil) async {
        guard let account, current(), !pendingLink, store.calls.featureOn, link == revoke else { return }
        pendingLink = true
        linkError = ""
        defer { pendingLink = false }
        do {
            let value = try await store.client.callLink(account: .string(account), action: .string(revoke == nil ? "create" : "revoke"),
                                                        token: revoke.map { .string($0.token) })
            guard current() else { return }
            if revoke != nil {
                guard value.bool == true else { throw URLError(.badServerResponse) }
                link = nil
            } else {
                guard let result = TGCallLink(value) else { throw URLError(.badServerResponse) }
                link = result
            }
        } catch {
            guard current() else { return }
            linkError = store.failureText(error) ?? t("Error")
        }
    }

    private var showSeconds: Bool { store.settings["show_seconds"]?.bool == true }

    func shortDate(_ record: TGCallRecord) -> String {
        TGChatTime.short(record.date, showSeconds: showSeconds)
    }

    /// Full date and time for each call in the details sheet.
    func date(_ record: TGCallRecord) -> String {
        guard record.date > 0 else { return "" }
        let key = DateKey(language: store.language, seconds: showSeconds)
        return Self.formatter(key).string(from: Date(timeIntervalSince1970: record.date))
    }

    private struct DateKey: Hashable {
        let language: String
        let seconds: Bool
    }
    private static var formatters: [DateKey: DateFormatter] = [:]

    private static func formatter(_ key: DateKey) -> DateFormatter {
        if let known = formatters[key] { return known }
        let format = DateFormatter()
        format.locale = TGJoined.locale(key.language)
        format.dateStyle = .short
        format.timeStyle = key.seconds ? .medium : .short
        formatters[key] = format
        return format
    }

    /// «Outgoing call · Video call · Missed · 1:23».
    func detail(_ record: TGCallRecord) -> String {
        [t(record.outgoing ? "Outgoing call" : "Incoming call"),
         t(record.conference ? "Conference call" : record.video ? "Video call" : "Call"),
         record.outcome.isEmpty ? (record.missed ? t("Missed") : "") : record.outcome,
         record.duration.map { $0 > 0 ? tgClockTime($0) : "" } ?? ""]
            .filter { !$0.isEmpty }.joined(separator: " · ")
    }

    /// The chat a call opens: the list's, or one made from the call.
    func chat(_ record: TGCallRecord) -> TGChat {
        if let known = store.chats.chat(record.peer) { return known }
        var chat = TGChat(id: record.peer, name: record.name.isEmpty ? String(record.peer) : record.name)
        if record.peer > 0 { chat.kind = "user" }
        return chat
    }
}
