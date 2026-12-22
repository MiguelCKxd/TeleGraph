// Telegram's AI editor for a draft. The sender and the send button's other actions are independent.
import SwiftUI

struct TGAITone: Identifiable, Equatable {
    let id: String
    let title: String
    let emoji: String
    let link: String
    let author: String
    let prompt: String
    let displayAuthor: Bool
    let creator: Bool
    var saved: Bool
    var builtIn: Bool { id.hasPrefix("default:") }

    init?(_ value: JSONValue?) {
        guard let id = value?["key"]?.string, !id.isEmpty,
              let title = value?["title"]?.string, !title.isEmpty else { return nil }
        self.id = id
        self.title = title
        emoji = value?["emoji_id"]?.string ?? ""
        link = value?["link"]?.string ?? ""
        author = value?["author"]?.string ?? ""
        prompt = value?["prompt"]?.string ?? ""
        displayAuthor = value?["display_author"]?.bool == true
        creator = value?["creator"]?.bool == true
        saved = value?["saved"]?.bool == true
    }
}

struct TGAIWriterOptions: Equatable {
    var proofread = false
    var emojify = false
    var language = ""
    var tone: TGAITone?
    var prompt = ""
    var instructions: String { prompt.trimmingCharacters(in: .whitespacesAndNewlines) }
    var ready: Bool { proofread || emojify || !language.isEmpty || tone != nil || !instructions.isEmpty }
}

/// The chat preference uses Telegram's stable key even when a shared style is
/// no longer in the local library. A one-time prompt is never a preference.
struct TGAIChatStyle: Equatable {
    let enabled: Bool
    var tone = ""
    var language = ""
    var proofread = false
    var emojify = false

    static func read(_ response: JSONValue) -> Self? {
        guard let enabled = response["enabled"]?.bool else { return nil }
        return Self(enabled: enabled, tone: response["tone"]?.string ?? "", language: response["language"]?.string ?? "",
                    proofread: response["proofread"]?.bool == true, emojify: response["emojify"]?.bool == true)
    }

    func matches(_ item: TGAITone) -> Bool {
        if item.id == tone { return true }
        guard tone.hasPrefix("slug:"), !item.link.isEmpty, let url = URL(string: item.link) else { return false }
        return url.lastPathComponent.caseInsensitiveCompare(String(tone.dropFirst(5))) == .orderedSame
    }

    func values(peer: Int64) -> JSONValue {
        guard enabled else { return ["peer": .number(Double(peer)), "enabled": .bool(false)] }
        return ["peer": .number(Double(peer)), "enabled": .bool(true), "proofread": .bool(proofread),
                "emojify": .bool(emojify), "language": .string(language), "tone": .string(tone)]
    }
}

/// Switching tabs preserves their selections, but each request only includes
/// the controls of its own tab. In particular proofread runs by itself.
struct TGAIWriterSelection: Equatable {
    enum Tab: String, CaseIterable { case translate = "Translate", style = "Style", proofread = "Proofread" }
    var tab = Tab.style
    var language = ""
    var translationTone: TGAITone?
    var style: TGAITone?
    var emojify = false
    var composingPrompt = false
    var prompt = ""

    var tone: TGAITone? {
        get { tab == .translate ? translationTone : style }
        set {
            if tab == .translate {
                translationTone = newValue
            } else {
                style = newValue
                composingPrompt = false
            }
        }
    }

    var options: TGAIWriterOptions {
        switch tab {
        case .translate: TGAIWriterOptions(emojify: emojify, language: language, tone: translationTone)
        case .style: TGAIWriterOptions(emojify: emojify, tone: composingPrompt ? nil : style,
                                       prompt: composingPrompt ? prompt : "")
        case .proofread: TGAIWriterOptions(proofread: true)
        }
    }

    var usesPrompt: Bool { tab == .style && composingPrompt }
    var ready: Bool { usesPrompt ? !options.instructions.isEmpty : options.ready }

    var preference: TGAIChatStyle? {
        let request = options
        guard !usesPrompt, request.ready else { return nil }
        if let tone = request.tone, !tone.builtIn && !tone.saved && !tone.creator { return nil }
        return TGAIChatStyle(enabled: true, tone: request.tone?.id ?? "", language: request.language,
                             proofread: request.proofread, emojify: request.emojify)
    }

    mutating func restore(_ saved: TGAIChatStyle, tones: [TGAITone]) {
        guard saved.enabled else { return }
        let selected = tones.first(where: saved.matches)
        guard saved.tone.isEmpty || selected != nil else { return }
        tab = saved.proofread ? .proofread : saved.language.isEmpty ? .style : .translate
        if !saved.language.isEmpty { language = saved.language }
        emojify = saved.emojify
        tone = selected
    }
}

/// Server offsets always refer to the unmodified diff text. Never advance them by old_text.
struct TGAIChange {
    enum Kind { case plain, removed, added }
    let kind: Kind
    let text: String

    static func pieces(_ value: JSONValue?) -> [Self] {
        guard let text = value?["text"]?.string, let changes = value?["changes"]?.array else { return [] }
        var pieces: [Self] = []
        let units = text.utf16
        func index(_ offset: Int64) -> String.Index? {
            guard offset >= 0, let at = units.index(units.startIndex, offsetBy: Int(offset), limitedBy: units.endIndex) else { return nil }
            return String.Index(at, within: text)
        }
        var cursor = text.startIndex
        for row in changes.sorted(by: { ($0[0]?.int ?? 0) < ($1[0]?.int ?? 0) }) {
            guard let start = row[0]?.int.flatMap(index), let end = row[1]?.int.flatMap(index),
                  start >= cursor, end > start, let kind = row[2]?.string, ["insert", "delete", "replace"].contains(kind)
            else { continue }
            if cursor < start { pieces.append(Self(kind: .plain, text: String(text[cursor..<start]))) }
            if kind == "replace", let old = row[3]?.string, !old.isEmpty {
                pieces.append(Self(kind: .removed, text: old))
                pieces.append(Self(kind: .plain, text: " "))
            }
            pieces.append(Self(kind: kind == "delete" ? .removed : .added, text: String(text[start..<end])))
            cursor = end
        }
        if !pieces.isEmpty, cursor < text.endIndex { pieces.append(Self(kind: .plain, text: String(text[cursor...]))) }
        return pieces
    }
}

@available(iOS 17.0, *)
extension TGConversation {
    /// The transport uses Unicode scalar offsets in drafts. The rich preview uses UTF-16.
    static func writerResult(_ data: JSONValue?) -> ComposeResult? {
        guard let text = data?["text"]?.string, !text.allSatisfy(\.isWhitespace) else { return nil }
        let formats = TGDraftFormat.list(data?["draft_formats"], text: text)
        let emoji = data?["custom"]?.array == nil
            ? TGDraftEmoji.placed(data?["emojis"], in: text)
            : TGDraftEmoji.list(data?["custom"], text: text)
        return ComposeResult(text: text, emoji: emoji, formats: formats.formats,
                             draftFormats: formats, diff: data?["diff"])
    }

