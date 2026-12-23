import SwiftUI
import UIKit

// MARK: data

/// When someone joined Telegram (the core's account_age.joined): the month Telegram sent, or an estimate
/// from the user ID.
public struct TGJoined: Hashable, Sendable {
    public var year: Int, month: Int
    /// Estimated from the user ID (≈), or only known to be that month or later (≥).
    public var approx = false, after = false

    init?(_ value: JSONValue?) {
        guard let year = value?["year"]?.int, let month = value?["month"]?.int, (1...12).contains(month) else { return nil }
        self.year = Int(year)
        self.month = Int(month)
        approx = value?["approx"]?.bool ?? false
        after = value?["after"]?.bool ?? false
    }

    /// «≈ marzo de 2015» in the app's language, as app.js's joinedText.
    public func text(language: String) -> String {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = TimeZone(identifier: "UTC") ?? .current
        guard let date = calendar.date(from: DateComponents(year: year, month: month, day: 15)) else { return "" }
        let formatter = DateFormatter()
        formatter.calendar = calendar
        formatter.timeZone = calendar.timeZone
        formatter.locale = Self.locale(language)
        formatter.setLocalizedDateFormatFromTemplate("yMMMM")
        return (after ? "≥ " : approx ? "≈ " : "") + formatter.string(from: date)
    }

    /// The app's language as a locale the system has, else its base language, else the device's.
    static func locale(_ language: String) -> Locale {
        let known = Set(Locale.availableIdentifiers)
        for code in [language, String(language.split(separator: "-").first ?? "")] {
            let identifier = code.replacingOccurrences(of: "-", with: "_")
            if known.contains(identifier) { return Locale(identifier: identifier) }
        }
        return .current
    }
}

/// What Core.api_profile says about a chat: the fields the native profile shows.
public struct TGProfile: Hashable, Sendable {
    public var id: Int64
    var emojiStatus: TGEmojiStatus?
    var verificationIcon: String?
    var nameEmoji: [TGDraftEmoji] = []
    var aboutEmoji: [TGDraftEmoji] = []
    public var name = "", kind = "", status = "", about = "", phone = "", birthday = "", note = ""
    /// The person's first and last name, for the contact form.
    public var first = "", last = ""
    public var link = "", shareLink = ""
    public var usernames: [String] = []
    public var members: Int?
    public var online = 0, admins = 0, common = 0
    public var telegramID: Int64?
    var card = TGCardAppearance()
    var hasPhoto = false, personalPhoto = false
    var photoID: String?, personalChannel: Int64?, personalPost: Int64?
    var channelPreview: JSONValue?
    /// When the person joined Telegram (4.0), if the core knows or estimates it.
    public var joined: TGJoined?
    public var savedContactAt: Int64?, firstMessageAt: Int64?
    static func dateText(_ stamp: Int64, language: String) -> String {
        Date(timeIntervalSince1970: Double(stamp)).formatted(
            Date.FormatStyle(date: .long, time: .omitted).locale(TGJoined.locale(language)))
    }
    public var mutualContact: Bool?
    public var mutualContactKey: String? {
        mutualContact.map { $0 ? "Te tiene en sus contactos" : "No te tiene en sus contactos" }
    }
    public var isSelf = false, contact = false, blocked = false, member = true, canLeave = false, canJoin = false
    var savedMusic: JSONValue?
    var businessIntro: JSONValue?
    var botHasMainApp = false
    public var bot = false, premium = false, verified = false, scam = false, fake = false, deleted = false
    /// The header band's colours (Telegram's profile colour, #rrggbb); none without one.
    public var banner: [String] = []
    var bannerPattern: String?
    var peerStyle = TGPeerStyle()
    /// Phase 3k: a secret chat's profile (the person's, with the chat's id).
    public var secret = false
    /// Phase 3m: a group's or channel's rights and settings (its members and «Ajustes»).
    public var manage: TGCommunityInfo?
    public var canViewStats = false
    /// Phase 3s: the person takes calls and video calls (their privacy allows them).
    public var phoneCalls = false, videoCalls = false

    /// Someone else (not a secret chat's profile, whose id is the chat's).
    public var person: Bool { kind == "user" && !isSelf && !secret }
    /// «Iniciar chat secreto» (app.js): with a person, not a bot.
    public var startsSecret: Bool { person && !bot }
    /// The secret chat this profile is of, for its key's sheet.
    public var secretChat: TGChat {
        var chat = TGChat(id: id, name: name)
        chat.kind = "secret"
        return chat
    }
    public var community: Bool { kind == "group" || kind == "channel" }

    /// app.js's badges: Premium, Verified, Bot, Scam, Fake and Block, those that apply.
    public var badges: [String] {
        [(premium, "Premium"), (verified, "Verified"), (bot, "Bot"), (scam, "Scam"), (fake, "Fake"), (blocked, "Block")]
            .filter(\.0).map(\.1)
    }

    /// Its t.me links: one per username, then the invite link.
    public var links: [String] {
        var found = usernames.map { "https://t.me/" + $0 }
        if !link.isEmpty, !found.contains(link) { found.append(link) }
        return found
    }

    /// What app.js's info section calls it: Contact, Bot, Group or Channel.
    public var kindLabel: String {
        bot ? "Bot" : ["group": "Group", "channel": "Channel"][kind] ?? "Contact"
    }

    public init(id: Int64) { self.id = id }

