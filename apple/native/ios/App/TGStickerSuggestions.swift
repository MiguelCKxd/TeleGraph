import SwiftUI

/// Only a single emoji draft can send a sticker. A custom emoji replaces the
/// last grapheme at the caret and keeps the surrounding text and its entities.
@available(iOS 17.0, *)
struct TGStickerSuggestions: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let focused: Bool
    let text: String
    let choice: TGComposerChoice?
    @Binding var caret: Int?
    @State private var results: [Suggestion] = []
    @State private var loaded: Request?
    @State private var sending = false

    private struct Suggestion: Hashable {
        let doc: TGStickerDoc
        let custom: Bool
    }

    private struct Request: Equatable {
        let owner: String
        let peer: Int64
        let emoji: String
        let offset: Int
        let stickers: String
        let custom: Bool
    }

    private var request: Request? {
        guard focused, !text.isEmpty, let owner = store.account, let peer = conversation.peer,
              conversation.account == owner, !store.locked, choice?.collapsed != false else { return nil }
        let preferences = store.theme.presentation
        let offset = choice?.end ?? text.utf16.count
        guard offset > 0, offset <= text.utf16.count,
              let index = String.Index(text.utf16.index(text.utf16.startIndex, offsetBy: offset), within: text),
              let last = text[..<index].last,
              last.unicodeScalars.contains(where: { $0.properties.isEmojiPresentation || $0 == "\u{FE0F}" ||
                  ($0.properties.isEmoji && $0.value > 127) }) else { return nil }
        let emoji = String(last), start = offset - emoji.utf16.count
        guard !conversation.composerEmoji.contains(where: { $0.at == start }) else { return nil }
        let stickers = text == emoji && conversation.editing == nil ? preferences.stickerSuggestions : "none"
        guard preferences.suggestAnimatedEmoji || stickers != "none" else { return nil }
        return Request(owner: owner, peer: peer, emoji: emoji, offset: start,
                       stickers: stickers, custom: preferences.suggestAnimatedEmoji)
    }

    var body: some View {
        let current = request
        VStack(spacing: 0) {
            if let current, loaded == current && !results.isEmpty {
                ScrollView(.horizontal, showsIndicators: false) {
                    LazyHStack(spacing: 6) {
                        ForEach(results, id: \.self) { item in
                            if let id = item.doc.docID {
                                Button { choose(item, id: id, for: current) } label: {
                                    TGStickerImage(store: store, id: id, emoji: item.doc.emoji, side: item.custom ? 36 : 58)
                                        .frame(minWidth: 44, minHeight: 44)
                                }
                                .accessibilityLabel(store.t(item.custom ? "Custom emoji" : "Sticker") + " " + item.doc.emoji)
                                .disabled(sending)
                            }
                        }
                    }.padding(.horizontal, 10)
                }
                .frame(height: results.allSatisfy(\.custom) ? 48 : 64)
                .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 20))
                .padding(.horizontal, 8)
            }
        }
        .task(id: current) {
            loaded = nil
            guard let current else { results = []; return }
            do { try await Task.sleep(for: .milliseconds(260)) } catch { return }
            async let emoji = matches(current, custom: true)
            async let stickers = matches(current, custom: false)
            let rows = await emoji + stickers
            guard !Task.isCancelled, request == current else { return }
            results = rows
            loaded = current
        }
    }

    private func matches(_ query: Request, custom: Bool) async -> [Suggestion] {
        guard custom ? query.custom : query.stickers != "none" else { return [] }
        let result = try? await store.client.bound(to: query.owner).stickerSuggestions(
            account: .string(query.owner), emoji: .string(query.emoji), custom: .bool(custom),
            installed: .bool(!custom && query.stickers == "installed"))
        return TGStickerDoc.unique(TGStickerDoc.list(result)).prefix(custom ? 6 : 24)
            .map { Suggestion(doc: $0, custom: custom) }
    }

    private func choose(_ item: Suggestion, id: String, for source: Request) {
        guard request == source && !sending && conversation.composerText == text else { return }
        if item.custom {
            conversation.useSuggestedEmoji(source.emoji, id: id, at: source.offset)
            caret = source.offset + source.emoji.utf16.count
        } else {
            sending = true
            let revision = conversation.composerRevision
            Task {
                defer { sending = false }
                if await conversation.sendSticker(id), conversation.peer == source.peer, conversation.account == source.owner,
                   conversation.composerRevision == revision, conversation.composerText == source.emoji {
                    conversation.deleteLastCharacter()
                    caret = 0
                }
            }
        }
    }
}
