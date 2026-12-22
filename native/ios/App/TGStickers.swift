// 4.0 phase 3h: stickers and custom emoji over the native chat on iOS, as app.js stickerPicker
// (the composer's picker: packs, recent, favourites and search; send a sticker, put a custom emoji
// in the text), packView («View pack», «Save pack») and the custom emoji reactions of reactionPicker.
// As native/android/App/TGStickers.kt and TGStickerViews.kt.
import SwiftUI
import UIKit
import PhotosUI

/// A sticker or custom emoji the core can send or show by its id (Core.remember_documents), or a
/// standard emoji among the recently used ones (`standard`: no id, it goes in as text).
extension TGStickerDoc {
    /// 5.1: the first of each sticker, in order. A grid needs one identity per cell.
    static func unique(_ documents: [TGStickerDoc]) -> [TGStickerDoc] {
        var seen = Set<TGStickerDoc>()
        return documents.filter { seen.insert($0).inserted }
    }
}

public struct TGStickerDoc: Hashable, Sendable {
    public var docID: String?
    public var emoji: String
    public var standard: Bool

    init(reaction: String) {
        standard = !TGReaction.isCustom(reaction)
        docID = standard ? nil : reaction
        emoji = standard ? reaction : "◆"
    }

    init?(_ value: JSONValue?) {
        guard let value, value.object != nil else { return nil }
        emoji = value["emoji"]?.string ?? ""
        standard = value["standard"]?.bool == true
        docID = value["id"]?.string ?? value["id"]?.int.map(String.init)
        if docID == nil && (!standard || emoji.isEmpty) { return nil }
    }

    static func list(_ value: JSONValue?) -> [TGStickerDoc] { value?.array?.compactMap { TGStickerDoc($0) } ?? [] }
}

/// A pack of stickers or of custom emoji (Core.pack_json).
public struct TGStickerPack: Hashable, Sendable {
    public var id: String
    public var title: String
    public var count: Int
    public var emoji: Bool
    // Opaque resource token, not a document ID. A cover must never be sent as a sticker.
    public var cover: String?
    public var shortName: String
    public var hashKey: String

    init?(_ value: JSONValue?) {
        guard let id = value?["id"]?.string ?? value?["id"]?.int.map(String.init) else { return nil }
        self.id = id
        title = value?["title"]?.string ?? ""
        count = Int(value?["count"]?.int ?? 0)
        emoji = value?["emoji"]?.bool == true
        cover = value?["cover"]?.string.flatMap { $0.isEmpty ? nil : $0 }
        shortName = value?["short_name"]?.string ?? ""
        hashKey = value?["hash"]?.string ?? ""
    }

    static func list(_ value: JSONValue?) -> [TGStickerPack] { value?.array?.compactMap { TGStickerPack($0) } ?? [] }
}

/// A pack as «View pack» shows it: whether it is saved and everything in it.
public struct TGPackInfo: Sendable {
    public var pack: TGStickerPack
    public var installed: Bool
    public var documents: [TGStickerDoc]
}

/// A custom emoji in the composer (app.js state.customEmoji): its document, its emoji and where it
/// starts in the text, in UTF-16 units (as the text field counts).
public struct TGDraftEmoji: Hashable, Sendable {
    public var id: String
    public var alt: String
    public var at: Int

    /// Received messages carry ordered [document, fallback] pairs, as in app.js richText.
    static func placed(_ value: JSONValue?, in text: String) -> [TGDraftEmoji] {
        let source = text as NSString
        var start = 0
        return value?.array?.compactMap { pair in
            guard let id = pair[0]?.string, Int64(id) != nil, let alt = pair[1]?.string, !alt.isEmpty else { return nil }
            let match = source.range(of: alt, options: .literal, range: NSRange(location: start, length: source.length - start))
            guard match.location != NSNotFound else { return nil }
            start = NSMaxRange(match)
            return TGDraftEmoji(id: id, alt: alt, at: match.location)
        } ?? []
    }

    /// Where they are once `old` became `new` (app.js updateDraftEmoji): those before the change
    /// stay, those after it move with it, those it touched are gone.
    static func follow(_ list: [TGDraftEmoji], from old: String, to new: String) -> [TGDraftEmoji] {
        if list.isEmpty || old == new { return list }
        let before = Array(old.utf16), after = Array(new.utf16)
        var prefix = 0
        while prefix < before.count, prefix < after.count, before[prefix] == after[prefix] { prefix += 1 }
        var oldEnd = before.count, newEnd = after.count
        while oldEnd > prefix, newEnd > prefix, before[oldEnd - 1] == after[newEnd - 1] {
            oldEnd -= 1
            newEnd -= 1
        }
        return list.compactMap { item in
            if item.at + item.alt.utf16.count <= prefix { return item }
            guard item.at >= oldEnd else { return nil }
            var moved = item
            moved.at += newEnd - oldEnd
            return moved
        }
    }

    /// Those the text still holds, as the core takes them (app.js draftContents): [start, end, id, alt]
    /// in code points, in order.
    static func spans(_ list: [TGDraftEmoji], in text: String) -> JSONValue {
        let units = Array(text.utf16)
        var found: [(Int, JSONValue)] = []
        for item in list {
            let length = item.alt.utf16.count
            guard length > 0, item.at >= 0, item.at + length <= units.count,
                  String(decoding: units[item.at..<item.at + length], as: UTF16.self) == item.alt else { continue }
            let start = String(decoding: units[..<item.at], as: UTF16.self).unicodeScalars.count
            let end = start + item.alt.unicodeScalars.count
            found.append((start, .array([.number(Double(start)), .number(Double(end)), .string(item.id), .string(item.alt)])))
        }
        return .array(found.sorted { $0.0 < $1.0 }.map(\.1))
    }

    /// A draft's custom emoji as the core keeps them ([start, end, id, alt] in code points), placed in `text`.
    static func list(_ value: JSONValue?, text: String) -> [TGDraftEmoji] {
        let scalars = Array(text.unicodeScalars)
        return value?.array?.compactMap { span in
            guard let start = span[0]?.int.map(Int.init), let alt = span[3]?.string,
                  let id = span[2]?.string ?? span[2]?.int.map(String.init), start >= 0, start <= scalars.count else { return nil }
            let at = scalars[..<start].reduce(0) { $0 + $1.utf16.count }
            return TGDraftEmoji(id: id, alt: alt, at: at)
        } ?? []
    }
}

/// What the picker's chooser offers (app.js stickerPicker options): the search's results, the recent
/// stickers, the favourite ones, the recent emoji (standard and custom) and each pack.
public enum TGStickerChoice: Hashable, Sendable {
    case results, recent, favourites, recentEmoji, reactions
    case pack(TGStickerPack)

    /// What `sticker_documents` asks for (nothing: the recent stickers).
    var request: JSONValue? {
        switch self {
        case .results, .recent, .reactions: return nil
        case .favourites: return "favourites"
        case .recentEmoji: return "recent_emoji"
        case .pack(let pack): return .string(pack.id)
        }
    }

    @available(iOS 17.0, *)
    @MainActor func label(_ store: TGStore) -> String {
        switch self {
        case .reactions: return store.t("Reactions")
        case .results: return store.t("Search results")
        case .recent, .recentEmoji: return store.t("Recent")
        case .favourites: return store.t("Favorites")
        case .pack(let pack): return pack.title
        }
    }
}

/// The picker's state (app.js stickerPicker): the tab, the chooser, what shows and the search.
@available(iOS 17.0, *)
@MainActor
public final class TGStickerPicker: ObservableObject {
    private let store: TGStore
    private let account: String?
    private let api: TGClient
    private let continuous: Bool
    @Published private(set) var generation = 0
    @Published public private(set) var custom: Bool
    @Published public private(set) var gifs = false
    @Published public private(set) var choices: [TGStickerChoice] = []
    @Published public private(set) var chosen = 0
    @Published public private(set) var documents: [TGStickerDoc] = []
    @Published public private(set) var status: String
    /// «More»: the search has another page.
    @Published public private(set) var more = false
    @Published public private(set) var query = ""
    private var packs: [TGStickerPack] = []
    private var results: [TGStickerDoc] = []
    private var next: JSONValue?
    /// Each request's number: an answer that is not the latest one changes nothing.
    private var version = 0
    private var timer: Task<Void, Never>?