    init?(_ value: JSONValue) {
        guard let id = value["id"]?.int else { return nil }
        self.id = id
        func text(_ key: String) -> String { value[key]?.string ?? "" }
        func flag(_ key: String) -> Bool { value[key]?.bool ?? false }
        func count(_ key: String) -> Int { Int(value[key]?.int ?? 0) }
        card = TGCardAppearance(value["card"])
        hasPhoto = flag("has_photo")
        personalPhoto = flag("personal_photo")
        photoID = value["photo_id"]?.string
        personalChannel = value["personal_channel"]?.int
        personalPost = value["personal_channel_message"]?.int
        name = text("name")
        first = text("first")
        last = text("last")
        kind = text("kind")
        status = text("status")
        savedMusic = value["saved_music"]
        businessIntro = value["business_intro"]
        botHasMainApp = flag("bot_has_main_app")
        about = text("about")
        emojiStatus = TGEmojiStatus(value)
        verificationIcon = value["bot_verification_icon"]?.string
        nameEmoji = TGDraftEmoji.placed(value["name_emojis"], in: name)
        aboutEmoji = TGDraftEmoji.placed(value["about_emojis"], in: about)
        phone = text("phone")
        birthday = text("birthday")
        note = text("note")
        link = text("link")
        shareLink = text("share_link")
        usernames = value["usernames"]?.array?.compactMap(\.string).filter { !$0.isEmpty } ?? []
        members = value["members"]?.int.map { Int($0) }
        online = count("online")
        admins = count("admins")
        common = count("common")
        telegramID = value["telegram_id"]?.int
        joined = TGJoined(value["joined"])
        mutualContact = value["mutual_contact"]?.bool
        isSelf = flag("is_self")
        contact = flag("contact")
        blocked = flag("blocked")
        member = value["member"]?.bool != false
        canLeave = flag("can_leave")
        canJoin = flag("can_join")
        bot = flag("bot")
        premium = flag("premium")
        verified = flag("verified")
        scam = flag("scam")
        fake = flag("fake")
        deleted = flag("deleted")
        banner = value["banner"]?["colors"]?.array?.compactMap(\.string) ?? []
        bannerPattern = value["banner"]?["pattern"]?.string
        peerStyle = TGPeerStyle(value["peer_style"])
        secret = flag("is_secret")
        manage = TGCommunityInfo(value)
        canViewStats = value["rights"]?["can_view_stats"]?.bool == true
        phoneCalls = flag("phone_calls_available")
        videoCalls = flag("video_calls_available")
    }
}

/// A profile on screen: asked of the core when it shows, and its actions (block, leave, join).
@available(iOS 17.0, *)
@MainActor
final class TGProfileModel: ObservableObject {
    let store: TGStore
    let peer: Int64
    let account: String?
    let ownerRevision: Int
    let api: TGClient
    @Published var editor: TGProfileEditor?
    @Published var viewingPhotos = false
    @Published var avatarRevision = 0
    @Published var profile: TGProfile? {
        didSet { if let profile, let account { Self.remember(profile, key: "\(account)|\(peer)") } }
    }
    @Published var failed: String?

    init(store: TGStore, peer: Int64) {
        self.store = store
        self.peer = peer
        account = store.account
        ownerRevision = store.revision
        api = store.account.map { store.client.bound(to: $0) } ?? store.client
        // 5.0: a card opened again starts from what it showed last time (its size, photo and sections) while the
        // fresh copy loads, instead of a default header that resized and sections that popped in.
        if let account = store.account, !store.locked { profile = Self.recent["\(account)|\(peer)"] }
    }

    /// The last cards shown this session, by account and peer (a few dozen at most).
    private static var recent: [String: TGProfile] = [:]
    private static var recentOrder: [String] = []

    private static func remember(_ profile: TGProfile, key: String) {
        recent[key] = profile
        recentOrder.removeAll { $0 == key }
        recentOrder.append(key)
        if recentOrder.count > 40 { recent[recentOrder.removeFirst()] = nil }
    }

    var current: Bool { store.account == account && store.revision == ownerRevision && !store.locked }
    var number: JSONValue { .number(Double(peer)) }

    private var revision = 0

    func load() async {
        revision += 1
        let request = revision
        do {
            let answer = try await api.profile(peer: number)
            guard current, revision == request else { return }
            let previous = profile
            profile = TGProfile(answer)
            if let previous, previous.personalChannel == profile?.personalChannel, previous.personalPost == profile?.personalPost {
                profile?.channelPreview = previous.channelPreview
            }
            // 5.1: the contact facts stay until fresh ones arrive. They vanished and came back on every reload.
            if let previous, previous.id == profile?.id {
                profile?.mutualContact = previous.mutualContact
                profile?.savedContactAt = previous.savedContactAt
                profile?.firstMessageAt = previous.firstMessageAt
            }
            failed = profile == nil ? store.t("Error") : nil
            if let account, let card = profile, card.kind == "user" || card.secret, !card.isSelf, !card.bot, !card.deleted,
               let facts = try? await api.contactFacts(account: .string(account), peer: number),
               current, revision == request, !Task.isCancelled {
                if let mutual = facts["mutual_contact"] { profile?.mutualContact = mutual.bool }
                profile?.savedContactAt = facts["saved_contact_at"]?.int
                profile?.firstMessageAt = facts["first_message_at"]?.int
            }
        } catch {
            guard current, revision == request else { return }
            failed = store.failureText(error) ?? failed
        }
    }

    func block(_ value: Bool) async {
        profile?.blocked = value
        if await answer({ try await self.api.block(peer: self.number, blocked: .bool(value)) }) == nil {
            profile?.blocked = !value
        }
    }

    func leave() async {
        guard await answer({ try await self.api.leaveChat(peer: self.number) }) != nil else { return }
        profile?.member = false
        profile?.canJoin = true
    }

    func join() async {
        guard let result = await answer({ try await self.api.join(peer: self.number) }) else { return }
        profile?.member = result["joined"]?.bool != false
        profile?.canJoin = false
    }

    /// The groups this person shares with the account (common_chats).
    func commonChats() async -> [TGChat]? {
        guard let result = await answer({ try await self.api.commonChats(peer: self.number) }) else { return nil }
        return result.array?.compactMap { TGChat($0) } ?? []
    }

    /// The contact form for this person: «Edit contact» when saved, else «Add contact».
    func contactForm() {
        guard let profile else { return }
        store.contacts.form = .contact(peer: profile.id, first: profile.first, last: profile.last, phone: profile.phone,
                                       adding: !profile.contact)
    }

