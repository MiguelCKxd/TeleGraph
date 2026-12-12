// 4.0 phase 3g: what a message's menu and the outbox raise over the native chat on iOS, as app.js:
// «Select text» (selectTextSheet), «Translation» (chooseLanguage, resultSheet), «Summarize with Telegram
// AI» and «Transcribe audio» (resultSheet), «Denunciar mensaje» (reportMessage), «Reactions»
// (reactionPicker) and «Editar» for a message still in the outbox (editPending). Phase 3h adds the
// sticker picker and «View pack» (TGStickers.swift) and the custom emoji reactions.
// As native/android/App/TGMessageTools.kt.
import SwiftUI
import UIKit

/// One reason Telegram offers to report a message: its words and the option it stands for (hex).
public struct TGReportReason: Hashable, Sendable {
    public var text: String
    public var option: String
}

/// A sheet raised over the chat by a message's menu or by the outbox.
public enum TGMessageTool: Identifiable, Hashable, Sendable {
    case selectText(String)
    case languages(TGMessage)
    case result(title: String, text: String)
    case reportReasons(id: Int64, title: String, reasons: [TGReportReason])
    case reportComment(id: Int64, option: String, optional: Bool)
    case reactions(id: Int64, values: [String], custom: [String])
    case editPending(TGPending)
    /// Phase 3h: the composer's picker (or, with `reactTo`, a custom emoji to react with) and «View pack».
    case stickers(custom: Bool, reactTo: Int64?)
    case pack(id: String, custom: Bool)
    /// Phase 3i: «Buscar en el chat» (a #hashtag's words), and the address of a link over the composer's words.
    case search(String)
    case formatLink(start: Int, end: Int)
    /// Phase 3l: the language «Traducción automática (Premium)» translates the chat into.
    case chatLanguages

    public var id: Self { self }

    /// The languages Telegram translates to (app.js TRANSLATE_LANGS), each in its own words.
    static let languages: [(code: String, name: String)] = [
        ("es", "Español"), ("en", "English"), ("ca", "Català"), ("gl", "Galego"), ("eu", "Euskara"), ("pt", "Português"),
        ("fr", "Français"), ("de", "Deutsch"), ("it", "Italiano"), ("nl", "Nederlands"), ("pl", "Polski"), ("ru", "Русский"),
        ("uk", "Українська"), ("ro", "Română"), ("el", "Ελληνικά"), ("tr", "Türkçe"), ("ar", "العربية"), ("he", "עברית"),
        ("hi", "हिन्दी"), ("zh", "中文"), ("ja", "日本語"), ("ko", "한국어"), ("vi", "Tiếng Việt"), ("th", "ไทย"),
        ("id", "Bahasa Indonesia"),
    ]
}

@available(iOS 17.0, *)
extension View {
    /// The sheet a message's menu or the outbox raised, over the open chat (each design's screen raises it).
    func tgMessageTools(_ store: TGStore, _ conversation: TGConversation, modern: Bool) -> some View {
        modifier(TGMessageToolsModifier(store: store, conversation: conversation, modern: modern))
    }
}

/// Presents `conversation.tool`; what a choice starts runs once its sheet has gone (another may follow).
@available(iOS 17.0, *)
private struct TGMessageToolsModifier: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    @State private var next: (() -> Void)?

    func body(content: Content) -> some View {
        content.sheet(item: Binding(get: { conversation.tool }, set: { conversation.tool = $0 }), onDismiss: {
            let work = next
            next = nil
            work?()
        }) { tool in
            TGMessageToolSheet(store: store, conversation: conversation, tool: tool, modern: modern) { work in
                next = work
                conversation.tool = nil
            }
        }
    }
}