    private let reactions: [TGStickerDoc]?
    private let allowed: Set<TGStickerDoc>?
    // Keep only the last few packs of this picker. Recents and favourites are live.
    private var recentPacks: [(TGStickerPack, [TGStickerDoc])] = []

    public init(store: TGStore, custom: Bool, reactions: [TGStickerDoc]? = nil, continuous: Bool = false) {
        self.continuous = continuous
        account = store.account
        api = store.account.map { store.client.bound(to: $0) } ?? store.client
        self.reactions = reactions
        allowed = reactions.map(Set.init)
        self.store = store
        self.custom = custom
        status = store.t("Cargando...")
    }

    private var current: Bool { store.account == account && !store.locked }

    /// The photo editor uses a single page. The keyboard uses the same queries, but only
    /// sections in or near its viewport need actual documents. Avoid fetching a pack once
    /// per cell. A cover and a section can share the same in-flight fallback on older cores.
    private struct Loading {
        let task: Task<[TGStickerDoc]?, Never>
        var readers = Set<UUID>()
    }
    private var pending: [TGStickerChoice: Loading] = [:]

    private func release(_ choice: TGStickerChoice, reader: UUID) {
        guard pending[choice]?.readers.remove(reader) != nil, pending[choice]?.readers.isEmpty == true else { return }
        pending.removeValue(forKey: choice)?.task.cancel()
    }

    private func invalidateSections() {
        for request in pending.values { request.task.cancel() }
        pending.removeAll()
        recentPacks.removeAll()
        generation += 1
    }

    func section(_ choice: TGStickerChoice) async -> [TGStickerDoc]? {
        guard current, !Task.isCancelled else { return nil }
        if choice == .reactions { return reactions }
        if choice == .results { return documents }
        if case .pack(let pack) = choice, let saved = recentPacks.first(where: { $0.0 == pack }) { return saved.1 }
        let epoch = generation, reader = UUID()
        if pending[choice] == nil {
            pending[choice] = Loading(task: Task { [api, allowed] in
                guard let page = try? await api.stickerDocuments(pack: choice.request), !Task.isCancelled else { return nil }
                let docs = TGStickerDoc.unique(TGStickerDoc.list(page))
                return allowed.map { allowed in docs.filter { !$0.standard || allowed.contains($0) } } ?? docs
            })
        }
        guard let request = pending[choice]?.task else { return nil }
        pending[choice]?.readers.insert(reader)
        defer { release(choice, reader: reader) }
        let docs = await withTaskCancellationHandler {
            await request.value
        } onCancel: {
            Task { @MainActor in self.release(choice, reader: reader) }
        }
        guard generation == epoch, current, !Task.isCancelled else { return nil }
        if let docs, case .pack(let pack) = choice, !recentPacks.contains(where: { $0.0 == pack }) {
            if recentPacks.count == 8 { recentPacks.removeFirst() }
            recentPacks.append((pack, docs))
        }
        return docs
    }

    func clearRecent() async throws {
        guard current, let account else { return }
        let tab = custom
        let result = try await api.call("sticker_manage", ["action": "clear_recent", "account": .string(account),
                                                            "custom": .bool(tab)])
        guard result["ok"]?.bool == true else { throw TGClientError.core(store.t("Error")) }
        if current, tab == custom, !gifs { invalidateSections() }
    }

    func refresh() async {
        timer?.cancel()
        query = ""
        results = []
        next = nil
        more = false
        documents = []
        await start()
    }

    /// The tab's packs, then the first choice (the recent ones).
    public func start() async {
        version += 1
        invalidateSections()
        let mine = version, custom = custom
        status = store.t("Cargando...")
        if gifs {
            guard let page = try? await api.stickerDocuments(pack: "gifs") else {
                if mine == version { status = store.t("Media unavailable.") }
                return
            }
            if mine == version { display(TGStickerDoc.list(page)) }
            return
        }
        if continuous {
            options([], searching: false)
        } else if let reactions { options([], searching: false); display(reactions) }
        guard let list = try? await api.stickerPacks(custom: .bool(custom)) else {
            if mine == version { status = store.t("Pack unavailable.") }
            return
        }
        guard mine == version, current else { return }
        packs = TGStickerPack.list(list)
        options(packs, searching: false)
        if continuous { status = "" } else { await change() }
    }

    /// «Custom emoji» or «Stickers»: the other tab, from its start.
    public func show(custom: Bool, gifs: Bool = false) async {
        guard custom != self.custom || gifs != self.gifs else { return }
        self.custom = custom
        self.gifs = gifs
        packs = []
        choices = []
        await refresh()
    }

    private func options(_ list: [TGStickerPack], searching: Bool) {
        let first: [TGStickerChoice] = reactions != nil ? [.reactions, .recentEmoji] : custom ? [.recentEmoji] : [.recent, .favourites]
        var ids = Set<String>()
        choices = (searching ? [.results] : first) + list.filter { ids.insert($0.id).inserted }.map { .pack($0) }
        chosen = 0
    }

    func cover(_ pack: TGStickerPack) -> String? {
        pack.cover ?? recentPacks.first { $0.0 == pack }?.1.first?.docID
    }

    private func display(_ docs: [TGStickerDoc]) {
        let visible = allowed.map { allowed in docs.filter { !$0.standard || allowed.contains($0) } } ?? docs
        if documents != visible { documents = visible }
        // 5.1: no count («1 · Stickers» had no plural, and Telegram shows none): only an empty page is said.
        let label = documents.isEmpty ? store.t("No results.") : ""
        if status != label { status = label }
    }

    public func choose(_ index: Int) async {
        guard choices.indices.contains(index) else { return }
        if index == chosen, status == store.t("Cargando...") { return }
        chosen = index
        await change()
    }

    private func change() async {
        guard choices.indices.contains(chosen) else { return display([]) }
        let choice = choices[chosen]
        version += 1
        if choice == .reactions {
            more = false
            return display(reactions ?? [])
        }
        if choice == .results, !query.trimmingCharacters(in: .whitespaces).isEmpty {
            display(results)
            more = next != nil
            return
        }
        let mine = version
        more = false
        if case .pack(let pack) = choice, let saved = recentPacks.first(where: { $0.0 == pack }) {
            return display(saved.1)
        }
        status = store.t("Cargando...")
        guard let answer = try? await api.stickerDocuments(pack: choice.request) else {
            // 5.1: a pack that does not load says so (it said «Search failed.»).
            if mine == version {
                if case .pack = choice { status = store.t("Pack unavailable.") } else { status = store.t("Media unavailable.") }
            }
            return
        }
        guard mine == version else { return }
        let docs = TGStickerDoc.list(answer)
        if case .pack(let pack) = choice, !docs.isEmpty {
            if recentPacks.count == 4 { recentPacks.removeFirst() }
            recentPacks.append((pack, docs))
        }
        // Nothing used yet: the first pack instead of an empty page.
        if reactions == nil, docs.isEmpty, choice == .recentEmoji, choices.count > 1 {
            chosen = 1
            return await change()
        }
        display(docs)
    }

    /// The search field changed: it searches once typing pauses (app.js: 350 ms).
    public func search(_ text: String) {
        guard text != query else { return }
        version += 1
        more = false
        next = nil
        query = text
        timer?.cancel()
        if continuous {
            status = store.t("Cargando...")
            documents = []
            choices = []
        }
        timer = Task { [weak self] in
            try? await Task.sleep(nanoseconds: 350_000_000)
            guard !Task.isCancelled else { return }
            await self?.runSearch(page: false)
        }
    }

