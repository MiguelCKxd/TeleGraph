// 4.0 phase 3q: «Historias» (stories.js): the active stories of the people and channels this account follows,
// asked for only when the section opens and grouped by who posted them (yours first, then the new ones and the
// seen ones, or the hidden ones), and the viewer with every action Telegram allows on a story: reactions, a
// private reply, sharing, the link, hiding someone's stories and reporting; on your own, who saw it, keeping it
// on your profile and deleting it. Publishing a photo or a video too. The model of both designs;
// TGStoriesViews.swift draws it. As native/android/App/TGStories.kt.
import Combine
import SwiftUI
import UIKit

/// The reactions the viewer offers (stories.js STORY_REACTIONS).
let tgStoryReactions = ["❤️", "👍", "🔥", "😂", "😮", "😢", "👏", "🎉"]
/// How long a photo stays before the next story (STORY_PHOTO_SECONDS).
let tgStoryPhotoSeconds: Double = 6
/// Who sees a new story (composeStory's «Audience»), as `publish_story` takes it.
let tgStoryAudiences = [("contacts", "Contacts only"), ("close", "Close friends"), ("everyone", "Everyone")]

/// One story (story_actions.story_row).
public struct TGStory: Identifiable, Hashable, Sendable {
    public let id: Int64
    let video: Bool
    let live: Bool
    let caption: String
    let date: Double
    var reaction: String?
    var pinned: Bool
    let noforwards: Bool
    let edited: Bool
    /// Your own stories: how many saw it and the reactions it got, the most first.
    let views: Int?
    let reactions: [TGStoryCount]

    init?(_ value: JSONValue) {
        guard let id = value["id"]?.int else { return nil }
        self.id = id
        video = value["kind"]?.string == "video"
        live = value["kind"]?.string == "live"
        caption = value["caption"]?.string ?? ""
        date = value["date"]?.double ?? 0
        reaction = value["reaction"]?.string
        pinned = value["pinned"]?.bool ?? false
        noforwards = value["noforwards"]?.bool ?? false
        edited = value["edited"]?.bool ?? false
        views = value["views"]?.int.map { Int($0) }
        reactions = value["reactions"]?.array?.compactMap { item in
            guard let emoji = item["emoji"]?.string else { return nil }
            return TGStoryCount(emoji: emoji, count: Int(item["count"]?.int ?? 0))
        } ?? []
    }
}

public struct TGStoryCount: Hashable, Sendable {
    let emoji: String
    let count: Int
}

/// The stories of one person or channel (story_actions.list_stories).
public struct TGStoryGroup: Identifiable, Hashable, Sendable {
    public var id: Int64 { peer }
    let peer: Int64
    let name: String
    let own: Bool
    let kind: String
    let username: String
    var unread: Bool
    /// The newest story already seen.
    var readMax: Int64
    var hidden: Bool
    var stories: [TGStory]

    init?(_ value: JSONValue) {
        guard let peer = value["peer"]?.int else { return nil }
        self.peer = peer
        name = value["name"]?.string ?? String(peer)
        own = value["own"]?.bool ?? false
        kind = value["kind"]?.string ?? "user"
        username = value["username"]?.string ?? ""
        unread = value["unread"]?.bool ?? false
        readMax = value["read_max"]?.int ?? 0
        hidden = value["hidden"]?.bool ?? false
        stories = value["stories"]?.array?.compactMap(TGStory.init) ?? []
    }

    /// How many are new: never on your own.
    var unseen: Int { own ? 0 : stories.filter { $0.id > readMax }.count }
    var newest: Double { stories.map(\.date).max() ?? 0 }
    var live: Bool { stories.contains(where: \.live) }
    /// The reaction you left on one of them, shown by the name.
    var reacted: String? { stories.first { $0.reaction != nil }?.reaction }
    /// The story the viewer starts at: the first one not seen yet, as Telegram does.
    var start: Int { own ? 0 : max(0, stories.firstIndex { $0.id > readMax } ?? 0) }
}

/// Someone who saw one of your stories (story_actions.viewers).
public struct TGStorySeer: Identifiable, Hashable, Sendable {
    public let id: Int64
    let name: String
    let date: Double
    let reaction: String?
}

/// The headings of the list: yours carry none.
struct TGStorySection: Identifiable {
    let key: String
    var items: [Int]
    /// 5.1: one section per heading now, so the heading is its identity (rows move between them with animation).
    var id: String { key }
}

