// 4.0 phase 3i: a message's formatting and links on iOS, as app.js formatText and linkify (bold, italic,
// underline, strikethrough, spoiler, monospace, links and quotes; web and mail addresses, @usernames and
// #hashtags in its plain text), the composer's formatting (applyFormat, refreshFormats, draftContents)
// and «Buscar en el chat» (searchInChat). As native/android/App/TGRichText.kt and TGRichTextViews.kt.
import SwiftUI
import UIKit

/// One piece of a text's formatting: UTF-16 [start, end), its style and its argument (a link's address).
public struct TGFormat: Hashable, Sendable {
    public var start: Int
    public var end: Int
    public var style: String
    public var argument = ""

    /// The core's `formats`: [[start, end, style, argument]], in UTF-16 as the web's strings.
    static func list(_ value: JSONValue?) -> [TGFormat] {
        value?.array?.compactMap { row in
            guard let start = row[0]?.int.map(Int.init), let end = row[1]?.int.map(Int.init), let style = row[2]?.string,
                  start >= 0, end > start, !style.isEmpty else { return nil }
            return TGFormat(start: start, end: end, style: style, argument: row[3]?.string ?? "")
        } ?? []
    }
}

/// Where a tap on a text's link goes: a web or mail address, a @username's chat, or a #hashtag's search.
public struct TGTextLink: Hashable, Sendable {
    public enum Kind: String, Sendable { case web, mail, mention, hashtag }
    public var kind: Kind
    public var target: String

    // Every alternative in LINK needs a slash, @, # or www. Check the UTF-8 bytes
    // before allocating UTF-16 ranges, attributed runs or a regex match list.
    static func mayContainLink(_ text: String) -> Bool {
        text.utf8.contains { $0 == 47 || $0 == 64 || $0 == 35 } ||
            (text.utf8.contains(46) && text.range(of: "www.", options: .caseInsensitive) != nil)
    }

    /// app.js LINK, with its \w spelled out: JavaScript's is ASCII.
    private static let w = "A-Za-z0-9_"
    static let pattern = try! NSRegularExpression(pattern:
        #"\b(?:https?://|t\.me/|telegram\.me/|tg://resolve\?|www\.)[^\s<>"]+[^\s<>".,;:!?)\]'»]"# +
        "|\\b[\(w).+-]+@[\(w)-]+(?:\\.[\(w)-]+)+" +
        "|(?<![\(w)@])@[A-Za-z][\(w)]{3,31}\\b" +
        "|(?<![\(w)#&])#[\\p{L}\\p{N}_]{1,64}", options: [.caseInsensitive])
    private static let mail = try! NSRegularExpression(pattern: "^[\(w).+-]+@[\(w)-]+(?:\\.[\(w)-]+)+$", options: [.caseInsensitive])
    private static let scheme = try! NSRegularExpression(pattern: "^[a-z][a-z0-9+.-]*:", options: [.caseInsensitive])

    /// The links in `text` (app.js linkify) and where each one is (UTF-16).
    static func find(_ text: String) -> [(range: Range<Int>, link: TGTextLink)] {
        guard mayContainLink(text) else { return [] }
        let ns = text as NSString
        return pattern.matches(in: text, range: NSRange(location: 0, length: ns.length)).compactMap { match in
            let value = ns.substring(with: match.range)
            let link: TGTextLink?
            if value.hasPrefix("@") {
                link = TGTextLink(kind: .mention, target: String(value.dropFirst()))
            } else if value.hasPrefix("#") {
                link = TGTextLink(kind: .hashtag, target: value)
            } else if mail.firstMatch(in: value, range: NSRange(location: 0, length: (value as NSString).length)) != nil {
                link = TGTextLink(kind: .mail, target: "mailto:" + value)
            } else {
                link = browserURL(value).map { TGTextLink(kind: .web, target: $0) }
            }
            guard let link else { return nil }
            return (match.range.location..<match.range.location + match.range.length, link)
        }
    }

    /// app.js messageBrowserUrl: an http(s) address with a host and no user or password (https:// when it
    /// has no scheme), or nil.
    static func browserURL(_ value: String) -> String? {
        if value.isEmpty || value.unicodeScalars.contains(where: { $0.properties.isWhitespace || $0.value < 0x20 || $0.value == 0x7f }) {
            return nil
        }
        let full = scheme.firstMatch(in: value, range: NSRange(location: 0, length: (value as NSString).length)) != nil
            ? value : "https://" + value
        guard let colon = full.firstIndex(of: ":") else { return nil }
        let name = full[..<colon].lowercased()
        if name == "tg", let parts = URLComponents(string: full), parts.host?.lowercased() == "resolve",
           parts.user == nil, parts.password == nil, parts.port == nil,
           parts.queryItems?.contains(where: { $0.name == "appname" || $0.name == "startapp" }) == true {
            return full
        }
        guard name == "http" || name == "https" else { return nil }
        let rest = full[full.index(after: colon)...]
        guard rest.hasPrefix("//") else { return nil }
        let authority = rest.dropFirst(2).prefix { !"/?#".contains($0) }
        if authority.contains("@") { return nil }
        let host: Substring
        if authority.hasPrefix("[") {
            host = authority.firstIndex(of: "]").map { authority[...$0] } ?? authority
        } else {
            host = authority.split(separator: ":", maxSplits: 1, omittingEmptySubsequences: false).first ?? ""
        }
        return host.isEmpty || host == "[]" ? nil : full
    }
}

/// A bare timestamp turns the selected words into a date link. Telegram's optional mask
/// replaces those words with the reader's local date. Keep the original text for editing.
struct TGFormattedDate: Hashable, Identifiable, Sendable {
    let date: Date
    let flags: Int
    var id: String { String(Int(date.timeIntervalSince1970)) + ":" + String(flags) }
    static var latest: Date { Date().addingTimeInterval(1098 * 86400) }

    init?(_ argument: String) {
        let parts = argument.split(separator: ":", omittingEmptySubsequences: false)
        guard (1...2).contains(parts.count), let seconds = Int32(parts[0]), seconds >= 0 else { return nil }
        let mask = parts.count == 2 ? Int(parts[1]) ?? -1 : 0
        guard (0...63).contains(mask), mask == 1 || mask & 1 == 0,
              mask & 6 != 6, mask & 24 != 24 else { return nil }
        date = Date(timeIntervalSince1970: TimeInterval(seconds))
        flags = mask
    }

    func display(_ locale: Locale, full: Bool = false) -> String? {
        if full { return date.formatted(Date.FormatStyle(date: .long, time: .shortened).locale(locale)) }
        let mode = flags
        if mode == 0 { return nil }
        if mode == 1 { return date.formatted(Date.RelativeFormatStyle().locale(locale)) }
        var pieces: [String] = []
        if mode & 32 != 0 { pieces.append(date.formatted(.dateTime.weekday(.wide).locale(locale))) }
        if mode & 6 != 0 {
            pieces.append(date.formatted(Date.FormatStyle(date: .omitted, time: mode & 2 != 0 ? .shortened : .standard).locale(locale)))
        }
        if mode & 24 != 0 {
            pieces.append(date.formatted(Date.FormatStyle(date: mode & 8 != 0 ? .numeric : .long, time: .omitted).locale(locale)))
        }
        return pieces.joined(separator: " ")
    }
}