    /// The search's first page, or (`page`) the next one after what shows.
    public func runSearch(page: Bool) async {
        guard !page || (more && next != nil) else { return }
        more = false
        let value = query.trimmingCharacters(in: .whitespaces)
        if value.isEmpty {
            if gifs || (continuous && packs.isEmpty) { return await start() }
            options(packs, searching: false)
            if continuous { status = ""; return }
            return await change()
        }
        version += 1
        let mine = version
        status = store.t("Cargando...")
        guard let found = try? await api.stickerSearch(query: .string(value), custom: gifs ? "gifs" : .bool(custom),
                                                     offset: page ? next : nil) else {
            if mine == version {
                more = page && next != nil
                status = store.t("Search failed.")
            }
            return
        }
        guard mine == version else { return }
        let docs = TGStickerDoc.list(found["documents"])
        if page { results.append(contentsOf: docs) } else { results = docs }
        next = gifs ? found["next"]?.string.map(JSONValue.string) : found["next"]?.int.map { .number(Double($0)) }
        if !page && !gifs { options(TGStickerPack.list(found["packs"]), searching: true) }
        display(results)
        if continuous && choices.count > 1 && documents.isEmpty { status = "" }
        more = next != nil
    }

    public func stop() {
        timer?.cancel()
        invalidateSections()
        version += 1
    }
}

/// A sticker's or custom emoji's picture (/sticker, the still one); its emoji while it comes or if it cannot.
@available(iOS 17.0, *)
struct TGStickerImage: View {
    let store: TGStore
    let id: String
    let emoji: String
    var side: CGFloat
    var api: TGClient? = nil
    /// 5.1: false for a still picture (a reaction chip): it does not tick forever.
    var animated = true
    var fill = false
    @State private var loaded: (url: URL, image: UIImage?)?

    var body: some View {
        let client = api ?? store.account.map { store.client.bound(to: $0) } ?? store.client
        let url = client.resource("/sticker", ["id": id])
        let still = loaded?.url == url ? loaded?.image : TGEmojiArt.cache.object(forKey: url as NSURL)
        TGStickerFrames(url: !animated || store.animationURL(id: id) == nil ? nil : url, size: side > 150 ? 256 : side > 56 ? 128 : 64) { frame in
            if let picture = frame ?? still {
                Image(uiImage: picture).resizable().aspectRatio(contentMode: fill ? .fill : .fit)
            } else {
                Text(emoji.isEmpty ? "◆" : emoji).font(.system(size: side * 0.6)).opacity(loaded?.url == url ? 1 : 0.35)
            }
        }
        .frame(width: side, height: side)
        .accessibilityLabel(emoji)
        .task(id: url) {
            let picture = await TGEmojiArt.source(url)
            guard !Task.isCancelled else { return }
            loaded = (url, picture)
        }
    }
}

/// A reaction's emoji, or the picture of a custom emoji reaction (app.js reactionEmoji).
@available(iOS 17.0, *)
struct TGReactionEmoji: View {
    @ObservedObject var store: TGStore
    let value: String
    let font: Font
    var side: CGFloat = 18
    var api: TGClient? = nil
    /// 5.1: whether it moves. By default only a large one does (a message that is one emoji, a picker's cell):
    /// every reaction chip of the chat ran its own clock forever, Telegram draws them still.
    var animated: Bool?

    @Environment(\.tgTheme) private var theme

    private var moves: Bool { animated ?? (side >= 30) }

    var body: some View {
        if TGReaction.isCustom(value) {
            TGStickerImage(store: store, id: value, emoji: "◆", side: side, api: api, animated: moves)
        } else {
            let url = moves ? store.animationURL(emoji: value, client: api) : nil
            // While its animation is on the way (or paused) the letter holds the animation's box, so the chip does not
            // change size twice; with none to come it stays as it is.
            let coming = url.map { !theme.reduceMotion && !TGStickerMotion.isStill($0) } ?? false
            // 5.1: a message that is one emoji (48 points) is decoded at 128 pixels; it was drawn from 64 and blurry.
            // A picker's cells stay at 64, dozens of them are on screen at once.
            TGStickerFrames(url: url, size: side >= 46 ? 128 : 64) { frame in
                if let frame { Image(uiImage: frame).resizable().frame(width: side, height: side).accessibilityLabel(value) }
                // 5.1: a big emoji's glyph stays in its box at the largest text sizes (it ran over the time and the
                // reactions while its animation came, and always with Reduce Motion).
                else if side >= 40 {
                    Text(value).font(.system(size: side * 0.8)).lineLimit(1).minimumScaleFactor(0.5)
                        .frame(width: side, height: side)
                }
                else if coming { Text(value).font(font).fixedSize().frame(width: side, height: side) }
                else { Text(value).font(font) }
            }
        }
    }
}

extension TGReaction {
    /// A custom emoji reaction: its document's id, all digits.
    static func isCustom(_ value: String) -> Bool { !value.isEmpty && value.allSatisfy(\.isASCII) && value.allSatisfy(\.isNumber) }
}

/// A button releases its pressed state when the scroll view takes over. Observing that state avoids
/// competing with the grid's pan recognizer and starts a timer only for a real press on a pack item.
@available(iOS 17.0, *)
private struct TGStickerPressStyle: ButtonStyle {
    let press: (Bool) -> Void

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .opacity(configuration.isPressed ? 0.65 : 1)
            .onChange(of: configuration.isPressed) { _, down in press(down) }
    }
}

/// One cell of a grid of stickers or emoji: a tap uses it, holding it opens its pack.
@available(iOS 17.0, *)
struct TGStickerCell: View {
    let store: TGStore
    let doc: TGStickerDoc
    let side: CGFloat
    let use: () -> Void
    var hold: (() -> Void)?
    /// 5.1: «View pack» for VoiceOver, when the hold shows a preview instead.
    var packAction: (() -> Void)?
    var gif = false
    var release: (() -> Void)?
    @State private var waiting: Task<Void, Never>?
    @State private var held = false

    private func press(_ down: Bool) {
        waiting?.cancel()
        if !down {
            if held { release?() }
            return
        }
        guard let hold else { return }
        held = false
        waiting = Task {
            do { try await Task.sleep(for: .milliseconds(500)) } catch { return }
            guard !Task.isCancelled else { return }
            held = true
            TGHaptics.tap()
            hold()
        }
    }