/// One of the tools, in «Clásico»'s sheet or «Moderno»'s.
@available(iOS 17.0, *)
struct TGMessageToolSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let tool: TGMessageTool
    let modern: Bool
    /// Closes the sheet, then runs `work`.
    let then: (@escaping () -> Void) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var selection = NSRange(location: 0, length: 0)
    @State private var written = ""

    private func close() { then {} }

    /// A choice: closes the sheet, then starts `work`.
    private func go(_ work: @escaping @MainActor () async -> Void) -> () -> Void {
        { then { Task { await work() } } }
    }

    var body: some View {
        switch tool {
        case .selectText(let text):
            reading(store.t("Select text"), text, copyLabel: store.t("Copy text"))
        case .result(let title, let text):
            reading(title, text, copyLabel: store.t("Copy"))
        case .languages(let message):
            choices(store.t("Translation"), conversation.translationLanguages.map { language in
                (language.name, go { await conversation.translate(message, to: language.code) })
            })
        case .chatLanguages:
            choices(store.t("Automatic translation (Premium)"), conversation.translationLanguages.map { language in
                (language.name, go { await conversation.translateChat(language.code) })
            })
        case .reportReasons(let id, let title, let reasons):
            choices(title.isEmpty ? store.t("Denunciar mensaje") : title, reasons.map { reason in
                (reason.text, go { await conversation.report(id, option: reason.option) })
            })
        case .reportComment(let id, let option, let optional):
            TGComposeForm(store: store, title: store.t("Denunciar mensaje"), action: store.t("Enviar"), modern: modern,
                          ready: optional || !written.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                          submit: { await conversation.report(id, option: option,
                                                              comment: written.trimmingCharacters(in: .whitespacesAndNewlines)) },
                          close: close) {
                TGComposeField(label: store.t("Comentario"), text: $written, modern: modern, lines: 3...6)
            }
        case .reactions(let id, let values, let custom):
            reactions(id, values, custom)
        case .stickers(let custom, let reactTo):
            TGStickerSheet(store: store, conversation: conversation, custom: custom, reactTo: reactTo, modern: modern, then: then)
        case .pack(let id, let custom):
            TGPackSheet(store: store, conversation: conversation, docID: id, custom: custom, modern: modern, then: then)
        case .search(let query):
            TGChatSearchSheet(store: store, conversation: conversation, query: query, modern: modern, then: then)
        case .formatLink(let start, let end):
            TGComposeForm(store: store, title: store.t("Link"), action: store.t("Guardar"), modern: modern,
                          ready: !written.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                          submit: { conversation.formatLink(start: start, end: end, address: written) }, close: close) {
                TGComposeField(label: store.t("Link"), text: $written, modern: modern, keyboard: .URL)
            }
            .onAppear { written = "https://" }
        case .editPending(let pending):
            TGComposeForm(store: store, title: store.t("Editar"), action: store.t("Guardar"), modern: modern,
                          ready: !written.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                          submit: { await conversation.editPending(pending.key, text: written) }, close: close) {
                TGComposeField(label: store.t("Mensaje"), text: $written, modern: modern, lines: 3...8)
            }
            .onAppear { written = pending.full.isEmpty ? pending.text : pending.full }
        }
    }

    // MARK: text to read and copy (selectTextSheet, resultSheet)

    private func copy(_ text: String) {
        let ns = text as NSString
        let range = NSIntersectionRange(selection, NSRange(location: 0, length: ns.length))
        UIPasteboard.general.string = range.length > 0 ? ns.substring(with: range) : text
        store.toast = store.t("Copiado.")
        close()
    }

    @ViewBuilder
    private func reading(_ title: String, _ text: String, copyLabel: String) -> some View {
        let field = TGSelectableText(text: text, font: theme.uiFont(1), color: UIColor(theme.text),
                                     maxHeight: UIScreen.main.bounds.height * (modern ? 0.7 : 0.5), selection: $selection)
        if modern {
            NavigationStack {
                field.padding(20)
                    .frame(maxHeight: .infinity, alignment: .top)
                    .background(theme.fill(theme.background))
                    .navigationTitle(title)
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(store.t("Cerrar"), action: close).foregroundStyle(theme.controlStrong)
                        }
                        ToolbarItem(placement: .confirmationAction) {
                            Button(copyLabel) { copy(text) }.bold().foregroundStyle(theme.controlStrong)
                        }
                    }
            }
            .presentationDetents([.medium, .large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: title) {
                field.padding(.horizontal, theme.emLength(0.4))
                HStack(spacing: theme.emLength(0.4)) {
                    TGButton(copyLabel, primary: true) { copy(text) }
                    TGButton(store.t("Cancelar"), action: close)
                }
                .frame(maxWidth: .infinity)
                .padding(.top, theme.emLength(0.5))
            }
        }
    }

    // MARK: a list to choose from (chooseLanguage, the report's reasons)

    @ViewBuilder
    private func choices(_ title: String, _ items: [(String, () -> Void)]) -> some View {
        if modern {
            NavigationStack {
                List {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                        Button(item.0, action: item.1).foregroundStyle(theme.text)
                    }
                    .listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                }
                .scrollContentBackground(.hidden)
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
        } else {
            TGSheet(title: title) {
                TGSheetScroll(maxHeight: UIScreen.main.bounds.height * 0.55) {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in TGSheetItem(item.0, action: item.1) }
                }
                TGSheetItem(store.t("Cancelar"), action: close)
            }
        }
    }

    // MARK: every reaction (reactionPicker)

    /// Phase 3h: the custom emoji reactions used lately and «+» for any custom emoji (Telegram Premium).
    @ViewBuilder
    private func customReactions(_ id: Int64, _ custom: [String], chosen: Set<String>, side: CGFloat,
                                 react: @escaping (String) -> Void) -> some View {
        let conversation = conversation
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: modern ? 8 : theme.emLength(0.3)) {
                ForEach(custom, id: \.self) { value in
                    Button { react(value) } label: {
                        TGStickerImage(store: store, id: value, emoji: "◆", side: side)
                            .padding(4)
                            .background(chosen.contains(value) ? theme.strong.opacity(0.25) : .clear,
                                        in: modern ? AnyShape(Circle()) : AnyShape(Rectangle()))
                    }
                    .buttonStyle(.plain)
                    .accessibilityLabel(store.t("Custom emoji"))
                    .accessibilityAddTraits(chosen.contains(value) ? .isSelected : [])
                }
                if modern {
                    Button { then { conversation.tool = .stickers(custom: true, reactTo: id) } } label: {
                        Image(systemName: "plus").font(.title3).frame(width: side + 8, height: side + 8)
                            .background(theme.text.opacity(0.08), in: Circle())
                    }
                    .buttonStyle(.plain)
                    .foregroundStyle(theme.controlStrong)
                    .accessibilityLabel(store.t("Custom emoji"))
                } else {
                    TGButton("+", label: store.t("Custom emoji")) { then { conversation.tool = .stickers(custom: true, reactTo: id) } }
                }
            }
        }
    }

    @ViewBuilder
    private func reactions(_ id: Int64, _ values: [String], _ custom: [String]) -> some View {
        let chosen = Set(conversation.message(id)?.reactions.filter(\.chosen).map(\.value) ?? [])
        let react = { (value: String) in go { await conversation.react(id, value) }() }
        if modern {
            NavigationStack {
                ScrollView {
                    customReactions(id, custom, chosen: chosen, side: 36, react: react)
                        .padding(.horizontal, 16).padding(.top, 12)
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 52), spacing: 8)], spacing: 8) {
                        ForEach(values, id: \.self) { value in
                            Button { react(value) } label: {
                                Text(value).font(.system(size: 30)).frame(width: 52, height: 52)
                                    .background(chosen.contains(value) ? theme.strong.opacity(0.25) : .clear, in: Circle())
                            }
                            .accessibilityLabel(value)
                            .accessibilityAddTraits(chosen.contains(value) ? .isSelected : [])
                        }
                    }
                    .padding(16)
                }
                .background(theme.fill(theme.background))
                .navigationTitle(store.t("Reactions"))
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
        } else {
            TGSheet(title: store.t("Reactions")) {
                TGSheetScroll(maxHeight: UIScreen.main.bounds.height * 0.5) {
                    TGFlow(spacing: theme.emLength(0.3)) {
                        ForEach(values, id: \.self) { value in
                            TGButton(value, label: value) { react(value) }
                                .background(chosen.contains(value) ? theme.strong.opacity(0.22) : .clear)
                                .accessibilityAddTraits(chosen.contains(value) ? .isSelected : [])
                        }
                    }
                    .padding(.horizontal, theme.emLength(0.4))
                }
                customReactions(id, custom, chosen: chosen, side: theme.emLength(1.6), react: react)
                    .padding(.horizontal, theme.emLength(0.4)).padding(.top, theme.emLength(0.4))
                TGSheetItem(store.t("Cancelar"), action: close).padding(.top, theme.emLength(0.4))
            }
        }
    }
}

