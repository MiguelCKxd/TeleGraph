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

    /// 5.1: each size of each emoji is drawn once. It was redrawn on every call, on the main thread.
    private static let scaled: NSCache<NSString, UIImage> = {
        let cache = NSCache<NSString, UIImage>()
        cache.totalCostLimit = 8 << 20
        return cache
    }()

    static func image(_ url: URL, side: CGFloat) async -> UIImage? {
        let key = "\(url.absoluteString)#\(Int(side * 10))" as NSString
        if let done = scaled.object(forKey: key) { return done }
        guard let source = await source(url) else { return nil }
        let size = CGSize(width: side, height: side)
        let drawn = UIGraphicsImageRenderer(size: size).image { _ in source.draw(in: CGRect(origin: .zero, size: size)) }
        let bytes = drawn.cgImage.map { $0.height * $0.bytesPerRow } ?? Int(side * side * 4)
        scaled.setObject(drawn, forKey: key, cost: bytes)
        return drawn
    }
}

/// The loops of one text's emoji, filled in as each one is decoded.
@available(iOS 17.0, *)
@MainActor
private final class TGEmojiLoops {
    var loops: [String: TGStickerMotion.Loop] = [:]
    var done = false
}

private struct TGEmojiRequest: Equatable {
    let urls: [String: URL]
    let stillIDs: Set<String>
    let side: CGFloat
}

@available(iOS 17.0, *)
extension View {
    @MainActor func tgEmojiImages(_ store: TGStore, _ emoji: [TGDraftEmoji], _ pictures: Binding<[String: UIImage]>,
                                  account: String? = nil, standard: [String: String] = [:], loadStills: Bool = true,
                                  inText: Bool = false, glyphSize: CGFloat? = nil) -> some View {
        let client = (account ?? store.account).map { store.client.bound(to: $0) } ?? store.client
        let side = glyphSize ?? store.theme.em * 1.12
        var urls: [String: URL] = [:]
        for item in emoji where urls[item.id] == nil { urls[item.id] = client.resource("/sticker", ["id": item.id]) }
        // Standard emoji have a Unicode fallback, not a document thumbnail.
        // QR owns its full-resolution still artwork for the exported poster.
        let stillIDs: Set<String> = loadStills ? Set(urls.keys) : []
        for (key, value) in standard where urls[key] == nil { urls[key] = client.resource("/sticker", ["emoji": value]) }
        return modifier(TGEmojiPictures(request: TGEmojiRequest(urls: urls, stillIDs: stillIDs, side: side),
                                        enabled: store.settings["animated_emoji"]?.bool != false && !store.locked,
                                        inText: inText, pictures: pictures))
    }
}

/// A single clock for all the glyphs in this label. Keep the UTF-16 text and
/// selections untouched and let the view's task stop when it leaves the screen.
/// 5.1: an inline emoji in a `Text`, tagged so the renderer below can find where it was laid out.
@available(iOS 18.0, *)
struct TGEmojiSlot: TextAttribute {
    let id: String
}

/// 5.1: draws the text as laid out, and each tagged emoji with its current frame. The text keeps the emoji's
/// still picture, so it is laid out once; a new frame only repaints. Before, every frame (up to 30 a second)
/// rebuilt and laid out the whole message, which made scrolling stutter and the animations themselves lag.
@available(iOS 18.0, *)
struct TGEmojiRenderer: TextRenderer {
    let frames: [String: UIImage]

    func draw(layout: Text.Layout, in context: inout GraphicsContext) {
        for line in layout {
            for run in line {
                if let slot = run[TGEmojiSlot.self], let frame = frames[slot.id] {
                    context.draw(Image(uiImage: frame), in: run.typographicBounds.rect)
                } else {
                    context.draw(run)
                }
            }
        }
    }
}

enum TGEmojiGlyph {
    /// An emoji picture inside a `Text`, findable by `TGEmojiRenderer` on iOS 18 and later.
    @MainActor static func text(_ image: UIImage, id: String, alt: String, em: CGFloat) -> Text {
        let glyph = Text(Image(uiImage: image)).accessibilityLabel(Text(alt)).baselineOffset(-em * 0.18)
        if #available(iOS 18.0, *) { return glyph.customAttribute(TGEmojiSlot(id: id)) }
        return glyph
    }
}

