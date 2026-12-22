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

/// An explicit destination only selects a language when translation is
/// requested. It must not enable chat, AI or news translation by itself.
struct TGTranslationTarget: Equatable, Sendable {
    enum Mode: String, Sendable { case ask, auto, fixed }
    enum Scope: String, Sendable {
        case all, sent, received

        func includes(outgoing: Bool) -> Bool {
            switch self {
            case .all: true
            case .sent: outgoing
            case .received: !outgoing
            }
        }
    }
    let mode: Mode
    let language: String
    let scope: Scope

    init(_ presentation: JSONValue? = nil) {
        scope = Scope(rawValue: presentation?["translation_scope"]?.string ?? "") ?? .all
        language = Self.code(presentation?["translation_language"]?.string ?? "") ?? ""
        let chosen = Mode(rawValue: presentation?["translation_mode"]?.string ?? "") ?? .ask
        mode = chosen == .fixed && language.isEmpty ? .ask : chosen
    }

    static func code(_ name: String) -> String? {
        let base = String(name.lowercased().prefix { $0 != "-" && $0 != "_" })
        guard (2...3).contains(base.count), base != "de", base.allSatisfy({ $0.isASCII && $0.isLetter }) else { return nil }
        switch base {
        case "oc": return "ca"
        case "an": return "es"
        default: return base
        }
    }

    func resolve(appLanguage: String) -> String? {
        switch mode {
        case .ask: nil
        case .auto: Self.code(appLanguage) ?? "en"
        case .fixed: language
        }
    }

    static func options(_ defaults: [(code: String, name: String)], appLanguages: [TGSettingOption]) -> [TGSettingOption] {
        var seen = Set<String>()
        var result = [TGSettingOption]()
        for item in defaults.map({ TGSettingOption(value: $0.code, label: $0.name) }) + appLanguages {
            guard let code = code(item.value), seen.insert(code).inserted else { continue }
            result.append(TGSettingOption(value: code, label: item.label))
        }
        return result
    }

    static func fixed(_ language: String) -> JSONValue? {
        guard let code = code(language) else { return nil }
        return .object(["presentation_changes": .object(["translation_mode": .string("fixed"),
                                                        "translation_language": .string(code)])])
    }
}

/// A sheet raised over the chat by a message's menu or by the outbox.
public enum TGMessageTool: Identifiable, Hashable, Sendable {
    case selectText(String)
    case selectQuote(TGMessage, TGChat)
    case composeQuote(TGChat, [String: JSONValue])
    case panel(TGCloudEntry, Int64, [String: JSONValue])
    case savedTags(TGMessage, Int64)
    case languages(TGMessage)
    case result(title: String, text: String)
    case reportReasons(id: Int64, title: String, reasons: [TGReportReason])
    case reportComment(id: Int64, option: String, optional: Bool)
    case reactions(id: Int64, values: [String], custom: [String])
    /// 4.3 (point 10): who reacted to a message, starting on one of its reactions.
    case reactors(id: Int64, value: String, reactions: [TGReaction])
    case editPending(TGPending)
    /// Phase 3h: the composer's picker (or, with `reactTo`, a custom emoji to react with) and «View pack».
    case stickers(custom: Bool, reactTo: Int64?)
    case pack(id: String, custom: Bool)
    case packs([String])
    /// Phase 3i: «Buscar en el chat» (a #hashtag's words), and the address of a link over the composer's words.
    case search(String)
    case formatLink(start: Int, end: Int)
    case formatDate(start: Int, end: Int)
    /// Phase 3l: the language «Traducción automática (Premium)» translates the chat into.
    case chatLanguages
    /// 4.3: «Scheduled messages», from the chat's «⋯» or from its menu in the chat list (no longer from «Enviar»).
    case scheduled

    public var id: Self { self }