    func writerMatches(_ input: ComposeInput) -> Bool {
        composerText == input.text && composerEmoji == input.emoji && composerFormats == input.formats
    }

    func rewriteDraft(_ input: ComposeInput, options: TGAIWriterOptions, client: TGClient) async throws -> ComposeResult? {
        guard composeCurrent(input), writerMatches(input),
              !input.text.allSatisfy(\.isWhitespace), options.ready else { return nil }
        let value = try await client.bound(to: input.owner).aiWrite(
            account: .string(input.owner), text: .string(input.text), tone: .string(options.tone?.id ?? ""),
            proofread: .bool(options.proofread), emojify: .bool(options.emojify), language: .string(options.language),
            formats: TGDraftFormat.spans(input.formats, in: input.text), custom: TGDraftEmoji.spans(input.emoji, in: input.text),
            prompt: .string(options.tone == nil ? options.instructions : ""))
        guard !Task.isCancelled, composeCurrent(input), writerMatches(input) else { return nil }
        return Self.writerResult(value)
    }
}

// MARK: entry points

/// Sample the actual (one to six lines) field before its padding, using the same font. This covers
/// soft line breaks, rotation, variable font sizes and custom emoji without reading or copying the text.
@available(iOS 17.0, *)
struct TGAIWriterMeasure: ViewModifier {
    @Binding var visible: Bool
    @State private var height: CGFloat = 0
    @State private var threeLines: CGFloat = 0

    func body(content: Content) -> some View {
        content
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { height = $0 }
            .background {
                Text(verbatim: "M\nM\nM")
                    .fixedSize().hidden().accessibilityHidden(true)
                    .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { threeLines = $0 }
            }
            .onChange(of: threeLines > 0 && height > threeLines * (3.5 / 3), initial: true) { _, show in
                if show != visible { visible = show }
            }
    }
}

/// Keep the original attachment control at the bottom, including its own disabled state. The AI
/// button has its own hit target and does not compete with the field, attachment menu or send gesture.
@available(iOS 17.0, *)
struct TGAIWriterAccess: ViewModifier {
    let store: TGStore
    let conversation: TGConversation
    let chat: TGChat
    let modern: Bool
    let visible: Bool
    @Environment(\.tgTheme) private var theme
    @State private var draft: TGConversation.ComposeInput?

    func body(content: Content) -> some View {
        Group {
            if modern {
                // Participating in HStack's layout can compress a multiline TextField on iOS.
                content.overlay(alignment: .top) { button.offset(y: -44) }
            } else {
                VStack(spacing: 0) {
                    button
                    content
                }
            }
        }
        .sheet(isPresented: Binding(get: { draft != nil }, set: { if !$0 { draft = nil } })) {
            if let draft {
                TGAIWriter(store: store, conversation: conversation, input: draft, modern: modern) { self.draft = nil }
            }
        }
    }

    @ViewBuilder private var button: some View {
        if (visible || conversation.editsSent), chat.kind != "secret", !conversation.composerText.allSatisfy(\.isWhitespace) {
            Button {
                draft = conversation.composeInput(chat)
            } label: {
                Text(verbatim: modern || !theme.decorated ? "Ai" : "[Ai]")
                    .font(modern ? .system(size: 19, weight: .semibold) : theme.ems(0.9, bold: true))
                    .foregroundStyle(theme.controlStrongStyle)
                    .frame(width: modern && !theme.glassChat ? 40 : 44, height: 44)
                    .minimumScaleFactor(0.55).lineLimit(1)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityLabel(store.t("Telegram AI"))
            .accessibilityIdentifier("writer.open")
        }
    }
}

/// 5.0.1.1: «Telegram AI» from the send button's menu opens the same writer as the «Ai» button (it opened
/// the older sheet of proofread, emojis and translation). A message being edited keeps that older sheet.
@available(iOS 17.0, *)
struct TGAIWriterEntry: View {
    let store: TGStore
    let conversation: TGConversation
    let chat: TGChat
    let modern: Bool
    let close: () -> Void
    @State private var input: TGConversation.ComposeInput?

    var body: some View {
        Group {
            if let input {
                TGAIWriter(store: store, conversation: conversation, input: input, modern: modern, finish: close)
            } else {
                Color.clear
            }
        }
        .onAppear {
            guard input == nil else { return }
            guard let draft = conversation.composeInput(chat) else { close(); return }
            guard !draft.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
                store.toast = store.t("Escribe un mensaje")
                close()
                return
            }
            input = draft
        }
    }
}

/// The long-press entry also works with a short message. Cancel returns to the preceding AI sheet.
@available(iOS 17.0, *)
struct TGAIWriterLink: View {
    let store: TGStore
    let conversation: TGConversation
    let input: TGConversation.ComposeInput
    let modern: Bool
    let close: () -> Void
    @State private var showing = false

    var body: some View {
        Group {
            if modern {
                Button(store.t("Writing tones")) { showing = true }
            } else {
                TGSheetItem(store.t("Writing tones")) { showing = true }
            }
        }
        .sheet(isPresented: $showing) {
            TGAIWriter(store: store, conversation: conversation, input: input, modern: modern) {
                showing = false
                close()
            }
        }
    }
}

// MARK: preview and controls

@available(iOS 17.0, *)
@MainActor
private struct TGAIWriterSession {
    let store: TGStore
    let conversation: TGConversation
    let input: TGConversation.ComposeInput
    let modern: Bool
    var current: Bool { conversation.composeCurrent(input) && store.stage == .ready }
    var api: TGClient { store.client.bound(to: input.owner) }

    func tone(_ action: String, _ key: String, values: JSONValue = [:]) async throws -> JSONValue {
        guard current else { throw CancellationError() }
        let value = try await api.aiTone(account: .string(input.owner), action: .string(action), tone: .string(key), values: values)
        guard !Task.isCancelled, current else { throw CancellationError() }
        return value
    }

    /// Only the two acceptance buttons reach this path. Register the accepted
    /// result locally before applying it so a normal send cannot rewrite it
    /// twice. The draft, destination or attachments could change at the await.
    func accept(_ value: TGConversation.ComposeResult, target: TGAIWriterTarget,
                sendNow: Bool, finish: () -> Void) async throws -> Bool {
        func valid() -> Bool {
            !Task.isCancelled && current && input.editing == nil && conversation.peer == target.peer
                && conversation.writerMatches(input) && (!sendNow || target.canSend(conversation))
        }
        if input.editing != nil {
            guard !sendNow, !Task.isCancelled, current, conversation.peer == target.peer,
                  conversation.writerMatches(input) else { return false }
            conversation.applyComposeAI(input, result: value)
            finish()
            return true
        }
        guard valid() else { return false }
        // The core can still know the preference when the UI's read failed.
        if conversation.attachments.isEmpty {
            let ack = try await tone("applied", "", values: [
                "peer": .number(Double(target.peer)), "text": .string(value.text)
            ])
            guard ack["ok"]?.bool == true, valid() else { return false }
        }
        conversation.applyComposeAI(input, result: value)
        finish()
        if sendNow { await conversation.submit() }
        return true
    }
}