/// Where the viewer is: which group and which of its stories.
struct TGStoryPosition: Equatable {
    var group: Int
    var story: Int
}

/// The person the viewer is turning away from, while the cube turns: their face stays until it has gone round.
struct TGStoryLeaving: Equatable {
    let peer: Int64
    let story: Int
    /// On to the next person (the cube turns left) or back to the previous one.
    let forward: Bool
    let serial: Int
}

/// A sheet over the list or over the viewer.
public enum TGStorySheet: Identifiable {
    /// «Clásico»: a group's «⋯» (storyGroupActions) and the viewer's «⋯» (storyActions).
    case groupMenu(Int64)
    case storyMenu
    case editStory(Int64)
    /// «Viewers» of one of your stories.
    case seers(views: Int, reactions: Int, forwards: Int, rows: [TGStorySeer])
    /// «Report»: Telegram's reasons, then maybe a comment.
    case reportReasons(peer: Int64, id: Int64, title: String, reasons: [TGReportReason])
    case reportComment(peer: Int64, id: Int64, option: String, optional: Bool)

    public var id: String {
        switch self {
        case .groupMenu(let peer): "group\(peer)"
        case .storyMenu: "story"
        case .editStory(let id): "editStory\(id)"
        case .seers: "seers"
        case .reportReasons(let peer, let id, _, _): "reasons\(peer)/\(id)"
        case .reportComment(let peer, let id, let option, _): "comment\(peer)/\(id)/" + option
        }
    }
}

@available(iOS 17.0, *)
@MainActor
final class TGStories: ObservableObject {
    /// nil while the core answers.
    @Published private(set) var groups: [TGStoryGroup]?
    /// The hidden stories are shown instead.
    @Published private(set) var hidden = false
    @Published private(set) var problem: String?
    @Published var sheet: TGStorySheet?
    @Published var question: TGSettingQuestion?
    /// The viewer is up, at `position`.
    @Published var viewing = false
    @Published private(set) var position = TGStoryPosition(group: 0, story: 0)
    /// While the cube turns to another person, the one it leaves.
    @Published private(set) var leaving: TGStoryLeaving?
    /// 5.1: the viewer is asked to go with its own fade (it watches this). Closing on its own (the last story ended,
    /// a swipe past the last person, Share, Open chat, Hide stories, the last story deleted) used the system's slide down.
    @Published private(set) var closeRequest = 0
    /// Both entry points use the same camera and story editor.
    @Published var picking = false
    @Published private(set) var uploading = false
    @Published private(set) var joiningLive = false
    let store: TGStore
    let account: String?
    /// Each list asked for: an answer for an older one is dropped.
    private var feed = 0
    /// Stories marked seen in this screen, so each is marked once.
    private var seen = Set<String>()
    private var turns = 0
    /// The stories tab and the list have independent viewers. Mirror read
    /// positions without requesting the entire feed again when changing tabs.
    private static let viewed = PassthroughSubject<(account: String, peer: Int64, id: Int64), Never>()
    private var observation: AnyCancellable?

    init(store: TGStore) {
        self.store = store
        account = store.account
        observation = Self.viewed.sink { [weak self] event in
            guard let self, event.account == self.account, self.current(),
                  let index = self.groups?.firstIndex(where: { $0.peer == event.peer }),
                  var group = self.groups?[index], !group.own, event.id > group.readMax else { return }
            group.readMax = event.id
            group.unread = group.stories.contains { $0.id > event.id }
            self.groups?[index] = group
        }
    }

    private var api: TGClient { store.client }
    private func current() -> Bool { store.account == account && !store.locked }
    func t(_ key: String) -> String { store.t(key) }

    private func call(_ work: () async throws -> JSONValue) async -> JSONValue? {
        guard current() else { return nil }
        do {
            let result = try await work()
            guard current() else { return .none }
            return result
        } catch {
            if error is CancellationError { return nil }
            if current(), let message = store.failureText(error) {
                store.toast = message
                TGHaptics.error()
            }
            return nil
        }
    }

    private static func number(_ value: Int64) -> JSONValue { .number(Double(value)) }

    // MARK: the list