/// A stretch of a text with one formatting (app.js formatText's parts); `link`: where a tap on it goes.
public struct TGTextRun: Hashable, Sendable {
    public var start: Int
    public var end: Int
    public var styles: Set<String> = []
    public var link: TGTextLink?
    var date: TGFormattedDate?
    public var spoiler: Bool { styles.contains("spoiler") }
}

/// A paragraph of a message: its own text, or a quote (Telegram's quotes are blocks; a collapsed one
/// opens with a tap).
public struct TGTextBlock: Hashable, Sendable {
    public var start: Int
    public var end: Int
    public var runs: [TGTextRun]
    public var quote = false
    public var collapsed = false
    /// 5.1: a code block (Telegram's «pre»), and its language when the sender gave one.
    public var code = false
    public var language: String?
    /// Nothing to draw but the words.
    public var plain: Bool { !quote && !code && runs.allSatisfy { $0.styles.isEmpty && $0.link == nil && $0.date == nil } }
}

public enum TGRichText {
    /// The styles drawn over the words; quotes cut the text into blocks instead.
    static let inline: Set<String> = ["bold", "italic", "underline", "strike", "spoiler", "code"]
    private static let quotes: Set<String> = ["quote", "collapsed_quote"]
    /// 5.1: what cuts the text into blocks: quotes and code blocks.
    private static let blockStyles: Set<String> = quotes.union(["pre"])

    /// `text` cut into its paragraphs and runs (UTF-16). No `formats` with «Texto ASCII»; no links when
    /// `links` is off (Settings › Advanced features).
    static func blocks(_ text: String, formats: [TGFormat], links: Bool) -> [TGTextBlock] {
        let units = Array(text.utf16)
        let length = units.count
        let spans = formats.map { TGFormat(start: min(max($0.start, 0), length), end: min(max($0.end, 0), length),
                                           style: $0.style, argument: $0.argument) }
            .filter { $0.end > $0.start }
        // The text underlying a formatted date is its fallback in older clients. It must not
        // create a clickable URL or split the displayed date if it happens to contain a link.
        let found = links ? TGTextLink.find(text).filter { item in
            !spans.contains { $0.style == "date" && item.range.overlaps($0.start..<$0.end) }
        } : []
        var blocks: [TGTextBlock] = []
        var previousQuote = false
        let newline = UInt16(UInt8(ascii: "\n"))
        func add(_ from: Int, _ to: Int, quote: TGFormat?, nextQuote: Bool) {
            var start = from, end = to
            // The line breaks around a quote belong to its block.
            if quote == nil, previousQuote, start < end, units[start] == newline { start += 1 }
            if nextQuote, start < end, units[end - 1] == newline { end -= 1 }
            if quote != nil, start < end, units[end - 1] == newline { end -= 1 }
            previousQuote = quote != nil
            guard start < end else { return }
            let code = quote?.style == "pre"
            blocks.append(TGTextBlock(start: start, end: end, runs: runs(start, end, spans, found, links && !code),
                                      quote: quote != nil && !code, collapsed: quote?.style == "collapsed_quote", code: code,
                                      language: code ? quote.map(\.argument).flatMap { $0.isEmpty ? nil : $0 } : nil))
        }
        var at = 0
        for quote in spans.filter({ blockStyles.contains($0.style) }).sorted(by: { $0.start < $1.start }) where quote.start >= at {
            add(at, quote.start, quote: nil, nextQuote: true)
            add(quote.start, quote.end, quote: quote, nextQuote: false)
            at = quote.end
        }
        add(at, length, quote: nil, nextQuote: false)
        return blocks
    }

    private static func runs(_ start: Int, _ end: Int, _ spans: [TGFormat], _ found: [(range: Range<Int>, link: TGTextLink)],
                             _ links: Bool) -> [TGTextRun] {
        var cuts: Set<Int> = [start, end]
        for span in spans where !quotes.contains(span.style) {
            if (start...end).contains(span.start) { cuts.insert(span.start) }
            if (start...end).contains(span.end) { cuts.insert(span.end) }
        }
        for item in found {
            if (start...end).contains(item.range.lowerBound) { cuts.insert(item.range.lowerBound) }
            if (start...end).contains(item.range.upperBound) { cuts.insert(item.range.upperBound) }
        }
        let points = cuts.sorted()
        return zip(points, points.dropFirst()).map { a, b in
            let covering = spans.filter { $0.start <= a && $0.end >= b }
            let styles = Set(covering.map(\.style)).intersection(inline)
            // A formatted link takes the words (its address may be gone: then they stay words).
            let link: TGTextLink?
            if !links {
                link = nil
            } else if let formatted = covering.first(where: { $0.style == "link" }) {
                link = TGTextLink.browserURL(formatted.argument).map { TGTextLink(kind: .web, target: $0) }
            } else {
                link = found.first { $0.range.lowerBound <= a && $0.range.upperBound >= b }?.link
            }
            let date = covering.first { $0.style == "date" && $0.start == a && $0.end == b }
                .flatMap { TGFormattedDate($0.argument) }
            return TGTextRun(start: a, end: b, styles: styles, link: link, date: date)
        }
    }
}

/// Formatting being written (app.js state.formats): UTF-16 [start, end) and the words it covers, so it
/// follows them as the rest of the text changes (refreshFormats).
public struct TGDraftFormat: Hashable, Sendable {
    public var start: Int
    public var end: Int
    public var style: String
    public var argument = ""
    public var text: String