@available(iOS 17.0, *)
private struct TGAIWriterPage<Content: View>: View {
    let session: TGAIWriterSession
    let title: String
    @ViewBuilder let content: () -> Content
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let cancel = session.store.t("Cancelar")
        if session.modern {
            NavigationStack {
                List { content() }
                    .scrollDismissesKeyboard(.interactively)
                    .scrollContentBackground(.hidden)
                    .background(theme.fill(theme.background))
                    .navigationTitle(title).navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) { Button(cancel) { dismiss() } }
                    }
            }
            .presentationDragIndicator(.visible)
        } else {
            TGSheet(title: title) {
                VStack(alignment: .leading, spacing: theme.emLength(0.6)) { content() }
                    .padding(.horizontal, theme.emLength(0.4))
                    .font(theme.ems(1)).foregroundStyle(theme.textStyle)
                TGSheetItem(cancel) { dismiss() }
            }
        }
    }
}

@available(iOS 17.0, *)
private struct TGAIWriterText: View {
    let session: TGAIWriterSession
    let title: String
    let value: TGConversation.ComposeResult
    @Environment(\.tgTheme) private var theme

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(theme.font(.footnote, bold: true)).foregroundStyle(theme.muted)
            TGRichTextView(store: session.store, conversation: session.conversation, text: value.text, formats: value.formats,
                           font: theme.font(.body), ink: theme.text, linkColor: theme.strong, emoji: value.emoji)
                .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}

/// Snapshot the destination and accompanying content when opening the sheet.
/// A file that finishes uploading while the preview is open must not be sent
/// without the user's review in the composer.
@available(iOS 17.0, *)
@MainActor
private struct TGAIWriterTarget {
    let peer: Int64
    let reply: Int64?
    let files: [String]
    let captions: [String: String]
    let quality: String

    init?(_ conversation: TGConversation) {
        guard let peer = conversation.peer else { return nil }
        self.peer = peer
        reply = conversation.replyTo
        files = conversation.attachments.map(\.key)
        captions = conversation.photoCaptions
        quality = conversation.photoQuality
    }

    func canSend(_ conversation: TGConversation) -> Bool {
        conversation.peer == peer && conversation.canWrite && conversation.canSubmit && !conversation.preview &&
            conversation.editing == nil && conversation.scheduledEditing == nil && conversation.replyTo == reply &&
            conversation.attachments.map(\.key) == files && conversation.photoCaptions == captions &&
            conversation.photoQuality == quality
    }
}

@available(iOS 17.0, *)
private struct TGAIWriterLanguage: Identifiable {
    let id: String
    let name: String
    let native: String

    static func list(_ current: [(code: String, name: String)], language: String) -> [Self] {
        let locale = Locale(identifier: language)
        let known = Dictionary(uniqueKeysWithValues: current.map { ($0.code, $0.name) })
        let codes = Set(Locale.LanguageCode.isoLanguageCodes.map(\.identifier).filter { $0.count == 2 })
        // The app excludes German from its translation menus, including ISO additions.
        let rows: [Self] = codes.union(known.keys).subtracting(["de"]).map { code in
            let local = Locale(identifier: code)
            let native = known[code] ?? local.localizedString(forLanguageCode: code) ?? code
            return Self(id: code, name: locale.localizedString(forLanguageCode: code) ?? native, native: native)
        }
        return rows.sorted { $0.name.compare($1.name, options: .caseInsensitive, locale: locale) == .orderedAscending }
    }
}

@available(iOS 17.0, *)
private struct TGAIWriterLanguagePicker: View {
    let store: TGStore
    let languages: [TGAIWriterLanguage]
    @Binding var selected: String
    @Environment(\.dismiss) private var dismiss
    @State private var query = ""

    private var filtered: [TGAIWriterLanguage] {
        guard !query.isEmpty else { return languages }
        return languages.filter { language in
            language.name.localizedStandardContains(query) || language.native.localizedStandardContains(query)
                || language.id.localizedCaseInsensitiveCompare(query) == .orderedSame
        }
    }

    var body: some View {
        NavigationStack {
            List(filtered) { language in
                Button {
                    selected = language.id
                    dismiss()
                } label: {
                    HStack {
                        VStack(alignment: .leading) {
                            Text(language.name).foregroundStyle(.primary)
                            if language.name.localizedCaseInsensitiveCompare(language.native) != .orderedSame {
                                Text(language.native).foregroundStyle(.secondary).font(.footnote)
                            }
                        }
                        Spacer()
                        if selected == language.id { Image(systemName: "checkmark") }
                    }
                }
                .accessibilityAddTraits(selected == language.id ? .isSelected : [])
            }
            .searchable(text: $query, prompt: store.t("Buscar"))
            .navigationTitle(store.t("Translate")).navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar"), systemImage: "xmark") { dismiss() }
                }
            }
        }
        .presentationDetents([.medium, .large])
    }
}

/// A custom accent can be very pale, including in dark mode. Pick the more
/// legible ink for that accent rather than assuming a white button label.
@available(iOS 17.0, *)
private extension EnvironmentValues {
    var aiWriterInk: Color {
        let color = tgTheme.controlStrong.resolve(in: self)
        let luminance = 0.2126 * color.linearRed + 0.7152 * color.linearGreen + 0.0722 * color.linearBlue
        return luminance > 0.179 ? .black : .white
    }
}

/// Use the platform's button materials, including Liquid Glass when available.
@available(iOS 17.0, *)
private struct TGAIPrimaryAction: ViewModifier {
    @ViewBuilder func body(content: Content) -> some View {
        if #available(iOS 26.0, *) {
            content.buttonStyle(.glassProminent)
        } else {
            content.buttonStyle(.borderedProminent)
        }
    }
}

