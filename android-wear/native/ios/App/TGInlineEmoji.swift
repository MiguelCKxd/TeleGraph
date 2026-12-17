// Emoji share the local, account-bound artwork and animation loops of the sticker picker.
import SwiftUI

@available(iOS 17.0, *)
@MainActor enum TGEmojiArt {
    static let cache: NSCache<NSURL, UIImage> = {
        let images = NSCache<NSURL, UIImage>()
        images.countLimit = 160
        images.totalCostLimit = 32 * 1024 * 1024
        return images
    }()

    // Several bubbles, reactions and the picker often need the same document in
    // one frame. Keep the request alive only while at least one view needs it.
    private struct Request {
        let task: Task<UIImage?, Never>
        var readers: Set<UUID> = []
    }
    private static var pending: [URL: Request] = [:]

    private static func release(_ url: URL, reader: UUID) {
        guard pending[url]?.readers.remove(reader) != nil, pending[url]?.readers.isEmpty == true else { return }
        pending.removeValue(forKey: url)?.task.cancel()
    }

    static func source(_ url: URL) async -> UIImage? {
        guard !Task.isCancelled else { return nil }
        if let cached = cache.object(forKey: url as NSURL) { return cached }
        let reader = UUID()
        if pending[url] == nil { pending[url] = Request(task: Task { await load(url) }) }
        pending[url]?.readers.insert(reader)
        guard let task = pending[url]?.task else { return nil }
        defer { release(url, reader: reader) }
        return await withTaskCancellationHandler {
            let image = await task.value
            return Task.isCancelled ? nil : image
        } onCancel: {
            Task { @MainActor in release(url, reader: reader) }
        }
    }

    private static func load(_ url: URL) async -> UIImage? {
        guard let (data, response) = try? await URLSession.shared.data(from: url),
              (response as? HTTPURLResponse)?.statusCode == 200,
              !Task.isCancelled, let decoded = UIImage(data: data) else { return nil }
        let ready = await decoded.byPreparingForDisplay() ?? decoded
        guard !Task.isCancelled else { return nil }
        let bytes = ready.cgImage.map { $0.height * $0.bytesPerRow } ?? 0
        cache.setObject(ready, forKey: url as NSURL, cost: bytes)
        return ready
    }

    static func image(_ url: URL, side: CGFloat) async -> UIImage? {
        guard let source = await source(url) else { return nil }
        let size = CGSize(width: side, height: side)
        return UIGraphicsImageRenderer(size: size).image { _ in source.draw(in: CGRect(origin: .zero, size: size)) }
    }
}

private struct TGEmojiRequest: Equatable {
    let urls: [String: URL]
    let stillIDs: Set<String>
    let side: CGFloat
}

@available(iOS 17.0, *)
extension View {
    @MainActor func tgEmojiImages(_ store: TGStore, _ emoji: [TGDraftEmoji], _ pictures: Binding<[String: UIImage]>,
                                  account: String? = nil, standard: [String: String] = [:], loadStills: Bool = true) -> some View {
        let client = (account ?? store.account).map { store.client.bound(to: $0) } ?? store.client
        let side = store.theme.em * 1.12
        var urls: [String: URL] = [:]
        for item in emoji where urls[item.id] == nil { urls[item.id] = client.resource("/sticker", ["id": item.id]) }
        // Standard emoji have a Unicode fallback, not a document thumbnail.
        // QR owns its full-resolution still artwork for the exported poster.
        let stillIDs: Set<String> = loadStills ? Set(urls.keys) : []
        for (key, value) in standard where urls[key] == nil { urls[key] = client.resource("/sticker", ["emoji": value]) }
        return modifier(TGEmojiPictures(request: TGEmojiRequest(urls: urls, stillIDs: stillIDs, side: side),
                                        enabled: store.settings["animated_emoji"]?.bool != false && !store.locked,
                                        pictures: pictures))
    }
}