    var body: some View {
        Button {
            if !held { use() }
        } label: {
            Group {
                if !doc.standard, let id = doc.docID {
                    TGStickerImage(store: store, id: id, emoji: doc.emoji, side: side, fill: gif).clipped()
                } else {
                    TGReactionEmoji(store: store, value: doc.emoji, font: .system(size: side * 0.7), side: side)
                        .frame(width: side, height: side)
                }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(TGStickerPressStyle(press: press))
        .onDisappear {
            waiting?.cancel()
            if held { release?() }
        }
        .accessibilityLabel(doc.emoji)
        .accessibilityActions {
            if let action = packAction ?? hold { Button(store.t("View pack"), action: action) }
        }
    }
}

@available(iOS 17.0, *)
private extension View {
    @ViewBuilder func stickerGlass<S: Shape>(_ theme: TGTheme, native: Bool, in shape: S) -> some View {
        if native {
            tgGlass(theme, in: shape)
        } else {
            background(.regularMaterial, in: shape)
                .overlay(shape.stroke(theme.line.opacity(0.35), lineWidth: 0.5))
        }
    }
}

/// The same height binding drives the button next to the empty composer and the drag handle.
/// When a draft needs the Send button, the handle remains available above the pack strip.
@available(iOS 17.0, *)
struct TGStickerExpandButton: View {
    let store: TGStore
    @Binding var height: CGFloat?
    let lift: CGFloat
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let expanded = (height ?? 0) > 360
        Button {
            withAnimation(theme.spring) { height = TGStickerDock.size(expanded: !expanded, lift: lift) }
        } label: {
            Image(systemName: "chevron.up")
                .font(.system(size: 20, weight: .medium))
                .rotationEffect(.degrees(expanded ? 180 : 0))
                .foregroundStyle(theme.textStyle)
                .frame(width: 44, height: 44)
                .stickerGlass(theme, native: store.settings["advanced_features"]?["native_liquid_glass"]?.bool == true, in: Circle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(store.t(expanded ? "Collapse picker" : "Expand picker"))
    }
}

/// The pinned-message strip and the native toolbar share the expanded keyboard's
/// space. This preference is scoped to the chat owning the keyboard, including iPad.
struct TGStickerExpanded: PreferenceKey {
    static let defaultValue = false
    static func reduce(value: inout Bool, nextValue: () -> Bool) { value = value || nextValue() }
}

/// Keep the emoji keyboard under the actual composer, including the draft, reply, edit and attachment bars.
/// A short window or accessibility text size gets the resizable sheet so both controls and content fit.
@available(iOS 17.0, *)
struct TGStickerDock: ViewModifier {
    let store: TGStore
    let conversation: TGConversation
    let modern: Bool
    @Binding var height: CGFloat?
    @Binding var focused: Bool
    let lift: CGFloat
    @Environment(\.verticalSizeClass) private var vertical
    @Environment(\.dynamicTypeSize) private var type
    @Environment(\.tgTheme) private var theme
    @State private var fieldHeight: CGFloat = 0
    @State private var searching = false

    static func preferredHeight(lift: CGFloat, compact: Bool, accessible: Bool, window: CGFloat) -> CGFloat? {
        guard !compact, !accessible, window >= 570 else { return nil }
        return min(window * 0.43, 360, lift > 180 ? lift : max(254, window * 0.38))
    }

    static func visibleHeight(_ height: CGFloat, window: CGFloat, field: CGFloat, lift: CGFloat, searching: Bool) -> CGFloat {
        let room = max(0, window - 145 - field - lift)
        // Never count the outgoing system keyboard twice. Search has its own focused field.
        return max(0, min(room, height - (searching ? 0 : lift)))
    }

    private func close() {
        searching = false
        height = nil
    }

    static func size(expanded: Bool, lift: CGFloat) -> CGFloat? {
        let window = tgWindowHeight()
        return expanded ? window : preferredHeight(lift: lift, compact: false, accessible: false, window: window)
    }

    private func availableHeight(_ height: CGFloat) -> CGFloat {
        let window = tgWindowHeight()
        if modern, height > 360, let insets = UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene })
            .flatMap(\.windows).first(where: \.isKeyWindow)?.safeAreaInsets {
            // The navigation chrome hides in the full keyboard. Keep the actual composer
            // under the status area, including its reply/editor bars and software-keyboard lift.
            return max(0, window - insets.top - insets.bottom - fieldHeight - lift)
        }
        return Self.visibleHeight(height, window: window, field: fieldHeight, lift: lift, searching: searching)
    }

    private func expand(_ value: Bool) {
        height = Self.size(expanded: value, lift: lift)
    }

    func body(content: Content) -> some View {
        VStack(spacing: 0) {
            content
                .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { fieldHeight = $0 }
                .background {
                    if modern && (height ?? 0) > 360 {
                        theme.backdrop.ignoresSafeArea(.container, edges: .top)
                    }
                }
            if let height {
                let visible = availableHeight(height)
                TGStickerSheet(store: store, conversation: conversation, custom: true, reactTo: nil,
                               modern: modern, then: { work in close(); work() },
                               keyboard: { close(); focused = true }, searchFocus: $searching,
                               expanded: height > 360, expand: expand)
                    .frame(height: visible)
                    .toolbar(modern && height > 360 ? .hidden : .automatic, for: .navigationBar)
                    .preference(key: TGStickerExpanded.self, value: height > 360)
                    .opacity(visible > 0 ? 1 : 0)
                    .allowsHitTesting(visible > 0)
                    .transition(.move(edge: .bottom).combined(with: .opacity))
                    .accessibilityAction(.escape, close)
            }
        }
        .onChange(of: focused) { _, value in if value { close() } }
        .onChange(of: vertical) { _, _ in close() }
        .onChange(of: type.isAccessibilitySize) { _, large in if large { close() } }
        .onChange(of: conversation.botKeysShown) { _, shown in if shown { close() } }
        .onChange(of: conversation.editing) { _, _ in close() }
        .onChange(of: conversation.peer) { _, _ in close() }
        .onChange(of: conversation.selection != nil) { _, selected in if selected { close() } }
        .onChange(of: conversation.tool != nil) { _, shown in if shown { close() } }
        .onChange(of: store.revision) { _, _ in close() }
        .onChange(of: store.locked) { _, locked in if locked { close() } }
    }
}

/// The composer's picker (app.js stickerPicker), in «Clásico»'s sheet or «Moderno»'s. With
/// `reactTo` its initial tab shows chat reactions alongside the account’s packs.
@available(iOS 17.0, *)
struct TGStickerSheet: View {
    @ObservedObject var store: TGStore
    /// 5.1: only read and acted on here. Watched, every event of the chat redrew the open sheet and its whole grid.
    let conversation: TGConversation
    let reactTo: Int64?
    let modern: Bool
    /// Closes the sheet, then runs `work`.
    let then: (@escaping () -> Void) -> Void
    /// Phase 3o: a custom emoji chosen for something else than a chat (Settings' «Emoji status»), with its title.
    let pick: (@MainActor (String) -> Void)?
    let pickTitle: String?
    /// 4.2: an emoji chosen with the text it stands for (a folder's name): its document id ("" for a standard
    /// emoji) and that emoji.
    let pickEmoji: (@MainActor (String, String) -> Void)?
    @StateObject private var picker: TGStickerPicker
    @Environment(\.tgTheme) private var theme
    @State private var text = ""
    /// 5.1: the sticker or emoji held: shown large, moving, with what can be done with it (as Telegram).
    @State private var previewing: TGStickerDoc?
    @State private var savedGIF: TGCloudEntry?
    @State private var selectedGIF = ""
    @State private var pinned = false
    private let keyboard: (() -> Void)?
    private let searchFocus: Binding<Bool>?
    @FocusState private var searching: Bool
    private var docked: Bool { keyboard != nil }
    private let expanded: Bool
    private let expand: ((Bool) -> Void)?
    @Namespace private var selection
    @Namespace private var scrollSpace
    @State private var active: TGStickerChoice?
    private struct Jump: Equatable {
        let choice: TGStickerChoice
        let token = UUID()
    }
    @State private var jump: Jump?
    private struct PageKey: Hashable { let choice: TGStickerChoice }
    @GestureState private var browsingPacks = false
    @State private var settings: SettingsDestination?
    @State private var clearing = false
    @State private var failed = false
    @State private var photo: PhotosPickerItem?
    @State private var request: TGStickerRequest?

    private enum SettingsDestination: Int, Identifiable {
        case featured, settings
        var id: Int { rawValue }
    }

    init(store: TGStore, conversation: TGConversation, custom: Bool, reactTo: Int64?, modern: Bool,
         then: @escaping (@escaping () -> Void) -> Void, pick: (@MainActor (String) -> Void)? = nil, pickTitle: String? = nil, reactionValues: [String]? = nil,
         pickEmoji: (@MainActor (String, String) -> Void)? = nil,
         keyboard: (() -> Void)? = nil, searchFocus: Binding<Bool>? = nil,
         expanded: Bool = false, expand: ((Bool) -> Void)? = nil) {
        self.expanded = expanded
        self.expand = expand
        self.keyboard = keyboard
        self.searchFocus = searchFocus
        self.store = store
        self.conversation = conversation
        self.reactTo = reactTo
        self.modern = modern
        self.then = then
        self.pick = pick
        self.pickTitle = pickTitle
        self.pickEmoji = pickEmoji
        _picker = StateObject(wrappedValue: TGStickerPicker(store: store, custom: custom || reactTo != nil,
                                                            reactions: reactionValues?.map(TGStickerDoc.init(reaction:)), continuous: true))
    }

    /// Only custom emoji count: reacting with one or choosing one.
    private var choosing: Bool { reactTo != nil || pick != nil || pickEmoji != nil }