@available(iOS 17.0, *)
private struct TGAIWriter: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let input: TGConversation.ComposeInput
    let modern: Bool
    let finish: () -> Void
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @State private var target: TGAIWriterTarget?
    @State private var languages: [TGAIWriterLanguage] = []
    @Environment(\.aiWriterInk) private var ink
    @State private var selection = TGAIWriterSelection()
    @State private var interacted = false
    @State private var catalog: [TGAITone] = []
    @State private var titleMax = 0
    @State private var promptMax = 0
    @State private var sheet: Sheet?
    @State private var loading = true
    @State private var catalogProblem: String?
    @State private var saved: TGAIChatStyle?
    @State private var saving: TGAIChatStyle?
    @State private var saveProblem: String?
    @State private var request: TGAIWriterOptions?
    @State private var result: TGConversation.ComposeResult?
    @State private var problem: String?
    @State private var expanded = false
    @State private var sending = false
    @State private var detent = PresentationDetent.fraction(0.7)
    /// 5.1: «Reintentar» after a problem set `loading`, which folded the whole editor into a spinner (and the
    /// choices made were hidden meanwhile). A retry reads again in place, its progress beside the message.
    @State private var retrying = false
    @Environment(\.dynamicTypeSize) private var typeSize

    /// 5.1: a chat setting is being saved or the result sent: only the controls that would change them wait (the
    /// whole sheet was disabled before: it dimmed, the keyboard went down and «Cancelar» could not close it).
    private var busy: Bool { saving != nil || sending }

    private enum Sheet: String, Identifiable {
        case library, create, languages
        var id: String { rawValue }
    }

    private var session: TGAIWriterSession {
        TGAIWriterSession(store: store, conversation: conversation, input: input, modern: modern)
    }

    private var current: Bool {
        session.current && (target == nil || conversation.peer == target?.peer)
    }

    /// Keep a short draft in the compact sheet. A multiline result or an
    /// expanded original gets more room, without overriding a user's zoom.
    private var needsRoom: Bool {
        if typeSize.isAccessibilitySize || expanded { return true }
        let text = result?.text ?? input.text
        if text.count > 160 || text.filter({ $0.isNewline }).count > 5 { return true }
        let secondary = selection.tab != .style || selection.usesPrompt || result != nil || selection.ready
        return secondary && (text.count > 60 || text.contains(where: \.isNewline))
    }

    private var editorList: some View {
        List {
            if current {
                tabs.listRowInsets(EdgeInsets()).listRowBackground(Color.clear)
                Section {
                    if loading {
                        ProgressView(store.t("Cargando..."))
                    } else if selection.tab == .style {
                        styles
                        if selection.usesPrompt {
                            TextField(store.t("Enter a prompt"), text: $selection.prompt, axis: .vertical)
                                .lineLimit(1...5)
                                .accessibilityIdentifier("writer.prompt")
                                .onChange(of: selection.prompt) { _, _ in resetPreview() }
                            if promptTooLong {
                                Text(verbatim: "\(selection.options.instructions.unicodeScalars.count) / \(promptMax)")
                                    .foregroundStyle(theme.danger).font(.footnote)
                            }
                        }
                    }
                    if let catalogProblem { retry(catalogProblem) }
                    panels.disabled(loading)
                    if let problem { Text(problem).foregroundStyle(theme.danger) }
                }
                if !loading && input.editing == nil { always }
            }
        }
        .listStyle(.insetGrouped)
        .contentMargins(.top, 8, for: .scrollContent)
        .listSectionSpacing(.compact)
        .scrollDismissesKeyboard(.interactively)
        .scrollContentBackground(.hidden)
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                editorList
                actions.padding(.horizontal, 22).padding(.vertical, 10)
            }
            .background(theme.fill(theme.background))
            .navigationTitle(store.t("AI editor"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar"), systemImage: "xmark") { dismiss() }
                }
                ToolbarItem(placement: .topBarTrailing) {
                    Button(store.t("Writing tones"), systemImage: "ellipsis") { sheet = .library }
                        .disabled(loading || busy)
                        .accessibilityIdentifier("writer.tones")
                }
            }
        }
        .tint(theme.controlStrong)
        .presentationDetents([.fraction(0.7), .fraction(0.85), .large], selection: $detent)
        .onChange(of: needsRoom, initial: true) { _, more in
            if more, detent == .fraction(0.7) { detent = .fraction(0.85) }
        }
        .interactiveDismissDisabled(busy)
        .onChange(of: current, initial: true) { _, valid in if !valid { finish() } }
        .sheet(item: $sheet) { page in
            switch page {
            case .library:
                TGAIToneBrowser(session: session, selected: Binding(get: { selection.tone }, set: choose),
                                instructions: selection.options.instructions, tones: $catalog)
            case .create:
                TGAIToneEditor(session: session, titleMax: titleMax, promptMax: promptMax,
                               initial: TGAIToneDraft(nil, instructions: selection.options.instructions)) { created in
                    catalog.append(created)
                    choose(created)
                }
            case .languages:
                TGAIWriterLanguagePicker(store: store, languages: languages, selected: Binding(
                    get: { selection.tab == .translate ? selection.language : "" },
                    set: { activateTranslation($0) }
                ))
            }
        }
        .task(id: loading) { if loading { await load() } }
        .task(id: retrying) {
            guard retrying else { return }
            await load()
            retrying = false
        }
        .task(id: saving) { if let saving { await save(saving) } }
        .task(id: request) { if let request { await generate(request) } }
    }

    private func activateTranslation(_ language: String) {
        guard current, !busy else { return }
        if selection.tab == .translate, selection.language == language, request != nil || result != nil { return }
        selection.tab = .translate
        selection.language = language
        changed()
    }

    private var tabSelection: Binding<TGAIWriterSelection.Tab> {
        Binding(get: { selection.tab }, set: { tab in
            guard tab != selection.tab, current, !busy else { return }
            if tab == .translate {
                // In Ask mode do not generate or save an AI preference until
                // the user has chosen the destination. Cancel leaves the old tab.
                if let language = conversation.preferredTranslation { activateTranslation(language) }
                else { sheet = .languages }
                return
            }
            selection.tab = tab
            changed()
        })
    }

    private var tabs: some View {
        Picker(store.t("AI editor"), selection: tabSelection) {
            ForEach(TGAIWriterSelection.Tab.allCases, id: \.self) { tab in
                Text(store.t(tab.rawValue)).tag(tab)
            }
        }
        .pickerStyle(.segmented)
        .disabled(loading || busy)
        .accessibilityIdentifier("writer.tabs")
    }

    private var styles: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal) {
                HStack(spacing: 4) {
                    chip(store.t("Prompt"), selected: selection.composingPrompt, icon: "text.bubble") {
                        selection.composingPrompt.toggle()
                        changed()
                    }
                    chip(store.t("Create"), selected: false, icon: "plus.circle") { sheet = .create }
                        .disabled(titleMax <= 0 || promptMax <= 0)
                        .accessibilityIdentifier("writer.create")
                    ForEach(catalog) { tone in
                        let selected = !selection.composingPrompt && selection.style?.id == tone.id
                        chip(tone.title, selected: selected, emoji: tone.emoji) {
                            choose(selected ? nil : tone)
                        }
                        .contextMenu {
                            Button(store.t("Writing tones"), systemImage: "ellipsis.circle") { sheet = .library }
                        }
                    }
                }
            }
            .scrollIndicators(.hidden)
            .disabled(busy)
            .onChange(of: selection.style?.id, initial: true) { _, id in
                if let id { proxy.scrollTo(id) }
            }
        }
        .listRowInsets(EdgeInsets(top: 6, leading: 6, bottom: 6, trailing: 6))
    }

    private func chip(_ title: String, selected: Bool, icon: String = "wand.and.stars",
                      emoji: String = "", action: @escaping () -> Void) -> some View {
        Button(action: action) {
            VStack(spacing: 4) {
                if !emoji.isEmpty {
                    TGStickerImage(store: store, id: emoji, emoji: "✦", side: 24, api: session.api)
                        .accessibilityHidden(true)
                } else {
                    Image(systemName: icon).font(.title3).frame(height: 24).accessibilityHidden(true)
                }
                Text(title).font(.caption.weight(.medium))
            }
            .fixedSize()
            .frame(minWidth: 44, minHeight: 44)
        }
        .buttonStyle(.bordered)
        .buttonBorderShape(.roundedRectangle)
        .tint(selected ? theme.controlStrong : .clear)
        .foregroundStyle(selected ? theme.controlStrong : theme.text)
        .accessibilityAddTraits(selected ? .isSelected : [])
    }

    private var translation: some View {
        HStack(spacing: 8) {
            Button { sheet = .languages } label: {
                HStack(spacing: 4) {
                    Text(languageTitle(selection.language)).fixedSize(horizontal: false, vertical: true)
                    Image(systemName: "chevron.up.chevron.down").font(.caption2)
                }
                .font(.subheadline.weight(.medium))
                .frame(minHeight: 44)
            }
            .buttonStyle(.borderless)
            .accessibilityIdentifier("writer.language")
            Menu {
                Picker(store.t("Style"), selection: Binding(get: { selection.translationTone?.id ?? "" }, set: { id in
                    choose(catalog.first { $0.id == id })
                })) {
                    Text(store.t("Neutral")).tag("")
                    ForEach(catalog) { tone in Text(tone.title).tag(tone.id) }
                }
            } label: {
                Label(store.t("Style"), systemImage: "wand.and.stars")
                    .labelStyle(.iconOnly).frame(width: 44, height: 44)
            }
            .accessibilityValue(selection.translationTone?.title ?? store.t("Neutral"))
            .accessibilityIdentifier("writer.translateStyle")
        }
        .disabled(busy)
    }

    private func languageTitle(_ code: String) -> String {
        languages.first { $0.id == code }?.name ?? code
    }

    @ViewBuilder private var panelTitle: some View {
        if selection.tab == .translate {
            translation
        } else {
            Text(store.t(selection.tab == .style && result == nil ? "Original" : "Result"))
                .font(.subheadline.weight(.medium)).foregroundStyle(.secondary)
        }
    }

    private var emojify: some View {
        Toggle(isOn: binding(\.emojify)) {
            Label(store.t("Emojify"), systemImage: selection.emojify ? "checkmark.circle.fill" : "circle")
                .font(.subheadline)
        }
        .toggleStyle(.button).buttonStyle(.borderless)
        .disabled(busy)
        .accessibilityIdentifier("writer.emojify")
    }

    @ViewBuilder private var panels: some View {
        let initial = TGConversation.ComposeResult(text: input.text, emoji: input.emoji, formats: input.formats.formats)
        if selection.tab != .style || result != nil {
            if selection.tab == .style || input.text.count > 240 || input.text.filter({ $0.isNewline }).count > 5 {
                DisclosureGroup(store.t("Original"), isExpanded: $expanded) { rich(initial) }
                    .font(.subheadline)
            } else {
                TGAIWriterText(session: session, title: store.t("Original"), value: initial)
            }
        }
        VStack(alignment: .leading, spacing: 4) {
            if selection.tab == .proofread {
                panelTitle
            } else if typeSize.isAccessibilitySize {
                VStack(alignment: .leading) {
                    panelTitle
                    emojify
                }
            } else {
                HStack {
                    panelTitle
                    Spacer(minLength: 4)
                    emojify
                }
            }
            if let result {
                contentWithCopy(result)
                // Telegram's diff does not carry the original spoiler mask.
                if !input.formats.contains(where: { $0.style == "spoiler" }),
                   !result.formats.contains(where: { $0.style == "spoiler" }), let changes = changes(result.diff) {
                    DisclosureGroup(store.t("Proofread")) {
                        Text(changes).font(theme.font(.body)).foregroundStyle(theme.textStyle)
                    }
                }
            } else if request != nil {
                ProgressView(store.t("Cargando..."))
            } else if selection.tab == .style {
                contentWithCopy(initial)
            }
        }
    }

    private func rich(_ value: TGConversation.ComposeResult) -> some View {
        TGRichTextView(store: store, conversation: conversation, text: value.text, formats: value.formats,
                       font: theme.font(.body), ink: theme.text, linkColor: theme.strong, emoji: value.emoji)
            .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func contentWithCopy(_ value: TGConversation.ComposeResult) -> some View {
        HStack(alignment: .top, spacing: 4) {
            rich(value)
            Button { copy(value) } label: {
                Label(store.t("Copy"), systemImage: "doc.on.doc")
                    .labelStyle(.iconOnly).frame(width: 44, height: 44)
            }
            .buttonStyle(.borderless)
            .accessibilityIdentifier("writer.copy")
        }
    }

    @ViewBuilder private var always: some View {
        let setting = saving ?? saved
        Section {
            Toggle(isOn: Binding(get: { setting?.enabled == true }, set: { enabled in
                interacted = true
                saving = enabled ? selection.preference : TGAIChatStyle(enabled: false)
            })) {
                VStack(alignment: .leading, spacing: 4) {
                    Text(store.t("Always use in this chat"))
                    if let shown = setting?.enabled == true ? setting : selection.preference {
                        HStack(spacing: 4) {
                            Image(systemName: "arrow.forward").accessibilityHidden(true)
                            Text(subtitle(shown))
                        }
                        .font(.footnote).foregroundStyle(.secondary)
                    }
                }
            }
            .toggleStyle(.switch).tint(.green)
            .disabled(busy || saved == nil || (saved?.enabled != true && selection.preference == nil))
            .accessibilityIdentifier("writer.always")
            if let saveProblem { retry(saveProblem) }
        } footer: {
            Text(store.t("Every message you send in this chat will be rewritten with these settings."))
        }
    }

    private func subtitle(_ style: TGAIChatStyle) -> String {
        var parts = [String]()
        if style.proofread { parts.append(store.t("Proofread")) }
        if !style.tone.isEmpty {
            parts.append(catalog.first(where: style.matches)?.title ?? store.t("No disponible"))
        }
        if !style.language.isEmpty {
            parts.append(languageTitle(style.language))
        }
        if style.emojify { parts.append(store.t("Emojify")) }
        return parts.joined(separator: " + ")
    }

    private func retry(_ message: String) -> some View {
        HStack {
            Text(message).font(theme.font(.footnote)).foregroundStyle(theme.danger)
            if retrying {
                ProgressView()
            } else {
                Button(store.t("Reintentar")) { retrying = true }.buttonStyle(.borderless)
            }
        }
    }

    private var promptTooLong: Bool {
        selection.usesPrompt && promptMax > 0 && selection.options.instructions.unicodeScalars.count > promptMax
    }

    private var canSend: Bool {
        current && conversation.writerMatches(input) && target?.canSend(conversation) == true
    }

    private var actions: some View {
        HStack(spacing: 10) {
            if let result {
                Button { start() } label: {
                    Label(store.t("Regenerate"), systemImage: "arrow.clockwise").labelStyle(.iconOnly)
                }
                .buttonBorderShape(.circle).buttonStyle(.bordered)
                .accessibilityIdentifier("writer.preview")
                Button { accept(result, sendNow: false) } label: {
                    Text(store.t("Apply")).fontWeight(.semibold).foregroundStyle(ink).frame(maxWidth: .infinity)
                }
                .buttonBorderShape(.capsule).modifier(TGAIPrimaryAction())
                .accessibilityIdentifier("writer.apply")
                if input.editing == nil {
                Button { accept(result, sendNow: true) } label: {
                    Label(store.t("Send now"), systemImage: "paperplane.fill").labelStyle(.iconOnly).foregroundStyle(ink)
                }
                .buttonBorderShape(.circle).modifier(TGAIPrimaryAction())
                .accessibilityIdentifier("writer.send")
                .disabled(!canSend)
                }
            } else {
                Button { start() } label: {
                    Text(store.t("Generate")).fontWeight(.semibold).foregroundStyle(ink).frame(maxWidth: .infinity)
                }
                .buttonBorderShape(.capsule).modifier(TGAIPrimaryAction())
                .accessibilityIdentifier("writer.preview")
                .disabled(!selection.ready || promptTooLong || loading || request != nil)
                if selection.usesPrompt {
                    Button { start() } label: {
                        Label(store.t("Regenerate"), systemImage: "arrow.clockwise")
                            .labelStyle(.iconOnly).foregroundStyle(ink)
                    }
                    .buttonBorderShape(.circle).modifier(TGAIPrimaryAction())
                    .accessibilityIdentifier("writer.regenerate")
                    .disabled(!selection.ready || promptTooLong || loading || request != nil)
                }
            }
        }
        .controlSize(.large)
        .disabled(busy)
    }

    private func binding<Value: Equatable>(_ path: WritableKeyPath<TGAIWriterSelection, Value>) -> Binding<Value> {
        Binding(get: { selection[keyPath: path] }, set: { value in
            guard selection[keyPath: path] != value else { return }
            selection[keyPath: path] = value
            changed()
        })
    }

    private func choose(_ tone: TGAITone?) {
        if selection.tab == .proofread { selection.tab = .style }
        selection.tone = tone
        changed()
    }

    private func resetPreview() {
        request = nil
        result = nil
        problem = nil
    }

    /// Only explicit user selections follow an enabled chat preference. Restoring
    /// Telegram's choice, typing a prompt and opening the sheet never write it.
    private func changed() {
        interacted = true
        resetPreview()
        if saved?.enabled == true, let setting = selection.preference, setting != saved {
            saving = setting
        }
        if !selection.usesPrompt { start() }
    }

    private func start() {
        guard request == nil, selection.ready, !promptTooLong, current else { return }
        interacted = true
        result = nil
        problem = nil
        request = selection.options
    }

    private func generate(_ request: TGAIWriterOptions) async {
        do {
            let output = try await conversation.rewriteDraft(input, options: request, client: store.client)
            guard !Task.isCancelled, current, self.request == request else { return }
            result = output
            if output == nil {
                problem = conversation.writerMatches(input)
                    ? store.t("No disponible") : store.t("Draft changed. The result was not applied.")
            }
        } catch {
            guard !Task.isCancelled, current, self.request == request else { return }
            problem = store.failureText(error, or: "No disponible")
        }
        self.request = nil
    }

    private func load() async {
        guard current, let peer = conversation.peer else { return }
        if target == nil {
            target = TGAIWriterTarget(conversation)
            languages = TGAIWriterLanguage.list(conversation.translationLanguages, language: store.language)
        }
        async let tones: Void = loadCatalog()
        async let preference: Void = readPreference(peer)
        _ = await (tones, preference)
        guard !Task.isCancelled, current else { return }
        if !interacted {
            if let saved { selection.restore(saved, tones: catalog) }
            // Preselect the new target without writing an existing chat style.
            if let target = conversation.preferredTranslation { selection.language = target }
        }
        loading = false
    }

    private func loadCatalog() async {
        catalogProblem = nil
        do {
            let data = try await session.api.aiTones(account: .string(input.owner))
            guard !Task.isCancelled, current else { return }
            catalog = data["tones"]?.array?.compactMap(TGAITone.init) ?? []
            titleMax = Int(data["title_max"]?.int ?? 0)
            promptMax = Int(data["prompt_max"]?.int ?? 0)
            if titleMax <= 0 || promptMax <= 0 { catalogProblem = store.t("No disponible") }
        } catch {
            guard !Task.isCancelled, current else { return }
            catalogProblem = store.failureText(error, or: "No disponible")
        }
    }

    private func readPreference(_ peer: Int64) async {
        guard input.editing == nil else { return }
        saveProblem = nil
        do {
            let value = try await session.tone("chat_style", "", values: ["peer": .number(Double(peer))])
            saved = TGAIChatStyle.read(value)
            if saved == nil { saveProblem = store.t("No disponible") }
        } catch {
            guard !Task.isCancelled, current else { return }
            saved = nil
            saveProblem = store.failureText(error, or: "No disponible")
        }
    }

    private func save(_ preference: TGAIChatStyle) async {
        guard current, let peer = target?.peer else { return }
        saveProblem = nil
        do {
            let value = try await session.tone("set_chat_style", "", values: preference.values(peer: peer))
            if let updated = TGAIChatStyle.read(value) {
                saved = updated
            } else {
                saveProblem = store.t("No disponible")
            }
        } catch {
            guard !Task.isCancelled, current else { return }
            saveProblem = store.failureText(error, or: "No disponible")
        }
        saving = nil
    }

    private func changes(_ value: JSONValue?) -> AttributedString? {
        var output = AttributedString()
        for piece in TGAIChange.pieces(value) {
            var part = AttributedString(piece.text)
            switch piece.kind {
            case .removed:
                part.foregroundColor = theme.danger
                part.strikethroughStyle = .single
            case .added:
                part.foregroundColor = theme.controlStrong
                part.underlineStyle = .single
            case .plain: break
            }
            output.append(part)
        }
        return output.characters.isEmpty ? nil : output
    }

    private func accept(_ value: TGConversation.ComposeResult, sendNow: Bool) {
        guard current, let target, !sending, saving == nil else { return }
        sending = true
        Task {
            defer { sending = false }
            do {
                let accepted = try await session.accept(value, target: target, sendNow: sendNow, finish: finish)
                if !accepted { problem = store.t("Draft changed. The result was not applied.") }
            } catch {
                if current { problem = store.failureText(error, or: "No disponible") }
            }
        }
    }

    private func copy(_ value: TGConversation.ComposeResult) {
        guard session.current else { return }
        UIPasteboard.general.string = value.text
        store.toast = store.t("Copiado.")
    }
}