@available(iOS 17.0, *)
private struct TGEmojiPictures: ViewModifier {
    let request: TGEmojiRequest
    let enabled: Bool
    /// The pictures sit in `Text` (tagged with `TGEmojiGlyph`): from iOS 18 the frames are only repainted.
    let inText: Bool
    @Binding var pictures: [String: UIImage]
    @Environment(\.tgTheme) private var theme
    @Environment(\.scenePhase) private var phase
    @State private var frames: [String: UIImage] = [:]
    @State private var frameSource: TGEmojiRequest?

    private var repaints: Bool {
        if #available(iOS 18.0, *) { return inText }
        return false
    }

    private struct Key: Equatable {
        let request: TGEmojiRequest
        let play: Bool
    }

    /// 5.1: on iOS 17 a text's emoji stay still. There each frame had to rebuild and lay out the whole text (every
    /// message with an animated emoji, about 30 times a second, which made the chat stutter); from iOS 18 frames are
    /// only repainted. Pictures drawn outside a text (a caption being edited, the QR code) still move.
    private var moves: Bool {
        if #available(iOS 18.0, *) { return true }
        return !inText
    }

    func body(content: Content) -> some View {
        // 5.1: still in Low Power Mode too, and moving in an iPad window that is shown but not active, as stickers.
        // 5.1.1: on a Mac, in the window being used only (TGMac.plays).
        let key = Key(request: request, play: enabled && moves && !theme.reduceMotion && TGMac.plays(in: phase)
                      && !TGPowerSaving.shared.on)
        return Group {
            if #available(iOS 18.0, *), inText {
                content.textRenderer(TGEmojiRenderer(frames: key.play && frameSource == request ? frames : [:]))
            } else {
                content
            }
        }
        .onDisappear {
            frameSource = nil
            frames.removeAll()
        }
        .task(id: key) {
            guard !Task.isCancelled else { return }
            if !key.play || frameSource != request {
                if frameSource != nil { frameSource = nil }
                if !frames.isEmpty { frames.removeAll() }
            }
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
            // 5.1: the glyphs start moving as each loop comes, and a loop that did not come is asked for again a
            // few times. While a chat scrolls the decoder is at its busiest: a decode that timed out (or was dropped
            // with its page) left the emoji of every message that appeared meanwhile still for good.
            let found = TGEmojiLoops()
            let refill = Task { @MainActor in
                for attempt in 0..<5 {
                    let wanted = request.urls.filter { found.loops[$0.key] == nil && !TGStickerMotion.isStill($0.value) }
                    guard !wanted.isEmpty, !Task.isCancelled else { break }
                    if attempt > 0 { do { try await Task.sleep(for: .seconds(1.5 * Double(attempt))) } catch { break } }
                    let waiting = wanted.map { id, url in
                        Task { @MainActor in
                            if let loop = await TGStickerMotion.load(url, size: 64) { found.loops[id] = loop }
                        }
                    }
                    await withTaskCancellationHandler {
                        for task in waiting { await task.value }
                    } onCancel: {
                        for task in waiting { task.cancel() }
                    }
                }
                found.done = true
            }
            defer { refill.cancel() }
            while !Task.isCancelled {
                let loops = found.loops
                if loops.isEmpty {
                    if found.done { return }
                    do { try await Task.sleep(for: .milliseconds(100)) } catch { return }
                    continue
                }
                let step = max(0.033, loops.values.map { $0.duration / Double($0.images.count) }.min() ?? 0.06)
                let now = Date.timeIntervalSinceReferenceDate
                var changed = false
                for (id, loop) in loops {
                    guard let image = loop.frame(at: now).cgImage, ready[id]?.cgImage !== image else { continue }
                    changed = true
                    ready[id] = UIImage(cgImage: image, scale: CGFloat(image.width) / max(1, request.side), orientation: .up)
                }
                if changed {
                    if repaints {
                        // The laid-out text needs each picture once (its still); after that only frames change.
                        if pictures.keys.count < ready.keys.count || ready.keys.contains(where: { pictures[$0] == nil }) {
                            var stills = pictures
                            for (id, image) in ready where stills[id] == nil { stills[id] = image }
                            pictures = stills
                        }
                        if frameSource == nil { frameSource = request }
                        frames = ready
                    } else {
                        pictures = ready
                    }
                }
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
    /// Only message drafts have a format menu. The photo editor uses this view for captions too.
    var formatting: TGComposerFormatting?
    /// 5.1.1: on a Mac, what Return sends (TGComposerField); nil elsewhere, where Return adds a line.
    var send: (() -> Void)?

    final class Editor: UITextView {
        var images: [(range: NSRange, icon: UIImageView, id: String)] = []
        var send: (() -> Void)?
        private var sent: UIPress?

        /// 5.1.1: Return sends from a Mac's keyboard (⇧↩ and ⌥↩ add a line; a word being composed takes it first).
        override func pressesBegan(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
            if let send, markedTextRange == nil, presses.count == 1, let press = presses.first, let key = press.key,
               key.keyCode == .keyboardReturnOrEnter || key.keyCode == .keypadEnter, TGReturnKey.sends(key.modifierFlags) {
                sent = press
                send()
                return
            }
            super.pressesBegan(presses, with: event)
        }

        override func pressesEnded(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
            if let sent, presses.contains(sent) {
                self.sent = nil
                if presses.count == 1 { return }
                super.pressesEnded(presses.subtracting([sent]), with: event)
                return
            }
            super.pressesEnded(presses, with: event)
        }

        override func pressesCancelled(_ presses: Set<UIPress>, with event: UIPressesEvent?) {
            if let sent, presses.contains(sent) { self.sent = nil }
            super.pressesCancelled(presses, with: event)
        }
        var decoratedText: String?
        var decoratedEmoji: [TGDraftEmoji] = []
        var decoratedIDs: Set<String> = []
        var decoratedFont: UIFont?
        var decoratedAlignment = NSTextAlignment.natural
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

    @MainActor final class Coordinator: NSObject, UITextViewDelegate, UIGestureRecognizerDelegate, @MainActor UIEditMenuInteractionDelegate {
        var parent: TGEmojiField
        var updating = false
        private var selectionTask: Task<Void, Never>?
        private var menuRange: NSRange?
        private lazy var selectionMenu = UIEditMenuInteraction(delegate: self)
        init(_ parent: TGEmojiField) { self.parent = parent }
        func textViewDidChange(_ view: UITextView) {
            if !updating { parent.text = view.text }
        }
        func textViewDidChangeSelection(_ view: UITextView) {
            guard !updating, view.selectedRange.location != NSNotFound else { return }
            let choice = TGComposerChoice(start: view.selectedRange.location, end: NSMaxRange(view.selectedRange))
            selectionTask?.cancel()
            guard choice != parent.choice else { return }
            if !choice.collapsed, parent.formatting != nil, parent.theme.presentation.formatPosition == "below",
               parent.theme.presentation.formatVisibility == "selection", parent.choice?.collapsed != false {
                // A spell check or double tap can select a word before the third tap. Raising the
                // field by a toolbar height at that instant would put the next touch outside it.
                selectionTask = Task { [weak self, weak view] in
                    do { try await Task.sleep(for: .milliseconds(300)) } catch { return }
                    guard let self, let view, view.selectedRange.location == choice.start,
                          NSMaxRange(view.selectedRange) == choice.end else { return }
                    self.parent.choice = choice
                }
            } else {
                parent.choice = choice
            }
        }

        // TextKit selects a paragraph on the third tap. Let native gestures finish first, then
        // extend the selection to every paragraph. Single and double taps keep their native timing.
        @objc func selectDraft(_ tap: UITapGestureRecognizer) {
            guard let view = tap.view as? UITextView, view.markedTextRange == nil else { return }
            DispatchQueue.main.async { [weak view] in
                guard let view, view.isFirstResponder, view.markedTextRange == nil, view.hasText else { return }
                self.menuRange = nil
                view.selectAll(nil)
                self.ensureSelectionMenu(view)
            }
        }

        /// A tap on an underlined word can keep a spelling-only popup above the new selection.
        /// Let TextKit show the ordinary menu first. Request it explicitly only if missing.
        private func ensureSelectionMenu(_ view: UITextView) {
            let full = view.selectedRange
            guard full.location == 0, full.length == view.textStorage.length,
                  parent.formatting?.store.asciiText == false else { return }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) { [weak self, weak view] in
                guard let self, let view, view.isFirstResponder, view.markedTextRange == nil,
                      view.selectedRange == full, self.menuRange != full else { return }
                if self.selectionMenu.view == nil { view.addInteraction(self.selectionMenu) }
                let point = CGPoint(x: view.bounds.midX, y: view.bounds.minY)
                self.selectionMenu.presentEditMenu(with: UIEditMenuConfiguration(identifier: nil, sourcePoint: point))
            }
        }

        func editMenuInteraction(_ interaction: UIEditMenuInteraction, menuFor configuration: UIEditMenuConfiguration,
                                 suggestedActions: [UIMenuElement]) -> UIMenu? {
            guard let view = interaction.view as? UITextView else { return nil }
            return textView(view, editMenuForTextIn: view.selectedRange, suggestedActions: suggestedActions)
        }

        func gestureRecognizer(_ gestureRecognizer: UIGestureRecognizer,
                               shouldRecognizeSimultaneouslyWith otherGestureRecognizer: UIGestureRecognizer) -> Bool {
            true
        }

        @available(iOS 26.0, *)
        func textView(_ view: UITextView, editMenuForTextInRanges ranges: [NSValue],
                      suggestedActions: [UIMenuElement]) -> UIMenu? {
            guard ranges.count == 1, let range = ranges.first?.rangeValue else { return nil }
            return textView(view, editMenuForTextIn: range, suggestedActions: suggestedActions)
        }

        func textView(_ view: UITextView, editMenuForTextIn range: NSRange,
                      suggestedActions: [UIMenuElement]) -> UIMenu? {
            guard let formatting = parent.formatting, !formatting.store.asciiText,
                  view.markedTextRange == nil, range.location != NSNotFound, range.length > 0,
                  NSMaxRange(range) <= view.textStorage.length else { return nil }
            menuRange = range
            let selection = TGComposerChoice(start: range.location, end: NSMaxRange(range))
            let draft = view.text ?? ""
            let peer = formatting.conversation.peer, thread = formatting.conversation.threadRoot
            let commands = TGDraftFormat.styles.map { item in
                UIAction(title: formatting.store.t(item.key)) { [weak view] _ in
                    // UIKit can move first responder to the menu. Check the original draft and
                    // chat instead, including replacements from a cloud draft while it was open.
                    guard let view, view.window != nil, view.markedTextRange == nil,
                          formatting.conversation.peer == peer, formatting.conversation.threadRoot == thread,
                          view.text == draft, formatting.conversation.composerText == draft else { return }
                    formatting.apply(item.style, to: selection)
                }
            }
            // Keep Cut, Copy, Paste and the other system commands and extensions intact.
            let format = UIMenu(title: formatting.store.t("Format"), children: commands)
            var actions = suggestedActions
            let standard = actions.firstIndex { ($0 as? UIMenu)?.identifier == .standardEdit }
            actions.insert(format, at: standard.map { $0 + 1 } ?? min(1, actions.count))
            return UIMenu(children: actions)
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
        if formatting != nil {
            let triple = UITapGestureRecognizer(target: context.coordinator, action: #selector(Coordinator.selectDraft(_:)))
            triple.numberOfTapsRequired = 3
            triple.cancelsTouchesInView = false
            triple.delaysTouchesEnded = false
            triple.delegate = context.coordinator
            view.addGestureRecognizer(triple)
        }
        view.setContentCompressionResistancePriority(.defaultLow, for: .horizontal)
        return view
    }

    func updateUIView(_ view: Editor, context: Context) {
        let coordinator = context.coordinator
        coordinator.parent = self
        view.send = send
        view.isUserInteractionEnabled = context.environment.isEnabled
        guard view.markedTextRange == nil else { return }
        coordinator.updating = true
        defer { coordinator.updating = false }
        let color = UIColor(theme.text)
        let font = formatting == nil ? UIFont.systemFont(ofSize: theme.em) : theme.uiFont(1)
        view.tintColor = UIColor(theme.strong)
        let replacing = view.text != text
        if replacing {
            view.text = text
            view.selectedRange = NSRange(location: text.utf16.count, length: 0)
        }
        if let caret {
            view.selectedRange = NSRange(location: min(max(0, caret), text.utf16.count), length: 0)
        }
        if replacing || caret != nil {
            // Programmatic cursor moves skip the delegate while SwiftUI is applying this update.
            // Sync its actual position once, after the update, without overwriting a newer request.
            DispatchQueue.main.async { [weak view, weak coordinator] in
                guard let view, let coordinator, coordinator.parent.caret == caret else { return }
                if caret != nil { coordinator.parent.caret = nil }
                coordinator.textViewDidChangeSelection(view)
            }
        }
        let alignment = formatting != nil ? theme.presentation.placement(.composer).paragraph : .natural
        if emoji.isEmpty && view.decoratedEmoji.isEmpty {
            // TextKit already applies typing attributes. Rewriting the entire
            // storage for each keystroke also resets the IME's typing context.
            if view.font != font { view.font = font }
            if view.textColor != color { view.textColor = color }
            if view.textAlignment != alignment { view.textAlignment = alignment }
            view.decoratedAlignment = alignment
        } else if replacing || view.decoratedText != text || view.decoratedEmoji != emoji
            || view.decoratedIDs != Set(pictures.keys) || view.ink != color || view.decoratedFont != font || view.decoratedAlignment != alignment {
            view.decoratedText = text
            view.decoratedEmoji = emoji
            view.decoratedIDs = Set(pictures.keys)
            view.decoratedFont = font
            view.ink = color
            view.decoratedAlignment = alignment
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
        var attributes: [NSAttributedString.Key: Any] = [.foregroundColor: color, .font: font]
        if view.decoratedAlignment != .natural {
            let paragraph = NSMutableParagraphStyle()
            paragraph.alignment = view.decoratedAlignment
            attributes[.paragraphStyle] = paragraph
        }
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
        let lines = tgComposerLines(context.environment.verticalSizeClass, context.environment.dynamicTypeSize)
        return CGSize(width: width, height: min(height, ceil((uiView.font ?? theme.uiFont(1)).lineHeight * CGFloat(lines))))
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
    var glyphSize: CGFloat?
    var formats: [TGFormat] = []
    @Environment(\.tgTheme) private var theme
    @State private var pictures: [String: UIImage] = [:]
    @State private var expired: TGEmojiStatus?

    var body: some View {
        let badge = status.flatMap { value in
            value == expired || (value.until ?? .infinity) <= Date().timeIntervalSince1970 ? nil : value
        }
        if store.asciiText || (emoji.isEmpty && badge == nil && formats.isEmpty) {
            prefix + Text(text)
        } else if emoji.isEmpty && badge == nil {
            label()
        } else if let badge {
            // Keep the status in its own view even with custom emoji in the name.
            // Repainting a status frame must not re-layout or tint the name.
            HStack(alignment: .firstTextBaseline, spacing: theme.em * 0.25) {
                if emoji.isEmpty { prefix + Text(text) }
                else { label().tgEmojiImages(store, emoji, $pictures, account: account, inText: true, glyphSize: glyphSize) }
                TGStatusBadge(store: store, id: badge.id, account: account, status: true)
                    .id(badge.id)
            }
            .task(id: status) { await expire() }
        } else {
            label().tgEmojiImages(store, emoji, $pictures, account: account, inText: true, glyphSize: glyphSize)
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

    private func label() -> Text {
        let source = text as NSString
        var result = prefix
        var start = 0
        for item in emoji where !item.alt.isEmpty {
            var range = NSRange(location: item.at, length: item.alt.utf16.count)
            if item.at < start || NSMaxRange(range) > source.length || source.substring(with: range) != item.alt {
                range = source.range(of: item.alt, options: .literal, range: NSRange(location: start, length: source.length - start))
            }
            guard range.location != NSNotFound else { continue }
            result = result + segment(source, start, range.location)
            result = result + glyph(item.id, item.alt)
            start = NSMaxRange(range)
        }
        result = result + segment(source, start, source.length)
        return result
    }

    private func segment(_ source: NSString, _ start: Int, _ end: Int) -> Text {
        if formats.isEmpty { return Text(source.substring(with: NSRange(location: start, length: end-start))) }
        var bounds: Set<Int> = [start, end]
        for format in formats {
            for i in [format.start,format.end] where i > start && i < end { bounds.insert(i) }
        }
        var result = Text("")
        let cuts = bounds.sorted()
        for (a,b) in zip(cuts, cuts.dropFirst()) {
            var run = Text(verbatim: source.substring(with: NSRange(location: a, length: b-a)))
            for format in formats where format.start <= a && format.end >= b {
                switch format.style {
                case "bold": run = run.bold()
                case "italic", "quote", "collapsed_quote": run = run.italic()
                case "strike": run = run.strikethrough()
                case "underline": run = run.underline()
                case "pre", "code": run = run.monospaced()
                case "link": run = run.foregroundColor(theme.strong)
                default: break
                }
            }
            result = result + run
        }
        return result
    }

    private func glyph(_ id: String, _ alt: String) -> Text {
        guard let image = pictures[id] else { return Text(alt) }
        return TGEmojiGlyph.text(image, id: id, alt: alt, em: glyphSize ?? theme.em)
    }
}

/// Cache the Telegram document flag, never a rendered colour. Light/dark
/// and accent changes are therefore reflected immediately, including animations.
@available(iOS 17.0, *)
@MainActor enum TGStatusTint {
    static let cache: NSCache<NSString, NSNumber> = {
        let cache = NSCache<NSString, NSNumber>()
        cache.countLimit = 384
        return cache
    }()
    static var requests: [String: Task<Bool?, Never>] = [:]

    static func cached(owner: String, id: String) -> Bool? {
        cache.object(forKey: (owner + "|" + id) as NSString)?.boolValue
    }

    static func usesAccent(_ client: TGClient, owner: String, id: String) async -> Bool {
        let key = owner + "|" + id
        if let value = cached(owner: owner, id: id) { return value }
        if let existing = requests[key] { return await existing.value ?? false }
        let task = Task<Bool?, Never> {
            let item = try? await client.telegramPanel(account: .string(owner), page: "status_style", peer: 0,
                                                       args: ["document_id": .string(id)])
            return item?["tint"]?.bool
        }
        requests[key] = task
        let resolved = await task.value
        requests[key] = nil
        if let resolved { cache.setObject(NSNumber(value: resolved), forKey: key as NSString) }
        return resolved ?? false
    }
}

/// 5.0.1: an emoji status on its own: only this picture ticks, the name beside it is laid out once.
@available(iOS 17.0, *)
private struct TGStatusBadge: View {
    let store: TGStore
    let id: String
    var account: String?
    var status = false
    @State private var resolved: (key: String, accent: Bool)?
    @Environment(\.tgTheme) private var theme
    @State private var still: (key: String, image: UIImage)?

    var body: some View {
        let side = theme.em * 1.12
        let owner = store.locked ? nil : account ?? store.account
        let key = (owner ?? "") + "|" + id
        let client = owner.map { store.client.bound(to: $0) } ?? store.client
        // Never paint a template in its source colour while waiting for the
        // document flag. The cached flag is available on the very first frame.
        let tint = status ? (resolved?.key == key ? resolved?.accent
            : owner.flatMap { TGStatusTint.cached(owner: $0, id: id) }) : false
        let fallback = still?.key == key ? still?.image : nil
        TGStickerFrames(url: owner == nil ? nil : store.animationURL(id: id, client: client), size: 64) { frame in
            if let tint, let image = frame ?? fallback {
                let artwork = Image(uiImage: image).renderingMode(.original)
                    .resizable().interpolation(.high).scaledToFit()
                if tint {
                    // Mask the current accent, including gradients. A parent
                    // toolbar's foreground style must not recolour this image.
                    Rectangle().fill(theme.accentFill(theme.strong)).mask(artwork)
                } else {
                    artwork
                }
            } else {
                Color.clear
            }
        }
        .frame(width: side, height: side)
        .alignmentGuide(.firstTextBaseline) { [em = theme.em] in $0[.bottom] - em * 0.18 }
        .accessibilityHidden(true)
        .task(id: key) {
            guard status, let owner else { return }
            let flag = await TGStatusTint.usesAccent(client, owner: owner, id: id)
            guard !Task.isCancelled, !store.locked else { return }
            resolved = (key, flag)
        }
        .task(id: key) {
            guard owner != nil, let image = await TGEmojiArt.image(client.resource("/sticker", ["id": id]), side: side),
                  !Task.isCancelled, !store.locked else { return }
            still = (key, image)
        }
    }
}

/// 5.1 (C3-K14): how many lines the composer's field grows to: six, but three at the largest text sizes and two in a
/// landscape phone, where six lines with the keyboard up pushed the chat (and the header in Clásico) off the screen.
func tgComposerLines(_ height: UserInterfaceSizeClass?, _ size: DynamicTypeSize) -> Int {
    height == .compact ? 2 : size.isAccessibilitySize ? 3 : 6
}

/// The same limit on the system's field.
@available(iOS 17.0, *)
struct TGComposerLineLimit: ViewModifier {
    @Environment(\.verticalSizeClass) private var height
    @Environment(\.dynamicTypeSize) private var size

    func body(content: Content) -> some View {
        content.lineLimit(1...tgComposerLines(height, size))
    }
}

/// Third-party verification has its own document, independent of Telegram's check and the peer's status.
@available(iOS 17.0, *)
struct TGVerificationIcon: View {
    let store: TGStore
    let id: String

    var body: some View {
        TGStatusBadge(store: store, id: id)
            .accessibilityElement(children: .ignore)
            .accessibilityHidden(false)
            .accessibilityLabel(store.t("Third-party verification"))
    }
}
