// 4.0 phase 3r: «Noticias» (news.js): Telegram's two feeds, «Añadidos» (the posts of the channels this account
// follows, in pages from the newest) and «Para ti» (recommended ones), each with the sponsored posts Telegram
// places between them. A post opens in its channel at that message; on iOS, a post with text can go to the
// Apple TV. A sponsored post counts as seen once it is wholly on the screen, and its link asks first. The model
// of both designs; TGNewsViews.swift draws it. As native/android/App/TGNews.kt.
import SwiftUI
import UIKit

/// One post of a feed (news_feed._posts).
public struct TGNewsPost: Hashable, Sendable {
    let peer: Int64
    let id: Int64
    let channel: String
    let color: Int?
    let peerStyle: TGPeerStyle
    let text: String
    /// "photo", a MIME type, "attachment" or "" (nothing attached).
    let media: String
    /// It may go to the Apple TV («Mostrar en Apple TV»).
    let canShare: Bool
    let protected: Bool
    let views: Int64
    let duration: Int
    let url: URL?
    let linkTitle: String
    let linkDescription: String
    let original: String
    var unread: Bool
    /// Its picture may be shown (not a spoiler, not protected).
    let previewSafe: Bool
    let date: Double
    /// 4.1: the blurred preview Telegram sends with the post (a tiny JPEG), shown until its picture loads.
    let preview: Data?

    init?(_ value: JSONValue) {
        guard let peer = value["peer"]?.int, let id = value["id"]?.int, id > 0 else { return nil }
        self.peer = peer
        self.id = id
        channel = value["channel"]?.string ?? ""
        color = value["color"]?.double.flatMap { $0 >= 0 ? Int(exactly: $0) : nil }
        peerStyle = TGPeerStyle(value["peer_style"])
        text = value["text"]?.string ?? ""
        media = value["media"]?.string ?? ""
        protected = value["protected"]?.bool ?? (value["can_share"]?.bool != true)
        canShare = !protected && value["can_share"]?.bool == true
        views = value["views"]?.int ?? 0
        duration = Int(value["duration"]?.int ?? 0)
        let link = URL(string: value["url"]?.string ?? "")
        url = ["http", "https"].contains(link?.scheme?.lowercased() ?? "") &&
            link?.host != nil && link?.user == nil && link?.password == nil ? link : nil
        linkTitle = value["link_title"]?.string ?? ""
        linkDescription = value["link_description"]?.string ?? ""
        original = value["original"]?.string ?? ""
        unread = value["unread"]?.bool == true
        previewSafe = value["protected"]?.bool != true && value["preview_safe"]?.bool == true
        date = value["date"]?.double ?? 0
        preview = value["preview"]?.string.flatMap { Data(base64Encoded: $0) }
    }

    var key: String { "\(peer)/\(id)" }

    /// 4.0.2: the photo or video as the viewer takes it (it fetches /media by the channel and the post's id).
    var viewable: TGMessage? {
        guard previewSafe, photo || video else { return nil }
        var message = TGMessage(id: id)
        message.sender = channel
        message.kind = photo ? "image" : "video"
        message.visual = true
        message.caption = text
        message.date = date > 0 ? date : nil
        message.protected = protected
        return message
    }
    var photo: Bool { media == "photo" || media.hasPrefix("image/") }
    var video: Bool { media.hasPrefix("video/") }
    /// What is attached, in words: «Foto», «Vídeo», «Audio» or «Archivo».
    var mediaLabel: String? {
        if media.isEmpty { return nil }
        return photo ? "Foto" : video ? "Vídeo" : media.hasPrefix("audio/") ? "Audio" : "Archivo"
    }
}

/// A sponsored post (news_feed._sponsored).
public struct TGNewsAd: Hashable, Sendable {
    let id: String
    let title: String
    let text: String
    /// Only an https link without a user or a password is offered.
    let url: URL?
    let button: String
    /// «Recomendado» instead of «Patrocinado».
    let recommended: Bool
    /// «Información del patrocinador»: who pays for it and why it is shown.
    let info: [String]

    init?(_ value: JSONValue) {
        guard let id = value["id"]?.string, !id.isEmpty else { return nil }
        self.id = id
        title = value["title"]?.string ?? ""
        text = value["text"]?.string ?? ""
        let link = URL(string: value["url"]?.string ?? "")
        url = link?.scheme == "https" && link?.host != nil && link?.user == nil && link?.password == nil ? link : nil
        button = value["button"]?.string ?? ""
        recommended = value["recommended"]?.bool == true
        info = [value["info"]?.string ?? "", value["additional_info"]?.string ?? ""].filter { !$0.isEmpty }
    }
}