// MARK: tone library

@available(iOS 17.0, *)
private struct TGAIToneLabel: View {
    let store: TGStore
    let tone: TGAITone
    @Environment(\.tgTheme) private var theme

    var body: some View {
        HStack(spacing: 8) {
            if !tone.emoji.isEmpty {
                TGStickerImage(store: store, id: tone.emoji, emoji: "✦", side: 24).accessibilityHidden(true)
            }
            VStack(alignment: .leading) {
                Text(tone.title)
                if !tone.author.isEmpty {
                    Text(tone.author).font(theme.font(.footnote)).foregroundStyle(theme.muted)
                }
            }
        }
        .accessibilityElement(children: .combine)
    }
}

private struct TGAIToneDraft: Identifiable {
    let id: String
    var title: String
    var emoji: String
    var prompt: String
    var displayAuthor: Bool

    init(_ tone: TGAITone?, instructions: String = "") {
        id = tone?.id ?? ""
        title = tone?.title ?? ""
        emoji = tone?.emoji ?? ""
        prompt = tone?.prompt ?? instructions
        displayAuthor = tone?.displayAuthor ?? false
    }

    var name: String { title.trimmingCharacters(in: .whitespacesAndNewlines) }
    var instructions: String { prompt.trimmingCharacters(in: .whitespacesAndNewlines) }
    var values: JSONValue {
        ["title": .string(name), "emoji_id": .string(emoji), "prompt": .string(instructions),
         "display_author": .bool(displayAuthor)]
    }
    func valid(titleMax: Int, promptMax: Int) -> Bool {
        !emoji.isEmpty && !name.isEmpty && !instructions.isEmpty &&
            name.unicodeScalars.count <= titleMax && instructions.unicodeScalars.count <= promptMax
    }
}