    /// The languages Telegram translates to (app.js TRANSLATE_LANGS), each in its own words.
    static let languages: [(code: String, name: String)] = [
        ("es", "Español"), ("en", "English"), ("ca", "Català"), ("gl", "Galego"), ("eu", "Euskara"), ("pt", "Português"),
        ("fr", "Français"), ("it", "Italiano"), ("nl", "Nederlands"), ("pl", "Polski"), ("ru", "Русский"),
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

/// Keep the same language codes, report options and targets in the native dialog and the themed sheet.
@available(iOS 17.0, *)
@MainActor private func tgMessageChoices(_ tool: TGMessageTool, store: TGStore, conversation: TGConversation) -> TGSystemChoices? {
    switch tool {
    case .languages(let message):
        return TGSystemChoices(title: store.t("Translation"), items: conversation.translationLanguages.map { language in
            TGSettingItem(text: language.name) { await conversation.translate(message, to: language.code) }
        })
    case .chatLanguages:
        return TGSystemChoices(title: store.t("Automatic translation (Premium)"), items: conversation.translationLanguages.map { language in
            TGSettingItem(text: language.name) { await conversation.translateChat(language.code) }
        })
    case .reportReasons(let id, let title, let reasons):
        return TGSystemChoices(title: title.isEmpty ? store.t("Denunciar mensaje") : title, items: reasons.map { reason in
            TGSettingItem(text: reason.text) { await conversation.report(id, option: reason.option) }
        })
    default:
        return nil
    }
}

/// Presents `conversation.tool`; what a choice starts runs once its sheet has gone (another may follow).
@available(iOS 17.0, *)
private struct TGMessageToolsModifier: ViewModifier {
    /// 5.1: neither is observed: only `conversation.tool` decides what is up, and watching the whole conversation
    /// built the open sheet again on every chat event (a message, a typing mark, a read receipt).
    let store: TGStore
    let conversation: TGConversation
    let modern: Bool
    @State private var tool: TGMessageTool?
    @State private var next: (() -> Void)?

    func body(content: Content) -> some View {
        content.tgChoiceSheet(store, item: Binding(get: { tool }, set: { value in
            tool = value
            if conversation.tool != value { conversation.tool = value }
        }), modern: modern, onDismiss: {
            let work = next
            next = nil
            work?()
        }) { tool in
            TGMessageToolSheet(store: store, conversation: conversation, tool: tool, modern: modern) { work in
                next = work
                conversation.tool = nil
            }
        }
        .onReceive(conversation.$tool.removeDuplicates()) { value in
            if tool != value { tool = value }
        }
    }
}

/// One of the tools, in «Clásico»'s sheet or «Moderno»'s.
@available(iOS 17.0, *)
struct TGMessageToolSheet: View {
    @ObservedObject var store: TGStore
    /// 5.1: only its actions are used here: watching it redrew the open sheet on every chat event.
    let conversation: TGConversation
    let tool: TGMessageTool
    let modern: Bool
    /// Closes the sheet, then runs `work`.
    let then: (@escaping () -> Void) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var selection = NSRange(location: 0, length: 0)
    @State private var written = ""

    private func argument(_ style: String, _ start: Int, _ end: Int) -> String? {
        conversation.composerFormats.first { $0.style == style && $0.start == start && $0.end == end }?.argument
    }

    private func close() { then {} }

    /// A choice: closes the sheet, then starts `work`.
    private func go(_ work: @escaping @MainActor () async -> Void) -> () -> Void {
        { then { Task { await work() } } }
    }

    var body: some View {
        switch tool {
        case .savedTags(let message, let me):
            TGSavedTagEditor(store: store, message: message, me: me, modern: modern, close: close)
        case .selectQuote(let message, let chat):
            quoteSelection(message, chat: chat)
        case .composeQuote(let chat, let args):
            TGPanelDraft(store: store, chat: chat, conversation: conversation, mode: "quote", quote: args)
        case .panel(let page, let peer, let args):
            TGCloudPanel(store: store, entry: page, peer: peer, topic: conversation.topic?.id, args: args) { _ in }
        case .selectText(let text):
            reading(store.t("Select text"), text, copyLabel: store.t("Copy text"))
        case .result(let title, let text):
            reading(title, text, copyLabel: store.t("Copy"))
        case .languages, .chatLanguages, .reportReasons:
            if let options = tgMessageChoices(tool, store: store, conversation: conversation) {
                // 5.1: the languages and a report's reasons are lists of different lengths: each keeps its own height.
                choices(options.title, options.items.map { ($0.text, go($0.work)) },
                        key: { if case .reportReasons = tool { "tool-reasons" } else { "tool-languages" } }())
            }
        case .reportComment(let id, let option, let optional):
            TGComposeForm(store: store, title: store.t("Denunciar mensaje"), action: store.t("Enviar"), modern: modern,
                          ready: optional || !written.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                          submit: { await conversation.report(id, option: option,
                                                              comment: written.trimmingCharacters(in: .whitespacesAndNewlines)) },
                          close: close) {
                TGComposeField(label: store.t("Comentario"), text: $written, modern: modern, lines: 3...6)
            }
        case .reactions(let id, let values, let custom):
            TGStickerSheet(store: store, conversation: conversation, custom: true, reactTo: id, modern: modern,
                           then: then, pickTitle: store.t("Reactions"), reactionValues: custom + values)
        case .reactors(let id, let value, let reactions):
            TGReactorsSheet(store: store, conversation: conversation, message: id, start: value, reactions: reactions,
                            modern: modern, then: then)
        case .stickers(let custom, let reactTo):
            TGStickerSheet(store: store, conversation: conversation, custom: custom, reactTo: reactTo, modern: modern, then: then)
        case .packs(let ids):
            TGPackSheet(store: store, conversation: conversation, docID: ids.first ?? "", custom: true,
                        modern: modern, then: then, documentIDs: ids)
        case .pack(let id, let custom):
            TGPackSheet(store: store, conversation: conversation, docID: id, custom: custom, modern: modern, then: then)
        case .search(let query):
            TGChatSearchSheet(store: store, conversation: conversation, query: query, modern: modern, then: then)
        case .scheduled:
            TGScheduledSheet(store: store, conversation: conversation, modern: modern, close: close)
        case .formatLink(let start, let end):
            TGComposeForm(store: store, title: store.t("Link"), action: store.t("Guardar"), modern: modern,
                          ready: !written.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                          submit: { conversation.formatLink(start: start, end: end, address: written) }, close: close) {
                TGComposeField(label: store.t("Link"), text: $written, modern: modern, keyboard: .URL)
            }
            .onAppear { written = argument("link", start, end) ?? "https://" }
        case .formatDate(let start, let end):
            TGFormatDateSheet(store: store, conversation: conversation, start: start, end: end, close: close)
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

    private func quoteSelection(_ message: TGMessage, chat: TGChat) -> some View {
        let title = store.panelText("Quote selection")
        let protected = chat.protected || message.protected
        let args = TGCloudInput.quote(message.body, selection: selection)
        return NavigationStack {
            TGSelectableText(text: message.body, font: theme.uiFont(1), color: UIColor(theme.text),
                             maxHeight: tgWindowHeight() * 0.62, selection: $selection, protected: protected)
                .padding(16).frame(maxHeight: .infinity, alignment: .top)
                .background(theme.backgroundStyle).navigationTitle(title).navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) { Button(store.t("Cerrar"), action: close) }
                    ToolbarItem(placement: .confirmationAction) {
                        Button(title) {
                            guard var args, conversation.peer == chat.id else { return }
                            args["message_id"] = .number(Double(message.id))
                            then { conversation.tool = .composeQuote(chat, args) }
                        }.disabled(args == nil)
                    }
                }
        }
        .tint(theme.controlStrong)
        .presentationDetents([.medium, .large])
    }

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
                                     maxHeight: tgWindowHeight() * (modern ? 0.7 : 0.5), selection: $selection)
        if modern {
            NavigationStack {
                field.padding(20)
                    .frame(maxHeight: .infinity, alignment: .top)
                    .background(theme.fill(theme.background))
                    .navigationTitle(title)
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(store.t("Cerrar"), action: close).foregroundStyle(theme.controlStrongStyle)
                        }
                        ToolbarItem(placement: .confirmationAction) {
                            Button(copyLabel) { copy(text) }.bold().foregroundStyle(theme.controlStrongStyle)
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
    private func choices(_ title: String, _ items: [(String, () -> Void)], key: String) -> some View {
        if modern {
            NavigationStack {
                List {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                        Button(item.0, action: item.1).foregroundStyle(theme.textStyle)
                    }
                    .listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                }
                .scrollContentBackground(.hidden)
                .background(theme.fill(theme.background))
                .navigationTitle(title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(store.t("Cancelar"), action: close).foregroundStyle(theme.controlStrongStyle)
                    }
                }
            }
            .presentationDetents([.medium, .large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: title, key: key) {
                TGSheetScroll(maxHeight: tgWindowHeight() * 0.55) {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in TGSheetItem(item.0, action: item.1) }
                }
                TGSheetItem(store.t("Cancelar"), action: close)
            }
        }
    }
}

/// A sheet's items that scroll once they would be taller than `maxHeight` (a long menu on a small phone).
/// Their height is known in the first layout: measured after it, the sheet rose at `maxHeight` and then shrank.
@available(iOS 17.0, *)
struct TGSheetScroll<Content: View>: View {
    let maxHeight: CGFloat
    @ViewBuilder let content: () -> Content