    /// Asks for the stories again, the hidden ones or not (the list stays while the same kind is asked for).
    func refresh(hidden: Bool? = nil, passive: Bool = false) async {
        guard let account, current() else { return }
        let wanted = hidden ?? self.hidden
        feed += 1
        let asked = feed
        if wanted != self.hidden || problem != nil { groups = nil }
        self.hidden = wanted
        problem = nil
        do {
            let value = try await api.stories(account: .string(account), hidden: .bool(wanted))
            // The chat list can begin playing a story while a background
            // request is in flight. Its indices belong to the current feed.
            guard current(), feed == asked, !passive || !viewing else { return }
            let fresh = value.array?.compactMap(TGStoryGroup.init) ?? []
            // 5.1: a list asked for again moves its rows with the theme's spring instead of jumping.
            if groups != nil, !viewing { withAnimation(motion ? store.theme.spring : nil) { groups = fresh } } else { groups = fresh }
        } catch {
            guard current(), feed == asked, !passive, !(error is CancellationError) else { return }
            problem = store.failureText(error) ?? t("Error")
            groups = nil
        }
    }

    /// The groups by heading: yours, then «New» and «Seen» (or «Hidden stories»).
    /// 5.1: in that order whatever the list's order, each keeping its own. Someone watched here turns «seen» in
    /// place, and the list split into «Seen / New / Seen» sections.
    var sections: [TGStorySection] {
        let order = ["own", "new", "seen", "hidden"]
        var buckets: [String: [Int]] = [:]
        for (index, group) in (groups ?? []).enumerated() {
            let key = group.own ? "own" : hidden ? "hidden" : group.unread ? "new" : "seen"
            buckets[key, default: []].append(index)
        }
        return order.compactMap { key in buckets[key].map { TGStorySection(key: key, items: $0) } }
    }

    /// Movement is allowed by the app's setting and by the system's «Reduce Motion».
    private var motion: Bool { !store.theme.reduceMotion && !UIAccessibility.isReduceMotionEnabled }

    func heading(_ key: String) -> String? {
        switch key {
        case "new": t("New")
        case "seen": t("Seen")
        case "hidden": t("Hidden stories")
        default: nil
        }
    }

    func name(_ group: TGStoryGroup) -> String { group.own ? t("Your stories") : group.name }

    /// «2 new · 3 stories · 5 min ago».
    func subtitle(_ group: TGStoryGroup) -> String {
        var parts = [group.stories.count == 1 ? t("1 story") : t("{count} stories").replacingOccurrences(of: "{count}", with: String(group.stories.count)),
                     ago(group.newest)]
        if group.unseen > 0 {
            parts.insert(group.unseen == 1 ? t("1 new") : t("{count} new").replacingOccurrences(of: "{count}", with: String(group.unseen)), at: 0)
        }
        return parts.filter { !$0.isEmpty }.joined(separator: " · ")
    }

    /// Only the viewer's explicit Join button can start a receive-only call.
    func watch(_ group: TGStoryGroup, _ story: TGStory) async {
        guard let account, current(), viewing, !joiningLive, story.live,
              currentGroup?.peer == group.peer, currentStory?.id == story.id else { return }
        let calls = store.calls
        guard calls.call == nil, calls.group == nil else {
            store.toast = t("Another call is already active")
            return
        }
        joiningLive = true
        defer { joiningLive = false }
        guard let result = await call({
            try await api.bound(to: account).storyLive(account: .string(account), action: .string("watch"),
                options: .object(["peer": Self.number(group.peer), "id": Self.number(story.id)]), token: nil)
        }) else { return }
        guard let snapshot = result["group"], let stream = TGCall.from(snapshot),
              stream.viewOnly, !stream.video, !stream.screen,
              calls.group == nil || calls.group?.token == stream.token else {
            store.toast = t("Stream unavailable.")
            return
        }
        if calls.group == nil { calls.receiveGroup(snapshot) }
        calls.minimised = false
        if currentGroup?.peer == group.peer, currentStory?.id == story.id { finish() }
    }

    /// «just now», «5 min ago», «3 h ago» (storyAgo).
    func ago(_ stamp: Double) -> String {
        guard stamp > 0 else { return "" }
        let minutes = max(0, Int((Date().timeIntervalSince1970 - stamp) / 60))
        if minutes < 1 { return t("just now") }
        if minutes < 60 { return t("{count} min ago").replacingOccurrences(of: "{count}", with: String(minutes)) }
        return t("{count} h ago").replacingOccurrences(of: "{count}", with: String(minutes / 60))
    }

    /// The chat a group's «Open chat» goes to.
    func chat(_ group: TGStoryGroup) -> TGChat {
        if let known = store.chats.chat(group.peer) { return known }
        var chat = TGChat(id: group.peer, name: group.name)
        chat.kind = group.kind
        return chat
    }