    /// The composer's styles and their names (app.js FORMAT_BUTTONS), then «Clear formatting».
    static let styles: [(style: String, key: String)] = [
        ("quote", "Quote"), ("spoiler", "Spoiler"), ("bold", "Bold"), ("italic", "Italic"),
        ("code", "Mono"), ("link", "Link"), ("date", "Date"), ("strike", "Strikethrough"),
        ("underline", "Underline"), ("pre", "Code"), ("collapsed_quote", "Collapsed quote"), ("clear", "Clear formatting"),
    ]
    /// What a link's address may be (app.js applyFormat).
    static let address = try! NSRegularExpression(pattern: #"^(https?|tg)://\S+$"#, options: [.caseInsensitive])

    static func validAddress(_ value: String) -> Bool {
        address.firstMatch(in: value, range: NSRange(location: 0, length: (value as NSString).length)) != nil
    }

    private static func piece(_ text: String, _ start: Int, _ end: Int) -> String {
        let units = Array(text.utf16)
        return String(decoding: units[start..<end], as: UTF16.self)
    }

    /// `style` over `text`'s [start, end): it goes on, or comes off when that very span had it.
    static func applied(_ list: [TGDraftFormat], text: String, start: Int, end: Int, style: String, argument: String = "") -> [TGDraftFormat] {
        guard start >= 0, end <= text.utf16.count, start < end else { return list }
        if let same = list.firstIndex(where: { $0.start == start && $0.end == end && $0.style == style }) {
            var left = list
            if left[same].argument != argument {
                left[same].argument = argument
                return left
            }
            left.remove(at: same)
            return left
        }
        return list + [TGDraftFormat(start: start, end: end, style: style, argument: argument, text: piece(text, start, end))]
    }

    /// «Clear formatting»: all of it with nothing selected, else what touches [start, end).
    static func cleared(_ list: [TGDraftFormat], start: Int, end: Int) -> [TGDraftFormat] {
        start >= end ? [] : list.filter { $0.end <= start || $0.start >= end }
    }

    /// After an edit: each span stays on its words, or moves to their nearest copy, or goes.
    static func follow(_ list: [TGDraftFormat], text: String) -> [TGDraftFormat] {
        if list.isEmpty { return list }
        let units = Array(text.utf16)
        return list.compactMap { span in
            let words = Array(span.text.utf16)
            guard !words.isEmpty, words.count <= units.count else { return nil }
            if span.end <= units.count, span.start >= 0, Array(units[span.start..<span.start + words.count]) == words { return span }
            var best = -1
            for at in 0...(units.count - words.count) where units[at] == words[0] && Array(units[at..<at + words.count]) == words {
                if best < 0 || abs(at - span.start) < abs(best - span.start) { best = at }
            }
            guard best >= 0 else { return nil }
            var moved = span
            moved.start = best
            moved.end = best + words.count
            return moved
        }
    }

    /// For the core (send, send_files, draft): [[start, end, style, argument]] in code points.
    static func spans(_ list: [TGDraftFormat], in text: String) -> JSONValue {
        let units = Array(text.utf16)
        func points(_ at: Int) -> Int { String(decoding: units[..<at], as: UTF16.self).unicodeScalars.count }
        return .array(list.compactMap { span in
            let start = min(max(span.start, 0), units.count), end = min(max(span.end, 0), units.count)
            guard start < end else { return nil }
            return .array([.number(Double(points(start))), .number(Double(points(end))), .string(span.style), .string(span.argument)])
        })
    }

    /// A draft's `formats` (code points) over its `text`.
    static func list(_ value: JSONValue?, text: String) -> [TGDraftFormat] {
        let scalars = Array(text.unicodeScalars)
        func units(_ at: Int) -> Int { scalars[..<at].reduce(0) { $0 + $1.utf16.count } }
        return value?.array?.compactMap { row in
            guard let first = row[0]?.int.map(Int.init), let last = row[1]?.int.map(Int.init), let style = row[2]?.string,
                  first >= 0, last > first, last <= scalars.count, !style.isEmpty else { return nil }
            let start = units(first), end = units(last)
            return TGDraftFormat(start: start, end: end, style: style, argument: row[3]?.string ?? "", text: piece(text, start, end))
        } ?? []
    }
}

extension Array where Element == TGDraftFormat {
    /// What the composer's words look like.
    var formats: [TGFormat] { map { TGFormat(start: $0.start, end: $0.end, style: $0.style, argument: $0.argument) } }
}

// MARK: the views

/// The links of a text that stay in the app: tgas-link://mention?value=name, …/hashtag?value=#tag and
/// …/spoiler (caught before the system would open them).
private enum TGLinkScheme {
    static let scheme = "tgas-link"

    static func url(_ kind: String, _ value: String = "") -> URL? {
        var parts = URLComponents()
        parts.scheme = scheme
        parts.host = kind
        if !value.isEmpty { parts.queryItems = [URLQueryItem(name: "value", value: value)] }
        return parts.url
    }
}

/// A text cut into its blocks, kept for as long as the text, its formatting and the links setting stay the same:
/// animated custom emoji redraw the view many times a second, and only their pictures change.
@MainActor
final class TGParsedText {
    private var key: (text: String, formats: [TGFormat], links: Bool)?
    private(set) var blocks: [TGTextBlock] = []
    private(set) var units: [UInt16] = []

    func update(_ text: String, formats: [TGFormat], links: Bool) {
        if let key, key.links == links, key.formats == formats, key.text == text { return }
        key = (text, formats, links)
        blocks = TGRichText.blocks(text, formats: formats, links: links)
        units = Array(text.utf16)
    }
}

extension String {
    /// 5.1: the direction of the text's first letter (Hebrew, Arabic and the scripts written like them read from the
    /// right), or nil without letters. A message in another direction than the interface's is laid out in its own.
    var tgWritingDirection: LayoutDirection? {
        for scalar in unicodeScalars.prefix(400) {
            switch scalar.value {
            case 0x0590...0x08FF, 0xFB1D...0xFDFF, 0xFE70...0xFEFF, 0x10800...0x10FFF, 0x1E800...0x1EFFF:
                return .rightToLeft
            default:
                if scalar.properties.isAlphabetic { return .leftToRight }
            }
        }
        return nil
    }
}

/// 5.1: room kept at the end of a message's last line for its time and ticks, drawn over it by the bubble, as in
/// Telegram and WhatsApp (they had a line of their own under every message).
struct TGTrailingRoom: Equatable, Sendable {
    var words: String
    var font: Font

    var text: Text { Text(verbatim: words).font(font).foregroundColor(.clear) }
}

extension EnvironmentValues {
    @Entry var tgTrailingRoom: TGTrailingRoom? = nil
}

/// A message's text with its formatting, links and quotes. A tap on a hidden spoiler shows them all;
/// a collapsed quote opens with a tap. Without formatting or links it is the plain text.
@available(iOS 17.0, *)
struct TGRichTextView: View {
    /// 5.1: not observed: the toasts, the busy mark and the connection redrew every text on screen. What it reads of
    /// the store is taken when it is made (`look`), so a change of those still draws it again.
    let store: TGStore
    let conversation: TGConversation
    let text: String
    let formats: [TGFormat]
    let font: Font
    let ink: Color
    var linkColor: Color?
    var emoji: [TGDraftEmoji] = []
    var quoteStyle = TGPeerStyle()
    private let look: TGRowLook
    private let messageID: Int64?
    private let outgoing: Bool?
    private var wordsStyle: AnyShapeStyle {
        guard let outgoing else { return AnyShapeStyle(ink) }
        return theme.messageStyle(out: outgoing, ink: ink)
    }
    @State private var dateMenu: TGFormattedDate?

    init(store: TGStore, conversation: TGConversation, text: String, formats: [TGFormat], font: Font, ink: Color,
         linkColor: Color? = nil, emoji: [TGDraftEmoji] = [], quoteStyle: TGPeerStyle = TGPeerStyle(), messageID: Int64? = nil, outgoing: Bool? = nil) {
        self.store = store
        self.conversation = conversation
        self.text = text
        self.formats = formats
        self.font = font
        self.ink = ink
        self.linkColor = linkColor
        self.emoji = emoji
        self.quoteStyle = quoteStyle
        self.messageID = messageID
        self.outgoing = outgoing
        look = TGRowLook(store)
    }
    @State private var pictures: [String: UIImage] = [:]
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate
    @Environment(\.openURL) private var openURL
    @Environment(\.layoutDirection) private var direction
    @Environment(\.tgTrailingRoom) private var room
    /// 5.1 (C3-17): shown spoilers stay shown for the visit (the conversation keeps them): a row scrolled away and
    /// back hid them again.
    @State private var revealedHere = false
    private var revealed: Bool { revealedHere || conversation.revealedSpoilers.contains(spoilerKey) }
    private var spoilerKey: Int { text.hashValue }

    private func reveal(_ animation: Animation?) {
        conversation.revealedSpoilers.insert(spoilerKey)
        withAnimation(animation) { revealedHere = true }
    }
    @State private var opened: Set<Int> = []
    @State private var parsed = TGParsedText()

    var body: some View {
        // 5.1: a right-to-left message in a left-to-right interface (or the other way round) starts its lines at its
        // own side, as Telegram does (it was aligned as the interface).
        Group {
            if let messageID, formats.contains(where: { $0.style == "date" }) {
                content.popover(item: $dateMenu) { value in
                    TGMessageDateActions(store: store, conversation: conversation, messageID: messageID, value: value)
                        .presentationCompactAdaptation(.popover)
                }
            } else {
                content
            }
        }
        .modifier(TGAlignedText(placement: messageID != nil ? theme.presentation.placement(.message) : .auto, width: nil))
        .environment(\.layoutDirection, text.tgWritingDirection ?? direction)
    }