/// A single clock for all the glyphs in this label. Keep the UTF-16 text and
/// selections untouched and let the view's task stop when it leaves the screen.
@available(iOS 17.0, *)
private struct TGEmojiPictures: ViewModifier {
    let request: TGEmojiRequest
    let enabled: Bool
    @Binding var pictures: [String: UIImage]
    @Environment(\.tgTheme) private var theme
    @Environment(\.scenePhase) private var phase

    private struct Key: Equatable {
        let request: TGEmojiRequest
        let play: Bool
    }

    func body(content: Content) -> some View {
        let key = Key(request: request, play: enabled && !theme.reduceMotion && phase == .active)
        return content.task(id: key) {
            if request.urls.isEmpty && pictures.isEmpty { return }
            var ready: [String: UIImage] = [:]
            for (id, url) in request.urls where request.stillIDs.contains(id) {
                ready[id] = await TGEmojiArt.image(url, side: request.side)
                guard !Task.isCancelled else { return }
            }
            if ready != pictures { pictures = ready }
            guard key.play else { return }
            // 5.0.1: every glyph's loop is asked for at once (one after another, a label with five emoji took
            // five decodes to start moving), and the clock follows the loops' own pace instead of 60 ms.
            var loops: [String: TGStickerMotion.Loop] = [:]
            let waiting = request.urls.mapValues { url in Task { await TGStickerMotion.load(url, size: 64) } }
            await withTaskCancellationHandler {
                for (id, task) in waiting { loops[id] = await task.value }
            } onCancel: {
                for task in waiting.values { task.cancel() }
            }
            guard !Task.isCancelled else { return }
            let step = max(0.033, loops.values.map { $0.duration / Double($0.images.count) }.min() ?? 0.06)
            while !loops.isEmpty && !Task.isCancelled {
                let now = Date.timeIntervalSinceReferenceDate
                var changed = false
                for (id, loop) in loops {
                    guard let image = loop.frame(at: now).cgImage, ready[id]?.cgImage !== image else { continue }
                    changed = true
                    ready[id] = UIImage(cgImage: image, scale: CGFloat(image.width) / max(1, request.side), orientation: .up)
                }
                if changed { pictures = ready }
                do { try await Task.sleep(for: .seconds(step)) } catch { return }
            }
        }
    }
}

/// Keep real characters in TextKit. Its selection, autocorrection, undo, copy and draft offsets
/// remain in UTF-16. Images move with the glyphs inside the scrolling text view.
@available(iOS 17.0, *)
struct TGEmojiField: UIViewRepresentable {
    @Binding var text: String
    @Binding var choice: TGComposerChoice?
    @Binding var caret: Int?
    let focus: Binding<Bool>
    let theme: TGTheme
    let emoji: [TGDraftEmoji]
    let pictures: [String: UIImage]

    final class Editor: UITextView {
        var images: [(range: NSRange, icon: UIImageView, id: String)] = []
        var decoratedText: String?
        var decoratedEmoji: [TGDraftEmoji] = []
        var decoratedIDs: Set<String> = []
        var decoratedSize: CGFloat?
        var ink: UIColor?
        override func layoutSubviews() {
            super.layoutSubviews()
            for (range, image, _) in images {
                guard NSMaxRange(range) <= textStorage.length else { image.isHidden = true; continue }
                image.isHidden = false
                let glyphs = layoutManager.glyphRange(forCharacterRange: range, actualCharacterRange: nil)
                let rect = layoutManager.boundingRect(forGlyphRange: glyphs, in: textContainer)
                let side = min(rect.width, rect.height)
                image.frame = CGRect(x: rect.midX - side / 2, y: rect.midY - side / 2, width: side, height: side)
            }
        }
    }

    final class Coordinator: NSObject, UITextViewDelegate {
        var parent: TGEmojiField
        var updating = false
        init(_ parent: TGEmojiField) { self.parent = parent }
        func textViewDidChange(_ view: UITextView) {
            if !updating { parent.text = view.text }
        }
        func textViewDidChangeSelection(_ view: UITextView) {
            if !updating {
                parent.choice = TGComposerChoice(start: view.selectedRange.location, end: NSMaxRange(view.selectedRange))
            }
        }
        func textViewDidBeginEditing(_ view: UITextView) { parent.focus.wrappedValue = true }
        func textViewDidEndEditing(_ view: UITextView) { parent.focus.wrappedValue = false }
    }