/// A sheet's items that scroll once they would be taller than `maxHeight` (a long menu on a small phone).
@available(iOS 17.0, *)
struct TGSheetScroll<Content: View>: View {
    let maxHeight: CGFloat
    @ViewBuilder let content: () -> Content
    @State private var height: CGFloat = 0

    var body: some View {
        ScrollView {
            VStack(spacing: 0) { content() }
                .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { height = $0 }
        }
        .scrollBounceBehavior(.basedOnSize)
        .frame(height: min(height > 0 ? height : maxHeight, maxHeight))
    }
}

/// Text to select part of and copy (the web's read-only textarea): the system's selection handles.
@available(iOS 17.0, *)
struct TGSelectableText: UIViewRepresentable {
    let text: String
    let font: UIFont
    let color: UIColor
    let maxHeight: CGFloat
    @Binding var selection: NSRange

    func makeCoordinator() -> Coordinator { Coordinator(selection: $selection) }

    func makeUIView(context: Context) -> UITextView {
        let view = UITextView()
        view.isEditable = false
        view.isSelectable = true
        view.backgroundColor = .clear
        view.textContainerInset = .zero
        view.textContainer.lineFragmentPadding = 0
        view.adjustsFontForContentSizeCategory = true
        view.dataDetectorTypes = []
        view.delegate = context.coordinator
        return view
    }

