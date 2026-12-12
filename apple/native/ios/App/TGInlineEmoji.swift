// Emoji use the same local, account-bound still images as the sticker picker.
import SwiftUI

@available(iOS 17.0, *)
@MainActor private enum TGEmojiArt {
    static let cache = NSCache<NSURL, UIImage>()

    static func image(_ url: URL, side: CGFloat) async -> UIImage? {
        let source: UIImage
        if let cached = cache.object(forKey: url as NSURL) {
            source = cached
        } else {
            guard let (data, _) = try? await URLSession.shared.data(from: url),
                  !Task.isCancelled, let decoded = UIImage(data: data) else { return nil }
            cache.countLimit = 160
            cache.setObject(decoded, forKey: url as NSURL)
            source = decoded
        }
        let size = CGSize(width: side, height: side)
        return UIGraphicsImageRenderer(size: size).image { _ in source.draw(in: CGRect(origin: .zero, size: size)) }
    }
}

@available(iOS 17.0, *)
extension View {
    @MainActor func tgEmojiImages(_ store: TGStore, _ emoji: [TGDraftEmoji], _ pictures: Binding<[String: UIImage]>) -> some View {
        let ids = Set(emoji.map(\.id))
        let side = store.theme.em * 1.12
        let urls = ids.map { store.client.resource("/sticker", ["id": $0]) }
        return task(id: urls.map(\.absoluteString).sorted() + [String(describing: side)]) {
            if ids.isEmpty && pictures.wrappedValue.isEmpty { return }
            pictures.wrappedValue = [:]
            for id in ids {
                let url = store.client.resource("/sticker", ["id": id])
                let image = await TGEmojiArt.image(url, side: side)
                guard !Task.isCancelled else { return }
                pictures.wrappedValue[id] = image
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
        var images: [(NSRange, UIImageView)] = []
        var decoratedText: String?
        var decoratedEmoji: [TGDraftEmoji] = []
        var decoratedPictures: [String: UIImage] = [:]
        var ink: UIColor?
        override func layoutSubviews() {
            super.layoutSubviews()
            for (range, image) in images {
                guard NSMaxRange(range) <= textStorage.length else { image.isHidden = true; continue }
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
        if view.text != text {
            view.text = text
            view.selectedRange = NSRange(location: text.utf16.count, length: 0)
        }
        if let caret {
            view.selectedRange = NSRange(location: min(caret, text.utf16.count), length: 0)
            DispatchQueue.main.async { self.caret = nil }
        }
        if view.decoratedText != text || view.decoratedEmoji != emoji || view.decoratedPictures != pictures
            || view.ink != color || view.font?.pointSize != font.pointSize {
            view.decoratedText = text
            view.decoratedEmoji = emoji
            view.decoratedPictures = pictures
            view.ink = color
            decorate(view, font: font, color: color)
        }
        if focus.wrappedValue && !view.isFirstResponder {
            DispatchQueue.main.async { if self.focus.wrappedValue { view.becomeFirstResponder() } }
        } else if !focus.wrappedValue && view.isFirstResponder { view.resignFirstResponder() }
    }

    private func decorate(_ view: Editor, font: UIFont, color: UIColor) {
        view.images.forEach { $0.1.removeFromSuperview() }
        view.images.removeAll()
        let attributes: [NSAttributedString.Key: Any] = [.foregroundColor: color, .font: font]
        view.textStorage.beginEditing()
        view.textStorage.setAttributes(attributes, range: NSRange(location: 0, length: view.textStorage.length))
        for item in emoji {
            let range = NSRange(location: item.at, length: item.alt.utf16.count)
            guard let image = pictures[item.id], NSMaxRange(range) <= view.textStorage.length,
                  (text as NSString).substring(with: range) == item.alt else { continue }
            view.textStorage.addAttribute(.foregroundColor, value: UIColor.clear, range: range)
            let icon = UIImageView(image: image)
            view.addSubview(icon)
            view.images.append((range, icon))
        }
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