    func makeCoordinator() -> Coordinator { Coordinator(self) }

    func makeUIView(context: Context) -> Editor {
        let view = Editor(frame: .zero, textContainer: nil)
        view.backgroundColor = .clear
        view.textContainer.lineFragmentPadding = 0
        view.textContainerInset = .zero
        view.delegate = context.coordinator
        view.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        return view
    }

    func updateUIView(_ view: Editor, context: Context) {
        let coordinator = context.coordinator
        coordinator.parent = self
        guard view.markedTextRange == nil else { return }
        coordinator.updating = true
        defer { coordinator.updating = false }
        let color = UIColor(theme.text)
        let font = UIFont.systemFont(ofSize: theme.em)
        view.tintColor = UIColor(theme.strong)
        let replacing = view.text != text
        if replacing {
            view.text = text
            view.selectedRange = NSRange(location: text.utf16.count, length: 0)
        }
        if let caret {
            view.selectedRange = NSRange(location: min(caret, text.utf16.count), length: 0)
            DispatchQueue.main.async { self.caret = nil }
        }
        if emoji.isEmpty && view.decoratedEmoji.isEmpty {
            // TextKit already applies typing attributes. Rewriting the entire
            // storage for each keystroke also resets the IME's typing context.
            if view.font != font { view.font = font }
            if view.textColor != color { view.textColor = color }
        } else if replacing || view.decoratedText != text || view.decoratedEmoji != emoji
            || view.decoratedIDs != Set(pictures.keys) || view.ink != color || view.decoratedSize != font.pointSize {
            view.decoratedText = text
            view.decoratedEmoji = emoji
            view.decoratedIDs = Set(pictures.keys)
            view.decoratedSize = font.pointSize
            view.ink = color
            decorate(view, font: font, color: color)
        } else {
            // A new frame changes only the overlaid pixels. Rewriting the
            // attributed string here would invalidate TextKit while typing.
            for (_, icon, id) in view.images {
                if let image = pictures[id], icon.image !== image { icon.image = image }
            }
        }
        if focus.wrappedValue && !view.isFirstResponder {
            DispatchQueue.main.async { if self.focus.wrappedValue { view.becomeFirstResponder() } }
        } else if !focus.wrappedValue && view.isFirstResponder { view.resignFirstResponder() }
    }

    private func decorate(_ view: Editor, font: UIFont, color: UIColor) {
        var used = 0
        let attributes: [NSAttributedString.Key: Any] = [.foregroundColor: color, .font: font]
        view.textStorage.beginEditing()
        view.textStorage.setAttributes(attributes, range: NSRange(location: 0, length: view.textStorage.length))
        for item in emoji {
            let range = NSRange(location: item.at, length: item.alt.utf16.count)
            guard let image = pictures[item.id], NSMaxRange(range) <= view.textStorage.length,
                  (text as NSString).substring(with: range) == item.alt else { continue }
            view.textStorage.addAttribute(.foregroundColor, value: UIColor.clear, range: range)
            if used < view.images.count {
                view.images[used].range = range
                view.images[used].id = item.id
                view.images[used].icon.image = image
            } else {
                let icon = UIImageView(image: image)
                view.addSubview(icon)
                view.images.append((range, icon, item.id))
            }
            used += 1
        }
        while view.images.count > used { view.images.removeLast().icon.removeFromSuperview() }
        view.textStorage.endEditing()
        view.typingAttributes = attributes
        view.setNeedsLayout()
    }

    func sizeThatFits(_ proposal: ProposedViewSize, uiView: Editor, context: Context) -> CGSize? {
        guard let width = proposal.width, width > 0 else { return nil }
        let height = uiView.sizeThatFits(CGSize(width: width, height: .greatestFiniteMagnitude)).height
        return CGSize(width: width, height: min(height, ceil(UIFont.systemFont(ofSize: theme.em).lineHeight * 6)))
    }
}