    @ViewBuilder private var content: some View {
        let _ = parsed.update(text, formats: store.asciiText ? [] : formats, links: store.textLinks)
        let blocks = parsed.blocks
        if theme.presentation.largeEmoji, !store.asciiText, formats.isEmpty, emoji.isEmpty, text.tgSingleEmoji {
            TGStickerFrames(url: store.animationURL(emoji: text), size: 128) { frame in
                if let frame {
                    Image(uiImage: frame).resizable().frame(width: 48, height: 48).accessibilityLabel(text)
                } else { Text(text).font(.system(size: 36)).frame(width: 48, height: 48) }
            }
        } else if (emoji.isEmpty || store.asciiText) && blocks.allSatisfy(\.plain) {
            if let room {
                (Text(text) + room.text).font(font).foregroundStyle(wordsStyle).tgMessageText(theme).accessibilityLabel(text)
            } else {
                Text(text).font(font).foregroundStyle(wordsStyle).tgMessageText(theme)
            }
        } else {
            VStack(alignment: .leading, spacing: 4) {
                ForEach(Array(blocks.enumerated()), id: \.offset) { index, block in
                    if block.quote {
                        let open = !block.collapsed || opened.contains(index)
                        TGPeerBlock(store: store, style: quoteStyle, fallback: linkColor ?? ink) { _ in
                            words(block).lineLimit(open ? nil : 3)
                                .frame(maxWidth: .infinity, alignment: .leading)
                        }
                            .contentShape(Rectangle())
                            .onTapGesture { if block.collapsed { if open { opened.remove(index) } else { opened.insert(index) } } }
                            .accessibilityHint(block.collapsed ? store.t("Collapsed quote") : "")
                    } else if block.code {
                        codeBlock(block)
                    } else {
                        words(block, last: index == blocks.count - 1)
                    }
                }
            }
            .environment(\.openURL, OpenURLAction { url in follow(url) })
            .tgEmojiImages(store, store.asciiText ? [] : emoji, $pictures, inText: true)
        }
    }

    @ViewBuilder
    private func words(_ block: TGTextBlock, last: Bool = false) -> some View {
        if block.runs.contains(where: { $0.date?.flags == 1 }) {
            TimelineView(.periodic(from: .now, by: 60)) { _ in rendered(block, last: last) }
        } else {
            rendered(block, last: last)
        }
    }

    @ViewBuilder private func rendered(_ block: TGTextBlock, last: Bool) -> some View {
        let room = last ? self.room : nil
        let shown = (inlineText(block) + (room?.text ?? Text(verbatim: ""))).font(font).foregroundStyle(wordsStyle)
            .tint(linkColor ?? ink).tgMessageText(theme)
        if !revealed, block.runs.contains(where: \.spoiler) {
            // Phase 4b: a screen reader says «[Spoiler]» for the hidden words, not each shade, and can show them.
            // 5.1: a tap on the text shows them (the hidden words are no longer a link of their own).
            shown
                // 5.1 (C3-17): alongside the text's links, so a link in the same paragraph still opens.
                .simultaneousGesture(TapGesture().onEnded { reveal(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) })
                .accessibilityLabel(spoken(block))
                .accessibilityAction(named: store.t("Spoiler")) { reveal(theme.spring) }
        } else if room != nil {
            shown.accessibilityLabel(spoken(block))
        } else {
            shown
        }
    }

    /// 5.1: a code block as Telegram draws it: monospaced on a faint panel, its language above, long lines scrolled
    /// sideways instead of wrapped, and a long press copies it whole.
    private func codeBlock(_ block: TGTextBlock) -> some View {
        let code = String(decoding: parsed.units[block.start..<block.end], as: UTF16.self)
        return VStack(alignment: .leading, spacing: 3) {
            HStack(alignment: .top, spacing: 4) {
                VStack(alignment: .leading, spacing: 3) {
                    if let language = block.language {
                        Text(verbatim: language).font(.caption.monospaced().bold()).foregroundStyle(linkColor ?? ink)
                    }
                    ScrollView(.horizontal, showsIndicators: false) {
                        Text(verbatim: code).font(.callout.monospaced()).foregroundStyle(wordsStyle).fixedSize()
                            .textSelection(.enabled)
                    }
                }
                if let messageID, conversation.message(messageID)?.protected == false {
                    Button {
                        guard conversation.message(messageID)?.protected == false else { return }
                        UIPasteboard.general.string = code
                        store.toast = store.t("Copiado.")
                    } label: {
                        Image(systemName: "doc.on.doc").font(.caption).frame(width: 32, height: 32)
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(store.t("Copy text"))
                }
            }
        }
        .padding(.horizontal, 8).padding(.vertical, 6)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(ink.opacity(0.08), in: RoundedRectangle(cornerRadius: theme.modern ? 8 : 2, style: .continuous))
        .environment(\.layoutDirection, .leftToRight)
        .accessibilityElement(children: .combine)
    }

    private func words(in run: TGTextRun) -> String {
        if let date = run.date, let display = date.display(store.language.isEmpty ? .current : Locale(identifier: store.language)) {
            return display
        }
        return String(decoding: parsed.units[run.start..<run.end], as: UTF16.self)
    }

    private func spoken(_ block: TGTextBlock) -> String {
        return block.runs.map { run in
            run.spoiler ? "[\(store.t("Spoiler"))]" : words(in: run)
        }.joined()
    }

    private func inlineText(_ block: TGTextBlock) -> Text {
        let units = parsed.units
        var whole = Text("")
        for run in block.runs {
            var piece = AttributedString(words(in: run))
            var intent: InlinePresentationIntent = []
            if run.styles.contains("bold") { intent.insert(.stronglyEmphasized) }
            if run.styles.contains("italic") { intent.insert(.emphasized) }
            if run.styles.contains("code") { intent.insert(.code) }
            if run.styles.contains("strike") { intent.insert(.strikethrough) }
            if !intent.isEmpty { piece.inlinePresentationIntent = intent }
            if run.spoiler && !revealed {
                // 5.1: hidden in place: the same words in the same type, drawn as a shade of their own size, so showing
                // them changes no line and the bubble keeps its size («▒» in their place were narrower or wider).
                // No link (a link's colour would show them): a tap on the text shows them (`words`).
                piece.swiftUI.foregroundColor = .clear
                piece.swiftUI.backgroundColor = ink.opacity(0.3)
            } else {
                if run.styles.contains("code") || run.spoiler { piece.swiftUI.backgroundColor = ink.opacity(0.1) }
                if let date = run.date {
                    if messageID != nil { piece.link = TGLinkScheme.url("date", date.id) }
                    piece.swiftUI.underlineStyle = .single
                    piece.swiftUI.foregroundColor = linkColor ?? ink
                } else if let link = run.link {
                    piece.link = url(link)
                    piece.swiftUI.underlineStyle = .single
                } else if run.styles.contains("underline") {
                    piece.swiftUI.underlineStyle = .single
                }
            }
            // Never replace a hidden spoiler. Split inside this run, preserving links and formatting.
            var start = run.start
            if run.date == nil && !store.asciiText && (revealed || !run.spoiler) {
                for item in emoji where item.at >= start && item.at + item.alt.utf16.count <= run.end {
                    guard let image = pictures[item.id] else { continue }
                    var before = piece
                    before.characters.replaceSubrange(before.startIndex..., with: String(decoding: units[start..<item.at], as: UTF16.self))
                    whole = whole + Text(before) + TGEmojiGlyph.text(image, id: item.id, alt: item.alt, em: theme.em)
                    start = item.at + item.alt.utf16.count
                }
            }
            if start > run.start {
                piece.characters.replaceSubrange(piece.startIndex..., with: String(decoding: units[start..<run.end], as: UTF16.self))
            }
            whole = whole + Text(piece)
        }
        return whole
    }

    private func url(_ link: TGTextLink) -> URL? {
        switch link.kind {
        case .web, .mail: return URL(string: link.target)
        case .mention: return TGLinkScheme.url("mention", link.target)
        case .hashtag: return TGLinkScheme.url("hashtag", link.target)
        }
    }

    private func follow(_ url: URL) -> OpenURLAction.Result {
        // Choosing messages: a tap chooses, it does not open.
        guard conversation.selection == nil else { return .handled }
        // 4.2: a chat folder link opens «Add folder» here instead of leaving for Telegram.
        if tgIsFolderLink(url) {
            store.folderLink = url.absoluteString
            return .handled
        }
        if store.openMiniApp(url, peer: conversation.peer) { return .handled }
        guard url.scheme == TGLinkScheme.scheme else {
            store.expectExternal()
            return .systemAction(url)
        }
        let value = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?.first { $0.name == "value" }?.value ?? ""
        switch url.host {
        case "date":
            if messageID != nil { dateMenu = TGFormattedDate(value) }
        case "spoiler":
            reveal(theme.spring)
        case "mention":
            Task { if let chat = await conversation.chatNamed(value) { navigate(.chat(chat)) } }
        case "hashtag":
            // 5.1.1: Telegram's search in the chat, or the sheet of 5.1 with «Búsqueda clásica en el chat».
            conversation.findInChat(value, classic: theme.presentation.classicChatSearch)
        default:
            break
        }
        return .handled
    }
}

/// What the composer's words look like while they have formatting (iOS's field draws plain text).
@available(iOS 17.0, *)
struct TGDraftNotice: View {
    let store: TGStore