public enum TGNewsItem: Identifiable, Hashable, Sendable {
    case post(TGNewsPost)
    case ad(TGNewsAd)

    public var id: String {
        switch self {
        case .post(let post): post.key
        case .ad(let ad): "ad" + ad.id
        }
    }
}

/// One section's feed, as far as it was read.
struct TGNewsPage {
    var items: [TGNewsItem] = []
    /// The server counts posts, not the ads inserted by the client.
    var interestsAt: Int?
    var interestAnchor: String? {
        guard let interestsAt else { return nil }
        var index = 0
        for case .post(let post) in items {
            if index == interestsAt { return post.key }
            index += 1
        }
        return nil
    }
    /// The posts already shown («peer/id»): a page that repeats one leaves it out.
    var seen = Set<String>()
    /// The sponsored posts still to place, after `nextAd` posts and then every `adGap`.
    var ads: [TGNewsAd] = []
    var nextAd = 0
    var adGap = 1
    /// The sponsored posts reported as seen.
    var viewed = Set<String>()
    /// Where the next page starts («Añadidos»): [date, channel, id].
    var cursor: JSONValue?
    var first = true
    var more = true
    var tried = false
    var loading = false
    /// 4.1: what is shown came from the device; Telegram's first page replaces it.
    var kept = false
    /// The line under the feed («Cargando...», «No hay publicaciones.», why it failed) and the error's own words.
    var status = ""
    var detail: String?
    /// The button under it: «Cargar más» or «Reintentar».
    var action: String?
    /// 5.0.1: when Telegram's first page came, so a feed left open for long is brought up to date on return.
    var loadedAt: Date?
    /// The first page failed (not a later one): opening the section, reconnecting or returning tries again.
    var failedFirst: Bool { first && tried && !loading && action == "Reintentar" }
    var stale: Bool { !loading && loadedAt.map { Date().timeIntervalSince($0) > TGNewsPage.freshness } ?? false }
    static let freshness: TimeInterval = 10 * 60

    /// The next sponsored post, once enough posts came before it (news.js addDueAd).
    mutating func addDueAd() {
        guard !ads.isEmpty, seen.count >= nextAd else { return }
        items.append(.ad(ads.removeFirst()))
        nextAd = seen.count + adGap
    }
}

struct TGNewsChoice: Identifiable, Hashable {
    let id: Int64
    let title: String
    let emoji: String
    let emojiID: String

    init?(_ data: JSONValue) {
        guard let id = data["id"]?.int ?? data["peer"]?.int else { return nil }
        self.id = id
        title = data["title"]?.string ?? data["channel"]?.string ?? ""
        emoji = data["emoji"]?.string ?? ""
        emojiID = data["emoji_id"]?.string ?? ""
    }
}

/// Setting updates and the server's notifications omit the category and folder lists.
struct TGNewsOptions {
    var expanded = true
    var includeArchived = true
    var language = ""
    var skipped = Set<String>()
    var folders: [TGNewsChoice] = []
    var folderIDs = Set<Int64>()
    var interests: [TGNewsChoice] = []
    var selected = Set<Int64>()

    mutating func merge(_ data: JSONValue) {
        if let value = data["expanded"]?.bool { expanded = value }
        if let value = data["include_archived"]?.bool { includeArchived = value }
        if let value = data["translate_to"]?.string { language = value }
        if let values = data["skip_languages"]?.array { skipped = Set(values.compactMap(\.string)) }
        if let values = data["folders"]?.array { folders = values.compactMap(TGNewsChoice.init) }
        if let values = data["folder_ids"]?.array { folderIDs = Set(values.compactMap(\.int)) }
        if let values = data["categories"]?.array { interests = values.compactMap(TGNewsChoice.init) }
        if let values = data["selected"]?.array { selected = Set(values.compactMap(\.int)) }
    }
}

@available(iOS 17.0, *)
extension TGStore {
    /// The tab action calls this after switching to News. The request survives the tab being mounted.
    public func openNewsSettings() {
        guard account != nil, !locked else { return }
        TGNews.feed(self).showSettings = true
    }
}

@available(iOS 17.0, *)
@MainActor
final class TGNews: ObservableObject {
    /// The sections, as news.js names them.
    static let sections = [("for_you", "Para ti"), ("added", "Añadidos")]
    /// What a feed Telegram does not give says (news.js messages).
    static let messages = ["premium_required": "Noticias requiere Telegram Premium.",
                           "unavailable": "Noticias no está disponible en esta cuenta.",
                           "unsupported": "Esta versión no admite Noticias de Telegram."]