    private var side: CGFloat {
        picker.custom ? 39 : picker.gifs ? 96 : 65
    }

    private func close() {
        picker.stop()
        then {}
    }

    private func use(_ doc: TGStickerDoc) {
        if pick != nil && (doc.standard || doc.docID == nil) { return }
        let close = choosing || theme.closePicker
        if close { picker.stop() }
        let choose: (@escaping () -> Void) -> Void = close ? then : { $0() }
        let conversation = conversation
        if let pickEmoji {
            then { pickEmoji(doc.standard ? "" : doc.docID ?? "", doc.emoji) }
        } else if let pick {
            guard let id = doc.docID, !doc.standard else { return }
            then { pick(id) }
        } else if let reactTo {
            guard let value = doc.docID ?? (doc.standard ? doc.emoji : nil) else { return }
            then { Task { await conversation.react(reactTo, value) } }
        } else if doc.standard || doc.docID == nil {
            choose { conversation.insertEmoji(doc.emoji, focus: close) }
        } else if picker.custom {
            choose { conversation.insertEmoji(doc.emoji, id: doc.docID, focus: close) }
        } else if let id = doc.docID {
            choose { Task { await conversation.sendSticker(id) } }
        }
    }

    private func pack(_ doc: TGStickerDoc) {
        guard let id = doc.docID, !doc.standard else { return }
        picker.stop()
        let conversation = conversation, custom = picker.custom
        then { conversation.tool = .pack(id: id, custom: custom) }
    }

    private var title: String { pickTitle ?? (picker.gifs ? "GIF" : store.t(picker.custom ? "Custom emoji" : "Stickers")) }

    private var nativeGlass: Bool { store.settings["advanced_features"]?["native_liquid_glass"]?.bool == true }
    private var hasTabs: Bool { !choosing && conversation.editing == nil }
    private var selectedTab: Int { picker.gifs ? 0 : picker.custom ? 2 : 1 }
    private var clearTitle: String { store.t(picker.custom ? "Clear recent emoji" : "Clear recent stickers") }

    private func tab(_ index: Int) {
        guard selectedTab != index else { return }
        text = ""
        active = nil
        jump = nil
        Task { await picker.show(custom: index == 2, gifs: index == 0) }
    }

    private func segment(_ index: Int, _ name: String) -> some View {
        let on = selectedTab == index
        return Button { tab(index) } label: {
            Text(name)
                .lineLimit(1)
                .minimumScaleFactor(0.65)
                .font(modern ? theme.font(.subheadline, bold: on) : theme.ems(0.9, bold: on))
                .frame(maxWidth: .infinity, minHeight: 36)
                .contentShape(Capsule())
                .background {
                    if on {
                        Capsule().fill(theme.text.opacity(0.14))
                            .matchedGeometryEffect(id: "tab", in: selection)
                    }
                }
        }
        .accessibilityAddTraits(on ? .isSelected : [])
    }

    private var settingsButton: some View {
        Button { settings = .settings } label: {
            Image(systemName: "gearshape").font(.system(size: 22)).frame(width: 44, height: 44)
                .stickerGlass(theme, native: nativeGlass, in: Circle())
        }
        .accessibilityLabel(store.t("Stickers and emojis"))
    }

    @ViewBuilder private var tabs: some View {
        if hasTabs && !searching {
            HStack(spacing: 8) {
                if picker.custom || !docked {
                    Button(action: keyboard ?? close) {
                        Image(systemName: docked ? "globe" : "xmark")
                            .font(.system(size: 21)).frame(width: 44, height: 44)
                            .stickerGlass(theme, native: nativeGlass, in: Circle())
                    }
                    .accessibilityLabel(store.t("Cerrar"))
                } else {
                    Color.clear.frame(width: 44, height: 44).allowsHitTesting(false)
                }
                Spacer(minLength: 0)
                HStack(spacing: 0) {
                    segment(0, "GIF")
                    segment(1, store.t("Stickers"))
                    segment(2, store.t("Emojis"))
                }
                .padding(3)
                .frame(maxWidth: 204)
                .stickerGlass(theme, native: nativeGlass, in: Capsule())
                .animation(theme.spring, value: selectedTab)
                Spacer(minLength: 0)
                if picker.custom {
                    Button { conversation.deleteLastCharacter() } label: {
                        Image(systemName: "delete.left").font(.system(size: 19)).frame(width: 44, height: 44)
                            .stickerGlass(theme, native: nativeGlass, in: Circle())
                    }
                    .accessibilityLabel(store.t("Eliminar"))
                } else {
                    settingsButton
                }
            }
            .buttonStyle(.plain)
            .foregroundStyle(theme.textStyle)
            .frame(maxWidth: 354)
            .padding(.horizontal, 8).padding(.bottom, 8)
        }
    }