    var body: some View {
        Label(store.t("Unsupported draft. Changes stay on this device."), systemImage: "icloud.slash")
            .font(.caption)
            .foregroundStyle(.secondary)
            .frame(maxWidth: .infinity, alignment: .leading)
            .fixedSize(horizontal: false, vertical: true)
            .accessibilityIdentifier("draft.localOnly")
    }
}

@available(iOS 17.0, *)
struct TGComposerPreview: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if conversation.unsupportedDraft && conversation.editing == nil { TGDraftNotice(store: store) }
        if !conversation.composerFormats.isEmpty, !store.asciiText {
            HStack(alignment: .top, spacing: 6) {
                Image(systemName: "textformat").font(.caption).foregroundStyle(theme.muted).accessibilityHidden(true)
                TGRichTextView(store: store, conversation: conversation, text: conversation.composerText,
                               formats: conversation.composerFormats.formats, font: modern ? theme.font(.subheadline) : theme.ems(0.85),
                               ink: theme.muted, linkColor: theme.strong, emoji: conversation.composerEmoji)
                    .lineLimit(3)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            .accessibilityElement(children: .combine)
            .accessibilityLabel(store.t("Formatting"))
        }
    }
}

/// Selection inside the message field. TextKit and Telegram entities use UTF-16 offsets.
struct TGComposerChoice: Equatable {
    var start = 0
    var end = 0
    var collapsed: Bool { start >= end }
}

extension TGPresentation {
    /// Only the focus of this composer matters, never the keyboard of a search field or sheet.
    func showsFormatBar(focused: Bool, hasText: Bool, selected: Bool) -> Bool {
        guard formatPosition != "menu" else { return false }
        switch formatVisibility {
        case "always": return true
        case "keyboard": return focused
        case "typing": return hasText
        default: return focused && hasText && selected
        }
    }
}

/// The system's selection menu and the optional toolbar must format the very same span.
/// A link continues in its own sheet. All other commands leave the caret after the selection.
@available(iOS 17.0, *)
@MainActor struct TGComposerFormatting {
    let store: TGStore
    let conversation: TGConversation
    let place: (Int) -> Void

    static let faces: [String: (classic: String, symbol: String)] = [
        "bold": ("B", "bold"), "italic": ("I", "italic"), "underline": ("U", "underline"), "strike": ("S", "strikethrough"),
        "spoiler": ("▒", "eye.slash"), "code": ("</>", "chevron.left.forwardslash.chevron.right"), "link": ("🔗", "link"),
        "date": ("📅", "calendar"), "pre": ("{}", "curlybraces"),
        "quote": ("❝", "text.quote"), "collapsed_quote": ("❝…", "text.append"), "clear": ("✕", "xmark"),
    ]

    func apply(_ style: String, to choice: TGComposerChoice?) {
        guard !store.asciiText else { return }
        let start = choice?.start ?? 0, end = choice?.end ?? 0
        TGHaptics.tap()
        guard start >= 0, end <= conversation.composerText.utf16.count, start < end || style == "clear" else {
            store.toast = store.t("Select the text to format first.")
            return
        }
        let exclusive = ["code", "pre", "date"]
        if style != "clear" {
            let conflict = conversation.composerFormats.contains { span in
                guard start < span.end && end > span.start else { return false }
                if start == span.start && end == span.end && style == span.style { return false }
                if exclusive.contains(style) || exclusive.contains(span.style) { return true }
                let quotes = ["quote", "collapsed_quote"]
                return quotes.contains(style) && quotes.contains(span.style) || style == "link" && span.style == "link" ||
                    !(start <= span.start && end >= span.end || span.start <= start && span.end >= end)
            }
            let overlapsEmoji = exclusive.contains(style) && conversation.composerEmoji.contains {
                start < $0.at + $0.alt.utf16.count && end > $0.at
            }
            guard !conflict && !overlapsEmoji else {
                store.toast = store.t("Remove overlapping formatting first.")
                return
            }
        }
        switch style {
        case "link": conversation.tool = .formatLink(start: start, end: end)
        case "date" where end - start > 127: store.toast = store.t("Select up to 127 characters for a date.")
        case "date": conversation.tool = .formatDate(start: start, end: end)
        default:
            if conversation.format(style, start: start, end: end, caret: false), start < end { place(end) }
        }
    }
}

@available(iOS 17.0, *)
struct TGFormatBar: View {
    @ObservedObject var store: TGStore
    let formatting: TGComposerFormatting
    let choice: TGComposerChoice?
    let modern: Bool
    let focused: Bool
    let hasText: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if !store.asciiText && theme.presentation.showsFormatBar(focused: focused, hasText: hasText,
                                                                  selected: choice?.collapsed == false) {
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: modern ? 6 : theme.emLength(0.3)) {
                    ForEach(TGDraftFormat.styles, id: \.style) { item in
                        let face = TGComposerFormatting.faces[item.style] ?? (item.style, "textformat")
                        if modern {
                            Button { formatting.apply(item.style, to: choice) } label: {
                                Image(systemName: face.symbol).font(.system(size: 15, weight: .semibold))
                                    .foregroundStyle(theme.textStyle).frame(width: 40, height: 34)
                                    .background(theme.text.opacity(0.08), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
                            }
                            .buttonStyle(.plain)
                            .accessibilityLabel(store.t(item.key))
                        } else {
                            TGButton(face.classic, label: store.t(item.key)) { formatting.apply(item.style, to: choice) }
                        }
                    }
                }
                .padding(.horizontal, modern ? 4 : 0)
            }
            // It fades by itself: the composer no longer animates as a whole as the field gains focus.
            .transition(.opacity.animation(theme.reduceMotion ? nil : .easeOut(duration: 0.18)))
        }
    }
}