    /// 5.0: starts on the section of the last visit, so the screen does not open on «Añadidos» and switch a moment
    /// later when the settings arrive.
    @Published private(set) var section = TGNews.lastSection {
        didSet { if section != oldValue { UserDefaults.standard.set(section, forKey: "tg.newsSection") } }
    }

    private static var lastSection: String {
        let saved = UserDefaults.standard.string(forKey: "tg.newsSection") ?? ""
        return sections.contains(where: { $0.0 == saved }) ? saved : "added"
    }
    @Published private(set) var pages: [String: TGNewsPage] = [:]
    @Published var question: TGSettingQuestion?
    @Published var showSettings = false
    @Published private(set) var options = TGNewsOptions()
    @Published private(set) var saving = false
    @Published private(set) var problem: String?
    @Published private(set) var query = ""
    @Published private(set) var pending: TGNewsPost?
    @Published private var excludedChannels = Set<Int64>()
    @Published private var excludedPosts = Set<String>()
    @Published private(set) var hidden: [TGNewsChoice] = []
    @Published private(set) var nextHidden = ""
    @Published private(set) var loadingHidden = false
    /// The load running is «Cargar más» (its progress goes under the rows), not a new search.
    @Published private(set) var pagingHidden = false
    private var hiddenSerial = 0
    private var settingsSerial = 0
    /// 5.0.1: the first settings answer of this session arrived (see `merge`).
    private var settingsKnown = false
    private var selectionSerial = 0
    private var choosing = false
    private var pendingSection = ""
    private var timer: Task<Void, Never>?
    let store: TGStore
    private let account: String?
    /// Each page asked for, by section: an answer for an older one (before «Actualizar») is dropped.
    private var serial = 0
    private var asking: [String: Int] = [:]

    init(store: TGStore) {
        self.store = store
        account = store.account
    }

    /// 4.1: one feed per account for the whole session, so «Noticias» shows at once what it already loaded when
    /// it is opened again (a tab, a window) instead of starting over.
    private static var feeds: [String: TGNews] = [:]
    static func feed(_ store: TGStore) -> TGNews {
        let key = store.account ?? ""
        if let feed = feeds[key], feed.store === store { return feed }
        let feed = TGNews(store: store)
        feeds[key] = feed
        return feed
    }

    /// 5.0.1: the feed this account already has, without making one (a reconnect or a return to the app).
    static func existing(_ store: TGStore) -> TGNews? {
        guard let feed = feeds[store.account ?? ""], feed.store === store else { return nil }
        return feed
    }

    /// 5.0.1: after a reconnect or a return to the app, a section whose first page failed asks again by itself
    /// (before, «No se pudieron cargar las noticias» stayed until «Reintentar» was pressed).
    static func resume(_ store: TGStore) {
        guard store.stage == .ready, !store.locked, let feed = existing(store) else { return }
        Task { await feed.appear() }
    }

    /// 4.1: the feed starts loading as soon as the app is ready, before «Noticias» is opened.
    /// 5.0: only once the core is ready: with the kept chat list on screen during «loading», the core turns away
    /// News' requests until then.
    /// 5.1: the background start runs once per account and session. The tab bar that asks for it is rebuilt on
    /// every return to a tab, and each time it fetched News's settings again.
    private var warmedRevision: Int?
    private var settingsChecked: (revision: Int, at: ContinuousClock.Instant)?
    private var starting: Int?
    private var activeRevision: Int?

    static func prefetch(_ store: TGStore) async {
        guard store.account != nil, store.stage == .ready, !store.locked,
              existing(store)?.warmedRevision != store.revision else { return }
        let revision = store.revision
        // Let the first chat-list requests start first. A disappearing tab
        // cancels only the delay, not work already shared with the feed.
        do { try await Task.sleep(for: .milliseconds(250)) } catch { return }
        guard !Task.isCancelled, revision == store.revision else { return }
        await warm(store)
    }

    static func warm(_ store: TGStore) async {
        guard store.account != nil, !store.locked, store.stage == .ready else { return }
        let model = feed(store)
        guard model.warmedRevision != store.revision else { return }
        await model.start()
    }