@available(iOS 17.0, *)
private struct TGAIToneBrowser: View {
    let session: TGAIWriterSession
    @Binding var selected: TGAITone?
    var instructions = ""
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @Binding var tones: [TGAITone]
    @State private var titleMax = 0
    @State private var promptMax = 0
    @State private var examples = 0
    @State private var link = ""
    @State private var editing: TGAIToneDraft?
    @State private var example: TGAITone?
    @State private var deleting: TGAITone?
    @State private var problem: String?
    @State private var request: Request? = .load

    private enum Request: Equatable {
        case load, resolve(String), change(String, TGAITone)
    }

    private var store: TGStore { session.store }

    var body: some View {
        TGAIWriterPage(session: session, title: store.t("Writing tones")) {
            if let problem {
                Text(problem).foregroundStyle(theme.danger)
                if titleMax <= 0 { Button(store.t("Reintentar")) { request = .load } }
            }
            // 5.1: any save, removal or deletion hid the whole list behind this spinner, and it came back scrolled
            // to the top. Only the first load (or its retry) shows it; a change keeps the list, dimmed, with its
            // progress over it.
            if request == .load { ProgressView(store.t("Cargando...")) }
            if titleMax > 0, request != .load {
                tools.disabled(request != nil)
                Button(store.t("No tone")) { choose(nil) }.disabled(request != nil)
                ForEach(tones) { tone in
                    HStack {
                        Button { choose(tone) } label: {
                            TGAIToneLabel(store: store, tone: tone)
                                .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(selected?.id == tone.id ? .isSelected : [])
                        if selected?.id == tone.id {
                            Image(systemName: "checkmark").foregroundStyle(theme.controlStrongStyle)
                        }
                        if !tone.builtIn {
                            Menu { actions(tone) } label: {
                                Image(systemName: "ellipsis.circle").frame(width: 44, height: 44)
                            }
                            .accessibilityLabel(store.t("More options") + " · " + tone.title)
                        }
                    }
                    .disabled(request != nil)
                }
            }
        }
        .overlay { if request != nil, request != .load { ProgressView() } }
        .interactiveDismissDisabled(mutating)
        .task(id: request) { if let request { await run(request) } }
        .sheet(item: $example) { tone in
            TGAIToneExample(session: session, tone: tone, count: examples)
        }
        .sheet(item: $editing) { draft in
            TGAIToneEditor(session: session, titleMax: titleMax, promptMax: promptMax, initial: draft) { updated in
                install(updated)
                selected = updated
            }
        }
        .confirmationDialog(store.t("Delete this tone?"),
                            isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }),
                            titleVisibility: .visible, presenting: deleting) { tone in
            Button(store.t("Delete tone"), role: .destructive) { request = .change("delete", tone) }
            Button(store.t("Cancelar"), role: .cancel) {}
        } message: { tone in Text(tone.title) }
    }

    private var mutating: Bool {
        if case .change = request { return true }
        return false
    }

    @ViewBuilder private var tools: some View {
        Button {
            editing = TGAIToneDraft(nil, instructions: instructions)
        } label: {
            Label(store.t("New tone"), systemImage: "plus.circle")
        }
        HStack {
            TGComposeField(label: store.t("Tone link"), text: $link, modern: session.modern,
                           prompt: store.t("Enter a tone link"), keyboard: .URL)
                .textInputAutocapitalization(.never).autocorrectionDisabled()
            Button(store.t("Open")) { request = .resolve(link.trimmingCharacters(in: .whitespacesAndNewlines)) }
                .disabled(link.allSatisfy(\.isWhitespace))
        }
    }

    @ViewBuilder private func actions(_ tone: TGAITone) -> some View {
        if examples > 0 {
            Button(store.t("Example"), systemImage: "text.quote") { example = tone }
        }
        if !tone.link.isEmpty {
            Button(store.t("Copy link"), systemImage: "link") {
                guard session.current else { return }
                UIPasteboard.general.string = tone.link
                store.toast = store.t("Copiado.")
            }
        }
        if tone.creator {
            Button(store.t("Edit tone"), systemImage: "pencil") { editing = TGAIToneDraft(tone) }
            Button(store.t("Delete tone"), systemImage: "trash", role: .destructive) { deleting = tone }
        } else if tone.saved {
            Button(store.t("Remove tone"), systemImage: "minus.circle") { request = .change("remove", tone) }
        } else {
            Button(store.t("Save tone"), systemImage: "plus.circle") { request = .change("save", tone) }
        }
    }

    private func choose(_ tone: TGAITone?) {
        guard session.current else { return }
        selected = tone
        dismiss()
    }

    private func install(_ tone: TGAITone) {
        tones.removeAll { $0.id == tone.id }
        tones.insert(tone, at: 0)
    }

    private func run(_ request: Request) async {
        guard session.current else { return }
        problem = nil
        defer { self.request = nil }
        do {
            switch request {
            case .load:
                let catalog = try await session.api.aiTones(account: .string(session.input.owner))
                guard !Task.isCancelled, session.current else { return }
                tones = catalog["tones"]?.array?.compactMap(TGAITone.init) ?? []
                if let selected, !tones.contains(where: { $0.id == selected.id }) { install(selected) }
                titleMax = Int(catalog["title_max"]?.int ?? 0)
                promptMax = Int(catalog["prompt_max"]?.int ?? 0)
                examples = Int(catalog["examples"]?.int ?? 0)
                if titleMax <= 0 || promptMax <= 0 { problem = store.t("No disponible") }
            case .resolve(let slug):
                let answer = try await session.tone("resolve", slug)
                guard let tone = TGAITone(answer["tone"]) else { problem = store.t("No disponible"); return }
                install(tone)
                selected = tone
                link = ""
            case .change(let action, var tone):
                let answer = try await session.tone(action, tone.id)
                guard answer["ok"]?.bool == true else { problem = store.t("No disponible"); return }
                if action == "save" {
                    tone.saved = true
                    install(tone)
                    if selected?.id == tone.id { selected = tone }
                } else {
                    tones.removeAll { $0.id == tone.id }
                    if selected?.id == tone.id { selected = nil }
                }
            }
        } catch {
            if !Task.isCancelled, session.current { problem = store.failureText(error, or: "No disponible") }
        }
    }
}