/// Use a single native editor even before the first custom emoji. Switching text controls
/// mid-draft otherwise loses the selection, keyboard and undo stack.
@available(iOS 17.0, *)
struct TGComposerField: View {
    @Binding var text: String
    @Binding var choice: TGComposerChoice?
    @Binding var caret: Int?
    let prompt: Text
    let focus: Binding<Bool>
    let formatting: TGComposerFormatting
    let emoji: [TGDraftEmoji]
    /// Return sends on a Mac. Elsewhere it adds a line, and ⌘↩ sends on all platforms.
    var send: (() -> Void)?
    @Environment(\.tgTheme) private var theme
    @State private var pictures: [String: UIImage] = [:]

    var body: some View {
        let marks = formatting.store.asciiText ? [] : emoji
        TGEmojiField(text: $text, choice: $choice, caret: $caret, focus: focus, theme: theme,
                     emoji: marks, pictures: pictures, formatting: formatting, send: TGMac.running ? send : nil)
            .tgEmojiImages(formatting.store, marks, $pictures)
            .overlay(alignment: .leading) {
                if text.isEmpty {
                    prompt.lineLimit(1).tgTextAlignment(theme, .composer).allowsHitTesting(false).accessibilityHidden(true)
                }
            }
            .accessibilityLabel(prompt)
    }
}

/// Bare Return on a Mac, including Caps Lock and the keypad's Enter.
enum TGReturnKey {
    static func sends(_ flags: UIKeyModifierFlags) -> Bool {
        flags.subtracting([.alphaShift, .numericPad]).isEmpty
    }
}

/// «Buscar en el chat» (app.js searchInChat): words, a day, or both; the results go to their message.
@available(iOS 17.0, *)
struct TGChatSearchSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let query: String
    let modern: Bool
    /// Closes the sheet, then runs `work`.
    let then: (@escaping () -> Void) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var text = ""
    @State private var day: Date?
    @State private var found: [TGMessage] = []
    @State private var status = ""
    @State private var searching: Task<Void, Never>?
    @State private var asked = false
    @State private var choosing = false
    @FocusState private var focused: Bool

    private func close() { then {} }

    /// 5.1: `then` runs once the sheet has gone (its onDismiss), so the jump starts right there instead of after
    /// 650 ms of waiting. The composer takes the keyboard back as the sheet goes: it is let go now and once more on
    /// the next turn (in case it came back just after), so the message stays in view.
    private func go(_ message: TGMessage) {
        let conversation = conversation
        then {
            let resign = { UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil) }
            _ = resign()
            DispatchQueue.main.async { _ = resign() }
            Task { await conversation.jump(message.id) }
        }
    }

    private func search() {
        let words = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !words.isEmpty || day != nil else { return }
        status = store.t("Cargando...")
        // 5.1: only the latest search answers. A slower earlier one used to overwrite newer results.
        searching?.cancel()
        let asked = (words, day)
        searching = Task {
            do {
                let messages = try await conversation.search(words, day: day)
                guard !Task.isCancelled else { return }
                // 5.1: the words or the day changed meanwhile: «Cargando...» no longer stays there for good.
                guard asked.0 == text.trimmingCharacters(in: .whitespacesAndNewlines), asked.1 == day else {
                    if status == store.t("Cargando...") { status = "" }
                    return
                }
                // A day alone goes to its first message (app.js: the date's own message).
                if words.isEmpty, let first = messages.first {
                    go(first)
                    return
                }
                found = messages
                status = messages.isEmpty ? store.t("Sin resultados.") : ""
            } catch {
                guard !Task.isCancelled else { return }
                found = []
                status = store.failureText(error) ?? store.t("Sin conexion")
            }
        }
    }

    private func dayLabel(_ date: Date) -> String {
        let calendar = Calendar.current
        if calendar.isDateInToday(date) { return store.t("Hoy") }
        if calendar.isDateInYesterday(date) { return store.t("Ayer") }
        return date.formatted(Date.FormatStyle(date: .abbreviated, time: .omitted).locale(Locale(identifier: store.language.isEmpty ? "es" : store.language)))
    }

    private func line(_ message: TGMessage) -> String {
        let when = message.date.map { Date(timeIntervalSince1970: $0) }
            .map { $0.formatted(Date.FormatStyle(date: .numeric, time: .shortened)) } ?? message.time
        let who = message.out ? store.t("Tú") : message.sender
        return when + " " + (who.isEmpty ? "" : who + ": ") + message.quote(store)
    }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        .onAppear {
            guard !asked else { return }
            asked = true
            text = query
            if !query.isEmpty { search() } else { focused = true }
        }
        // 5.1 (C3-K22): a search still on its way when the sheet closes answers no one: a day's search fired its jump
        // later, when some other sheet closed.
        .onDisappear { searching?.cancel() }
    }

    private var field: some View {
        TextField("", text: $text, prompt: TGPrompt(store.t("Buscar en el chat"), theme))
            .focused($focused)
            .textInputAutocapitalization(.never)
            .autocorrectionDisabled()
            .submitLabel(.search)
            .onSubmit(search)
            .font(modern ? theme.font(.body) : theme.ems(1))
            .foregroundStyle(theme.textStyle)
            .tint(theme.text)
            .accessibilityLabel(store.t("Buscar en el chat"))
    }

    private func moveDay(_ by: Int) {
        let calendar = Calendar.current
        let start = calendar.startOfDay(for: day ?? Date())
        guard let next = calendar.date(byAdding: .day, value: day == nil ? 0 : by, to: start),
              next <= calendar.startOfDay(for: Date()) else { return }
        day = next
    }

    private var classicBody: some View {
        TGSheet(title: store.t("Buscar en el chat")) {
            VStack(alignment: .leading, spacing: theme.emLength(0.4)) {
                HStack(spacing: theme.emLength(0.3)) {
                    field
                        .padding(.horizontal, theme.emLength(0.6))
                        .padding(.vertical, theme.emLength(0.45))
                        .background(theme.fill(theme.panel), in: theme.buttonShape)
                        .overlay(theme.buttonShape.stroke(theme.line, lineWidth: 1))
                    TGButton(store.t("Buscar"), primary: true, action: search)
                }
                HStack(spacing: theme.emLength(0.3)) {
                    Text(store.t("Date") + ":").font(theme.ems(0.9)).foregroundStyle(theme.muted)
                    TGSymbolButton("‹", label: store.t("Previous page")) { moveDay(-1) }
                    Text(day.map(dayLabel) ?? "—").font(theme.ems(0.95, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                    TGSymbolButton("›", label: store.t("Next page")) { moveDay(1) }
                        .disabled(day == nil || Calendar.current.isDateInToday(day!))
                    if day != nil { TGSymbolButton("×", label: store.t("Quitar")) { day = nil } }
                }
                if !status.isEmpty { Text(status).font(theme.ems(0.85)).foregroundStyle(theme.muted) }
            }
            .padding(.horizontal, theme.emLength(0.4))
            .padding(.bottom, theme.emLength(0.3))
            if !found.isEmpty {
                ScrollView {
                    VStack(spacing: 0) {
                        ForEach(found) { message in TGSheetItem(line(message), label: TGInlineLabel(store: store, text: line(message), emoji: message.emoji)) { go(message) } }
                    }
                }
                .frame(maxHeight: tgWindowHeight() * 0.4)
            }
            TGSheetItem(store.t("Cancelar"), action: close)
        }
    }

    private var modernBody: some View {
        NavigationStack {
            List {
                Section {
                    HStack(spacing: 8) {
                        Image(systemName: "magnifyingglass").foregroundStyle(theme.muted)
                        field
                        if !text.isEmpty {
                            Button { text = "" } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(theme.muted) }
                                .buttonStyle(.plain).accessibilityLabel(store.t("Quitar"))
                        }
                    }
                    HStack {
                        Button {
                            choosing.toggle()
                        } label: {
                            Label(day.map(dayLabel) ?? store.t("Date"), systemImage: "calendar")
                                .font(theme.font(.subheadline)).foregroundStyle(day == nil ? theme.text : theme.background)
                                .padding(.horizontal, 12).padding(.vertical, 6)
                                .background(day == nil ? theme.text.opacity(0.08) : theme.strong, in: Capsule())
                        }
                        .buttonStyle(.plain)
                        if day != nil {
                            Button { day = nil } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(theme.muted) }
                                .buttonStyle(.plain).accessibilityLabel(store.t("Quitar"))
                        }
                    }
                    if choosing {
                        DatePicker(store.t("Date"), selection: Binding(get: { day ?? Date() }, set: { day = Calendar.current.startOfDay(for: $0) }),
                                   in: ...Date(), displayedComponents: .date)
                            .datePickerStyle(.graphical)
                            .tint(theme.strong)
                            .environment(\.locale, Locale(identifier: store.language.isEmpty ? "es" : store.language))
                        Button(store.t("Buscar")) {
                            if day == nil { day = Calendar.current.startOfDay(for: Date()) }
                            choosing = false
                            search()
                        }
                        .frame(maxWidth: .infinity).foregroundStyle(theme.controlStrongStyle)
                    }
                    if !status.isEmpty { Text(status).font(theme.font(.footnote)).foregroundStyle(theme.muted) }
                }
                .listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                if !found.isEmpty {
                    Section {
                        ForEach(found) { message in
                            Button { go(message) } label: {
                                VStack(alignment: .leading, spacing: 2) {
                                    HStack {
                                        Text(message.out ? store.t("Tú") : message.sender).font(theme.font(.subheadline, bold: true))
                                            .foregroundStyle(message.peerStyle.nameColor(dark: theme.dark, enabled: theme.presentation.peerColors) ?? theme.strong).lineLimit(1)
                                        Spacer()
                                        Text(message.date.map { Date(timeIntervalSince1970: $0).formatted(date: .numeric, time: .shortened) }
                                             ?? message.time)
                                            .font(theme.font(.caption)).foregroundStyle(theme.muted)
                                    }
                                    TGInlineLabel(store: store, text: message.quote(store), emoji: message.emoji).font(theme.font(.body)).foregroundStyle(theme.textStyle).lineLimit(2)
                                }
                            }
                        }
                    }
                    .listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                }
            }
            .scrollContentBackground(.hidden)
            .background(theme.fill(theme.background))
            .navigationTitle(store.t("Buscar en el chat"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar"), action: close).foregroundStyle(theme.controlStrongStyle)
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t("Buscar"), action: search).foregroundStyle(theme.controlStrongStyle)
                }
            }
        }
    }
}