    /// A list photo: the chat's own when the list knows it, else whatever /avatar has.
    func avatar(_ group: TGStoryGroup) -> TGChat {
        var chat = chat(group)
        if chat.photo == nil { chat.photo = "" }
        return chat
    }

    func group(_ peer: Int64) -> TGStoryGroup? { groups?.first { $0.peer == peer } }

    /// «Hide stories» (with a question first) or «Show stories» of someone.
    func toggleHidden(_ peer: Int64) {
        guard let group = group(peer) else { return }
        let run: @MainActor () async -> Void = { [weak self] in
            guard let self, let account = self.account,
                  let result = await self.call({ try await self.api.storyHide(account: .string(account), peer: Self.number(peer),
                                                                              hidden: .bool(!group.hidden)) }) else { return }
            self.store.toast = self.t(result["hidden"]?.bool == true ? "Stories hidden." : "Stories shown again.")
            TGHaptics.success()
            await self.refresh()
        }
        if group.hidden {
            Task { await run() }
        } else {
            question = TGSettingQuestion(text: t("Hide stories from {name}? You can see them again under Hidden stories.")
                .replacingOccurrences(of: "{name}", with: group.name), danger: false, action: run)
        }
    }

    // MARK: the viewer

    var currentGroup: TGStoryGroup? {
        guard let groups, groups.indices.contains(position.group) else { return nil }
        return groups[position.group]
    }

    var currentStory: TGStory? {
        guard let group = currentGroup, group.stories.indices.contains(position.story) else { return nil }
        return group.stories[position.story]
    }

    /// An archived or pinned story need not exist in the active feed. Keep
    /// its viewer separate so leaving the album preserves both lists.
    func showAlbum(_ route: JSONValue) -> Bool {
        guard current(), let peer = route["peer"]?.int, let id = route["story"]?.int,
              let info = route["story_info"], info["id"]?.int == id else { return false }
        let chat = store.chats.chat(peer)
        var row = route.object ?? [:]
        row["name"] = .string(route["name"]?.string ?? chat?.name ?? String(peer))
        row["kind"] = .string(chat?.kind ?? route["kind"]?.string ?? "user")
        row["stories"] = .array([info])
        guard let group = TGStoryGroup(.object(row)), !group.stories.isEmpty else { return false }
        groups = [group]
        open(0)
        return true
    }

    /// Opens the viewer at someone's first story not seen yet.
    func open(_ index: Int) {
        guard current(), let groups, groups.indices.contains(index), !groups[index].stories.isEmpty else { return }
        // A refresh launched by the tab may finish after the viewer opens.
        // Its indices (and a typed reply) belong to the feed selected here.
        feed &+= 1
        leaving = nil
        position = TGStoryPosition(group: index, story: groups[index].start)
        viewing = true
    }

    /// Closes at once (the viewer's own fade has run, or the account changed or locked).
    func close() {
        viewing = false
        leaving = nil
    }

    /// 5.1: the viewer closes by itself, with its fade.
    func finish() {
        guard viewing else { return }
        closeRequest += 1
    }

    /// The next or previous story: past the last one of someone, the next person's (or the viewer closes).
    func move(_ step: Int) {
        guard let groups, groups.indices.contains(position.group) else { return finish() }
        var next = position
        next.story += step
        if next.story >= groups[next.group].stories.count {
            guard next.group + 1 < groups.count else { return finish() }
            return go(TGStoryPosition(group: next.group + 1, story: 0), forward: true)
        }
        if next.story < 0 {
            guard next.group > 0 else { return }
            return go(TGStoryPosition(group: next.group - 1, story: groups[next.group - 1].stories.count - 1), forward: false)
        }
        position = next
    }

    /// A swipe to the side: the next person (at their first story not seen) or the previous one.
    func moveGroup(_ step: Int) {
        guard let groups else { return }
        let index = position.group + step
        if index >= groups.count { return finish() }
        guard index >= 0, !groups[index].stories.isEmpty else { return }
        go(TGStoryPosition(group: index, story: step > 0 ? groups[index].start : 0), forward: step > 0)
    }

    /// Another person: the cube turns from the one showing (unless motion is reduced).
    private func go(_ next: TGStoryPosition, forward: Bool) {
        // 5.1: the system's «Reduce Motion» too, not only the app's own setting.
        if motion, let group = currentGroup {
            turns += 1
            leaving = TGStoryLeaving(peer: group.peer, story: position.story, forward: forward, serial: turns)
        } else {
            leaving = nil
        }
        position = next
    }