    private var field: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass").foregroundStyle(theme.muted)
            TextField("", text: $text, prompt: TGPrompt(store.t("Buscar"), theme))
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .submitLabel(.search)
                .focused($searching)
                .onChange(of: searching) { _, value in searchFocus?.wrappedValue = value }
                .font(modern ? theme.font(.body) : theme.ems(1))
                .foregroundStyle(theme.textStyle)
                .tint(theme.controlStrong)
                .onChange(of: text) { _, value in active = nil; picker.search(value) }
                .accessibilityLabel(store.t("Search packs, keywords or an emoji"))
                .frame(minWidth: 78)
            if text.isEmpty && !searching {
                // Real queries, including the text representation of each symbol. Leave
                // room for the localized prompt on narrow windows or large text sizes.
                ViewThatFits(in: .horizontal) {
                    shortcuts(7)
                    shortcuts(5)
                    shortcuts(3)
                    Color.clear.frame(width: 0, height: 0)
                }
                .layoutPriority(1)
            } else {
                Button { text = ""; searching = false } label: {
                    Image(systemName: "xmark.circle.fill").frame(width: 30, height: 36)
                }
                .accessibilityLabel(store.t("Cerrar"))
            }
        }
        .buttonStyle(.plain)
        .foregroundStyle(theme.muted)
        .padding(.horizontal, 12).frame(minHeight: 38)
        .background(theme.text.opacity(0.085), in: Capsule())
    }

    private func shortcuts(_ count: Int) -> some View {
        let symbols = [("❤️", "heart"), ("👍", "hand.thumbsup"), ("👎", "hand.thumbsdown"),
                       ("🎉", "party.popper"), ("👋", "hand.wave"), ("😂", "face.smiling"), ("😭", "cloud.rain")]
        return HStack(spacing: 0) {
            ForEach(0..<count, id: \.self) { i in
                Button { text = symbols[i].0 } label: {
                    Image(systemName: symbols[i].1).font(.system(size: 18)).frame(width: 34, height: 36)
                        .contentShape(Rectangle())
                }
                .accessibilityLabel(symbols[i].0)
            }
        }
    }

    private var resize: some View {
        Button {
            withAnimation(theme.spring) { expand?(!expanded) }
        } label: {
            Capsule().fill(theme.muted.opacity(0.52))
                .frame(width: 36, height: 4)
                .frame(maxWidth: .infinity, minHeight: 13)
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityLabel(store.t(expanded ? "Collapse picker" : "Expand picker"))
    }

    private var resizeGesture: some Gesture {
        DragGesture(minimumDistance: theme.presentation.gestures.drag(12), coordinateSpace: .global).onEnded { value in
            let change = value.predictedEndTranslation
            guard abs(change.height) > theme.presentation.gestures.swipe(46), abs(change.height) > 1.5 * abs(change.width) else { return }
            withAnimation(theme.spring) {
                if change.height > 0 && !expanded { close() }
                else { expand?(change.height < 0) }
            }
        }
    }

    private func packStrip(_ vertical: ScrollViewProxy) -> some View {
        ScrollViewReader { horizontal in
            ScrollView(.horizontal, showsIndicators: false) {
                LazyHStack(spacing: 1) {
                    if hasTabs && !picker.custom && !picker.gifs {
                        Button { settings = .featured } label: {
                            Image(systemName: "plus.square.on.square")
                                .font(.system(size: 19)).frame(width: 42, height: 44)
                        }
                        .accessibilityLabel(store.t("Add stickers"))
                    }
                    ForEach(picker.choices, id: \.self) { choice in
                        let on = choice == (active ?? picker.choices.first)
                        Button {
                            jump = Jump(choice: choice)
                            active = choice
                            if choice == picker.choices.first {
                                vertical.scrollTo("start", anchor: .top)
                            } else {
                                vertical.scrollTo(PageKey(choice: choice), anchor: .top)
                            }
                        } label: {
                            VStack(spacing: 0) {
                                TGStickerIcon(store: store, picker: picker, choice: choice, large: browsingPacks)
                                    .font(.system(size: 20))
                                    .frame(width: browsingPacks ? 38 : 32, height: browsingPacks ? 38 : 32)
                                    .background(theme.text.opacity(on ? 0.15 : 0), in: Circle())
                                if browsingPacks {
                                    Text(choice.label(store)).lineLimit(1).font(.system(size: 10, weight: .medium))
                                }
                            }
                            .frame(width: browsingPacks ? 58 : 36, height: browsingPacks ? 62 : 44)
                            .contentShape(Rectangle())
                        }
                        .id(choice)
                        .accessibilityLabel(choice.label(store))
                        .accessibilityAddTraits(on ? .isSelected : [])
                    }
                }
            }
            .frame(height: browsingPacks ? 62 : 44)
            .contentMargins(.horizontal, 10, for: .scrollContent)
            .buttonStyle(.plain)
            .foregroundStyle(theme.textStyle)
            .onChange(of: active) { _, choice in
                guard let choice else { return }
                withAnimation(theme.spring) {
                    horizontal.scrollTo(choice, anchor: choice == picker.choices.first ? .trailing : .center)
                }
            }
        }
    }

    private func heading(_ choice: TGStickerChoice, canClear: Bool) -> some View {
        ZStack(alignment: .trailing) {
            Text(choice.label(store).uppercased())
                .lineLimit(1)
                .font(modern ? theme.font(.caption, bold: true) : theme.ems(0.8, bold: true))
                .padding(.horizontal, canClear ? 34 : 0)
                .frame(maxWidth: .infinity)
            if canClear {
                Button { clearing = true } label: {
                    Image(systemName: "xmark").font(.system(size: 13, weight: .semibold))
                        .frame(width: 32, height: 30).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(clearTitle)
                .confirmationDialog(clearTitle, isPresented: $clearing, titleVisibility: .visible) {
                    Button(store.t("Eliminar"), role: .destructive) {
                        Task {
                            do { try await picker.clearRecent() }
                            catch { failed = true }
                        }
                    }
                    Button(store.t("Cancelar"), role: .cancel) {}
                }
            }
        }
        .foregroundStyle(theme.muted)
        .frame(minHeight: 30)
    }

    private var create: some View {
        let title = store.t("Create sticker"), theme = theme, side = side
        return PhotosPicker(selection: $photo, matching: .images, photoLibrary: .shared()) {
            VStack(spacing: 2) {
                Image(systemName: "plus").font(.system(size: 22, weight: .medium))
                Text(title)
                    .font(.system(size: 11, weight: .medium))
                    .multilineTextAlignment(.center)
                    .lineLimit(2)
                    .minimumScaleFactor(0.8)
            }
            .foregroundStyle(theme.muted)
            .frame(width: side, height: side)
            .background(theme.text.opacity(0.09), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        }
        .accessibilityLabel(title)
    }

    private func loadPhoto() async {
        guard let photo else { return }
        let account = store.account, peer = conversation.peer, thread = conversation.threadRoot, topic = conversation.topic?.id
        let image = try? await photo.loadTransferable(type: Data.self)
        guard !Task.isCancelled, self.photo == photo else { return }
        self.photo = nil
        guard store.account == account, peer == conversation.peer, thread == conversation.threadRoot,
              topic == conversation.topic?.id else { return }
        guard let image, !image.isEmpty, let source = TGStickerRequest(store: store, photo: image) else {
            failed = true
            return
        }
        request = source
    }

    private var columns: [GridItem] {
        let gap: CGFloat = picker.gifs ? 2 : 6
        return [GridItem(.adaptive(minimum: side), spacing: gap)]
    }

    private func grid(_ documents: [TGStickerDoc], createSticker: Bool) -> some View {
        // Each sticker is its own identity within its section, including across search pages.
        let chosen = Set(reactTo.flatMap { conversation.message($0) }?.reactions.filter(\.chosen).map(\.value) ?? [])
        return LazyVGrid(columns: columns, spacing: picker.gifs ? 2 : 6) {
            if createSticker { create }
            ForEach(documents, id: \.self) { doc in
                let selected = chosen.contains(doc.docID ?? doc.emoji)
                TGStickerCell(store: store, doc: doc, side: side, use: { use(doc) },
                              hold: { pinned = false; previewing = doc },
                              packAction: doc.standard || choosing || picker.gifs ? nil : { pack(doc) }, gif: picker.gifs,
                              release: { if !pinned && previewing == doc { previewing = nil } })
                    .background(selected ? theme.strong.opacity(0.22) : .clear, in: Circle())
                    .accessibilityAddTraits(selected ? .isSelected : [])
            }
        }
    }

    private var results: some View {
        // A single scroll target owns both the grid and the paging control. Without
        // the stack a multi-view section can lay the button over the first row.
        VStack(spacing: 0) {
            grid(TGStickerDoc.unique(picker.documents), createSticker: false)
            if picker.more {
                Button(store.t("More")) { Task { await picker.runSearch(page: true) } }
                    .frame(maxWidth: .infinity, minHeight: 44).foregroundStyle(theme.controlStrongStyle)
            }
        }
    }

    @ViewBuilder private func section(_ choice: TGStickerChoice) -> some View {
        if choice == .results {
            results
        } else {
            TGStickerPage(store: store, picker: picker, choice: choice, generation: picker.generation,
                          columns: columns, side: side) { page in
                let documents = pick == nil ? page : page.filter { !$0.standard && $0.docID != nil }
                let createSticker = choice == .recent && hasTabs && conversation.composesAttachments
                if !documents.isEmpty || createSticker {
                    heading(choice, canClear: hasTabs && !documents.isEmpty && (choice == .recent || choice == .recentEmoji))
                    grid(documents, createSticker: createSticker)
                }
            }
        }
    }

    private var pages: some View {
        let space = scrollSpace
        return ScrollView {
            LazyVStack(alignment: .leading, spacing: 0) {
                field.padding(.top, 5).padding(.bottom, 7).id("start")
                if picker.gifs { results }
                ForEach(picker.choices.map(PageKey.init), id: \.self) { key in
                    let choice = key.choice
                    section(choice)
                        .padding(.bottom, 8)
                        .onGeometryChange(for: Bool.self) { proxy in
                            let frame = proxy.frame(in: .named(space))
                            return frame.minY <= 18 && frame.maxY > 18
                        } action: { atTop in
                            if atTop, jump == nil, active != choice { active = choice }
                        }
                }
                if !picker.status.isEmpty {
                    Text(picker.status).font(theme.font(.footnote)).foregroundStyle(theme.muted)
                        .padding(.vertical, 12)
                }
                if picker.custom {
                    Text(store.t("Some emoji require Telegram Premium.")).font(theme.font(.footnote)).foregroundStyle(theme.muted)
                        .padding(.vertical, 8)
                }
            }
            .padding(.horizontal, 10)
            .padding(.bottom, hasTabs && !searching ? 68 : 10)
        }
        .coordinateSpace(name: scrollSpace)
        .simultaneousGesture(DragGesture(minimumDistance: 12).onChanged { _ in
            if jump != nil { jump = nil }
        })
        .scrollDismissesKeyboard(.immediately)
        .overlay(alignment: .bottom) { tabs }
    }

    private var browser: some View {
        ScrollViewReader { vertical in
            VStack(spacing: 0) {
                VStack(spacing: 0) {
                    if docked && !searching { resize }
                    if !searching && !picker.gifs { packStrip(vertical) }
                }
                .simultaneousGesture(resizeGesture, including: docked ? .all : .subviews)
                .simultaneousGesture(DragGesture(minimumDistance: 12).updating($browsingPacks) { drag, browsing, _ in
                    browsing = abs(drag.translation.width) > abs(drag.translation.height)
                })
                pages
            }
            .onChange(of: picker.generation) { _, _ in jump = nil }
            .onChange(of: picker.query) { _, _ in jump = nil }
            .task(id: jump) {
                guard let request = jump else { return }
                let target = request.choice
                // Keep one reader alive even when the initial estimate puts this
                // section outside LazyVStack's live range. The page shares its request.
                if case .pack = target { _ = await picker.section(target) }
                guard !Task.isCancelled, jump == request, picker.choices.contains(target) else { return }
                if target != picker.choices.first {
                    // Align again after the grid replaces the count placeholder.
                    for delay in [0, 40, 100] {
                        do { try await Task.sleep(for: .milliseconds(delay)) } catch { return }
                        guard !Task.isCancelled, jump == request else { return }
                        vertical.scrollTo(PageKey(choice: target), anchor: .top)
                    }
                }
                active = target
                jump = nil
            }
        }
    }

    private func refresh() {
        jump = nil
        active = nil
        text = ""
        Task { await picker.refresh() }
    }

    var body: some View {
        Group {
            if docked {
                let shape = UnevenRoundedRectangle(topLeadingRadius: 24, topTrailingRadius: 24, style: .continuous)
                browser
                    .clipShape(shape)
                    .background {
                        shape.fill(theme.translucent && modern ? AnyShapeStyle(.regularMaterial) : theme.barFill)
                            .ignoresSafeArea(.container, edges: .bottom)
                    }
            } else if modern { modernBody } else { classicBody }
        }
        .overlay(alignment: .bottom) {
            if let doc = previewing {
                TGHeldStickerPreview(store: store, doc: doc, custom: picker.custom, modern: modern, pinned: $pinned,
                                     close: { previewing = nil }, use: { use(doc) },
                                     pack: doc.standard || choosing || picker.gifs ? nil : { pack(doc) },
                                     gif: !picker.gifs || choosing || doc.docID == nil ? nil : {
                                         selectedGIF = doc.docID ?? ""
                                         savedGIF = .gif
                                     })
                    .frame(height: docked && !pinned ? tgWindowHeight() : nil)
            }
        }
        .animation(theme.reduceMotion ? nil : .spring(response: 0.28, dampingFraction: 0.82), value: previewing)
        .tgCloud(store, $savedGIF, peer: conversation.peer ?? 0, args: ["document_id": .string(selectedGIF)], completed: { value in
            if value["done"]?.bool == true, picker.gifs, text.isEmpty { refresh() }
        })
        .task { await picker.start() }
        .task(id: photo) { await loadPhoto() }
        .onDisappear { picker.stop() }
        .sheet(item: $settings, onDismiss: refresh) { target in
            TGStickerSettingsSheet(store: store, featured: target == .featured, custom: picker.custom)
                .environment(\.tgTheme, theme)
        }
        .fullScreenCover(item: $request) { item in
            TGPhotoEditor(store: store, sticker: item).environment(\.tgTheme, theme)
        }
        .alert(store.t("Media unavailable."), isPresented: $failed) { Button(store.t("Cerrar")) {} }
    }

    private var classicBody: some View {
        TGSheet(title: choosing ? title : nil) {
            browser
                .frame(height: tgWindowHeight() * 0.52)
                .padding(.horizontal, theme.emLength(0.4))
            TGSheetItem(store.t("Cancelar"), action: close).padding(.top, theme.emLength(0.3))
        }
    }

    private var modernBody: some View {
        NavigationStack {
            browser
                .background(theme.fill(theme.background))
                .toolbar(choosing || conversation.editing != nil ? .visible : .hidden, for: .navigationBar)
                .navigationTitle(title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(store.t("Cancelar"), action: close).foregroundStyle(theme.controlStrongStyle)
                    }
                }
        }
        .presentationContentInteraction(.scrolls)
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
        .presentationCornerRadius(theme.modernSheetRadius)
    }
}

/// A thumbnail is available immediately from the pack directory. Only a pack without
/// artwork needs a document request, and only while the strip actually displays it.
@available(iOS 17.0, *)
private struct TGStickerIcon: View {
    let store: TGStore
    let picker: TGStickerPicker
    let choice: TGStickerChoice
    let large: Bool
    @State private var fallback: String?

    @ViewBuilder var body: some View {
        switch choice {
        case .favourites: Image(systemName: "star")
        case .recent, .recentEmoji: Image(systemName: "clock")
        case .results: Image(systemName: "magnifyingglass")
        case .reactions: Image(systemName: "hand.thumbsup")
        case .pack(let pack):
            if let id = picker.cover(pack) ?? fallback {
                TGStickerImage(store: store, id: id, emoji: "", side: large ? 34 : 27, animated: false)
            } else {
                Image(systemName: "square.stack").opacity(0.35)
                    .task(id: choice) {
                        try? await Task.sleep(for: .milliseconds(90))
                        guard !Task.isCancelled else { return }
                        fallback = await picker.section(choice)?.first?.docID
                    }
            }
        }
    }
}

/// One stable vertical scroll target per pack. Empty places use Telegram's count
/// so loading a neighbouring pack does not move the chosen one. LazyVStack ends
/// these tasks when the section leaves the viewport, including quick strip jumps.
@available(iOS 17.0, *)
private struct TGStickerPage<Content: View>: View {
    let store: TGStore
    let picker: TGStickerPicker
    let choice: TGStickerChoice
    let generation: Int
    let columns: [GridItem]
    let side: CGFloat
    @ViewBuilder let content: ([TGStickerDoc]) -> Content
    @Environment(\.tgTheme) private var theme
    @State private var documents: [TGStickerDoc]?
    @State private var failed = false
    @State private var retry = 0

    private var count: Int {
        if case .pack(let pack) = choice { return max(1, min(200, pack.count)) }
        return 1
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if let documents {
                content(documents)
            } else if failed {
                Button(store.t("Reintentar")) { retry += 1 }
                    .foregroundStyle(theme.controlStrongStyle).frame(maxWidth: .infinity, minHeight: 44)
            } else {
                LazyVGrid(columns: columns, spacing: 6) {
                    ForEach(0..<count, id: \.self) { _ in
                        RoundedRectangle(cornerRadius: side * 0.26, style: .continuous)
                            .fill(theme.text.opacity(0.04)).frame(width: side, height: side)
                    }
                }
                .padding(.top, 30)
                .accessibilityHidden(true)
            }
        }
        .task(id: [generation, retry]) {
            failed = false
            if case .pack = choice {
                try? await Task.sleep(for: .milliseconds(45))
                guard !Task.isCancelled else { return }
            }
            let page = await picker.section(choice)
            guard !Task.isCancelled else { return }
            documents = page
            failed = page == nil
        }
    }
}