/// The accent belongs to the quoted author for a reply, and to the sender for a quote or a link.
@available(iOS 17.0, *)
private struct TGPeerBlock<Content: View>: View {
    let store: TGStore
    let style: TGPeerStyle
    let fallback: Color
    var modern = true
    var panel = false
    @ViewBuilder var content: (Color) -> Content
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let colors = theme.presentation.peerColors ? style.nameColors(dark: theme.dark) : []
        let accent = colors.first ?? fallback
        content(accent)
            .padding(.leading, 10).padding(.trailing, 7).padding(.vertical, modern ? 4 : 3)
            .background {
                if panel { theme.panel }
                accent.opacity(0.10)
                if theme.presentation.peerColors, let icon = style.icon { TGPeerPattern(store: store, icon: icon, color: accent) }
            }
            .overlay(alignment: .leading) {
                TGPeerStripe(colors: colors.isEmpty ? [fallback] : colors).frame(width: 3)
            }
            .clipShape(RoundedRectangle(cornerRadius: modern ? 6 : 2, style: .continuous))
    }
}

@available(iOS 17.0, *)
struct TGReplyPreview: View {
    let store: TGStore
    let chat: TGChat
    let original: TGMessage?
    @Environment(\.tgNavigate) private var navigate
    let reply: TGMessage
    let modern: Bool
    let fallback: Color
    let quiet: Color
    let jump: (() -> Void)?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let original = reply.quotePeer.map { $0 == chat.id } == false ? nil : self.original
        let source = original?.authorStyle(in: chat) ?? TGPeerStyle()
        let style = store.peerPalette.apply(source.isEmpty ? reply.replyStyle : source)
        let name = original?.who(store, chat) ?? reply.replySender ?? "↩"
        let custom = !style.isEmpty
        let textColor = custom ? theme.text : quiet
        TGPeerBlock(store: store, style: style, fallback: custom ? theme.strong : fallback, modern: modern, panel: custom) { accent in
            if modern {
                VStack(alignment: .leading, spacing: 0) {
                    Text(name).font(theme.font(.footnote, bold: true)).foregroundStyle(accent).tgReadableLines()
                    if let original {
                        TGInlineLabel(store: store, text: reply.replyQuote ?? original.quote(store),
                                      emoji: quotedEmoji(original))
                            .font(theme.font(.footnote)).foregroundStyle(textColor).tgReadableLines()
                    } else if let line = reply.replyLine(store) {
                        // 5.1: an original that is not loaded still says what it was.
                        Text(line).font(theme.font(.footnote)).foregroundStyle(textColor).tgReadableLines()
                    }
                }
            } else {
                // 5.1: the words it quoted (Telegram's quote reply) first; an original that is not loaded still
                // says what it was.
                let line = reply.replyQuote ?? original?.quote(store) ?? reply.replyLine(store)
                TGInlineLabel(store: store, text: line ?? "", emoji: original.map(quotedEmoji) ?? [],
                              prefix: Text(name + (line == nil ? "" : ": ")).foregroundColor(accent))
                    .font(theme.ems(0.82)).foregroundStyle(textColor).tgReadableLines()
            }
        }
        .contentShape(Rectangle())
        .onTapGesture {
            if let peer = reply.quotePeer, peer != 0, peer != chat.id, let message = reply.replyTo, message > 0 {
                guard !store.locked, let owner = store.account else { return }
                let target = store.chats.chat(peer) ?? TGChat(id: peer, name: reply.replySender ?? "")
                navigate(.chat(target))
                Task {
                    guard !store.locked, store.account == owner else { return }
                    await store.conversation.jumpWhenOpen(peer, message)
                }
            } else { jump?() }
        }
        .accessibilityAddTraits(jump == nil ? [] : .isButton)
        .accessibilityHint(store.t("Go to message"))
    }

    private func quotedEmoji(_ original: TGMessage) -> [TGDraftEmoji] {
        guard let quote = reply.replyQuote else { return original.emoji }
        guard let offset = reply.quoteOffset, offset >= 0, offset <= original.body.utf16.count,
              quote.utf16.count <= original.body.utf16.count - offset else { return [] }
        let range = NSRange(location: offset, length: quote.utf16.count)
        guard (original.body as NSString).substring(with: range) == quote else { return [] }
        return original.emoji.compactMap { item in
            guard item.at >= offset, item.at <= NSMaxRange(range) - item.alt.utf16.count else { return nil }
            return TGDraftEmoji(id: item.id, alt: item.alt, at: item.at - offset)
        }
    }
}