    /// The cube has gone round: the face it left goes.
    func turned(_ serial: Int) {
        if leaving?.serial == serial { leaving = nil }
    }

    /// The address of a story's photo or video; `view` keeps one download per showing.
    func url(_ group: TGStoryGroup, _ story: TGStory, view: String) -> URL {
        api.resource("/story", ["account": account ?? "", "peer": String(group.peer), "id": String(story.id), "view": view])
    }

    /// The story showing was seen (the photo loaded or the video started): marked once, for others only.
    func read(_ group: TGStoryGroup, _ story: TGStory) {
        let key = "\(group.peer)/\(story.id)"
        guard let account, current(), viewing, !group.own,
              currentGroup?.peer == group.peer, currentStory?.id == story.id,
              seen.insert(key).inserted else { return }
        Task {
            // Suppress duplicate readiness callbacks while in flight. If the
            // request failed, a later actual viewing can try again.
            guard await call({
                try await api.storyRead(account: .string(account), peer: Self.number(group.peer), id: Self.number(story.id))
            }) != nil else {
                seen.remove(key)
                return
            }
            if story.id > group.readMax { Self.viewed.send((account, group.peer, story.id)) }
        }
    }

    private func locate(_ peer: Int64, _ id: Int64) -> (Int, Int)? {
        guard let group = groups?.firstIndex(where: { $0.peer == peer }),
              let story = groups?[group].stories.firstIndex(where: { $0.id == id }) else { return nil }
        return (group, story)
    }

    /// A reaction on the story showing, or none (the same one again takes it away).
    func react(_ emoji: String) async {
        guard let account, let group = currentGroup, let story = currentStory else { return }
        let chosen: String? = story.reaction == emoji ? nil : emoji
        guard let result = await call({
            try await api.storyReact(account: .string(account), peer: Self.number(group.peer), id: Self.number(story.id),
                                     emoji: chosen.map(JSONValue.string) ?? .null)
        }) else { return }
        if let (g, s) = locate(group.peer, story.id) { groups?[g].stories[s].reaction = result["reaction"]?.string }
        store.toast = t(chosen == nil ? "Reaction removed." : "Reaction sent.")
        TGHaptics.success()
    }

    /// «Reply privately…»: true once sent.
    func reply(_ text: String) async -> Bool {
        let text = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let account, !text.isEmpty, let group = currentGroup, let story = currentStory,
              await call({ try await api.storyReply(account: .string(account), peer: Self.number(group.peer), id: Self.number(story.id),
                                                    text: .string(text)) }) != nil else { return false }
        store.toast = t("Reply sent.")
        TGHaptics.success()
        return true
    }

    /// «Share»: the viewer closes and the chats to send it to come up.
    func share() {
        guard let group = currentGroup, let story = currentStory, !story.noforwards else { return }
        finish()
        store.sharing.showSoon(.story(peer: group.peer, id: story.id))
    }

    func canCopyLink(_ group: TGStoryGroup) -> Bool { group.own || !group.username.isEmpty }

    func copyLink() async {
        guard let account, let group = currentGroup, let story = currentStory,
              let result = await call({ try await api.storyLink(account: .string(account), peer: Self.number(group.peer), id: Self.number(story.id)) }),
              let link = result["link"]?.string else { return }
        UIPasteboard.general.string = link
        store.toast = t("Copiado.")
    }

    /// «Viewers» of one of your stories.
    func showSeers() async {
        guard let account, let story = currentStory,
              let result = await call({ try await api.storyViewers(account: .string(account), id: Self.number(story.id)) }) else { return }
        let rows = result["rows"]?.array?.compactMap { row -> TGStorySeer? in
            guard let peer = row["peer"]?.int else { return nil }
            return TGStorySeer(id: peer, name: row["name"]?.string ?? "", date: row["date"]?.double ?? 0, reaction: row["reaction"]?.string)
        } ?? []
        sheet = .seers(views: Int(result["views"]?.int ?? 0), reactions: Int(result["reactions"]?.int ?? 0),
                       forwards: Int(result["forwards"]?.int ?? 0), rows: rows)
    }