/// Release the short preview to return to the same position in the grid. A longer hold leaves
/// the actions available. The backdrop starts intercepting taps only when the actions appear.
@available(iOS 17.0, *)
private struct TGHeldStickerPreview: View {
    let store: TGStore
    let doc: TGStickerDoc
    let custom: Bool
    let modern: Bool
    @Binding var pinned: Bool
    let close: () -> Void
    let use: () -> Void
    var pack: (() -> Void)?
    var gif: (() -> Void)?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        ZStack {
            Color.black.opacity(0.52).ignoresSafeArea()
                .onTapGesture(perform: close)
                .accessibilityAddTraits(.isButton).accessibilityLabel(store.t("Cerrar"))
            VStack(spacing: 12) {
                let side: CGFloat = custom ? 144 : pinned ? 160 : 200
                if let id = doc.docID, !doc.standard {
                    TGStickerImage(store: store, id: id, emoji: doc.emoji, side: side)
                } else {
                    TGReactionEmoji(store: store, value: doc.emoji, font: .largeTitle, side: side)
                }
                if !doc.emoji.isEmpty && doc.emoji != "◆" {
                    Text(doc.emoji).font(.system(size: 28)).lineLimit(1)
                }
                if pinned {
                    HStack(spacing: 12) {
                        Button(store.t(custom ? "Add" : "Enviar")) { close(); use() }
                            .buttonStyle(.borderedProminent).tint(modern ? theme.controlStrong : theme.strong)
                        if let gif {
                            Button(store.panelText("Saved GIFs")) { close(); gif() }
                                .buttonStyle(.bordered)
                        }
                        if let pack {
                            Button(store.t("View pack")) { close(); pack() }
                                .buttonStyle(.bordered).tint(modern ? theme.controlStrong : theme.text)
                        }
                    }
                    .font(modern ? theme.font(.body, bold: true) : theme.ems(1, bold: true))
                    .padding(6).background(.regularMaterial, in: RoundedRectangle(cornerRadius: modern ? 22 : 6))
                }
            }
            .transition(.scale(scale: 0.85).combined(with: .opacity))
            .accessibilityAction(.escape, close)
        }
        .allowsHitTesting(pinned)
        .task(id: doc) {
            do { try await Task.sleep(for: .milliseconds(500)) } catch { return }
            if !Task.isCancelled { pinned = true }
        }
    }
}