    func updateUIView(_ view: UITextView, context: Context) {
        if view.text != text { view.text = text }
        view.font = font
        view.textColor = color
    }

    func sizeThatFits(_ proposal: ProposedViewSize, uiView: UITextView, context: Context) -> CGSize? {
        let width = proposal.width ?? UIScreen.main.bounds.width
        let size = uiView.sizeThatFits(CGSize(width: width, height: .greatestFiniteMagnitude))
        uiView.isScrollEnabled = size.height > maxHeight
        return CGSize(width: width, height: min(max(size.height, font.lineHeight), maxHeight))
    }

    final class Coordinator: NSObject, UITextViewDelegate {
        var selection: Binding<NSRange>
        init(selection: Binding<NSRange>) { self.selection = selection }
        func textViewDidChangeSelection(_ view: UITextView) { selection.wrappedValue = view.selectedRange }
    }
}

@available(iOS 17.0, *)
extension TGTheme {
    /// The app's typeface at `value` em as a UIKit font, for text UIKit draws (as `ems`).
    func uiFont(_ value: CGFloat) -> UIFont {
        let size = em * value
        let design: UIFontDescriptor.SystemDesign
        switch font {
        case "sans", "system", "sf", "sf_compact", "humanist", "smallcaps", "light", "medium": design = .default
        case "rounded", "sf_rounded", "casual": design = .rounded
        case "serif", "classic", "book", "new_york", "noto_serif", "handwriting": design = .serif
        default: return .monospacedSystemFont(ofSize: size, weight: .regular)
        }
        let base = UIFont.systemFont(ofSize: size)
        return base.fontDescriptor.withDesign(design).map { UIFont(descriptor: $0, size: size) } ?? base
    }
}