/// A compact label keeps wrapping, ellipsis and accessibility text in the parent row.
/// Quotes may have a prefix or folded whitespace, so re-locate only displaced spans.
@available(iOS 17.0, *)
struct TGInlineLabel: View {
    let store: TGStore
    let text: String
    var emoji: [TGDraftEmoji] = []
    var status: TGEmojiStatus?
    var prefix = Text("")
    var account: String?
    @Environment(\.tgTheme) private var theme
    @State private var pictures: [String: UIImage] = [:]
    @State private var expired: TGEmojiStatus?

    var body: some View {
        let badge = status.flatMap { value in
            value == expired || (value.until ?? .infinity) <= Date().timeIntervalSince1970 ? nil : value
        }
        let items = emoji + (badge.map { [TGDraftEmoji(id: $0.id, alt: "★", at: text.utf16.count)] } ?? [])
        if items.isEmpty || store.asciiText {
            prefix + Text(text)
        } else if emoji.isEmpty, let badge {
            // 5.0.1: a name whose only picture is the status draws it beside the text: inside it, every frame of
            // the animation laid the whole name out again (a list of such rows, ~24 times a second each).
            HStack(alignment: .firstTextBaseline, spacing: theme.em * 0.25) {
                prefix + Text(text)
                TGStatusBadge(store: store, id: badge.id, account: account)
            }
            .task(id: status) { await expire() }
        } else {
            label(badge)
                .tgEmojiImages(store, items, $pictures, account: account)
                .task(id: status) { await expire() }
        }
    }

    private func expire() async {
        guard let status, let until = status.until else { return }
        while until > Date().timeIntervalSince1970 {
            do { try await Task.sleep(for: .seconds(min(86400, until - Date().timeIntervalSince1970))) }
            catch { return }
        }
        expired = status
    }

    private func label(_ badge: TGEmojiStatus?) -> Text {
        let source = text as NSString
        var result = prefix
        var start = 0
        for item in emoji where !item.alt.isEmpty {
            var range = NSRange(location: item.at, length: item.alt.utf16.count)
            if item.at < start || NSMaxRange(range) > source.length || source.substring(with: range) != item.alt {
                range = source.range(of: item.alt, options: .literal, range: NSRange(location: start, length: source.length - start))
            }
            guard range.location != NSNotFound else { continue }
            result = result + Text(source.substring(with: NSRange(location: start, length: range.location - start)))
            result = result + glyph(item.id, item.alt)
            start = NSMaxRange(range)
        }
        result = result + Text(source.substring(from: start))
        if let badge { result = result + Text(" ") + glyph(badge.id, "★") }
        return result
    }

    private func glyph(_ id: String, _ alt: String) -> Text {
        guard let image = pictures[id] else { return Text(alt) }
        return Text(Image(uiImage: image)).accessibilityLabel(Text(alt)).baselineOffset(-theme.em * 0.18)
    }
}

/// 5.0.1: an emoji status on its own: only this picture ticks, the name beside it is laid out once.
@available(iOS 17.0, *)
private struct TGStatusBadge: View {
    let store: TGStore
    let id: String
    var account: String?
    @Environment(\.tgTheme) private var theme
    @State private var still: UIImage?

    var body: some View {
        let side = theme.em * 1.12
        let client = (account ?? store.account).map { store.client.bound(to: $0) } ?? store.client
        TGStickerFrames(url: store.animationURL(id: id, client: client), size: 64) { frame in
            if let image = frame ?? still {
                Image(uiImage: image).resizable().interpolation(.high).scaledToFit()
            } else {
                Color.clear
            }
        }
        .frame(width: side, height: side)
        .alignmentGuide(.firstTextBaseline) { $0[.bottom] - theme.em * 0.18 }
        .accessibilityHidden(true)
        .task(id: "\(id)|\(account ?? "")") {
            still = await TGEmojiArt.image(client.resource("/sticker", ["id": id]), side: side)
        }
    }
}