    /// 4.1: the posts the core kept from this section's last first page go on screen at once; Telegram's first
    /// answer replaces them.
    private func seed(_ key: String, request: Int) async {
        guard let account, current(), asking[key] == request, !Task.isCancelled,
              let value = try? await api.newsKept(account: .string(account), section: .string(key)),
              current(), asking[key] == request, !Task.isCancelled else { return }
        var page = pages[key] ?? TGNewsPage()
        guard page.items.isEmpty, page.first, page.loading else { return }
        for post in value["rows"]?.array?.compactMap(TGNewsPost.init) ?? [] where !page.seen.contains(post.key) {
            page.seen.insert(post.key)
            page.items.append(.post(post))
        }
        page.kept = !page.items.isEmpty
        pages[key] = page
    }

    private var api: TGClient { account.map { store.client.bound(to: $0) } ?? store.client }
    private func current() -> Bool { store.account == account && !store.locked }
    func t(_ key: String) -> String { store.t(key) }

    private func pageKey(_ key: String) -> String { key == "for_you" && !query.isEmpty ? "search" : key }

    var page: TGNewsPage {
        var page = pages[pageKey(section)] ?? TGNewsPage()
        if !excludedChannels.isEmpty || !excludedPosts.isEmpty {
            page.items.removeAll {
                guard case .post(let row) = $0 else { return false }
                return excludedChannels.contains(row.peer) || excludedPosts.contains(row.key)
            }
        }
        if section == "added", !query.isEmpty {
            page.items = page.items.filter {
                guard case .post(let post) = $0 else { return false }
                return post.channel.localizedCaseInsensitiveContains(query) || post.text.localizedCaseInsensitiveContains(query) ||
                    post.original.localizedCaseInsensitiveContains(query)
            }
            if page.items.isEmpty && !page.loading && page.status.isEmpty { page.status = t("Sin resultados.") }
        }
        if page.items.isEmpty && page.tried && !page.loading && page.status.isEmpty {
            page.status = t("No hay publicaciones.")
        }
        return page
    }

    func search(_ text: String) async {
        let term = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard current(), term != query else { return }
        asking["search"] = nil
        pages["search"] = nil
        query = term
        if section == "for_you" { await appear() }
    }

    // MARK: per-account settings

    /// 5.0: the section on screen loads (what the device kept, then Telegram's first page) while the settings
    /// arrive, instead of after them. A section or language the settings change is asked for again at the end:
    /// the answers for the old one are dropped by `invalidate`.
    func start() async {
        guard current(), account != nil, store.stage == .ready else { return }
        let revision = store.revision
        warmedRevision = revision
        // Entering an already warmed tab used to fetch its settings twice.
        // Live updates still apply immediately; don't cache a cancelled read.
        if let checked = settingsChecked, checked.revision == revision,
           checked.at.duration(to: .now) < .seconds(30) {
            return await appear()
        }
        // The tab, its warm-up and a reconnection can arrive in the same frame.
        guard starting != revision else { return await appear() }
        starting = revision
        defer { if starting == revision { starting = nil } }
        async let first: Void = appear()
        await settings()
        // Settings can select another section. Start it now even if the old
        // request is still in flight; never repeat a failed first request here.
        if current(), revision == store.revision, !page.tried { await appear() }
        await first
    }

    func settings(details: Bool = false) async {
        guard let account, current(), details || !saving else { return }
        let token = settingsSerial
        let revision = store.revision
        let selection = selectionSerial
        do {
            let value = try await api.newsSettings(account: .string(account), details: .bool(details))
            guard current(), revision == store.revision, !Task.isCancelled else { return }
            guard token == settingsSerial, !saving else {
                // A concurrent settings change supersedes the preferences, not the lists of choices.
                if details {
                    options.merge(["folders": value["folders"] ?? .null, "categories": value["categories"] ?? .null])
                }
                return
            }
            if !details { settingsChecked = (revision, .now) }
            if problem != nil { problem = nil }
            merge(value, syncSection: !details && selection == selectionSerial)
        } catch {
            if details, current(), token == settingsSerial { problem = store.failureText(error) }
        }
    }

    private func merge(_ data: JSONValue, syncSection: Bool = false) {
        let old = options
        options.merge(data)
        // 5.0.1: the first answer only tells this model what the core already used for the pages (they do not
        // carry the language or the folders): it emptied the feed being loaded and asked for it twice.
        let known = settingsKnown
        settingsKnown = true
        if syncSection, !choosing, let source = data["section"]?.string,
           Self.sections.contains(where: { $0.0 == source }) { section = source }
        guard known else { return }
        if old.folderIDs != options.folderIDs || old.includeArchived != options.includeArchived {
            invalidate(["added"])
        }
        if old.language != options.language || old.skipped != options.skipped {
            invalidate(["for_you", "search"])
        }
    }