    func seersLine(views: Int, reactions: Int, forwards: Int) -> String {
        t("{views} views · {reactions} reactions · {forwards} shares").replacingOccurrences(of: "{views}", with: String(views))
            .replacingOccurrences(of: "{reactions}", with: String(reactions)).replacingOccurrences(of: "{forwards}", with: String(forwards))
    }

    /// Under one of your stories: how many saw it and its first reactions.
    func stats(_ story: TGStory) -> String {
        guard let views = story.views else { return "" }
        return t("{count} views").replacingOccurrences(of: "{count}", with: String(views))
            + story.reactions.prefix(4).map { "  \($0.emoji) \($0.count)" }.joined()
    }

    /// «Keep on profile» or «Remove from profile».
    func togglePinned() async {
        guard let account, let group = currentGroup, let story = currentStory,
              let result = await call({ try await api.storyPin(account: .string(account), id: Self.number(story.id), pinned: .bool(!story.pinned)) })
        else { return }
        let pinned = result["pinned"]?.bool ?? !story.pinned
        if let (g, s) = locate(group.peer, story.id) { groups?[g].stories[s].pinned = pinned }
        store.toast = t(pinned ? "Kept on your profile." : "Removed from your profile.")
    }

    /// «Delete story», asked first.
    func askDelete() {
        guard let group = currentGroup, let story = currentStory else { return }
        question = TGSettingQuestion(text: t("Delete this story for everyone?"), danger: true) { [weak self] in
            guard let self, let account = self.account,
                  await self.call({ try await self.api.storyDelete(account: .string(account), id: Self.number(story.id)) }) != nil else { return }
            self.store.toast = self.t("Story deleted.")
            guard let (g, s) = self.locate(group.peer, story.id) else { return }
            self.groups?[g].stories.remove(at: s)
            if self.groups?[g].stories.isEmpty != false || !self.viewing {
                if self.viewing { self.finish() } else { self.close() }
                await self.refresh()
            } else if self.position.group == g {
                self.position.story = min(self.position.story, (self.groups?[g].stories.count ?? 1) - 1)
            }
        }
    }

    /// «Report»: Telegram answers with reasons to choose, a comment to write or that it was sent.
    func report(peer: Int64, id: Int64, option: String = "", message: String = "") async -> Bool {
        guard let account, let result = await call({
            try await api.storyReport(account: .string(account), peer: Self.number(peer), id: Self.number(id),
                                      option: .string(option), message: .string(message))
        }) else { return false }
        switch result["status"]?.string {
        case "done":
            store.toast = t("Report sent. Thank you.")
            TGHaptics.success()
            return true
        case "choose":
            sheet = .reportReasons(peer: peer, id: id, title: result["title"]?.string ?? "", reasons: result["options"]?.array?.map {
                TGReportReason(text: $0["text"]?.string ?? "", option: $0["option"]?.string ?? "")
            } ?? [])
        default:
            sheet = .reportComment(peer: peer, id: id, option: result["option"]?.string ?? option, optional: result["optional"]?.bool ?? false)
        }
        return false
    }

    // MARK: publishing

    /// Staging begins only after the author confirms the edited preview and its audience.
    func stage(_ file: URL) async -> String? {
        guard let account, current(), !uploading, !Task.isCancelled else { return nil }
        let revision = store.revision
        uploading = true
        defer { uploading = false }
        do {
            let client = api.bound(to: account)
            let answer = try await client.upload(file, name: file.lastPathComponent)
            guard let key = answer["result"]?["key"]?.string else { throw CocoaError(.fileWriteUnknown) }
            guard current(), store.revision == revision, !Task.isCancelled else {
                _ = try? await client.discardFiles(keys: .array([.string(key)]))
                return nil
            }
            return key
        } catch {
            if current(), let message = store.failureText(error) { store.toast = message }
            return nil
        }
    }

    /// The caller advances its part counter only on a positive acknowledgement.
    func publish(key: String, caption: String, audience: String, options: [String: JSONValue]) async -> Bool {
        guard let account else { return false }
        let client = api.bound(to: account)
        guard current(), !Task.isCancelled, !uploading else {
            _ = try? await client.discardFiles(keys: .array([.string(key)]))
            return false
        }
        uploading = true
        defer { uploading = false }
        let result = await call {
            try await client.publishStory(account: .string(account), key: .string(key), caption: .string(caption),
                                          audience: .string(audience), options: .object(options))
        }
        guard result?.bool == true else {
            _ = try? await client.discardFiles(keys: .array([.string(key)]))
            return false
        }
        return true
    }
}
