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
    let text: String
    /// "photo", a MIME type, "attachment" or "" (nothing attached).
    let media: String
    /// It may go to the Apple TV («Mostrar en Apple TV»).
    let canShare: Bool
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
        text = value["text"]?.string ?? ""
        media = value["media"]?.string ?? ""
        canShare = value["can_share"]?.bool == true
        previewSafe = value["preview_safe"]?.bool == true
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
        message.protected = !canShare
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

    /// The next sponsored post, once enough posts came before it (news.js addDueAd).
    mutating func addDueAd() {
        guard !ads.isEmpty, seen.count >= nextAd else { return }
        items.append(.ad(ads.removeFirst()))
        nextAd = seen.count + adGap
    }
}

@available(iOS 17.0, *)
@MainActor
final class TGNews: ObservableObject {
    /// The sections, as news.js names them.
    static let sections = [("added", "Añadidos"), ("for_you", "Para ti")]
    /// What a feed Telegram does not give says (news.js messages).
    static let messages = ["premium_required": "Noticias requiere Telegram Premium.",
                           "unavailable": "Noticias no está disponible en esta cuenta.",
                           "unsupported": "Esta versión no admite Noticias de Telegram."]

    @Published private(set) var section = "added"
    @Published private(set) var pages: [String: TGNewsPage] = [:]
    @Published var question: TGSettingQuestion?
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
        if let feed = feeds[key] { return feed }
        let feed = TGNews(store: store)
        feeds[key] = feed
        return feed
    }

    /// 4.1: the feed starts loading as soon as the app is ready, before «Noticias» is opened.
    static func warm(_ store: TGStore) async {
        guard store.account != nil, !store.locked else { return }
        await feed(store).appear()
    }

    /// 4.1: the posts the core kept from this section's last first page go on screen at once; Telegram's first
    /// answer replaces them.
    private func seed(_ key: String) async {
        guard let account, current(), (pages[key] ?? TGNewsPage()).items.isEmpty,
              let value = try? await api.newsKept(account: .string(account), section: .string(key)), current() else { return }
        var page = pages[key] ?? TGNewsPage()
        guard page.items.isEmpty, page.first else { return }
        for post in value["rows"]?.array?.compactMap(TGNewsPost.init) ?? [] where !page.seen.contains(post.key) {
            page.seen.insert(post.key)
            page.items.append(.post(post))
        }
        page.kept = !page.items.isEmpty
        pages[key] = page
    }

    private var api: TGClient { store.client }
    private func current() -> Bool { store.account == account && !store.locked }
    func t(_ key: String) -> String { store.t(key) }

    var page: TGNewsPage { pages[section] ?? TGNewsPage() }

    /// The section shown asks for its first page once.
    func appear() async {
        let key = section
        guard !page.tried else { return }
        await seed(key)
        await load(key)
    }

    func choose(_ key: String) async {
        guard key != section, current() else { return }
        section = key
        await appear()
    }

    /// «Actualizar»: the section again from its newest posts.
    func refresh() async {
        guard current() else { return }
        let key = section
        asking[key] = nil
        pages[key] = TGNewsPage()
        await load(key)
    }

    /// The section's next page (or its first). A failure is tried again once, quietly: it covers a
    /// reconnect right after the app comes back.
    func load(_ key: String, again: Bool = false) async {
        guard let account, current() else { return }
        var page = pages[key] ?? TGNewsPage()
        guard again || !page.loading, page.more else { return }
        serial += 1
        let asked = serial
        asking[key] = asked
        page.tried = true
        page.loading = true
        page.status = t("Cargando...")
        page.detail = nil
        page.action = nil
        pages[key] = page
        do {
            let value = try await api.newsPage(account: .string(account), section: .string(key), cursor: page.cursor,
                                               limit: .number(20), first: .bool(page.first))
            guard current(), asking[key] == asked, var page = pages[key] else { return }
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
            page.addDueAd()
            for post in value["rows"]?.array?.compactMap(TGNewsPost.init) ?? [] where !page.seen.contains(post.key) {
                page.seen.insert(post.key)
                page.items.append(.post(post))
                page.addDueAd()
            }
            let cursor = value["cursor"]?.array != nil ? value["cursor"] : nil
            // «Para ti» has no cursor; «Añadidos» stops if Telegram gives the same place again.
            page.more = value["more"]?.bool == true && (key == "for_you" || (cursor != nil && cursor != page.cursor))
            page.cursor = cursor
            page.first = false
            page.status = page.items.isEmpty ? t("No hay publicaciones.") : ""
            page.action = page.more ? "Cargar más" : nil
            pages[key] = page
        } catch {
            guard current(), asking[key] == asked, !(error is CancellationError) else { return }
            if !again {
                try? await Task.sleep(nanoseconds: 1_200_000_000)
                guard current(), asking[key] == asked else { return }
                return await load(key, again: true)
            }
            guard var page = pages[key] else { return }
            page.loading = false
            page.status = t("No se pudieron cargar las noticias.")
            page.detail = store.failureText(error, or: "")
            page.action = "Reintentar"
            pages[key] = page
        }
    }

    // MARK: a post

    /// The channel a post opens in.
    func chat(_ post: TGNewsPost) -> TGChat {
        if let known = store.chats.chat(post.peer) { return known }
        var chat = TGChat(id: post.peer, name: post.channel.isEmpty ? t("Channel") : post.channel)
        chat.kind = "channel"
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

    /// Its picture, when there is one to show (news.js post).
    func thumbnail(_ post: TGNewsPost) -> URL? {
        guard post.previewSafe, post.photo || post.video, store.inlineMedia else { return nil }
        return api.resource("/media", ["peer": String(post.peer), "id": String(post.id), "thumb": "1"])
    }

    /// The date and time it was posted, in the app's language.
    func date(_ post: TGNewsPost) -> String {
        guard post.date > 0 else { return "" }
        let formatter = DateFormatter()
        formatter.locale = TGJoined.locale(store.language)
        formatter.dateStyle = .medium
        formatter.timeStyle = .short
        return formatter.string(from: Date(timeIntervalSince1970: post.date))
    }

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
        let key = section
        guard let account, current(), var page = pages[key], !page.viewed.contains(ad.id) else { return }
        page.viewed.insert(ad.id)
        pages[key] = page
        Task { _ = try? await api.newsAdEvent(account: .string(account), section: .string(key), adId: .string(ad.id), clicked: .bool(false)) }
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