    /// 5.0.1: what is on screen stays (as kept posts) until the new first page comes, instead of a blank list.
    private func invalidate(_ keys: [String]) {
        for key in keys {
            asking[key] = nil
            var fresh = TGNewsPage()
            if let shown = pages[key], !shown.items.isEmpty {
                fresh.items = shown.items
                fresh.seen = shown.seen
                fresh.kept = true
            }
            pages[key] = fresh
        }
    }

    func receiveSettings(_ data: JSONValue) {
        guard current(), !saving else { return }
        settingsSerial += 1
        merge(data, syncSection: true)
        Task { await appear() }
    }

    /// The selection follows the tap immediately. Only the matching server reply can replace it.
    func update(_ changes: JSONValue) async {
        guard let account, current(), !saving else { return }
        let old = options
        settingsSerial += 1
        saving = true
        problem = nil
        options.merge(changes)
        defer { settingsSerial += 1; saving = false }
        do {
            let value = try await api.newsUpdate(account: .string(account), changes: changes)
            guard current() else { return }
            options = old
            merge(value)
            if !page.tried { Task { await appear() } }
        } catch {
            options = old
            guard current() else { return }
            problem = store.failureText(error)
            store.toast = problem
        }
    }

    func setExpanded(_ expanded: Bool) {
        guard expanded != options.expanded, !saving else { return }
        TGHaptics.select()
        Task { await update(["expanded": .bool(expanded)]) }
    }

    func toggleChoice(_ key: String, _ id: Int64) {
        var selected = key == "selected" ? options.selected : options.folderIDs
        if !selected.insert(id).inserted { selected.remove(id) }
        let value = JSONValue.array(selected.sorted().map { .number(Double($0)) })
        Task { await update(.object([key: value])) }
    }

    func loadHidden(query: String, more: Bool = false) async {
        guard let account, current(), !more || (!nextHidden.isEmpty && !loadingHidden) else { return }
        hiddenSerial += 1
        let token = hiddenSerial
        loadingHidden = true
        pagingHidden = more
        // 5.1: a new search emptied the list first, so each keystroke swapped the rows for a spinner and back. The
        // rows on screen stay now until the answer replaces them.
        let offset = more ? nextHidden : ""
        defer { if token == hiddenSerial { loadingHidden = false; pagingHidden = false } }
        do {
            let value = try await api.newsHidden(account: .string(account), offset: .string(offset), query: .string(query))
            guard current(), token == hiddenSerial, !Task.isCancelled else { return }
            problem = nil
            let kept = more ? hidden : []
            var known = Set(kept.map(\.id))
            hidden = kept + (value["channels"]?.array?.compactMap(TGNewsChoice.init) ?? []).filter { known.insert($0.id).inserted }
            let next = value["next"]?.string ?? ""
            nextHidden = next == offset ? "" : next
        } catch {
            if current(), token == hiddenSerial { problem = store.failureText(error) }
        }
    }

    /// The section shown asks for its first page once.
    /// 5.0.1: the work belongs to the feed, not to the view that asked: leaving the tab (or the bar disappearing
    /// with the keyboard) cancelled the read half way and the next visit started over. A first page that failed
    /// is asked for again, and one older than ten minutes is brought up to date, keeping the posts on screen.
    func appear() async {
        await Task { @MainActor in await self.show() }.value
    }

    private func show() async {
        guard current(), store.stage == .ready else { return }
        if activeRevision != store.revision {
            // An old request still pending over a lock or account transition
            // must not suppress the new visit or overwrite its result.
            invalidate(Array(asking.keys))
            activeRevision = store.revision
        }
        let key = section
        if let stored = pages[pageKey(key)], stored.failedFirst || stored.stale {
            return await refreshNow()
        }
        guard !page.tried else { return }
        await load(key)
    }

    func choose(_ key: String) async {
        guard let account, current(), key != section, Self.sections.contains(where: { $0.0 == key }) else { return }
        selectionSerial += 1
        section = key
        Task { await appear() }
        // Reading either tab must work even when saving the preferred tab takes time or fails.
        // Coalesce rapid taps and keep at most one preference request in flight.
        guard !choosing else { return }
        choosing = true
        defer { choosing = false }
        while current() {
            let requested = section
            do {
                _ = try await api.newsUpdate(account: .string(account), changes: ["section": .string(requested)])
            } catch {
                if current(), requested == section { store.toast = store.failureText(error) }
            }
            if requested == section { return }
        }
    }