    var body: some View {
        TGHeightLimit(maxHeight: maxHeight) {
            ScrollView {
                VStack(spacing: 0) { content() }
            }
            .scrollBounceBehavior(.basedOnSize)
        }
    }
}

/// As tall as what it holds wants to be (a scroll view: its content), up to `maxHeight`.
@available(iOS 17.0, *)
private struct TGHeightLimit: Layout {
    let maxHeight: CGFloat

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        guard let content = subviews.first else { return .zero }
        let ideal = content.sizeThatFits(ProposedViewSize(width: proposal.width, height: nil))
        return CGSize(width: proposal.width ?? ideal.width, height: min(ideal.height, maxHeight))
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        subviews.first?.place(at: bounds.origin, proposal: ProposedViewSize(width: bounds.width, height: bounds.height))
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
    var protected = false

    final class ProtectedTextView: UITextView {
        override func canPerformAction(_ action: Selector, withSender sender: Any?) -> Bool {
            action == #selector(selectAll(_:)) || action == #selector(select(_:))
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator(selection: $selection) }

    func makeUIView(context: Context) -> UITextView {
        let view = protected ? ProtectedTextView() : UITextView()
        if protected { view.textDragInteraction?.isEnabled = false }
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
        let weight: UIFont.Weight = font == "light" ? .light : font == "medium" ? .medium : .regular
        let base = UIFont.systemFont(ofSize: size, weight: weight)
        var descriptor = base.fontDescriptor.withDesign(design) ?? base.fontDescriptor
        if font == "handwriting" { descriptor = descriptor.withSymbolicTraits(.traitItalic) ?? descriptor }
        return UIFont(descriptor: descriptor, size: size)
    }
}
