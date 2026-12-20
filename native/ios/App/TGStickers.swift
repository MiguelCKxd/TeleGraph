// 4.0 phase 3h: stickers and custom emoji over the native chat on iOS, as app.js stickerPicker
// (the composer's picker: packs, recent, favourites and search; send a sticker, put a custom emoji
// in the text), packView («View pack», «Save pack») and the custom emoji reactions of reactionPicker.
// As native/android/App/TGStickers.kt and TGStickerViews.kt.
import SwiftUI
import UIKit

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

    init?(_ value: JSONValue?) {
        guard let id = value?["id"]?.string ?? value?["id"]?.int.map(String.init) else { return nil }
        self.id = id
        title = value?["title"]?.string ?? ""
        count = Int(value?["count"]?.int ?? 0)
        emoji = value?["emoji"]?.bool == true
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

    public init(store: TGStore, custom: Bool, reactions: [TGStickerDoc]? = nil) {
        self.reactions = reactions
        allowed = reactions.map(Set.init)
        self.store = store
        self.custom = custom
        status = store.t("Cargando...")
    }

    private var api: TGClient { store.client }

    /// The tab's packs, then the first choice (the recent ones).
    public func start() async {
        version += 1
        recentPacks.removeAll()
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
        if let reactions { options([], searching: false); display(reactions) }
        guard let list = try? await api.stickerPacks(custom: .bool(custom)) else {
            if mine == version { status = store.t("Pack unavailable.") }
            return
        }
        guard mine == version else { return }
        packs = TGStickerPack.list(list)
        options(packs, searching: false)
        await change()
    }

    /// «Custom emoji» or «Stickers»: the other tab, from its start.
    public func show(custom: Bool, gifs: Bool = false) async {
        guard custom != self.custom || gifs != self.gifs else { return }
        timer?.cancel()
        self.custom = custom
        self.gifs = gifs
        packs = []
        query = ""
        results = []
        next = nil
        more = false
        documents = []
        choices = []
        await start()
    }

    private func options(_ list: [TGStickerPack], searching: Bool) {
        let first: [TGStickerChoice] = reactions != nil ? [.reactions, .recentEmoji] : custom ? [.recentEmoji] : [.recent, .favourites]
        choices = (searching ? [.results] : first) + list.map { .pack($0) }
        chosen = 0
    }

    func cover(_ pack: TGStickerPack) -> String? {
        recentPacks.first { $0.0 == pack }?.1.first?.docID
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
            if gifs { return await start() }
            options(packs, searching: false)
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
        more = next != nil
    }

    public func stop() {
        timer?.cancel()
        recentPacks.removeAll()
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
    @State private var fieldHeight: CGFloat = 0
    @State private var searching = false

    static func preferredHeight(lift: CGFloat, compact: Bool, accessible: Bool, window: CGFloat) -> CGFloat? {
        guard !compact, !accessible, window >= 570 else { return nil }
        return min(window * 0.43, 360, lift > 180 ? lift : max(254, window * 0.36))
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

    func body(content: Content) -> some View {
        VStack(spacing: 0) {
            content
                .onGeometryChange(for: CGFloat.self, of: { $0.size.height }) { fieldHeight = $0 }
            if let height {
                let visible = Self.visibleHeight(height, window: tgWindowHeight(), field: fieldHeight,
                                                lift: lift, searching: searching)
                TGStickerSheet(store: store, conversation: conversation, custom: true, reactTo: nil,
                               modern: modern, then: { work in close(); work() },
                               keyboard: { close(); focused = true }, searchFocus: $searching)
                    .frame(height: visible)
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
    @State private var pinned = false
    private let keyboard: (() -> Void)?
    private let searchFocus: Binding<Bool>?
    @FocusState private var searching: Bool
    private var docked: Bool { keyboard != nil }

    init(store: TGStore, conversation: TGConversation, custom: Bool, reactTo: Int64?, modern: Bool,
         then: @escaping (@escaping () -> Void) -> Void, pick: (@MainActor (String) -> Void)? = nil, pickTitle: String? = nil, reactionValues: [String]? = nil,
         pickEmoji: (@MainActor (String, String) -> Void)? = nil,
         keyboard: (() -> Void)? = nil, searchFocus: Binding<Bool>? = nil) {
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
                                                            reactions: reactionValues?.map(TGStickerDoc.init(reaction:))))
    }

    /// Only custom emoji count: reacting with one or choosing one.
    private var choosing: Bool { reactTo != nil || pick != nil || pickEmoji != nil }

    private var side: CGFloat {
        if docked { return picker.custom ? 32 : picker.gifs ? 96 : 66 }
        return picker.custom ? 36 : picker.gifs ? 104 : 72
    }

    private func close() {
        picker.stop()
        then {}
    }

    private func use(_ doc: TGStickerDoc) {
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

    private func tab(_ index: Int) {
        text = ""
        Task { await picker.show(custom: index == 2, gifs: index == 0) }
    }

    @ViewBuilder private var tabs: some View {
        if !choosing, conversation.editing == nil {
            if modern {
                HStack(spacing: 10) {
                    Button(action: keyboard ?? close) { Image(systemName: "keyboard").frame(width: 40, height: 40) }
                        .accessibilityLabel(store.t("Cerrar"))
                        .background(.regularMaterial, in: Circle())
                    Picker("", selection: Binding(get: { picker.gifs ? 0 : picker.custom ? 2 : 1 }, set: tab)) {
                        Text("GIF").tag(0)
                        Text(store.t("Stickers")).tag(1)
                        Text(store.t("Emoji")).tag(2)
                    }
                    .pickerStyle(.segmented)
                    .frame(maxWidth: 280)
                    .padding(4).background(.regularMaterial, in: Capsule())
                    if picker.custom {
                        Button { conversation.deleteLastCharacter() } label: {
                            Image(systemName: "delete.left").frame(width: 40, height: 40)
                        }
                        .accessibilityLabel(store.t("Eliminar"))
                        .background(.regularMaterial, in: Circle())
                    }
                }
                .foregroundStyle(theme.text)
                .padding(.horizontal, 12).padding(.bottom, 6)
            } else {
                HStack(spacing: theme.emLength(0.3)) {
                    TGButton("GIF", primary: picker.gifs) { tab(0) }
                    TGButton(store.t("Stickers"), primary: !picker.custom && !picker.gifs) { tab(1) }
                    TGButton(store.t("Emoji"), primary: picker.custom) { tab(2) }
                }
            }
        }
    }

    private var field: some View {
        TextField("", text: $text, prompt: TGPrompt(store.t("Search packs, keywords or an emoji"), theme))
            .textInputAutocapitalization(.never)
            .autocorrectionDisabled()
            .submitLabel(.search)
            .focused($searching)
            .onChange(of: searching) { _, value in searchFocus?.wrappedValue = value }
            .font(modern ? theme.font(.body) : theme.ems(1))
            .foregroundStyle(theme.text)
            .tint(theme.text)
            .onChange(of: text) { _, value in picker.search(value) }
            .accessibilityLabel(store.t("Search packs, keywords or an emoji"))
    }

    private var grid: some View {
        // 5.1: each sticker is its own identity. Keyed by position, a new search or tab handed one cell's
        // animation and picture to another (wrong sticker for a moment) and `.id` then rebuilt every cell.
        let documents = TGStickerDoc.unique(picker.documents)
        let chosen = Set(reactTo.flatMap { conversation.message($0) }?.reactions.filter(\.chosen).map(\.value) ?? [])
        let gap: CGFloat = picker.gifs ? 2 : 6
        let minSide = side + (picker.gifs ? 0 : 6)
        return LazyVGrid(columns: [GridItem(.adaptive(minimum: minSide), spacing: gap)], spacing: gap) {
            ForEach(documents, id: \.self) { doc in
                TGStickerCell(store: store, doc: doc, side: side, use: { use(doc) },
                              hold: { pinned = false; previewing = doc },
                              packAction: doc.standard || choosing || picker.gifs ? nil : { pack(doc) }, gif: picker.gifs,
                              release: { if !pinned && previewing == doc { previewing = nil } })
                    .background(chosen.contains(doc.docID ?? doc.emoji) ? theme.strong.opacity(0.22) : .clear, in: Circle())
                    .accessibilityAddTraits(chosen.contains(doc.docID ?? doc.emoji) ? .isSelected : [])
            }
        }
    }

    var body: some View {
        Group {
            if docked {
                VStack(spacing: 2) {
                    browser
                    if !searching { tabs }
                }
                .background(theme.translucent && modern ? AnyShapeStyle(.regularMaterial) : theme.fill(theme.bar))
            } else if modern { modernBody } else { classicBody }
        }
        .overlay(alignment: .bottom) {
            if let doc = previewing {
                TGHeldStickerPreview(store: store, doc: doc, custom: picker.custom, modern: modern, pinned: $pinned,
                                     close: { previewing = nil }, use: { use(doc) },
                                     pack: doc.standard || choosing || picker.gifs ? nil : { pack(doc) })
                    .frame(height: docked && !pinned ? tgWindowHeight() : nil)
            }
        }
        .animation(theme.reduceMotion ? nil : .spring(response: 0.28, dampingFraction: 0.82), value: previewing)
        .task { await picker.start() }
        .onDisappear { picker.stop() }
    }

    private var classicBody: some View {
        TGSheet(title: choosing ? title : nil) {
            VStack(alignment: .leading, spacing: theme.emLength(0.4)) {
                field
                    .padding(.horizontal, theme.emLength(0.6))
                    .padding(.vertical, theme.emLength(0.45))
                    .background(theme.fill(theme.panel), in: theme.buttonShape)
                    .overlay(theme.buttonShape.stroke(theme.line, lineWidth: 1))
                if !picker.gifs {
                Menu {
                    let choices = picker.choices
                    ForEach(choices.indices, id: \.self) { index in
                        Button(choices[index].label(store)) { Task { await picker.choose(index) } }
                    }
                } label: {
                    HStack {
                        Text(picker.choices.indices.contains(picker.chosen) ? picker.choices[picker.chosen].label(store) : "")
                            .lineLimit(1)
                        Spacer()
                        Text("▾")
                    }
                    .font(theme.ems(0.95)).foregroundStyle(theme.text)
                    .padding(.horizontal, theme.emLength(0.6)).padding(.vertical, theme.emLength(0.35))
                    .overlay(theme.buttonShape.stroke(theme.line, lineWidth: 1))
                }
                .disabled(picker.choices.isEmpty)
                }
                // A line kept even when empty, so the grid does not move when a status comes and goes.
                Text(picker.status.isEmpty ? " " : picker.status).font(theme.ems(0.82)).foregroundStyle(theme.muted)
                ScrollView { grid }
                    .frame(height: tgWindowHeight() * 0.36)
                tabs
                if picker.more {
                    TGButton(store.t("More")) { Task { await picker.runSearch(page: true) } }
                }
                if picker.custom {
                    Text(store.t("Some emoji require Telegram Premium.")).font(theme.ems(0.82)).foregroundStyle(theme.muted)
                }
            }
            .padding(.horizontal, theme.emLength(0.4))
            TGSheetItem(store.t("Cancelar"), action: close).padding(.top, theme.emLength(0.3))
        }
    }

    private var browser: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: docked ? 7 : 12) {
                if !picker.choices.isEmpty {
                    ScrollView(.horizontal, showsIndicators: false) {
                        LazyHStack(spacing: 5) {
                            let choices = picker.choices
                            ForEach(choices.indices, id: \.self) { index in
                                let choice = choices[index]
                                let on = index == picker.chosen
                                Button { Task { await picker.choose(index) } } label: {
                                    Group {
                                        switch choice {
                                        case .favourites: Image(systemName: "star")
                                        case .recent, .recentEmoji: Image(systemName: "clock")
                                        case .results: Image(systemName: "magnifyingglass")
                                        case .reactions: Image(systemName: "hand.thumbsup")
                                        case .pack(let pack):
                                            if let id = picker.cover(pack) {
                                                TGStickerImage(store: store, id: id, emoji: "", side: 29, animated: false)
                                            } else { Text(String(pack.title.prefix(2))) }
                                        }
                                    }
                                    .font(modern ? theme.font(.subheadline, bold: on) : theme.ems(0.9, bold: on))
                                    .frame(width: 36, height: 36).foregroundStyle(theme.text)
                                    .background(theme.text.opacity(on ? 0.15 : 0), in: Circle())
                                }
                                .buttonStyle(.plain)
                                .accessibilityLabel(choice.label(store))
                                .accessibilityAddTraits(on ? .isSelected : [])
                            }
                        }
                    }
                }
                HStack(spacing: 8) {
                    Image(systemName: "magnifyingglass").foregroundStyle(theme.muted)
                    field
                    if text.isEmpty && !searching {
                        ForEach(["❤️", "👍", "😂", "😭", "😍"], id: \.self) { emoji in
                            Button(emoji) { text = emoji }.buttonStyle(.plain)
                        }
                    } else {
                        Button { text = ""; searching = false } label: { Image(systemName: "xmark.circle.fill") }
                            .accessibilityLabel(store.t("Cerrar"))
                    }
                }
                .padding(.horizontal, 12).padding(.vertical, 9)
                .background(theme.text.opacity(0.08), in: Capsule())
                if picker.choices.indices.contains(picker.chosen) {
                    Text(picker.choices[picker.chosen].label(store).uppercased())
                        .lineLimit(1).font(modern ? theme.font(.caption, bold: true) : theme.ems(0.8, bold: true)).foregroundStyle(theme.muted)
                }
                if !picker.status.isEmpty {
                    Text(picker.status).font(theme.font(.footnote)).foregroundStyle(theme.muted)
                }
                grid
                if picker.more {
                    Button(store.t("More")) { Task { await picker.runSearch(page: true) } }
                        .frame(maxWidth: .infinity).foregroundStyle(theme.controlStrong)
                }
                if picker.custom {
                    Text(store.t("Some emoji require Telegram Premium.")).font(theme.font(.footnote)).foregroundStyle(theme.muted)
                }
            }
            .padding(docked ? 8 : 16)
        }
        .scrollDismissesKeyboard(.immediately)
    }

    private var modernBody: some View {
        NavigationStack {
            browser
                .safeAreaInset(edge: .bottom) { tabs }
                .background(theme.fill(theme.background))
                .toolbar(choosing || conversation.editing != nil ? .visible : .hidden, for: .navigationBar)
                .navigationTitle(title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(store.t("Cancelar"), action: close).foregroundStyle(theme.controlStrong)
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
        .foregroundStyle(theme.text)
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
                                Button(store.t("Cerrar")) { then {} }.foregroundStyle(theme.controlStrong)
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
    let minimum: Double
    let tap: () -> Void
    let hold: (() -> Void)?
    @State private var held = false

    func body(content: Content) -> some View {
        content
            .onTapGesture { if held { held = false } else { tap() } }
            .simultaneousGesture(LongPressGesture(minimumDuration: minimum)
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