    /// «Actualizar»: the section again from its newest posts.
    /// 5.0: what is on screen stays until Telegram answers (as the kept posts at start): a slow or failed
    /// refresh no longer leaves the feed blank.
    func refresh() async {
        await Task { @MainActor in await self.refreshNow() }.value
    }

    private func refreshNow() async {
        guard current() else { return }
        let key = pageKey(section)
        // Repeated pulls while the first page is in flight share that page.
        // An older session or pagination may still be superseded.
        if activeRevision == store.revision, let page = pages[key], page.loading && page.first { return }
        asking[key] = nil
        var fresh = TGNewsPage()
        if let shown = pages[key], !shown.items.isEmpty {
            fresh.items = shown.items
            fresh.seen = shown.seen
            fresh.kept = true
        }
        pages[key] = fresh
        await load(section, refresh: true)
    }

    /// The section's next page (or its first). A failure is tried again once, quietly: it covers a
    /// reconnect right after the app comes back.
    func load(_ source: String, again: Bool = false, refresh: Bool = false) async {
        guard let account, current() else { return }
        let key = pageKey(source)
        var page = pages[key] ?? TGNewsPage()
        guard again || !page.loading, page.more else { return }
        serial += 1
        let asked = serial
        let revision = store.revision
        asking[key] = asked
        page.tried = true
        page.loading = true
        page.status = t("Cargando...")
        page.detail = nil
        page.action = nil
        pages[key] = page
        // The cache request shares the snapshot queue. Mark loading immediately
        // and start the independent feed request without waiting behind avatars,
        // settings or a slow local read. A late cache hit never replaces live data.
        let cached: Task<Void, Never>? = page.first && page.items.isEmpty && !again && !refresh && key != "search"
            ? Task { @MainActor in await self.seed(key, request: asked) } : nil
        defer {
            cached?.cancel()
            if asking[key] == asked {
                asking[key] = nil
                if var pending = pages[key], pending.loading {
                    pending.loading = false
                    pending.tried = false
                    pending.status = t("No se pudieron cargar las noticias.")
                    pending.action = "Reintentar"
                    pages[key] = pending
                }
            }
        }
        do {
            let value = try await api.newsPage(account: .string(account), section: .string(source), cursor: page.cursor,
                                               limit: .number(20), first: .bool(page.first), refresh: .bool(refresh),
                                               query: .string(key == "search" ? query : ""))
            guard current(), revision == store.revision, asking[key] == asked, var page = pages[key] else { return }
            page.loading = false
            guard value["status"]?.string == "ok" else {
                page.more = false
                page.status = t(Self.messages[value["status"]?.string ?? ""] ?? Self.messages["unavailable"]!)
                pages[key] = page
                return
            }
            if page.first {
                if page.kept {
                    page.items = []
                    page.seen = []
                    page.kept = false
                }
                page.ads = value["sponsored"]?.array?.compactMap(TGNewsAd.init) ?? []
                page.nextAd = max(0, Int(value["ad_policy"]?["first_after_posts"]?.int ?? 0))
                page.adGap = max(1, Int(value["ad_policy"]?["posts_between"]?.int ?? 1))
            }
            if let at = value["interests_at"]?.int, at >= 0, page.interestsAt == nil, key == "for_you" {
                page.interestsAt = page.seen.count + Int(at)
            }
            page.addDueAd()
            for post in value["rows"]?.array?.compactMap(TGNewsPost.init) ?? [] where !page.seen.contains(post.key) {
                page.seen.insert(post.key)
                page.items.append(.post(post))
                page.addDueAd()
            }
            if value["cached"]?.bool == true {
                page.kept = true
                page.first = true
                page.more = true
                page.status = t("Showing saved news")
                page.action = "Reintentar"
                pages[key] = page
                return
            }
            let cursor = value["cursor"]?.array != nil ? value["cursor"] : nil
            // «Para ti» has no cursor; «Añadidos» stops if Telegram gives the same place again.
            page.more = value["more"]?.bool == true && (source == "for_you" || (cursor != nil && cursor != page.cursor))
            page.cursor = cursor
            if page.first { page.loadedAt = Date() }
            page.first = false
            page.status = page.items.isEmpty ? t("No hay publicaciones.") : ""
            page.action = page.more ? "Cargar más" : nil
            pages[key] = page
        } catch {
            // The local transport can cancel a read independently from the
            // owning Swift task. Only a genuinely cancelled owner should stop.
            guard current(), revision == store.revision, asking[key] == asked, !Task.isCancelled else { return }
            if !again {
                // Cancelled meanwhile (the screen closed or opened again): no retry; the defer lets it ask again.
                do { try await Task.sleep(nanoseconds: 1_200_000_000) } catch { return }
                guard current(), revision == store.revision, asking[key] == asked, !Task.isCancelled else { return }
                return await load(source, again: true, refresh: refresh)
            }
            guard var page = pages[key] else { return }
            page.loading = false
            page.status = t("No se pudieron cargar las noticias.")
            page.detail = store.failureText(error, or: "")
            page.action = "Reintentar"
            pages[key] = page
        }
    }