/// The composer identifies the same author as the eventual reply. Editing keeps its neutral title.
@available(iOS 17.0, *)
struct TGReplyTarget: View {
    let store: TGStore
    let chat: TGChat
    let target: TGMessage
    let editing: Bool
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    @Environment(\.dynamicTypeSize) private var typeSize

    var body: some View {
        let style = editing ? TGPeerStyle() : store.peerPalette.apply(target.authorStyle(in: chat))
        let who = editing ? store.t("Editando mensaje") : target.who(store, chat)
        let photo = (editing || target.album != nil) && target.visual
        let quote = photo ? store.t(target.mediaLabel ?? "Foto") + " × 1" : target.quote(store)
        let emoji = photo ? [] : target.emoji
        TGPeerBlock(store: store, style: style, fallback: theme.strong, modern: modern) { accent in
          HStack(spacing: 8) {
            if photo {
                TGMediaPreview(store: store, peer: chat.id, message: target, side: 38, fill: theme.panel, ink: theme.text,
                               modern: modern, tile: CGSize(width: 38, height: 38), look: TGRowLook(store))
                    .clipShape(RoundedRectangle(cornerRadius: 5)).accessibilityHidden(true)
            }
            if modern {
                VStack(alignment: .leading, spacing: 0) {
                    Text(who).font(theme.font(.footnote, bold: true)).foregroundStyle(accent).tgReadableLines()
                    // 5.1: at most three lines at the accessibility sizes (the whole message filled the screen).
                    TGInlineLabel(store: store, text: quote, emoji: emoji)
                        .font(theme.font(.footnote)).foregroundStyle(theme.muted).lineLimit(typeSize.isAccessibilitySize ? 3 : 1)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
            } else {
                let what = editing ? who : store.t("Respondiendo a") + " " + who
                TGInlineLabel(store: store, text: quote, emoji: emoji, prefix: Text(what + ": ").foregroundColor(accent))
                    .font(theme.ems(0.82)).foregroundStyle(theme.muted).lineLimit(typeSize.isAccessibilitySize ? 3 : 1)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
          }
        }
    }
}

@available(iOS 17.0, *)
struct TGLinkPreviewCard: View {
    let store: TGStore
    let chat: TGChat
    let message: TGMessage
    let page: TGLinkPreview
    let author: TGPeerStyle
    let modern: Bool
    let fallback: Color
    let ink: Color
    @Environment(\.tgTheme) private var theme
    @Environment(\.openURL) private var openURL

    var body: some View {
        let custom = !author.isEmpty
        let textColor = custom ? theme.text : ink
        let pictured = page.photo && store.inlineMedia
        let url = store.client.resource("/media", ["peer": String(chat.id), "id": String(message.id), "thumb": "1"])
        // 5.1 (C3-M17): a square picture beside the words, small, as Telegram's; a wide one under them, in a box of
        // its own proportions from the start (the core's size), so nothing resizes when it comes.
        let side = pictured && (message.previewSize == "small" || (message.previewSize != "large" && page.sideThumbnail))
        TGPeerBlock(store: store, style: author, fallback: custom ? theme.strong : fallback, modern: modern, panel: custom) { accent in
            VStack(alignment: .leading, spacing: 2) {
                HStack(alignment: .top, spacing: 8) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(page.site).foregroundStyle(accent).lineLimit(1)
                        if !page.title.isEmpty { Text(page.title).foregroundStyle(textColor).lineLimit(2) }
                        if !page.summary.isEmpty {
                            Text(page.summary).font(modern ? theme.font(.footnote) : theme.ems(0.85))
                                .foregroundStyle(textColor).lineLimit(4)
                        }
                    }
                    .frame(maxWidth: side ? .infinity : nil, alignment: .leading)
                    if side {
                        TGCachedPicture(url: url) { image in
                            RoundedRectangle(cornerRadius: 6).fill(textColor.opacity(0.08))
                                .frame(width: 54, height: 54)
                                .overlay {
                                    if let image {
                                        Image(uiImage: image).resizable().scaledToFill().transition(.opacity)
                                    }
                                }
                                .clipShape(RoundedRectangle(cornerRadius: 6))
                                .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.15), value: image != nil)
                                .accessibilityHidden(true)
                        }
                    }
                }
                if pictured && !side {
                    TGLinkPicture(url: url, fill: textColor.opacity(0.08), known: page.ratio)
                }
            }
            .font(modern ? theme.font(.footnote, bold: true) : theme.ems(0.85, bold: true))
        }
        .contentShape(Rectangle())
        .onTapGesture {
            guard store.textLinks, store.conversation.selection == nil else { return }
            guard !store.openMiniApp(page.url, peer: chat.id) else { return }
            store.expectExternal()
            openURL(page.url)
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(store.textLinks ? .isLink : [])
    }
}

/// A link preview's picture. One read before is there in the first frame; otherwise its box is kept from the first
/// frame, with the picture's proportions when they are known and 16:9 (a link's usual picture) when not, so the card
/// never grows under the reader when it comes (5.1: one never seen had no box at all). The picture fills that box and
/// fades in (at once with Reduce Motion) instead of popping.
@available(iOS 17.0, *)
private struct TGLinkPicture: View {
    let url: URL
    let fill: Color
    /// 5.1 (C3-M17): the proportions the core gave, before the picture is read.
    var known: CGFloat?
    @Environment(\.tgTheme) private var theme
    /// The box's proportions, fixed when it first comes so a picture of other proportions does not resize the card.
    @State private var ratio: CGFloat?

    var body: some View {
        TGCachedPicture(url: url) { image in
            let box = ratio ?? known ?? image.map { $0.size.width / max($0.size.height, 1) } ?? TGThumbnails.ratio(url) ?? 16 / 9
            // 5.1: a picture of other proportions than its box (a square one seen for the first time in a 16:9 box) is
            // shown whole on the box's shade instead of losing its top and bottom (it cut faces off avatars); one close
            // to the box fills it.
            let own = image.map { $0.size.width / max($0.size.height, 1) }
            let close = own.map { abs($0 - min(4, max(0.5, box))) / max($0, 0.01) < 0.2 } ?? true
            RoundedRectangle(cornerRadius: 4).fill(image == nil || !close ? fill : .clear)
                .aspectRatio(min(4, max(0.5, box)), contentMode: .fit)
                .frame(maxWidth: 268, maxHeight: 160)
                .overlay {
                    if let image {
                        Image(uiImage: image).resizable().aspectRatio(contentMode: close ? .fill : .fit)
                            .transition(.opacity)
                    }
                }
                .clipShape(RoundedRectangle(cornerRadius: 4))
                .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.15), value: image != nil)
                .onAppear { if ratio == nil { ratio = box } }
                .accessibilityHidden(true)
        }
    }
}