    /// One action's answer, or nil once it has said what failed; a note when it waits for the connection.
    func answer(_ work: @escaping () async throws -> JSONValue) async -> JSONValue? {
        guard current, !Task.isCancelled else { return nil }
        do {
            let result = try await work()
            guard current else { return nil }
            if result["queued"]?.bool == true { store.toast = store.t("Accion guardada; se enviara al volver la conexion.") }
            return result
        } catch {
            if current {
                store.toast = store.failureText(error) ?? store.toast
                TGHaptics.error()
            }
            return nil
        }
    }
}

/// A chat's shared media of one kind (app.js's openShared and loadSharedPage), 50 at a time.
@available(iOS 17.0, *)
@MainActor
final class TGSharedModel: ObservableObject {
    /// The tabs (SHARED_KINDS), and the filters of «Photos and videos».
    static let kinds = [("photos", "Photos and videos"), ("files", "Files"), ("audio", "Audio"), ("voice", "Voice messages"),
                        ("links", "Links"), ("gifs", "GIF"), ("polls", "Encuestas")]
    let choices: [(String, String)]
    static let filters = [("photos", "All"), ("photos_only", "Photos"), ("videos", "Videos")]

    let store: TGStore
    let peer: Int64
    private let account: String?
    private let ownerRevision: Int
    private var current: Bool { store.account == account && store.revision == ownerRevision && !store.locked }
    @Published private(set) var kind: String
    @Published private(set) var items: [TGMessage]?
    @Published private(set) var done = false
    @Published private(set) var loading = false
    /// Retry the first page when items is nil, or continue from the last successful page.
    @Published private(set) var failed = false
    private var generation = 0

    init(store: TGStore, peer: Int64, kind: String, sections: [String]) {
        let options = Self.kinds + [("saved", "Saved")]
        choices = sections.compactMap { key in options.first { $0.0 == key } }
        self.store = store
        self.peer = peer
        self.kind = kind
        account = store.account
        ownerRevision = store.revision
    }

    var visual: Bool { ["photos", "photos_only", "videos"].contains(kind) }
    /// Photos, videos and GIFs are a grid of thumbnails; the rest a list.
    var grid: Bool { visual || kind == "gifs" }

    func select(_ kind: String) async {
        self.kind = kind
        items = nil
        done = false
        loading = false
        generation += 1
        let mine = generation
        failed = false
        // Saved rows are addressed by their origin but belong to the self chat.
        if kind == "saved" { return }
        let found = await page(before: nil)
        guard current, mine == generation, !Task.isCancelled else { return }
        if found == nil { failed = true }
        // 5.1: a first page that failed or was cancelled leaves the list unloaded, so the next appearance
        // asks again. It used to become an empty list for good («no media»).
        guard let found else { return }
        items = found.rows
        done = !found.full || found.rows.isEmpty
    }

    /// The viewer from a picture of the grid; it pages through the same list (and loads more of it).
    func viewer(_ item: TGMessage, title: String) -> TGViewerRequest {
        TGViewerRequest(peer: peer, title: title, selected: item, items: { [weak self] in self?.items ?? [] },
                        more: { [weak self] in
                            guard let self else { return false }
                            await self.more()
                            return !self.done
                        })
    }

    /// A file, song or voice message: fetched once, then opened with the system.
    func open(_ item: TGMessage) {
        TGHaptics.tap()
        Task { await store.downloads.start(peer: peer, message: item, action: "file") }
    }

    /// The page before the last one shown, when the end of the list comes into view.
    func more() async {
        guard current, !Task.isCancelled, !loading, !done, let before = items?.last?.id else { return }
        loading = true
        failed = false
        let mine = generation
        let found = await page(before: before)
        guard mine == generation else { return }
        loading = false
        guard current, !Task.isCancelled else { return }
        guard let found else { failed = true; return }
        let older = found.rows.filter { $0.id < before }
        items?.append(contentsOf: older)
        done = older.isEmpty || !found.full
    }

    private func page(before: Int64?) async -> (rows: [TGMessage], full: Bool)? {
        guard current, !Task.isCancelled else { return nil }
        let mine = generation
        do {
            let answer = try await store.client.sharedMedia(peer: .number(Double(peer)), kind: .string(kind),
                                                            offset: before.map { .number(Double($0)) },
                                                            account: account.map(JSONValue.string))
            guard current, generation == mine, !Task.isCancelled, let rows = answer.array else { return nil }
            // Keep the 50-slot transport boundary independent of row identity.
            var seen = Set<Int64>()
            let unique = rows.compactMap { TGMessage($0) }.filter { seen.insert($0.id).inserted }
            return (unique.sorted { $0.id > $1.id }, rows.count >= 50)
        } catch {
            if current, generation == mine, !Task.isCancelled {
                store.toast = store.failureText(error) ?? store.toast
            }
            return nil
        }
    }
}

/// What a shared file, song or link says on its row: its name, or its text on one line.
@available(iOS 17.0, *)
extension TGMessage {
    var sharedTitle: String {
        if voice, let duration { return String(format: "%d:%02d", duration / 60, duration % 60) }
        if kind == "audio", let title { return performer.map { "\($0) — \(title)" } ?? title }
        let text = filename ?? (caption?.isEmpty == false ? caption : nil) ?? self.text
        let line = text.split(whereSeparator: \.isWhitespace).joined(separator: " ")
        return line.isEmpty ? kind ?? "" : line
    }

    /// Who sent it and, for a file, how big it is.
    var sharedDetail: String {
        let bytes = size.map { ByteCountFormatter.string(fromByteCount: $0, countStyle: .file) }
        return [sender.isEmpty ? nil : sender, bytes].compactMap { $0 }.joined(separator: " · ")
    }

    /// The first web address in its text, for the «Links» tab.
    var firstLink: URL? {
        guard let detector = try? NSDataDetector(types: NSTextCheckingResult.CheckingType.link.rawValue) else { return nil }
        return detector.firstMatch(in: text, range: NSRange(text.startIndex..., in: text))?.url
    }
}

/// Copies `text` and says so, as app.js's copy().
@available(iOS 17.0, *)
@MainActor func tgCopy(_ store: TGStore, _ text: String) {
    UIPasteboard.general.string = text
    store.toast = store.t("Copiado.")
    TGHaptics.tap()
}