@available(iOS 17.0, *)
private struct TGAIToneEditor: View {
    let session: TGAIWriterSession
    let titleMax: Int
    let promptMax: Int
    let saved: (TGAITone) -> Void
    @State private var draft: TGAIToneDraft
    @Environment(\.aiWriterInk) private var ink
    @State private var choosing = false
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme

    // A one-time copy. Closing the emoji picker must not reset what the user has typed.
    init(session: TGAIWriterSession, titleMax: Int, promptMax: Int, initial: TGAIToneDraft, saved: @escaping (TGAITone) -> Void) {
        self.session = session
        self.titleMax = titleMax
        self.promptMax = promptMax
        _draft = State(initialValue: initial)
        self.saved = saved
    }

    @State private var saving = false
    @State private var problem: String?

    var body: some View {
        let store = session.store
        NavigationStack {
            VStack(spacing: 0) {
                Form {
                    Button { choosing = true } label: {
                        if draft.emoji.isEmpty {
                            Image(systemName: "face.smiling").font(.largeTitle).frame(width: 72, height: 72)
                        } else {
                            TGStickerImage(store: store, id: draft.emoji, emoji: "✦", side: 72, api: session.api)
                        }
                    }
                    .buttonBorderShape(.circle).buttonStyle(.bordered)
                    .accessibilityLabel(store.t("Choose an emoji"))
                    .accessibilityIdentifier("writer.emoji")
                    .frame(maxWidth: .infinity)
                    .listRowBackground(Color.clear)
                    .listRowInsets(EdgeInsets())
                    Section {
                        TextField(store.t("Style name"), text: $draft.title)
                            .accessibilityIdentifier("writer.name")
                        counter(draft.name, max: titleMax)
                    }
                    Section {
                        TextField(store.t("Instructions"), text: $draft.prompt, axis: .vertical)
                            .lineLimit(3...8)
                            .accessibilityIdentifier("writer.instructions")
                        counter(draft.instructions, max: promptMax)
                    }
                    Toggle(store.t("Add a link to my account"), isOn: $draft.displayAuthor)
                        .accessibilityIdentifier("writer.author")
                    if let problem { Text(problem).foregroundStyle(theme.danger) }
                }
                .listSectionSpacing(.compact)
                .scrollDismissesKeyboard(.interactively)
                .scrollContentBackground(.hidden)
                Button {
                    guard !saving, draft.valid(titleMax: titleMax, promptMax: promptMax) else { return }
                    saving = true
                    problem = nil
                    Task {
                        if await save() { dismiss() }
                        saving = false
                    }
                } label: {
                    if saving {
                        ProgressView()
                    } else {
                        Text(draft.id.isEmpty ? store.t("Create") : store.t("Save tone"))
                            .fontWeight(.semibold).foregroundStyle(ink).frame(maxWidth: .infinity)
                    }
                }
                .controlSize(.large).buttonBorderShape(.capsule).modifier(TGAIPrimaryAction())
                .disabled(!draft.valid(titleMax: titleMax, promptMax: promptMax))
                .accessibilityIdentifier("writer.save")
                .padding(.horizontal, 22).padding(.vertical, 10)
            }
            .background(theme.fill(theme.background))
            .navigationTitle(draft.id.isEmpty ? store.t("New style") : store.t("Edit tone"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar"), systemImage: "xmark") { dismiss() }
                }
            }
        }
        .tint(theme.controlStrong)
        .disabled(saving)
        .interactiveDismissDisabled(saving)
        .presentationDetents([.fraction(0.65), .large])
        .sheet(isPresented: $choosing) {
            TGStickerSheet(store: store, conversation: session.conversation, custom: true, reactTo: nil, modern: session.modern,
                           then: { work in choosing = false; if session.current { work() } },
                           pick: { id in draft.emoji = id }, pickTitle: store.t("Choose an emoji"))
        }
    }