    // MARK: interactions

    func preview(_ post: TGNewsPost) async -> [TGNewsPost] {
        guard let account, current(),
              let value = try? await api.newsPreview(account: .string(account), peer: .number(Double(post.peer)),
                                                     id: .number(Double(post.id))), current(), !Task.isCancelled else { return [] }
        return (value["rows"]?.array?.compactMap(TGNewsPost.init) ?? []).filter { $0.peer == post.peer }
    }

    @discardableResult
    private func action(_ command: String, source: String, peer: Int64, id: Int64 = 0, silent: Bool = false) async -> Bool {
        guard let account, current() else { return false }
        do {
            _ = try await api.newsAction(account: .string(account), section: .string(source), action: .string(command),
                                         peer: .number(Double(peer)), id: .number(Double(id)))
            return current()
        } catch {
            if !silent, current() { store.toast = store.failureText(error) }
            return false
        }
    }

    func report(_ command: String, _ post: TGNewsPost) {
        let source = section
        Task {
            let liked = command == "more"
            if await action(command, source: source, peer: post.peer, id: post.id, silent: !liked), liked {
                TGHaptics.select()
                store.toast = "👍 " + t("More like this")
            }
        }
    }

    func share(_ post: TGNewsPost) {
        guard current(), !post.protected else { return }
        report("forward", post)
        Task {
            // As in TGSharing.showSoon, wait for the native preview to close, then recheck its owner.
            do { try await Task.sleep(for: .milliseconds(450)) } catch { return }
            guard current(), store.sharing.request == nil else { return }
            store.sharing.show(.messages(peer: post.peer, ids: [post.id]))
        }
    }

    func readAll() {
        let source = section
        Task {
            guard await action("read_all", source: source, peer: 0) else { return }
            for key in Array(pages.keys) {
                guard var page = pages[key] else { continue }
                page.items = page.items.map { item in
                    guard case .post(var post) = item else { return item }
                    post.unread = false
                    return .post(post)
                }
                pages[key] = page
            }
            TGHaptics.select()
        }
    }

    /// Keep the post at the same index while its undo controls replace it. The timer belongs to the
    /// account model, not to the row (which the system may recycle as soon as the user scrolls).
    func less(_ post: TGNewsPost) {
        guard current() else { return }
        commitHide()
        pending = post
        pendingSection = section
        timer = Task { [weak self] in
            do { try await Task.sleep(for: .seconds(5)) } catch { return }
            self?.commitHide()
        }
    }

    func undo() {
        timer?.cancel()
        timer = nil
        pending = nil
    }

    func commitHide(channel: Bool = false) {
        guard let post = pending else { return }
        let source = pendingSection
        undo()
        guard current() else { return }
        // A post can also occur on the other tab or in search. Retain its position until confirmed.
        if channel { excludedChannels.insert(post.peer) }
        else { excludedPosts.insert(post.key) }
        Task {
            let saved = await action(channel ? "hide_channel" : "less", source: source, peer: post.peer, id: post.id)
            guard !saved else { return }
            if channel { excludedChannels.remove(post.peer) }
            else { excludedPosts.remove(post.key) }
        }
    }

    func unhide(_ item: TGNewsChoice) async {
        if await action("show_channel", source: "for_you", peer: item.id) {
            excludedChannels.remove(item.id)
            hidden.removeAll { $0.id == item.id }
            invalidate(["for_you", "added", "search"])
            await appear()
        }
    }

    func openLink(_ url: URL) {
        question = TGSettingQuestion(text: t("Abrir enlace externo") + "\n" + url.absoluteString, danger: false) { [weak self] in
            guard let self, self.current() else { return }
            self.store.expectExternal()
            await UIApplication.shared.open(url)
        }
    }