@available(iOS 17.0, *)
extension TGConversation {
    func packsInMessage(_ ids: [String], store: TGStore) async throws -> [TGPackInfo] {
        guard let owner = store.account else { return [] }
        let result = try await store.client.bound(to: owner).messagePacks(ids: .array(ids.map(JSONValue.string)))
        guard store.account == owner, !Task.isCancelled else { return [] }
        return result.array?.compactMap { answer in
            guard let pack = TGStickerPack(answer["pack"]) else { return nil }
            return TGPackInfo(pack: pack, installed: answer["installed"]?.bool == true,
                              documents: TGStickerDoc.list(answer["documents"]))
        } ?? []
    }
}

/// A pack opened from the picker or all distinct sets referenced by the message, in reading order.
@available(iOS 17.0, *)
struct TGPackSheet: View {
    @ObservedObject var store: TGStore
    let conversation: TGConversation
    let docID: String
    let custom: Bool
    let modern: Bool
    let then: (@escaping () -> Void) -> Void
    var documentIDs: [String] = []
    @Environment(\.tgTheme) private var theme
    @State private var groups: [TGPackInfo] = []
    @State private var notice: String?
    @State private var saving: Set<String> = []
    @State private var preview: TGStickerDoc?
    @State private var previewCustom = false
    @State private var pinned = false

    private func use(_ doc: TGStickerDoc, emoji: Bool) {
        guard let id = doc.docID else { return }
        let conversation = conversation
        let close = theme.closePicker
        let choose: (@escaping () -> Void) -> Void = close ? then : { $0() }
        if emoji { choose { conversation.insertEmoji(doc.emoji, id: id, focus: close) } }
        else { choose { Task { await conversation.sendSticker(id) } } }
    }

    private func load() async {
        notice = store.t("Cargando...")
        do {
            if documentIDs.isEmpty { groups = [try await conversation.packOf(docID)] }
            else { groups = try await conversation.packsInMessage(documentIDs, store: store) }
            notice = groups.isEmpty ? store.t("Pack unavailable.") : nil
        } catch { notice = store.failureText(error, or: "Pack unavailable.") }
    }

    private func save(_ id: String) {
        guard saving.insert(id).inserted else { return }
        notice = nil
        Task {
            defer { saving.remove(id) }
            do {
                let archived = try await conversation.installPack(id)
                if let index = groups.firstIndex(where: { $0.pack.id == id }) { groups[index].installed = true }
                if archived { notice = store.t("Telegram archived older packs to make room for this pack.") }
            } catch { notice = store.failureText(error); TGHaptics.error() }
        }
    }

    private var header: String {
        if groups.count > 1 {
            return store.t("View {count} packs").replacingOccurrences(of: "{count}", with: String(groups.count))
        }
        return groups.first?.pack.title ?? store.t("View pack")
    }

    private var bodyList: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 12) {
                if let notice { Text(notice).foregroundStyle(theme.muted) }
                ForEach(groups, id: \.pack.id) { info in
                    let pack = info.pack
                    let side: CGFloat = pack.emoji ? 42 : 72
                    HStack {
                        VStack(alignment: .leading, spacing: 2) {
                            Text(pack.title).font(modern ? theme.font(.headline) : theme.ems(1, bold: true))
                            Text("\(pack.count) " + store.t(pack.emoji ? "Emoji" : "Stickers"))
                                .font(modern ? theme.font(.caption) : theme.ems(0.82)).foregroundStyle(theme.muted)
                        }
                        Spacer()
                        Button(store.t(info.installed ? "Pack saved" : "Save pack")) { save(pack.id) }
                            .buttonStyle(.borderedProminent).tint(modern ? theme.controlStrong : theme.strong)
                            .disabled(info.installed || saving.contains(pack.id))
                    }
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: side + 8), spacing: 6)], spacing: 6) {
                        ForEach(TGStickerDoc.unique(info.documents), id: \.self) { doc in
                            TGStickerCell(store: store, doc: doc, side: side, use: { use(doc, emoji: pack.emoji) },
                                          hold: { pinned = false; previewCustom = pack.emoji; preview = doc },
                                          release: { if !pinned && preview == doc { preview = nil } })
                        }
                    }
                }
            }
            .padding(16)
        }
        .foregroundStyle(theme.textStyle)
    }

    var body: some View {
        Group {
            if modern {
                NavigationStack {
                    bodyList.background(theme.fill(theme.background))
                        .navigationTitle(header)
                        .navigationBarTitleDisplayMode(.inline)
                        .toolbar {
                            ToolbarItem(placement: .cancellationAction) {
                                Button(store.t("Cerrar")) { then {} }.foregroundStyle(theme.controlStrongStyle)
                            }
                        }
                }
                .presentationDetents([.medium, .large])
                .presentationDragIndicator(.visible)
                .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
                .presentationCornerRadius(theme.modernSheetRadius)
            } else {
                TGSheet(title: header) {
                    bodyList.frame(height: tgWindowHeight() * 0.48)
                    TGSheetItem(store.t("Cerrar")) { then {} }
                }
            }
        }
        .presentationContentInteraction(.scrolls)
        .overlay {
            if let doc = preview {
                TGHeldStickerPreview(store: store, doc: doc, custom: previewCustom, modern: modern, pinned: $pinned,
                                     close: { preview = nil }, use: { use(doc, emoji: previewCustom) })
            }
        }
        .task { await load() }
    }
}

/// A tap and a hold on one view. With `onTapGesture` and `onLongPressGesture` together the tap wins and
/// the hold never comes; here the hold runs alongside and the tap that ends it is dropped.
@available(iOS 17.0, *)
struct TGTapHold: ViewModifier {
    @Environment(\.tgTheme) private var theme
    let minimum: Double
    let tap: () -> Void
    let hold: (() -> Void)?
    @State private var held = false

    func body(content: Content) -> some View {
        content
            .onTapGesture { if held { held = false } else { tap() } }
            .simultaneousGesture(LongPressGesture(minimumDuration: theme.presentation.gestures.hold(minimum))
                .onChanged { _ in held = false }
                .onEnded { _ in
                    guard let hold else { return }
                    held = true
                    TGHaptics.tap()
                    hold()
                })
    }
}

@available(iOS 17.0, *)
extension View {
    func tgTapHold(_ minimum: Double = 0.45, tap: @escaping () -> Void, hold: (() -> Void)?) -> some View {
        modifier(TGTapHold(minimum: minimum, tap: tap, hold: hold))
    }
}
