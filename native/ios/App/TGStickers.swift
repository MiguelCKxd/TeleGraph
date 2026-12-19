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
    @Published public private(set) var choices: [TGStickerChoice] = []
    @Published public private(set) var chosen = 0
    @Published public private(set) var documents: [TGStickerDoc] = []
    @Published public private(set) var status: String
    /// «More»: the search has another page.
    @Published public private(set) var more = false
    @Published public private(set) var query = ""
    private var packs: [TGStickerPack] = []
    private var results: [TGStickerDoc] = []
    private var next: Int?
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
    public func show(custom: Bool) async {
        guard custom != self.custom else { return }
        timer?.cancel()
        self.custom = custom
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
            options(packs, searching: false)
            return await change()
        }
        version += 1
        let mine = version
        status = store.t("Cargando...")
        guard let found = try? await api.stickerSearch(query: .string(value), custom: .bool(custom),
                                                     offset: .number(Double(page ? next ?? 0 : 0))) else {
            if mine == version {
                more = page && next != nil
                status = store.t("Search failed.")
            }
            return
        }
        guard mine == version else { return }
        let docs = TGStickerDoc.list(found["documents"])
        if page { results.append(contentsOf: docs) } else { results = docs }
        next = found["next"]?.int.map(Int.init)
        if !page { options(TGStickerPack.list(found["packs"]), searching: true) }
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
    @State private var loaded: (url: URL, image: UIImage?)?

    var body: some View {
        let client = api ?? store.account.map { store.client.bound(to: $0) } ?? store.client
        let url = client.resource("/sticker", ["id": id])
        let still = loaded?.url == url ? loaded?.image : TGEmojiArt.cache.object(forKey: url as NSURL)
        TGStickerFrames(url: !animated || store.animationURL(id: id) == nil ? nil : url, size: side > 150 ? 256 : side > 56 ? 128 : 64) { frame in
            if let picture = frame ?? still {
                Image(uiImage: picture).resizable().scaledToFit()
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
    @State private var waiting: Task<Void, Never>?
    @State private var held = false

    private func press(_ down: Bool) {
        waiting?.cancel()
        guard down, let hold else { return }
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
                    TGStickerImage(store: store, id: id, emoji: doc.emoji, side: side)
                } else {
                    TGReactionEmoji(store: store, value: doc.emoji, font: .system(size: side * 0.7), side: side)
                        .frame(width: side, height: side)
                }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(TGStickerPressStyle(press: press))
        .onDisappear { waiting?.cancel() }
        .accessibilityLabel(doc.emoji)
        .accessibilityActions {
            if let action = packAction ?? hold { Button(store.t("View pack"), action: action) }
        }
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

    init(store: TGStore, conversation: TGConversation, custom: Bool, reactTo: Int64?, modern: Bool,
         then: @escaping (@escaping () -> Void) -> Void, pick: (@MainActor (String) -> Void)? = nil, pickTitle: String? = nil, reactionValues: [String]? = nil,
         pickEmoji: (@MainActor (String, String) -> Void)? = nil) {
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

    private var side: CGFloat { picker.custom ? 44 : 72 }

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

    private var title: String { pickTitle ?? store.t(picker.custom ? "Custom emoji" : "Stickers") }

    @ViewBuilder private var tabs: some View {
        // 4.3: while a message for later is edited only custom emoji go into its words (a sticker would be a new
        // message), as in Telegram.
        if !choosing, conversation.scheduledEditing == nil {
            if modern {
                Picker("", selection: Binding(get: { picker.custom }, set: { value in Task { await picker.show(custom: value) } })) {
                    Text(store.t("Custom emoji")).tag(true)
                    Text(store.t("Stickers")).tag(false)
                }
                .pickerStyle(.segmented)
            } else {
                HStack(spacing: theme.emLength(0.3)) {
                    TGButton(store.t("Custom emoji"), primary: picker.custom) { Task { await picker.show(custom: true) } }
                    TGButton(store.t("Stickers"), primary: !picker.custom) { Task { await picker.show(custom: false) } }
                }
            }
        }
    }

    private var field: some View {
        TextField("", text: $text, prompt: TGPrompt(store.t("Search packs, keywords or an emoji"), theme))
            .textInputAutocapitalization(.never)
            .autocorrectionDisabled()
            .submitLabel(.search)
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
        return LazyVGrid(columns: [GridItem(.adaptive(minimum: side + 8), spacing: 6)], spacing: 6) {
            ForEach(documents, id: \.self) { doc in
                TGStickerCell(store: store, doc: doc, side: side, use: { use(doc) },
                              hold: doc.standard || choosing ? nil : { previewing = doc },
                              packAction: doc.standard || choosing ? nil : { pack(doc) })
                    .background(chosen.contains(doc.docID ?? doc.emoji) ? theme.strong.opacity(0.22) : .clear, in: Circle())
                    .accessibilityAddTraits(chosen.contains(doc.docID ?? doc.emoji) ? .isSelected : [])
            }
        }
    }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        .presentationContentInteraction(.scrolls)
        .overlay { if let previewing, let id = previewing.docID { preview(previewing, id: id) } }
        .animation(theme.reduceMotion ? nil : .spring(response: 0.28, dampingFraction: 0.82), value: previewing)
        .task { await picker.start() }
        .onDisappear { picker.stop() }
    }

    /// 5.1: a held sticker, large: «Enviar» (or «Add» for an emoji) and «View pack»; a tap outside closes it. The
    /// hold went straight to the pack before, so a sticker could not be seen bigger before sending it.
    private func preview(_ doc: TGStickerDoc, id: String) -> some View {
        ZStack {
            Color.black.opacity(0.35).ignoresSafeArea()
                .onTapGesture { previewing = nil }
                .accessibilityAddTraits(.isButton)
                .accessibilityLabel(store.t("Cerrar"))
            VStack(spacing: 16) {
                TGStickerImage(store: store, id: id, emoji: doc.emoji, side: picker.custom ? 120 : 200)
                    .accessibilityLabel(doc.emoji)
                HStack(spacing: 12) {
                    Button(store.t(picker.custom ? "Add" : "Enviar")) {
                        previewing = nil
                        use(doc)
                    }
                    .buttonStyle(.borderedProminent).tint(modern ? theme.controlStrong : theme.strong)
                    Button(store.t("View pack")) {
                        previewing = nil
                        pack(doc)
                    }
                    .buttonStyle(.bordered).tint(modern ? theme.controlStrong : theme.text)
                }
                .font(modern ? theme.font(.body, bold: true) : theme.ems(1, bold: true))
            }
            .padding(20)
            .background(.regularMaterial, in: RoundedRectangle(cornerRadius: modern ? 24 : 6, style: .continuous))
            .transition(.scale(scale: 0.85).combined(with: .opacity))
            .accessibilityAction(.escape) { previewing = nil }
        }
    }

    private var classicBody: some View {
        TGSheet(title: choosing ? title : nil) {
            VStack(alignment: .leading, spacing: theme.emLength(0.4)) {
                tabs
                field
                    .padding(.horizontal, theme.emLength(0.6))
                    .padding(.vertical, theme.emLength(0.45))
                    .background(theme.fill(theme.panel), in: theme.buttonShape)
                    .overlay(theme.buttonShape.stroke(theme.line, lineWidth: 1))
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
                // A line kept even when empty, so the grid does not move when a status comes and goes.
                Text(picker.status.isEmpty ? " " : picker.status).font(theme.ems(0.82)).foregroundStyle(theme.muted)
                ScrollView { grid }
                    .frame(height: tgWindowHeight() * 0.36)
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

    private var modernBody: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    tabs
                    HStack(spacing: 8) {
                        Image(systemName: "magnifyingglass").foregroundStyle(theme.muted)
                        field
                    }
                    .padding(.horizontal, 12).padding(.vertical, 9)
                    .background(theme.text.opacity(0.08), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                    ScrollView(.horizontal, showsIndicators: false) {
                        LazyHStack(spacing: 8) {
                            let choices = picker.choices
                            ForEach(choices.indices, id: \.self) { index in
                                let choice = choices[index]
                                let on = index == picker.chosen
                                Button { Task { await picker.choose(index) } } label: {
                                    Text(choice.label(store)).font(theme.font(.subheadline, bold: on)).lineLimit(1)
                                        .foregroundStyle(on ? theme.background : theme.text)
                                        .padding(.horizontal, 12).padding(.vertical, 6)
                                        .background(on ? theme.strong : theme.text.opacity(0.08), in: Capsule())
                                }
                                .buttonStyle(.plain)
                                .accessibilityAddTraits(on ? .isSelected : [])
                            }
                        }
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
                .padding(16)
            }
            .background(theme.fill(theme.background))
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar"), action: close).foregroundStyle(theme.controlStrong)
                }
            }
        }
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
        .presentationCornerRadius(theme.modernSheetRadius)
    }
}

/// «View pack» (app.js packView): the pack a sticker or custom emoji belongs to; a tap sends the
/// sticker or puts the emoji in the text, and «Save pack» saves it.
@available(iOS 17.0, *)
struct TGPackSheet: View {
    @ObservedObject var store: TGStore
    /// 5.1: only its actions are used here: watching it redrew the open sheet on every chat event.
    let conversation: TGConversation
    let docID: String
    let custom: Bool
    let modern: Bool
    let then: (@escaping () -> Void) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var info: TGPackInfo?
    @State private var status = ""
    @State private var saving = false
    /// What saving said: the archived packs, or why it failed.
    @State private var notice: String?

    private var emoji: Bool { info?.pack.emoji ?? custom }
    private var side: CGFloat { emoji ? 44 : 72 }

    private func close() { then {} }

    private func use(_ doc: TGStickerDoc) {
        guard let id = doc.docID else { return }
        let conversation = conversation
        let close = theme.closePicker
        let choose: (@escaping () -> Void) -> Void = close ? then : { $0() }
        if emoji {
            choose { conversation.insertEmoji(doc.emoji, id: id, focus: close) }
        } else {
            choose { Task { await conversation.sendSticker(id) } }
        }
    }

    private func load() async {
        status = store.t("Cargando...")
        do {
            let found = try await conversation.packOf(docID)
            info = found
            // 5.1: without a count, which had no plural.
            status = found.pack.title + " · " + store.t(found.pack.emoji ? "Custom emoji" : "Stickers")
        } catch {
            status = store.failureText(error, or: "Pack unavailable.") ?? status
        }
    }

    private func save() {
        guard let pack = info?.pack, !saving else { return }
        saving = true
        notice = nil
        Task {
            do {
                let archived = try await conversation.installPack(pack.id)
                info?.installed = true
                if archived { notice = store.t("Telegram archived older packs to make room for this pack.") }
            } catch {
                notice = store.failureText(error) ?? notice
                TGHaptics.error()
            }
            saving = false
        }
    }

    private var grid: some View {
        let documents = TGStickerDoc.unique(info?.documents ?? [])
        return LazyVGrid(columns: [GridItem(.adaptive(minimum: side + 8), spacing: 6)], spacing: 6) {
            ForEach(documents, id: \.self) { doc in
                TGStickerCell(store: store, doc: doc, side: side, use: { use(doc) })
            }
        }
    }

    private var saveLabel: String { store.t(info?.installed == true ? "Pack saved" : "Save pack") }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        .presentationContentInteraction(.scrolls)
        .task { await load() }
    }

    private var classicBody: some View {
        TGSheet(title: store.t("View pack")) {
            VStack(alignment: .leading, spacing: theme.emLength(0.4)) {
                Text(status).font(theme.ems(0.82)).foregroundStyle(theme.muted)
                ScrollView { grid }
                    .frame(height: tgWindowHeight() * (info == nil ? 0.1 : 0.4))
                if info != nil {
                    TGButton(saveLabel, primary: true, action: save)
                        .disabled(info?.installed == true || saving)
                        .opacity(info?.installed == true ? 0.6 : 1)
                }
                if let notice { Text(notice).font(theme.ems(0.85)).foregroundStyle(theme.text) }
            }
            .padding(.horizontal, theme.emLength(0.4))
            TGSheetItem(store.t("Cancelar"), action: close).padding(.top, theme.emLength(0.3))
        }
    }

    private var modernBody: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    Text(status).font(theme.font(.footnote)).foregroundStyle(theme.muted)
                    grid
                    if let notice { Text(notice).font(theme.font(.subheadline)).foregroundStyle(theme.text) }
                }
                .padding(16)
            }
            .safeAreaInset(edge: .bottom) {
                if info != nil {
                    Button(action: save) {
                        Text(saveLabel).font(theme.font(.body, bold: true)).frame(maxWidth: .infinity).padding(.vertical, 12)
                            .foregroundStyle(theme.background)
                            .background(theme.strong.opacity(info?.installed == true ? 0.45 : 1),
                                        in: RoundedRectangle(cornerRadius: 14, style: .continuous))
                    }
                    .buttonStyle(.plain)
                    .disabled(info?.installed == true || saving)
                    .padding(.horizontal, 16).padding(.bottom, 8)
                }
            }
            .background(theme.fill(theme.background))
            .navigationTitle(info?.pack.title ?? store.t("View pack"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar"), action: close).foregroundStyle(theme.controlStrong)
                }
            }
        }
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
        .presentationCornerRadius(theme.modernSheetRadius)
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