    // MARK: a post

    /// The channel a post opens in.
    func chat(_ post: TGNewsPost) -> TGChat {
        if let known = store.chats.chat(post.peer) { return known }
        var chat = TGChat(id: post.peer, name: post.channel.isEmpty ? t("Channel") : post.channel)
        chat.kind = "channel"
        chat.color = post.color
        chat.peerStyle = post.peerStyle
        return chat
    }

    /// 4.0.2: the viewer at a post's photo or video, with the others of its channel in the feed to swipe to.
    func viewer(_ post: TGNewsPost) -> TGViewerRequest? {
        guard let selected = post.viewable else { return nil }
        let peer = post.peer
        let name = chat(post).name
        return TGViewerRequest(peer: peer, title: name, selected: selected, items: { [weak self] in
            (self?.page.items ?? []).compactMap { item -> TGMessage? in
                guard case .post(let other) = item, other.peer == peer else { return nil }
                return other.viewable
            }.sorted { $0.id < $1.id }
        }, more: nil)
    }

    func showsThumbnail(_ post: TGNewsPost) -> Bool {
        post.previewSafe && (post.photo || post.video) && store.inlineMedia
    }

    /// Its picture, when there is one to show (news.js post).
    func thumbnail(_ post: TGNewsPost) -> URL? {
        guard showsThumbnail(post) else { return nil }
        return api.resource("/media", ["peer": String(post.peer), "id": String(post.id), "thumb": "1"])
    }

    /// The date and time it was posted, in the app's language.
    func date(_ post: TGNewsPost) -> String {
        guard post.date > 0 else { return "" }
        // 5.0: one formatter per language, not one per post on every redraw of the feed.
        if dateFormatter?.language != store.language {
            let formatter = DateFormatter()
            formatter.locale = TGJoined.locale(store.language)
            formatter.dateStyle = .medium
            formatter.timeStyle = .short
            dateFormatter = (store.language, formatter)
        }
        if dateFormatter?.formatter.timeZone != .current { dateFormatter?.formatter.timeZone = .current }
        return dateFormatter?.formatter.string(from: Date(timeIntervalSince1970: post.date)) ?? ""
    }

    private var dateFormatter: (language: String, formatter: DateFormatter)?

    /// «Mostrar en Apple TV»: only on iOS, for a post with text that may be shared.
    func canShowOnTV(_ post: TGNewsPost) -> Bool {
        post.canShare && !post.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    func showOnTV(_ post: TGNewsPost) {
        guard current(), canShowOnTV(post) else { return }
        let text = [t("¿Mostrar esta publicación en Apple TV?"), post.channel, String(post.text.prefix(100))]
            .filter { !$0.isEmpty }.joined(separator: "\n")
        question = TGSettingQuestion(text: text, danger: false) { [weak self] in
            guard let self, let account = self.account, self.current() else { return }
            do {
                _ = try await self.api.tvShareNews(account: .string(account), peer: .number(Double(post.peer)),
                                                   id: .number(Double(post.id)))
                if self.current() { self.store.toast = self.t("Publicación compartida con Apple TV.") }
            } catch {
                if self.current(), !(error is CancellationError), let message = self.store.failureText(error) {
                    self.store.toast = message
                    TGHaptics.error()
                }
            }
        }
    }

    // MARK: a sponsored post

    /// It is wholly on the screen: Telegram hears so once.
    func adShown(_ ad: TGNewsAd) {
        let key = pageKey(section)
        let source = section
        guard let account, current(), var page = pages[key], !page.viewed.contains(ad.id) else { return }
        page.viewed.insert(ad.id)
        pages[key] = page
        Task { _ = try? await api.newsAdEvent(account: .string(account), section: .string(source), adId: .string(ad.id), clicked: .bool(false)) }
    }

    /// Its button: the link, after asking.
    func openAd(_ ad: TGNewsAd) {
        guard let url = ad.url, current() else { return }
        let key = section
        question = TGSettingQuestion(text: t("Abrir enlace externo") + "\n" + url.absoluteString, danger: false) { [weak self] in
            guard let self, let account = self.account, self.current() else { return }
            let api = self.api
            Task { _ = try? await api.newsAdEvent(account: .string(account), section: .string(key), adId: .string(ad.id), clicked: .bool(true)) }
            self.store.expectExternal()
            await UIApplication.shared.open(url)
        }
    }

    func buttonTitle(_ ad: TGNewsAd) -> String { ad.button.isEmpty ? t("Open link") : ad.button }
}