/// A question before an action that cannot be undone at once (app.js's confirmThen).
@available(iOS 17.0, *)
struct TGProfileQuestion: Identifiable {
    let text: String
    let action: @MainActor () async -> Void
    var id: String { text }
}

/// Puts its children side by side and wraps them onto new lines (flex-wrap), as `.profile-actions` and `.badges`.
@available(iOS 17.0, *)
struct TGFlow: Layout {
    var spacing: CGFloat = 6

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let width = proposal.width ?? .infinity
        var x: CGFloat = 0, y: CGFloat = 0, line: CGFloat = 0, widest: CGFloat = 0
        for view in subviews {
            let size = view.sizeThatFits(.unspecified)
            if x > 0, x + size.width > width {
                x = 0
                y += line + spacing
                line = 0
            }
            x += size.width + spacing
            widest = max(widest, x - spacing)
            line = max(line, size.height)
        }
        return CGSize(width: proposal.width ?? widest, height: y + line)
    }

    /// Each line's children centred on its height (a text beside buttons sits on their middle).
    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        var lines: [[(LayoutSubview, CGSize)]] = [[]]
        var x = bounds.minX
        for view in subviews {
            let size = view.sizeThatFits(.unspecified)
            if x > bounds.minX, x + size.width > bounds.maxX {
                lines.append([])
                x = bounds.minX
            }
            lines[lines.count - 1].append((view, size))
            x += size.width + spacing
        }
        var y = bounds.minY
        for line in lines where !line.isEmpty {
            let height = line.map(\.1.height).max() ?? 0
            x = bounds.minX
            for (view, size) in line {
                view.place(at: CGPoint(x: x, y: y + (height - size.height) / 2), proposal: ProposedViewSize(size))
                x += size.width + spacing
            }
            y += height + spacing
        }
    }
}

/// A square of the shared media grid (`.grid .cell`): the thumbnail filling it, a play mark on videos,
/// or «Foto» and «Vídeo» with «Photo previews» off.
@available(iOS 17.0, *)
struct TGSharedCell: View {
    @ObservedObject var store: TGStore
    let peer: Int64
    let message: TGMessage
    var modern = false
    @Environment(\.tgTheme) private var theme

    private var video: Bool { message.kind == "video" || message.kind == "round" }

    var body: some View {
        let label = store.t(video ? "Vídeo" : "Foto")
        Color.clear
            .aspectRatio(1, contentMode: .fit)
            .overlay {
                if store.inlineMedia, !store.locked, store.account != nil {
                    // Use the same account and edit revision as the chat and viewer.
                    TGCachedImage(url: TGMediaPreview.thumbnail(store, peer: peer, message: message),
                                  side: 160, fade: theme.reduceMotion ? nil : .easeOut(duration: 0.15)) { Color.clear }
                } else {
                    Text(label).font(modern ? theme.font(.footnote) : theme.ems(0.85)).foregroundStyle(theme.muted)
                }
            }
            .clipped()
            .background(modern ? theme.text.opacity(0.08) : theme.panel)
            .overlay(alignment: modern ? .bottomLeading : .center) {
                if video && store.inlineMedia {
                    if modern {
                        Image(systemName: "play.fill").font(.caption).foregroundStyle(.white)
                            .padding(6).background(.black.opacity(0.45), in: Circle()).padding(5)
                    } else {
                        Text("▶").font(theme.ems(1.4)).foregroundStyle(.white).shadow(radius: 3)
                    }
                }
            }
            .contentShape(Rectangle())
            .accessibilityElement()
            .accessibilityLabel(label + " " + message.time)
    }
}

/// Shared by the contact card and the full profile. The chat is only a placeholder:
/// a fresh profile can explicitly have no colour or pattern after a reset.
@available(iOS 17.0, *)
struct TGProfileBand {
    let animated: Bool
    let colors: [Color]
    let icon: String?
    let ink: Color?

    init(profile: TGProfile?, chat: TGChat, palette: TGPeerPalette, dark: Bool, peerColors: Bool = true) {
        let style = palette.apply(profile?.peerStyle ?? chat.peerStyle)
        let card = profile?.card ?? TGCardAppearance()
        let legacy = (profile?.banner ?? []).map { Color(hex: $0) }
        var gradient = peerColors ? style.profileColors(dark: dark, fallback: legacy) : []
        animated = gradient.isEmpty && card.colors("background").count > 1 && card.motion.enabled("c:contact_background")
        if gradient.isEmpty && !card.text("background").isEmpty {
            gradient = card.colors("background").map(Color.init(hex:))
        }
        colors = gradient.count == 1 ? gradient + gradient : gradient
        icon = peerColors ? style.profileIcon ?? profile?.bannerPattern : nil
        if !card.text("text").isEmpty { ink = Color(hex: card.text("text")) }
        else { ink = gradient.isEmpty ? nil : TGPeerStyle.ink(on: gradient) }
    }
}

// MARK: Classic