    @ViewBuilder private func counter(_ text: String, max: Int) -> some View {
        let count = text.unicodeScalars.count
        if count > 0 {
            Text(verbatim: "\(count) / \(max)").font(.footnote)
                .foregroundStyle(count > max ? theme.danger : theme.muted)
                .frame(maxWidth: .infinity, alignment: .trailing)
        }
    }

    private func save() async -> Bool {
        do {
            let value = try await session.tone(draft.id.isEmpty ? "create" : "update", draft.id, values: draft.values)
            guard let tone = TGAITone(value["tone"]) else { problem = session.store.t("No disponible"); return false }
            saved(tone)
            return true
        } catch {
            if !Task.isCancelled, session.current { problem = session.store.failureText(error) }
            return false
        }
    }
}

@available(iOS 17.0, *)
private struct TGAIToneExample: View {
    let session: TGAIWriterSession
    let tone: TGAITone
    let count: Int
    @State private var number = 0
    @State private var before: TGConversation.ComposeResult?
    @State private var after: TGConversation.ComposeResult?
    @State private var problem: String?

    var body: some View {
        let store = session.store
        TGAIWriterPage(session: session, title: store.t("Example")) {
            TGAIToneLabel(store: store, tone: tone)
            if let before, let after {
                TGAIWriterText(session: session, title: store.t("Original"), value: before)
                TGAIWriterText(session: session, title: store.t("Result"), value: after)
                if count > 1 {
                    Button(store.t("Another example")) { number = (number + 1) % count }
                }
            } else if let problem {
                Text(problem)
            } else {
                ProgressView(store.t("Cargando..."))
            }
        }
        .task(id: number) {
            before = nil
            after = nil
            problem = nil
            do {
                let value = try await session.tone("example", tone.id, values: ["num": .number(Double(number))])
                before = TGConversation.writerResult(value["before"])
                after = TGConversation.writerResult(value["after"])
                if before == nil || after == nil { problem = store.t("No disponible") }
            } catch {
                if session.current { problem = store.failureText(error) }
            }
        }
    }
}