/// The profile (app.js's profileView): the header band with the photo, the name (tap to copy) and the
/// status, the badges, the actions, the details (tap to copy), the shared media, then leave and block.
@available(iOS 17.0, *)
struct TGProfileScreen: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    @ObservedObject var contacts: TGContacts
    let seed: TGChat
    /// Opened from this chat: no «Abrir chat».
    let fromChat: Bool
    @StateObject private var model: TGProfileModel
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @Environment(\.openURL) private var openURL
    @Environment(\.tgNavigate) private var navigate
    @State private var section = "info"
    @State private var shared: String?
    @State private var savedJump: TGProfileMessageJump?
    @State private var muting: TGMenuRequest?
    @State private var question: TGProfileQuestion?
    @State private var common: TGCommonChats?
    /// The group chosen among those in common, opened once the sheet has gone.
    @State private var chosen: TGChat?
    /// Phase 3m: the group's or channel's «Ajustes», and its members when they show.
    @StateObject private var community: TGCommunity
    @State private var membersOf: TGCommunityInfo?

    init(store: TGStore, chats: TGChatList, seed: TGChat, fromChat: Bool = false) {
        self.store = store
        self.chats = chats
        contacts = store.contacts
        self.seed = seed
        self.fromChat = fromChat
        _model = StateObject(wrappedValue: TGProfileModel(store: store, peer: seed.id))
        _community = StateObject(wrappedValue: TGCommunity(store: store, peer: seed.id))
    }

    private var chat: TGChat { chats.chat(seed.id) ?? seed }
    private var name: String { chat.isSelf ? store.t("Saved Messages") : model.profile?.name ?? chat.name }

    var body: some View {
        ZStack {
            theme.backdrop.ignoresSafeArea()
            VStack(spacing: 0) {
                TGBar {
                    TGSymbolButton("<", label: store.t("Volver")) { dismiss() }
                    TGBarTitle(store.t("Profile"))
                }
                ScrollView {
                    VStack(alignment: .leading, spacing: 0) {
                        head
                        if let profile = model.profile {
                            TGProfileHighlights(model: model, profile: profile).padding(.horizontal, 12)
                            details(profile)
                        } else if let failed = model.failed {
                            TGEmpty(text: failed)
                        }
                    }
                    .frame(maxWidth: model.profile?.card.width ?? 620)
                    .frame(maxWidth: .infinity)
                }
                .refreshable { await model.load() }
            }
        }
        .modifier(TGProfileTools(model: model, modern: false, open: go))
        .toolbar(.hidden, for: .navigationBar)
        .task {
            let model = model
            community.changed = { [weak model] in await model?.load() }
            await model.load()
        }
        .onChange(of: contacts.revision) { Task { await model.load() } }
        .navigationDestination(item: $shared) { kind in
            TGSharedScreen(store: store, peer: chat.id, name: name, kind: kind,
                           sections: model.profile.map { model.visibleSections($0) } ?? []) { peer, id, topic in
                let destination = chat.id == peer ? chat : (store.chats.chat(peer)
                    ?? TGChat(id: peer, name: store.t("Saved Messages"), isSelf: true))
                savedJump = TGProfileMessageJump(chat: destination, message: id, topic: topic, revision: store.revision)
                shared = nil
            }
            .onDisappear {
                guard let jump = savedJump else { return }
                savedJump = nil
                jump.open(store: store, fromChat: fromChat ? chat.id : nil, dismiss: dismiss, navigate: navigate)
            }
        }
        .navigationDestination(item: $membersOf) { info in TGMembersScreen(store: store, chats: chats, chat: chat, info: info) }
        .tgCommunitySheets(store, community, modern: false) { place in
            switch place {
            case .chat(let target): go(.chat(chats.chat(target.id) ?? target))
            case .profile(let person): go(.profile(chats.chat(person.id) ?? person))
            }
        }
        .sheet(item: $common, onDismiss: {
            if let chat = chosen { go(.chat(chats.chat(chat.id) ?? chat)) }
            chosen = nil
        }) { list in
            TGSheet(title: store.t("Groups in common")) {
                if list.chats.isEmpty { TGEmpty(text: store.t("Sin resultados.")) }
                ForEach(list.chats) { chat in
                    TGSheetItem(chat.name) {
                        chosen = chat
                        common = nil
                    }
                }
                TGSheetItem(store.t("Cancelar")) { common = nil }
            }
        }
        .sheet(item: $muting) { request in
            TGChatMenu(store: store, chats: chats, request: request, searching: false) { _ in }
        }
        .sheet(item: $question) { question in
            TGSheet(title: question.text) {
                TGSheetItem(store.t("Confirm"), danger: true) {
                    self.question = nil
                    Task { await question.action() }
                }
                TGSheetItem(store.t("Cancelar")) { self.question = nil }
            }
        }
    }

    /// Another chat: over a chat's own profile, the profile goes first, so the two chat screens do not
    /// open their conversations at once.
    private func go(_ route: TGRoute) {
        guard fromChat else { return navigate(route) }
        dismiss()
        Task {
            try? await Task.sleep(nanoseconds: 450_000_000)
            navigate(route)
        }
    }

    /// `.profile-head`: the photo and the name over the profile's colour, when it has one.
    private var head: some View {
        let card = model.profile?.card ?? TGCardAppearance()
        let band = TGProfileBand(profile: model.profile, chat: chat, palette: store.peerPalette, dark: theme.dark, peerColors: theme.presentation.peerColors)
        let ink = band.ink
        let status = model.profile == nil ? store.t("Cargando...")
            : model.profile?.deleted == true ? store.t("Deleted account") : model.profile?.status ?? ""
        let layout = card.centered ? AnyLayout(VStackLayout(spacing: card.padding / 2)) : AnyLayout(HStackLayout(spacing: card.padding / 2))
        return layout {
            TGProfileHeaderAvatar(model: model, chat: chat, band: band)
            VStack(alignment: card.centered ? .center : .leading, spacing: theme.emLength(0.15)) {
                // 4.3 (point 17): the emoji status apart from the name, so a tap on it opens its pack.
                let badge = model.profile?.emojiStatus ?? chat.emojiStatus
                HStack(spacing: theme.emLength(0.3)) {
                    if let icon = model.profile.map({ $0.verificationIcon }) ?? chat.verificationIcon {
                        TGVerificationIcon(store: store, id: icon)
                    }
                    Button { tgCopy(store, name) } label: {
                        TGInlineLabel(store: store, text: name, emoji: model.profile?.nameEmoji ?? chat.nameEmoji,
                                      status: TGStatusPackButton.live(badge, store) == nil ? badge : nil)
                            .font(theme.ems(1.15, bold: true)).foregroundStyle(card.style("text", fallback: ink ?? theme.strong))
                            .multilineTextAlignment(.leading)
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(store.t("Copy") + " · " + name)
                    TGStatusPackButton(store: store, status: badge, font: theme.ems(1.15), side: theme.emLength(1.3), modern: false)
                }
                if !status.isEmpty {
                    Text(status).font(theme.ems(0.9)).foregroundStyle(card.style("text", fallback: ink ?? theme.muted)).opacity(ink == nil ? 1 : 0.8)
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: card.centered ? .center : .leading)
        .padding(card.padding)
        .clipped()
        .overlay { Rectangle().strokeBorder(card.style("border_color", fallback: theme.line), lineWidth: CGFloat(card.number("border_width", 0))) }
        .background {
            if !band.colors.isEmpty {
                Rectangle().fill(TGTheme.paint(band.colors, animated: band.animated))
            }
        }
        .modifier(TGColorStopClock(enabled: card.hasMotion && !theme.reduceMotion))
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    @ViewBuilder
    private func details(_ profile: TGProfile) -> some View {
        if !profile.badges.isEmpty {
            TGFlow(spacing: theme.emLength(0.3)) {
                ForEach(profile.badges, id: \.self) { label in
                    Text(store.t(label)).font(theme.ems(0.78)).foregroundStyle(theme.textStyle)
                        .padding(.horizontal, theme.emLength(0.35))
                        .overlay(Rectangle().stroke(theme.line, lineWidth: 1))
                }
            }
            .padding(.horizontal, theme.emLength(0.9))
            .padding(.top, theme.emLength(0.5))
        }
        TGFlow(spacing: theme.emLength(0.35)) {
            ForEach(profile.card.visible("action"), id: \.self) { key in
                switch key {
                case "message" where !fromChat && !chat.isSelf: TGButton(store.t("Abrir chat")) { navigate(.chat(chat)) }
                // Phase 3s: «Call» and «Video call», when calls work here and the person takes them.
                case "call" where store.calls.dials(profile) && profile.phoneCalls:
                    TGButton(store.t("Call")) { Task { await store.calls.start(profile.id, video: false) } }
                case "video_call" where store.calls.dials(profile) && profile.videoCalls:
                    TGButton(store.t("Video call")) { Task { await store.calls.start(profile.id, video: true) } }
                case "edit_contact" where profile.person: TGButton(store.t(profile.contact ? "Edit contact" : "Add contact")) { model.contactForm() }
                case "share" where profile.person:
                    TGButton(store.t("Share contact")) { store.sharing.show(.contacts([profile.id])) }
                    // 4.2: Telegram's QR code to add this person (your own, on your card).
                    TGButton(store.t("QR code")) { store.qrCode = TGQRRequest(peer: profile.isSelf ? nil : profile.id) }
                case "notifications": TGButton(store.t("Notifications")) { Task { await store.notifications.chat(chat.id, name: chat.name) } }
                case "add_username": TGButton(store.t("Add by username")) { contacts.form = .username }
                case "membership" where profile.community && (profile.canJoin || !profile.member):
                    TGButton(store.t("Unirse"), primary: true) { Task { await model.join() } }
                case "edit_self" where profile.isSelf: TGButton(store.t("Editar mi perfil")) { go(.settings("account")) }
                case "profile_design" where profile.isSelf: TGButton(store.t("Diseño del perfil")) { go(.settings("premium")) }
                case "refresh": TGButton(store.t("Actualizar")) { Task { await model.load() } }
                case "manage": TGButton(store.t("Ajustes")) { section = "settings" }
                default: EmptyView()
                }
            }
            // Phase 3k: a secret chat with this person, or this secret chat's key.
            if profile.startsSecret {
                TGButton("🔒 " + store.t("Iniciar chat secreto")) {
                    Task { if let started = await store.secrets.start(chat) { go(.chat(started)) } }
                }
            }
            if profile.secret {
                TGButton("🔒 " + store.t("Clave de cifrado y autodestrucción")) { Task { await store.secrets.show(profile.secretChat) } }
            }
            TGButton(store.t("Apariencia")) { model.editor = .appearance }
        }
        .padding(.horizontal, theme.emLength(0.6))
        .padding(.vertical, theme.emLength(0.6))
        .tgSeparator(theme, style: "solid", color: theme.line)
        TGProfileSections(model: model, profile: profile, section: $section, classic: true) { shared = $0 }
        if TGProfileSections.tabs.contains(section) && model.visibleSections(profile).contains(section) {
            TGProfileTab(model: model, kind: section, classic: true) { go(.profile($0)) }.id(section)
            Color.clear.frame(height: theme.emLength(2))
        } else {
            lasting(profile)
        }
    }

    /// Under «Información» and «Ajustes»: the details, then what stays on both (as Android's `lasting`).
    @ViewBuilder
    private func lasting(_ profile: TGProfile) -> some View {
        if section == "info" && model.visibleSections(profile).contains("info") { info(profile) }
        else { TGSheetItem(store.t("Notifications")) { Task { await store.notifications.chat(chat.id, name: name) } } }
        TGSheetItem(store.t(chat.muted ? "Activar sonido" : "Silenciar")) { mute() }
        TGProfileContactControls(model: model, profile: profile, modern: false)
        if !profile.secret {
            VStack(spacing: 0) {
                TGCloudLink(store: store, entry: .calendar, peer: chat.id, fromChat: fromChat)
                ForEach(TGCloudEntry.tools(for: chat).filter { [.tags, .protect, .invites, .moderation].contains($0) }) { entry in
                    TGCloudLink(store: store, entry: entry, peer: chat.id, fromChat: fromChat)
                }
                if !profile.bot, profile.kind != "group" || chat.canSendAs {
                    TGCloudLink(store: store, entry: .albums, peer: chat.id, fromChat: fromChat)
                }
                if chat.canAdmin || profile.manage?.manages == true {
                    TGCloudLink(store: store, entry: .admin, peer: chat.id, fromChat: fromChat)
                }
                if profile.canViewStats {
                    TGCloudLink(store: store, entry: .stats, peer: chat.id, fromChat: fromChat)
                }
            }.foregroundStyle(theme.controlStrongStyle).padding(.horizontal, theme.emLength(0.6))
        }
        // Phase 3m: the members and «Ajustes» of a group or channel.
        if let manage = profile.manage {
            if manage.viewMembers { TGSheetItem(store.t("Members")) { membersOf = manage } }
            if manage.manages { TGSheetItem(store.t("Ajustes")) { community.manage(manage) } }
        }
        if profile.person && profile.common > 0 {
            TGSheetItem(store.t("Groups in common") + " (\(profile.common))") {
                Task { if let found = await model.commonChats() { common = TGCommonChats(chats: found) } }
            }
        }
        if profile.person && profile.contact {
            TGSheetItem(store.t("Delete contact"), danger: true) {
                question = TGProfileQuestion(text: store.t("Delete contact") + ": " + profile.name + "?") {
                    await contacts.delete(profile.id)
                }
            }
        }
        if profile.community && profile.canLeave && profile.member {
            TGSheetItem(store.t("Leave"), danger: true) {
                question = TGProfileQuestion(text: store.t("Leave") + ": " + profile.name + "?") { await model.leave() }
            }
        }
        if profile.person {
            TGSheetItem(store.t(profile.blocked ? "Unblock" : "Block"), danger: !profile.blocked) {
                if profile.blocked {
                    Task { await model.block(false) }
                } else {
                    question = TGProfileQuestion(text: store.t("Block") + ": " + profile.name + "?") { await model.block(true) }
                }
            }
        }
        Color.clear.frame(height: theme.emLength(2))
    }

    /// The details: name, usernames, ID, phone, birthday, members, bio and links, as app.js's info section.
    @ViewBuilder
    private func info(_ profile: TGProfile) -> some View {
        let copy = store.t("Copy")
        VStack(alignment: .leading, spacing: 0) {
            field(store.t(profile.kindLabel), profile.name, copy: copy)
            ForEach(profile.usernames, id: \.self) { field(store.t("Nombre de usuario"), "@" + $0, copy: copy) }
            field("Telegram ID", profile.telegramID.map(String.init) ?? "", copy: copy)
            field(store.t("Telefono internacional"), profile.phone.isEmpty ? "" : "+" + profile.phone.drop { $0 == "+" }, copy: copy)
            field(store.t("Birthday"), profile.birthday, copy: copy)
            if let stamp = profile.savedContactAt {
                field(store.t("Saved in your contacts"), TGProfile.dateText(stamp, language: store.language))
            }
            if let stamp = profile.firstMessageAt {
                field(store.t("First retained message"), TGProfile.dateText(stamp, language: store.language))
            }
            if let key = profile.mutualContactKey { field(store.t("Contactos"), store.t(key)) }
            if profile.person, let joined = profile.joined {
                field(store.t("Joined Telegram"), joined.text(language: store.language), copy: copy)
            }
            if profile.person { field(store.t("Type"), store.t(profile.contact ? "Contact" : "User"), copy: copy) }
            if let members = profile.members, members > 0 {
                field(store.t("Members"), members.formatted() + (profile.online > 0 ? " · \(profile.online) " + store.t("Online") : ""))
            }
            if profile.admins > 0 { field(store.t("Administrators"), String(profile.admins)) }
            if !profile.about.isEmpty {
                VStack(alignment: .leading, spacing: theme.emLength(0.2)) {
                    Text(store.t(profile.kind == "user" ? "Biografia" : "Description")).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                    Group {
                        if profile.aboutEmoji.isEmpty { Text(LocalizedStringKey(profile.about)) }
                        else { TGInlineLabel(store: store, text: profile.about, emoji: profile.aboutEmoji) }
                    }.font(theme.ems(1)).foregroundStyle(theme.textStyle).tint(theme.strong)
                }
                .padding(.vertical, theme.emLength(0.5))
                .padding(.horizontal, theme.emLength(0.8))
            }
            if !profile.badges.isEmpty { field(store.t("Status"), profile.badges.map(store.t).joined(separator: " · ")) }
            if !profile.shareLink.isEmpty && !profile.links.contains(profile.shareLink) {
                field(store.t("Link"), profile.shareLink, copy: copy)
            }
            if let channel = profile.personalChannel {
                TGProfileChannel(model: model, channel: channel, post: profile.personalPost, open: go).padding(.horizontal)
            }
            if profile.person && profile.contact {
                TGSheetItem(store.t("Note (only you can see it)") + " · " + (profile.note.isEmpty ? "+" : profile.note)) { model.editor = .note }
            }
            if !profile.links.isEmpty {
                TGFlow(spacing: theme.emLength(0.35)) {
                    ForEach(profile.links, id: \.self) { url in TGButton(url) { tgCopy(store, url) } }
                }
                .padding(.horizontal, theme.emLength(0.6))
                .padding(.vertical, theme.emLength(0.4))
            }
        }
        .padding(.vertical, theme.emLength(0.3))
    }

    @ViewBuilder
    private func field(_ label: String, _ value: String, copy: String? = nil) -> some View {
        if !value.isEmpty {
            TGProfileField(label: label, value: value, hint: copy) { tgCopy(store, value) }
        }
    }

    private func mute() {
        if chat.muted { Task { await chats.mute(chat, false) } } else { muting = TGMenuRequest(chat: chat, muting: true) }
    }
}

/// A detail (`.setting`, `.setting.copyable`): its name, quiet, over its value; with a hint, a tap copies it.
@available(iOS 17.0, *)
struct TGProfileField: View {
    let label: String
    let value: String
    var hint: String?
    let copy: () -> Void
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let content = VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
            HStack {
                Text(label).font(theme.ems(0.85)).foregroundStyle(theme.muted)
                Spacer()
                if let hint { Text(hint).font(theme.ems(0.8)).foregroundStyle(theme.muted) }
            }
            Text(value).font(theme.ems(1)).foregroundStyle(theme.textStyle).multilineTextAlignment(.leading)
        }
        .padding(.vertical, theme.emLength(0.45))
        .padding(.horizontal, theme.emLength(0.8))
        .frame(maxWidth: .infinity, alignment: .leading)
        .contentShape(Rectangle())
        if hint != nil {
            Button(action: copy) { content }
                .buttonStyle(TGItemPressStyle())
                .accessibilityElement(children: .ignore)
                .accessibilityLabel(label + ": " + value)
                .accessibilityHint(hint ?? "")
        } else {
            content.accessibilityElement(children: .combine)
        }
    }
}

/// Shared media (app.js's sharedView): the tabs, the filters of photos and videos, then a grid of
/// thumbnails or a list of files, songs and links; the next page comes when the end shows.
@available(iOS 17.0, *)
struct TGSharedScreen: View {
    @ObservedObject var store: TGStore
    let name: String
    @StateObject private var model: TGSharedModel
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @Environment(\.openURL) private var openURL
    @State private var viewer: TGViewerRequest?

    let openMessage: (Int64, Int64, Int64?) -> Void

    init(store: TGStore, peer: Int64, name: String, kind: String, sections: [String], openMessage: @escaping (Int64, Int64, Int64?) -> Void) {
        self.openMessage = openMessage
        self.store = store
        self.name = name
        _model = StateObject(wrappedValue: TGSharedModel(store: store, peer: peer, kind: kind, sections: sections))
    }

    var body: some View {
        ZStack {
            theme.backdrop.ignoresSafeArea()
            VStack(spacing: 0) {
                TGBar {
                    TGSymbolButton("<", label: store.t("Volver")) { dismiss() }
                    TGBarTitle(store.t("Shared media"), sub: name)
                    if model.visual, let chat = store.chats.chat(model.peer), chat.kind != "secret" {
                        TGCloudLink(store: store, entry: .calendar, peer: model.peer, compact: true, jump: openMessage)
                    }
                }
                tabs(model.choices) { $0 == model.kind || ($0 == "photos" && model.visual) }
                if model.visual { tabs(TGSharedModel.filters) { $0 == model.kind } }
                content.frame(maxHeight: .infinity, alignment: .top)
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .task { if model.items == nil { await model.select(model.kind) } }
        .fullScreenCover(item: $viewer) { request in
            TGViewer(store: store, request: request) { tgPresentViewer($viewer, nil) }.environment(\.tgTheme, theme)
        }
    }

    /// `.tabs`: the chosen one framed in the text colour and bold, the rest quiet; the row scrolls to it.
    private func tabs(_ choices: [(String, String)], on: @escaping (String) -> Bool) -> some View {
        let chosen = choices.first { on($0.0) }?.0
        return ScrollViewReader { proxy in
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: theme.emLength(0.2)) {
                ForEach(choices, id: \.0) { kind, label in
                    let selected = on(kind)
                    Button { if kind != model.kind { Task { await model.select(kind) } } } label: {
                        Text(store.t(label)).font(theme.ems(1, bold: selected))
                            .foregroundStyle(selected ? theme.strong : theme.muted)
                            .padding(.horizontal, theme.emLength(0.6))
                            .padding(.vertical, theme.emLength(0.25))
                            .overlay(theme.buttonShape.stroke(selected ? theme.text : .clear, lineWidth: 1))
                            .frame(minHeight: 44)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(selected ? .isSelected : [])
                    .id(kind)
                }
            }
            .padding(.horizontal, theme.emLength(0.5))
        }
        .onAppear { if let chosen { proxy.scrollTo(chosen, anchor: .center) } }
        .onChange(of: chosen) { _, kind in
            if let kind { withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { proxy.scrollTo(kind, anchor: .center) } }
        }
        }
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    @ViewBuilder private var content: some View {
        if model.kind == "saved" {
            TGSavedHistory(store: store, peer: model.peer, modern: false) { openMessage($0, $1, nil) }
                .id("\(model.peer)/\(store.revision)")
        } else if let items = model.items {
            if items.isEmpty {
                TGEmpty(text: store.t("Sin resultados."))
            } else {
                ScrollView {
                    if model.grid {
                        LazyVGrid(columns: [GridItem(.adaptive(minimum: theme.emLength(6.5)), spacing: 2)], spacing: 2) {
                            ForEach(items) { item in
                                TGSharedCell(store: store, peer: model.peer, message: item)
                                    .onTapGesture { tgPresentViewer($viewer, model.viewer(item, title: name)) }
                                    .accessibilityAddTraits(.isButton)
                                    .onAppear { if item.id == items.last?.id { Task { await model.more() } } }
                            }
                        }
                        .padding(2)
                    } else {
                        LazyVStack(spacing: 0) {
                            ForEach(items) { item in
                                row(item).onAppear { if item.id == items.last?.id { Task { await model.more() } } }
                            }
                        }
                    }
                    if model.loading { TGSpinner(color: theme.muted).padding(theme.emLength(0.6)) }
                }
            }
        } else if model.failed {
            VStack(spacing: theme.emLength(0.6)) {
                TGEmpty(text: store.t("Error"))
                Button(store.t("Retry")) { Task { await model.select(model.kind) } }
                    .font(theme.ems(1, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
            }
        } else {
            TGEmpty(text: store.t("Cargando..."), busy: true)
        }
    }

    /// A file, song, voice message or link (`.row`): what it is, when, who sent it; a link opens.
    @ViewBuilder
    private func row(_ item: TGMessage) -> some View {
        let content = VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
            HStack(alignment: .firstTextBaseline, spacing: theme.emLength(0.5)) {
                Text(item.sharedTitle).font(theme.ems(1, bold: true)).foregroundStyle(theme.accentFill(theme.strong)).lineLimit(1)
                Spacer(minLength: 0)
                Text(TGChatTime.short(item.date)).font(theme.ems(0.8)).foregroundStyle(theme.muted)
            }
            if !item.sharedDetail.isEmpty {
                Text(item.sharedDetail).font(theme.ems(1)).foregroundStyle(theme.muted).lineLimit(1)
            }
        }
        .padding(theme.emLength(0.7))
        .frame(maxWidth: .infinity, alignment: .leading)
        .contentShape(Rectangle())
        Group {
            if model.kind == "links", let url = item.firstLink {
                Button { openURL(url.scheme == nil ? URL(string: "https://" + url.absoluteString) ?? url : url) } label: { content }
                    .buttonStyle(TGItemPressStyle())
            } else if item.fileBox {
                Button { model.open(item) } label: { content }
                    .buttonStyle(TGItemPressStyle())
                    .accessibilityHint(store.t("Open"))
            } else {
                content
            }
        }
        .tgSeparator(theme, style: "dashed", color: theme.line)
        .accessibilityElement(children: .combine)
    }
}

/// The groups in common, as a sheet's item.
struct TGCommonChats: Identifiable {
    let id = UUID()
    let chats: [TGChat]
}
