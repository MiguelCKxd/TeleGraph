// 4.0 phase 3f: what the native chat on iOS sends besides text and files, and the polls it shows, as
// app.js: «Adjuntar»'s Poll, Contact, Article and Checklist (pollSheet, shareContactSheet, articleSheet,
// checklistSheet), holding «Enviar» (sendOptions: without sound, scheduleSheet, scheduledList), a poll in
// a message (pollNode: vote, results, take the vote back, add an answer, close it) and an article read
// whole (articleView). As native/android/App/TGCompose.kt and TGComposeViews.kt.
import SwiftUI

// MARK: a form in a sheet

/// A sheet that makes a message (app.js formSheet): its fields, «Create» or «Enviar» and «Cancelar».
/// What failed shows inside it (the app's short message would stay under the sheet).
@available(iOS 17.0, *)
struct TGComposeForm<Content: View>: View {
    @ObservedObject var store: TGStore
    let title: String
    let action: String
    let modern: Bool
    let ready: Bool
    let submit: () async -> Bool
    let close: () -> Void
    @ViewBuilder let content: () -> Content
    @Environment(\.tgTheme) private var theme
    @State private var busy = false
    @State private var problem: String?
    /// How much of the screen the keyboard takes: «Clásico»'s sheet is measured, so its fields shrink
    /// to keep «Create» and «Cancelar» above it.
    @State private var keyboard: CGFloat = 0

    var body: some View {
        if modern { modernBody } else { classicBody }
    }

    private var fieldsHeight: CGFloat {
        let screen = UIScreen.main.bounds.height
        return keyboard > 0 ? max(120, screen - keyboard - theme.emLength(13)) : screen * 0.55
    }

    @ViewBuilder private var problemNote: some View {
        if let problem {
            Text(problem).font(modern ? theme.font(.footnote) : theme.ems(0.9)).foregroundStyle(theme.danger)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private var classicBody: some View {
        TGSheet(title: title) {
            ScrollView {
                VStack(alignment: .leading, spacing: theme.emLength(0.6)) { content() }
                    .padding(.horizontal, theme.emLength(0.4))
                    .padding(.bottom, theme.emLength(0.4))
                    .frame(maxWidth: .infinity, alignment: .leading)
            }
            .frame(maxHeight: fieldsHeight)
            .scrollDismissesKeyboard(.interactively)
            .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillChangeFrameNotification)) { note in
                let frame = note.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? CGRect ?? .zero
                keyboard = max(0, UIScreen.main.bounds.height - frame.minY)
            }
            .onReceive(NotificationCenter.default.publisher(for: UIResponder.keyboardWillHideNotification)) { _ in keyboard = 0 }
            VStack(alignment: .leading, spacing: theme.emLength(0.5)) {
                problemNote
                HStack(spacing: theme.emLength(0.4)) {
                    if busy { TGSpinner(color: theme.strong) }
                    TGButton(action, primary: true) { run() }.disabled(!ready || busy)
                    TGButton(store.t("Cancelar"), action: close)
                }
                .frame(maxWidth: .infinity)
            }
            .padding(.horizontal, theme.emLength(0.4))
            .padding(.top, theme.emLength(0.4))
        }
        // 5.1: as in Moderno, not swiped away while publishing (that discarded the file still being sent).
        .interactiveDismissDisabled(busy)
    }

    private var modernBody: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    content()
                    problemNote
                }
                .padding(20)
            }
            .scrollDismissesKeyboard(.interactively)
            .background(theme.fill(theme.background))
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(store.t("Cancelar"), action: close).foregroundStyle(theme.controlStrongStyle)
                }
                ToolbarItem(placement: .confirmationAction) {
                    if busy {
                        ProgressView().tint(theme.strong)
                    } else {
                        Button(action) { run() }.bold().foregroundStyle(ready ? theme.controlStrong : theme.muted).disabled(!ready)
                    }
                }
            }
        }
        .presentationDetents([.large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
        .presentationCornerRadius(theme.modernSheetRadius)
        .interactiveDismissDisabled(busy)
    }

    private func run() {
        guard ready, !busy else { return }
        busy = true
        problem = nil
        store.toast = nil
        store.status.held += 1
        Task {
            let done = await submit()
            busy = false
            if done {
                close()
            } else if let toast = store.toast {
                problem = toast
                store.toast = nil
            }
            store.status.held -= 1
        }
    }
}

/// A field of a form: its label above in «Clásico», the label as the prompt in «Moderno».
@available(iOS 17.0, *)
struct TGComposeField: View {
    let label: String
    @Binding var text: String
    let modern: Bool
    var prompt: String?
    var lines: ClosedRange<Int> = 1...1
    var keyboard: UIKeyboardType = .default
    /// Phase 3o: hides what is typed (the app lock's password).
    var secure = false
    @Environment(\.tgTheme) private var theme
    @FocusState private var focused: Bool

    var body: some View {
        if modern {
            VStack(alignment: .leading, spacing: 6) {
                if prompt != nil { Text(label).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle) }
                field(Text(prompt ?? label).foregroundStyle(theme.secondaryStyle))
                    .font(theme.font(.body)).foregroundStyle(theme.textStyle)
                    .padding(12)
                    .tgModernField(theme)
            }
        } else {
            TGLabeledField(label: label) {
                field(prompt.map { TGPrompt($0, theme) }).tgField(focused: focused)
            }
        }
    }

    @ViewBuilder
    private func field(_ prompt: Text?) -> some View {
        if secure {
            SecureField("", text: $text, prompt: prompt)
                .keyboardType(keyboard)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .focused($focused)
                .accessibilityLabel(label)
        } else {
            TextField("", text: $text, prompt: prompt, axis: lines.upperBound > 1 ? .vertical : .horizontal)
                .lineLimit(lines)
                .keyboardType(keyboard)
                .focused($focused)
                .accessibilityLabel(label)
        }
    }
}

/// A choice that is on or off: «[x] Text» in «Clásico», the system's switch in «Moderno».
@available(iOS 17.0, *)
struct TGComposeToggle: View {
    let label: String
    @Binding var isOn: Bool
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if modern {
            Toggle(label, isOn: $isOn).tint(theme.controlStrong).font(theme.font(.body)).foregroundStyle(theme.textStyle)
        } else {
            HStack(spacing: theme.emLength(0.5)) {
                TGToggle(isOn: $isOn, label: label)
                Text(label).font(theme.ems(0.9)).foregroundStyle(theme.textStyle)
                    .fixedSize(horizontal: false, vertical: true)
                    .onTapGesture { isOn.toggle() }
            }
        }
    }
}

// MARK: the sheets of «Adjuntar»

/// The sheet a choice of «Adjuntar» that is not a file raises.
@available(iOS 17.0, *)
struct TGComposeSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let kind: TGAttachKind
    let modern: Bool
    let close: () -> Void

    var body: some View {
        switch kind {
        case .poll: TGPollForm(store: store, conversation: conversation, modern: modern, close: close)
        case .checklist: TGChecklistForm(store: store, conversation: conversation, modern: modern, close: close)
        case .article: TGArticleForm(store: store, conversation: conversation, modern: modern, close: close)
        default: TGContactCardSheet(store: store, conversation: conversation, modern: modern, close: close)
        }
    }
}

/// «Poll» (app.js pollSheet): the question, two to twelve answers, quiz with its right answers and
/// explanation, anonymous and several answers; «More options» holds the rest.
@available(iOS 17.0, *)
struct TGPollForm: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    let close: () -> Void
    @State private var draft = TGConversation.PollDraft()
    @State private var more = false
    @Environment(\.tgTheme) private var theme

    private var ready: Bool {
        !draft.question.trimmingCharacters(in: .whitespaces).isEmpty
            && draft.answers.filter { !$0.trimmingCharacters(in: .whitespaces).isEmpty }.count >= 2
            && (!draft.quiz || !draft.correct.isEmpty)
    }

    var body: some View {
        TGComposeForm(store: store, title: store.t("Poll"), action: store.t("Create"), modern: modern, ready: ready,
                      submit: { await conversation.sendPoll(draft) }, close: close) {
            TGComposeField(label: store.t("Question"), text: $draft.question, modern: modern, lines: 1...3)
            TGComposeToggle(label: store.t("Quiz"), isOn: $draft.quiz, modern: modern)
            ForEach(draft.answers.indices, id: \.self) { index in
                VStack(alignment: .leading, spacing: modern ? 6 : theme.emLength(0.3)) {
                    // 5.0.1: a field still focused when its answer is removed writes back once more; an index binding crashed.
                    TGComposeField(label: store.t("Answer") + " \(index + 1)", text: Binding(
                        get: { draft.answers.indices.contains(index) ? draft.answers[index] : "" },
                        set: { if draft.answers.indices.contains(index) { draft.answers[index] = $0 } }), modern: modern)
                    if draft.quiz {
                        TGComposeToggle(label: store.t("Correct answer"), isOn: Binding(
                            get: { draft.correct.contains(index) },
                            set: { if $0 { draft.correct.insert(index) } else { draft.correct.remove(index) } }), modern: modern)
                    }
                }
            }
            buttons
            if draft.quiz {
                TGComposeField(label: store.t("Quiz explanation"), text: $draft.solution, modern: modern, lines: 2...4)
            }
            TGComposeToggle(label: store.t("Anonymous votes"), isOn: $draft.anonymous, modern: modern)
            TGComposeToggle(label: store.t("Multiple answers"), isOn: $draft.multiple, modern: modern)
            disclosure
            if more {
                if !draft.quiz {
                    TGComposeToggle(label: store.t("Participants can add answers"), isOn: $draft.openAnswers, modern: modern)
                    TGComposeToggle(label: store.t("Allow changing the vote"), isOn: $draft.revoting, modern: modern)
                }
                TGComposeToggle(label: store.t("Shuffle answer order"), isOn: $draft.shuffle, modern: modern)
                TGComposeToggle(label: store.t("Hide results until the poll closes"), isOn: $draft.hiddenResults, modern: modern)
                TGComposeToggle(label: store.t("Only eligible subscribers can vote"), isOn: $draft.subscribersOnly, modern: modern)
                TGComposeField(label: store.t("Allowed country codes, comma-separated (optional)"), text: $draft.countries,
                               modern: modern, prompt: "ES, MX")
                TGComposeField(label: store.t("Close after this many seconds (optional)"), text: $draft.closePeriod,
                               modern: modern, prompt: "3600", keyboard: .numberPad)
            }
        }
        .onChange(of: draft.answers.count) { _, count in draft.correct = draft.correct.filter { $0 < count } }
    }

    /// «Add answer» and «Remove last answer» (two at least, twelve at most).
    @ViewBuilder private var buttons: some View {
        let add = { draft.answers.append("") }
        let remove = { _ = draft.answers.popLast() }
        if modern {
            HStack(spacing: 16) {
                Button(action: add) { Label(store.t("Add answer"), systemImage: "plus.circle") }
                    .disabled(draft.answers.count >= 12)
                Button(action: remove) { Label(store.t("Remove last answer"), systemImage: "minus.circle") }
                    .disabled(draft.answers.count <= 2)
            }
            .font(theme.font(.subheadline)).foregroundStyle(theme.controlStrongStyle)
        } else {
            TGFlow(spacing: theme.emLength(0.3)) {
                TGButton(store.t("Add answer"), action: add).disabled(draft.answers.count >= 12)
                TGButton(store.t("Remove last answer"), action: remove).disabled(draft.answers.count <= 2)
            }
        }
    }

    /// «More options» (the web's <details>).
    @ViewBuilder private var disclosure: some View {
        if modern {
            Button { withAnimation(theme.spring) { more.toggle() } } label: {
                Label(store.t("More options"), systemImage: more ? "chevron.down" : "chevron.right")
            }
            .font(theme.font(.subheadline, bold: true)).foregroundStyle(theme.controlStrongStyle)
        } else {
            TGButton((more ? "▾ " : "▸ ") + store.t("More options")) { more.toggle() }
        }
    }
}

/// «Checklist» (app.js checklistSheet): a title and one task per line.
@available(iOS 17.0, *)
struct TGChecklistForm: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    let close: () -> Void
    @State private var title = ""
    @State private var tasks = ""

    var body: some View {
        let ready = !title.trimmingCharacters(in: .whitespaces).isEmpty
            && tasks.split(whereSeparator: \.isNewline).contains { !$0.trimmingCharacters(in: .whitespaces).isEmpty }
        TGComposeForm(store: store, title: store.t("Checklist"), action: store.t("Enviar"), modern: modern, ready: ready,
                      submit: { await conversation.sendChecklist(title: title, tasks: tasks) }, close: close) {
            TGComposeField(label: store.t("Title"), text: $title, modern: modern)
            TGComposeField(label: store.t("Tasks"), text: $tasks, modern: modern, prompt: store.t("One task per line"), lines: 4...10)
        }
    }
}

/// «Article» (app.js articleSheet): Markdown or HTML, right to left, addresses left as they are.
@available(iOS 17.0, *)
struct TGArticleForm: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    let close: () -> Void
    @State private var source = ""
    @State private var html = false
    @State private var rtl = false
    @State private var noLinks = false
    @Environment(\.tgTheme) private var theme

    var body: some View {
        let example = "# " + store.t("Title") + "\n\n" + store.t("Text") + " **" + store.t("Bold") + "** _" + store.t("Italic") + "_"
        TGComposeForm(store: store, title: store.t("Article"), action: store.t("Enviar"), modern: modern,
                      ready: !source.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                      submit: { await conversation.sendArticle(source: source, html: html, rtl: rtl, noLinks: noLinks) },
                      close: close) {
            TGComposeField(label: store.t("Article"), text: $source, modern: modern, prompt: example, lines: 8...16)
                .autocorrectionDisabled()
                .textInputAutocapitalization(.never)
            if modern {
                Picker(store.t("Format"), selection: $html) {
                    Text("Markdown").tag(false)
                    Text("HTML").tag(true)
                }
                .pickerStyle(.segmented)
            } else {
                TGLabeledField(label: store.t("Format")) {
                    HStack(spacing: theme.emLength(0.3)) {
                        TGButton("Markdown", primary: !html) { html = false }
                        TGButton("HTML", primary: html) { html = true }
                    }
                }
            }
            TGComposeToggle(label: store.t("Right to left"), isOn: $rtl, modern: modern)
            TGComposeToggle(label: store.t("Do not turn addresses into links"), isOn: $noLinks, modern: modern)
        }
    }
}

/// «Share contact» (app.js shareContactSheet): any name and number, or one of the contacts that has a phone.
@available(iOS 17.0, *)
struct TGContactCardSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    @ObservedObject private var contacts: TGContacts
    let modern: Bool
    let close: () -> Void
    @State private var manual = false
    @State private var first = ""
    @State private var last = ""
    @State private var phone = ""
    @Environment(\.tgTheme) private var theme

    init(store: TGStore, conversation: TGConversation, modern: Bool, close: @escaping () -> Void) {
        self.store = store
        self.conversation = conversation
        contacts = store.contacts
        self.modern = modern
        self.close = close
    }

    private var people: [TGContact] { (contacts.items ?? []).filter { !$0.phone.isEmpty } }

    var body: some View {
        Group {
            if manual {
                TGComposeForm(store: store, title: store.t("Share contact"), action: store.t("Enviar"), modern: modern,
                              ready: !(first + last).trimmingCharacters(in: .whitespaces).isEmpty && phone.filter(\.isNumber).count >= 5,
                              submit: { await conversation.sendContact(first: first, last: last, phone: phone) }, close: close) {
                    TGComposeField(label: store.t("First name"), text: $first, modern: modern)
                    TGComposeField(label: store.t("Last name"), text: $last, modern: modern)
                    TGComposeField(label: store.t("Phone number"), text: $phone, modern: modern, prompt: "+34…", keyboard: .phonePad)
                }
            } else if modern {
                modernList
            } else {
                classicList
            }
        }
        .task { if contacts.items == nil { await contacts.load() } }
    }

    private func send(_ person: TGContact) {
        let first = person.first.isEmpty ? person.name : person.first
        close()
        Task { await conversation.sendContact(first: first, last: person.last, phone: person.phone) }
    }

    private var classicList: some View {
        TGSheet(title: store.t("Share contact")) {
            TGSheetItem(store.t("First name") + " / " + store.t("Phone number") + "…") { manual = true }
            ScrollView {
                VStack(spacing: 0) {
                    if contacts.items == nil { TGSpinner().padding(theme.emLength(0.6)) }
                    ForEach(people) { person in
                        TGSheetItem(person.name + " · +" + person.phone) { send(person) }
                    }
                }
            }
            .frame(maxHeight: tgWindowHeight() * 0.5)
            TGSheetItem(store.t("Cancelar"), action: close)
        }
    }

    private var modernList: some View {
        NavigationStack {
            List {
                Button { manual = true } label: {
                    Label(store.t("First name") + " / " + store.t("Phone number") + "…", systemImage: "square.and.pencil")
                        .foregroundStyle(theme.controlStrongStyle)
                }
                .listRowBackground(theme.panel)
                Section {
                    if contacts.items == nil { ProgressView().frame(maxWidth: .infinity).listRowBackground(Color.clear) }
                    ForEach(people) { person in
                        Button { send(person) } label: {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(person.name).font(theme.font(.body)).foregroundStyle(theme.textStyle)
                                Text("+" + person.phone).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
                            }
                        }
                        .listRowBackground(theme.panel)
                    }
                }
            }
            .scrollContentBackground(.hidden)
            .background(theme.fill(theme.background))
            .navigationTitle(store.t("Share contact"))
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
    }
}

// MARK: holding «Enviar»

/// What holding «Enviar» leads to: its choices, the time for later and the chat's messages for later.
enum TGSendSheet: String, Identifiable {
    case options, schedule, ai, effects, preview, bot
    var id: String { rawValue }
}

@available(iOS 17.0, *)
extension TGConversation {
    /// app.js sendOptions: «Send without sound» and «Schedule message» when there is something to send.
    /// 4.3: «Scheduled messages» is in the chat's menus instead (`TGMessageTool.scheduled`).
    func sendChoices(_ chat: TGChat) -> [TGSendSheet] {
        let secret = chat.kind == "secret"
        let sending = canSubmit && editing == nil
        return [!secret ? .ai : nil, sending ? .options : nil, sending && !secret ? .schedule : nil].compactMap { $0 }
    }

    /// 4.3: «Send when online» (Telegram's): a person offline whose last seen shows, not in a secret chat, a topic
    /// or a thread.
    func sendsWhenOnline(_ chat: TGChat) -> Bool {
        canSubmit && editing == nil && chat.kind == "user" && chat.sendWhenOnline && topic == nil && threadRoot == nil
    }

    /// Sends it to wait among the messages for later until the other person comes online.
    func submitWhenOnline() async {
        await submit(schedule: "online")
    }

    /// 4.3: the chat's messages for later, raised over the open chat (none in a secret chat).
    func showScheduled(_ chat: TGChat) {
        if chat.kind != "secret" { tool = .scheduled }
    }
}

/// The sheets of holding «Enviar», raised one after another (two presentations cannot rise at once).
@available(iOS 17.0, *)
struct TGSendSheets: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let chat: TGChat
    let modern: Bool
    @Binding var sheet: TGSendSheet?
    @State private var next: TGSendSheet?

    /// 5.1: «Telegram AI» with nothing written raised an empty sheet that slid up and straight back down (the writer
    /// closes itself without a draft). It is not raised then: the note says to write first. Editing a message keeps
    /// the older sheet, which needs no draft.
    private var aiWithoutDraft: Bool {
        conversation.editing == nil
            && (conversation.composeInput(chat)?.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ?? true)
    }

    func body(content: Content) -> some View {
        content.sheet(item: Binding(get: { sheet == .ai && aiWithoutDraft ? nil : sheet }, set: { sheet = $0 }), onDismiss: {
            sheet = next
            next = nil
        }) { which in
            switch which {
            case .options: options
            case .preview, .effects, .bot:
                TGPanelDraft(store: store, chat: chat, conversation: conversation, mode: which.rawValue)
            case .schedule:
                if chat.isSelf && conversation.attachments.isEmpty {
                    TGReminderSheet(store: store, initial: nil, close: { sheet = nil }) { date, period, silent in
                        guard conversation.peer == chat.id, conversation.account == store.account,
                              conversation.attachments.isEmpty, conversation.editing == nil,
                              await conversation.submit(silent: silent, reminder: date, repeatPeriod: period) else {
                            throw TGClientError.core(store.toast ?? store.t("Error"))
                        }
                    }
                } else {
                    TGScheduleSheet(store: store, modern: modern) { when in
                        sheet = nil
                        Task { await conversation.submit(schedule: when) }
                    } close: { sheet = nil }
                }
            case .ai:
                if conversation.editing == nil {
                    TGAIWriterEntry(store: store, conversation: conversation, chat: chat, modern: modern) { sheet = nil }
                } else {
                    TGComposeAISheet(store: store, conversation: conversation, chat: chat, modern: modern) { sheet = nil }
                }
            }
        }
        .onChange(of: sheet) { _, value in
            guard value == .ai, aiWithoutDraft else { return }
            sheet = nil
            if conversation.composeInput(chat) != nil { store.toast = store.t("Escribe un mensaje") }
        }
    }

    /// «Clásico»'s sheet of choices (in «Moderno» they are the send button's menu).
    private var options: some View {
        let choices = conversation.sendChoices(chat)
        return TGSheet(title: store.t("Enviar")) {
            ForEach(TGCloudInput.options(chat, conversation)) { option in
                TGSheetItem(store.panelText(option.label)) { next = option; sheet = nil }
            }
            if choices.contains(.ai) {
                TGSheetItem(store.t("Telegram AI")) {
                    next = .ai
                    sheet = nil
                }
            }
            if choices.contains(.options) {
                TGSheetItem(store.t("Send without sound")) {
                    sheet = nil
                    Task { await conversation.submit(silent: true) }
                }
            }
            if choices.contains(.schedule) {
                TGSheetItem(store.t(chat.isSelf ? "Create a reminder" : "Schedule message")) {
                    next = .schedule
                    sheet = nil
                }
            }
            if conversation.sendsWhenOnline(chat) {
                TGSheetItem(store.t("Send when online")) {
                    sheet = nil
                    Task { await conversation.submitWhenOnline() }
                }
            }
            TGSheetItem(store.t("Cancelar")) { sheet = nil }
        }
    }
}

@available(iOS 17.0, *)
extension View {
    func tgSendSheets(_ store: TGStore, _ conversation: TGConversation, chat: TGChat, modern: Bool,
                      sheet: Binding<TGSendSheet?>) -> some View {
        modifier(TGSendSheets(store: store, conversation: conversation, chat: chat, modern: modern, sheet: sheet))
    }
}

@available(iOS 17.0, *)
private struct TGComposeAISheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let chat: TGChat
    let modern: Bool
    let close: () -> Void
    @Environment(\.tgTheme) private var theme
    @State private var input: TGConversation.ComposeInput?
    @State private var result: TGConversation.ComposeResult?
    @State private var languages = false
    @State private var problem: String?
    @State private var request: Request?

    private struct Request: Equatable {
        let mode: String
        var language: String?
    }

    private var title: String { languages ? store.t("Translation") : store.t("Telegram AI") }
    private var current: Bool { input.map(conversation.composeCurrent) ?? false }

    var body: some View {
        Group {
            if modern {
                NavigationStack {
                    List { contents }
                        .scrollContentBackground(.hidden)
                        .background(theme.fill(theme.background))
                        .navigationTitle(title).navigationBarTitleDisplayMode(.inline)
                        .toolbar {
                            ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar"), action: close) }
                        }
                }
                .presentationDetents([.medium, .large])
                .presentationDragIndicator(.visible)
            } else {
                TGSheet(title: title) {
                    TGSheetScroll(maxHeight: tgWindowHeight() * 0.55) { contents }
                    TGSheetItem(store.t("Cancelar"), action: close)
                }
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
        .onChange(of: current) { _, valid in if !valid { close() } }
        .task(id: request) {
            guard let request, let input else { return }
            do {
                let value = try await conversation.composeAI(input, mode: request.mode, language: request.language)
                guard !Task.isCancelled, current else { return }
                result = value
                if value == nil { problem = store.t("No disponible") }
            } catch {
                if current { problem = store.failureText(error, or: "No disponible") }
            }
        }
    }

    @ViewBuilder private var contents: some View {
        if let input, current {
            if let result {
                TGRichTextView(store: store, conversation: conversation, text: result.text, formats: result.formats,
                               font: modern ? theme.font(.body) : theme.ems(1), ink: theme.text,
                               emoji: result.draftFormats == nil ? [] : result.emoji)
                    .modifier(TGComposeAIText(modern: modern))
                row(store.t("Use in draft")) { conversation.applyComposeAI(input, result: result); close() }
                row(store.t("Copy")) {
                    if conversation.composeCurrent(input) {
                        UIPasteboard.general.string = result.text
                        store.toast = store.t("Copiado.")
                    }
                }
            } else if let problem {
                Text(problem).modifier(TGComposeAIText(modern: modern))
            } else if request != nil {
                ProgressView(store.t("Cargando..."))
            } else if languages {
                ForEach(conversation.translationLanguages, id: \.code) { language in
                    row(language.name) { languages = false; request = Request(mode: "translate", language: language.code) }
                }
            } else {
                row(store.t("Proofread")) { request = Request(mode: "proofread") }
                row(store.t("Add emojis")) { request = Request(mode: "emojify") }
                row(store.t("Translation")) {
                    if let target = conversation.preferredTranslation {
                        request = Request(mode: "translate", language: target)
                    } else { languages = true }
                }
                if !input.text.allSatisfy(\.isWhitespace) {
                    TGAIWriterLink(store: store, conversation: conversation, input: input, modern: modern, close: close)
                }
            }
        }
    }

    @ViewBuilder private func row(_ title: String, action: @escaping () -> Void) -> some View {
        if modern { Button(title, action: action).foregroundStyle(theme.textStyle) }
        else { TGSheetItem(title, action: action) }
    }
}

/// The answer of Telegram AI starts where the sheet's rows do (TGSheetItem), not in the middle of the sheet.
@available(iOS 17.0, *)
private struct TGComposeAIText: ViewModifier {
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    func body(content: Content) -> some View {
        content.frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, modern ? 0 : theme.emLength(0.6))
    }
}

/// «Schedule message» (app.js scheduleSheet): a day and time, an hour from now to begin with.
@available(iOS 17.0, *)
struct TGScheduleSheet: View {
    @ObservedObject var store: TGStore
    let modern: Bool
    let send: (String) -> Void
    let close: () -> Void
    @State private var when = Date().addingTimeInterval(3600)
    @Environment(\.tgTheme) private var theme

    /// The core's format: local time, «YYYY-MM-DDTHH:MM» (core.py scheduled_at).
    /// 5.1 (C3-K25): never a minute already gone: the earliest time the picker offered was fixed when the sheet opened,
    /// and a minute on the sheet later it was in the past (the core refused it or sent at once). Rounded up to the
    /// minute, at least a minute ahead.
    static func stamp(_ chosen: Date) -> String {
        let earliest = Date().addingTimeInterval(60)
        var date = max(chosen, earliest)
        let seconds = Calendar.current.component(.second, from: date)
        if seconds > 0, date <= earliest.addingTimeInterval(60) { date = date.addingTimeInterval(Double(60 - seconds)) }
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.calendar = Calendar(identifier: .gregorian)
        formatter.timeZone = .current
        formatter.dateFormat = "yyyy-MM-dd'T'HH:mm"
        return formatter.string(from: date)
    }

    private var picker: some View {
        DatePicker(store.t("Schedule message"), selection: $when, in: Date().addingTimeInterval(60)...,
                   displayedComponents: [.date, .hourAndMinute])
            .environment(\.locale, TGJoined.locale(store.language))
            .tint(theme.controlStrong)
    }

    var body: some View {
        if modern {
            NavigationStack {
                VStack(spacing: 16) {
                    picker.datePickerStyle(.graphical).labelsHidden()
                    Button(store.t("Enviar")) { send(Self.stamp(when)) }.buttonStyle(TGModernPrimaryButtonStyle())
                }
                .padding(20)
                .frame(maxHeight: .infinity, alignment: .top)
                .background(theme.fill(theme.background))
                .navigationTitle(store.t("Schedule message"))
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(store.t("Cancelar"), action: close).foregroundStyle(theme.controlStrongStyle)
                    }
                }
            }
            .presentationDetents([.large])
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: store.t("Schedule message")) {
                picker.datePickerStyle(.wheel).labelsHidden().frame(maxWidth: .infinity)
                    .foregroundStyle(theme.textStyle)
                TGSheetItem(store.t("Enviar")) { send(Self.stamp(when)) }
                TGSheetItem(store.t("Cancelar"), action: close)
            }
        }
    }
}

/// «Scheduled messages» (app.js scheduledList): the chat's messages for later, soonest first; each one
/// can go now or be deleted.
@available(iOS 17.0, *)
struct TGScheduledSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var conversation: TGConversation
    let modern: Bool
    let close: () -> Void
    @State private var items: [TGMessage]?
    @State private var reminderText = ""
    @State private var composing = false
    @State private var isSaved = false
    @State private var chosen: TGMessage?
    @State private var deleting = false
    /// 4.3: the message for later whose time changes, and that time (its words change in the input bar).
    @State private var rescheduling: TGMessage?
    @State private var moment = Date()
    @Environment(\.tgTheme) private var theme

    /// Whether a message for later's words can change: a text, or a caption (not a sticker's nor a poll's).
    static func wordsEditable(_ message: TGMessage) -> Bool { message.words != nil }

    /// The words an edit starts from: its text, or its caption.
    static func words(_ message: TGMessage) -> String { message.words ?? "" }

    /// 4.3: as in Telegram, a tap edits it in the chat's own input bar: its words, formatting, emoji and a new
    /// photo, video or file (no voice: Telegram does not turn a message into one). A sticker or a poll has no
    /// words, so only its time changes.
    private func edit(_ message: TGMessage) {
        chosen = nil
        guard Self.wordsEditable(message) else { return reschedule(message) }
        conversation.startEditingScheduled(message)
        close()
    }

    private func reschedule(_ message: TGMessage) {
        chosen = nil
        let later = Date().addingTimeInterval(3600)
        moment = message.whenOnline ? later
            : message.scheduled.map { Date(timeIntervalSince1970: $0) }.map { max($0, Date().addingTimeInterval(120)) } ?? later
        rescheduling = message
    }

    /// A new time for it; its words stay as they are.
    private func saveTime(_ message: TGMessage) async -> Bool {
        guard let left = await conversation.scheduledEdit(message.id, text: nil, when: TGScheduleSheet.stamp(moment)) else {
            return false
        }
        items = left
        return true
    }

    private func editor(_ message: TGMessage) -> some View {
        TGComposeForm(store: store, title: store.t("Schedule message"), action: store.t("Guardar"), modern: modern,
                      ready: true,
                      submit: { await saveTime(message) }, close: { rescheduling = nil }) {
            DatePicker(store.t("Schedule message"), selection: $moment, in: Date().addingTimeInterval(60)...,
                       displayedComponents: [.date, .hourAndMinute])
                .environment(\.locale, TGJoined.locale(store.language))
                .font(modern ? theme.font(.body) : theme.ems(1))
                .foregroundStyle(theme.textStyle)
                .tint(theme.controlStrong)
        }
    }

    private func when(_ message: TGMessage) -> String {
        if message.whenOnline { return store.t("Send when online") }
        guard let seconds = message.scheduled else { return "" }
        return TGDateFormatters.formatter(TGJoined.locale(store.language), date: .short, time: .short)
            .string(from: Date(timeIntervalSince1970: seconds))
    }

    private func scheduledBy(_ message: TGMessage) -> String {
        [when(message), message.sender].filter { !$0.isEmpty }.joined(separator: " · ")
    }

    private func line(_ message: TGMessage) -> String {
        let text = (message.visual ? message.caption ?? "" : message.text).split(whereSeparator: \.isWhitespace).joined(separator: " ")
        return String((text.isEmpty ? message.kind ?? "" : text).prefix(70))
    }

    private func act(_ message: TGMessage, now: Bool) {
        chosen = nil
        Task {
            if let left = await conversation.scheduledAction(message.id, sendNow: now) {
                items = left
                if left.isEmpty && !isSaved { close() }
            }
        }
    }

    var body: some View {
        Group {
            if let rescheduling { editor(rescheduling) }
            else if isSaved { remindersBody }
            else if modern { modernBody }
            else { classicBody }
        }
        .task {
            if let peer = conversation.peer {
                isSaved = store.chats.chat(peer)?.isSelf == true
                if !isSaved && store.chats.chat(peer) == nil, let owner = store.account {
                    let me = try? await store.client.bound(to: owner).savedMessages()
                    isSaved = me?["id"]?.int == peer && conversation.peer == peer && store.account == owner
                }
            }
            guard let list = await conversation.scheduledMessages() else { return close() }
            if list.isEmpty && !isSaved {
                store.toast = store.t("No scheduled messages.")
                close()
            } else {
                items = list
            }
        }
        .alert(store.t("Delete") + "?", isPresented: $deleting, presenting: chosen) { message in
            Button(store.t("Delete"), role: .destructive) { act(message, now: false) }
            Button(store.t("Cancelar"), role: .cancel) { chosen = nil }
        }
    }

    private var remindersBody: some View {
        NavigationStack {
            ScrollViewReader { reader in
                ScrollView {
                    LazyVStack(spacing: 10) {
                        if items == nil { ProgressView() }
                        if items?.isEmpty == true {
                            ContentUnavailableView(store.t("No reminders yet."), systemImage: "bell")
                        }
                        ForEach(items ?? []) { message in
                            VStack(alignment: .trailing, spacing: 5) {
                                Text(when(message)).font(.caption).foregroundStyle(theme.secondaryStyle)
                                    .frame(maxWidth: .infinity)
                                VStack(alignment: .trailing, spacing: 5) {
                                    TGInlineLabel(store: store, text: message.text.isEmpty ? line(message) : message.text,
                                                  emoji: message.emoji).foregroundStyle(theme.textStyle)
                                    HStack(spacing: 6) {
                                        if message.reminderPeriod > 0 { Image(systemName: "repeat") }
                                        if message.reminderSilent { Image(systemName: "bell.slash") }
                                        if let date = message.scheduled {
                                            Text(Date(timeIntervalSince1970: date), style: .time)
                                        }
                                    }.font(.caption2).foregroundStyle(theme.secondaryStyle)
                                }
                                .padding(11).background(theme.controlStrong.opacity(0.18), in: RoundedRectangle(cornerRadius: 16))
                                .frame(maxWidth: .infinity, alignment: .trailing)
                                .contextMenu {
                                    if Self.wordsEditable(message) {
                                        Button(store.t("Editar")) { edit(message) }
                                    }
                                    Button(store.t("Schedule message")) { reschedule(message) }
                                    Button(store.t("Send now")) { act(message, now: true) }
                                    Button(store.t("Delete"), role: .destructive) { chosen = message; deleting = true }
                                }
                            }.id(message.id)
                        }
                    }.padding()
                }
                .defaultScrollAnchor(.bottom)
                .refreshable { if let result = await conversation.scheduledMessages() { items = result } }
                .onChange(of: items?.last?.id) { _, last in
                    if let last { reader.scrollTo(last, anchor: .bottom) }
                }
            }
            .background(theme.fill(theme.background))
            .navigationTitle(store.t("Reminders")).navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(action: close) { Label(store.t("Close"), systemImage: "xmark") }
                }
            }
            .safeAreaInset(edge: .bottom) {
                HStack {
                    TextField(store.t("Escribe un mensaje"), text: $reminderText, axis: .vertical)
                        .lineLimit(1...5).textFieldStyle(.plain)
                        .padding(.horizontal, 16).padding(.vertical, 11).background(.regularMaterial, in: Capsule())
                    Button { composing = true } label: {
                        Image(systemName: "bell.badge.fill").frame(width: 44, height: 44)
                            .foregroundStyle(theme.accentInk).background(theme.accentFill(theme.controlStrong), in: Circle())
                    }.accessibilityLabel(store.t("Create a reminder"))
                        .disabled(reminderText.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }.padding(10)
            }
        }
        .presentationDetents([.large])
        .sheet(isPresented: $composing) {
            if let owner = store.account, let peer = conversation.peer {
                TGReminderSheet(store: store, initial: nil, close: { composing = false }) { date, period, silent in
                    guard owner == store.account, peer == conversation.peer else { throw TGClientError.core(store.t("Error")) }
                    _ = try await store.client.bound(to: owner).noteReminder(account: .string(owner), peer: .number(Double(peer)),
                        text: .string(reminderText), when: .string(String(Int(date.timeIntervalSince1970))),
                        repeatPeriod: .number(Double(period)), silent: .bool(silent))
                    reminderText = ""
                    if let result = await conversation.scheduledMessages() { items = result }
                }
            }
        }
    }

    private var classicBody: some View {
        TGSheet(title: chosen.map(scheduledBy) ?? store.t("Scheduled messages")) {
            if let message = chosen {
                TGInlineLabel(store: store, text: line(message), emoji: message.emoji).font(theme.ems(0.9)).foregroundStyle(theme.muted).padding(.horizontal, theme.emLength(0.4))
                    .padding(.bottom, theme.emLength(0.4))
                if Self.wordsEditable(message) { TGSheetItem(store.t("Editar")) { edit(message) } }
                TGSheetItem(store.t("Schedule message")) { reschedule(message) }
                TGSheetItem(store.t("Send now")) { act(message, now: true) }
                TGSheetItem(store.t("Delete"), danger: true) { deleting = true }
                TGSheetItem(store.t("Volver")) { chosen = nil }
            } else {
                ScrollView {
                    VStack(spacing: 0) {
                        if items == nil { TGSpinner().padding(theme.emLength(0.6)) }
                        ForEach(items ?? []) { message in
                            TGSheetItem(scheduledBy(message) + " · " + line(message)) { chosen = message }
                        }
                    }
                }
                .frame(maxHeight: tgWindowHeight() * 0.5)
                TGSheetItem(store.t("Cancelar"), action: close)
            }
        }
    }

    private var modernBody: some View {
        NavigationStack {
            List {
                if items == nil { ProgressView().frame(maxWidth: .infinity).listRowBackground(Color.clear) }
                ForEach(items ?? []) { message in
                    // 4.3: a tap edits it (its words and when it goes), as in Telegram.
                    Button { edit(message) } label: {
                        VStack(alignment: .leading, spacing: 3) {
                            TGInlineLabel(store: store, text: line(message), emoji: message.emoji).font(theme.font(.body)).foregroundStyle(theme.textStyle).lineLimit(2)
                            Label(scheduledBy(message), systemImage: "clock").font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityHint(store.t("Editar"))
                    .listRowBackground(theme.panel)
                    .swipeActions(edge: .trailing) {
                        Button(store.t("Delete"), role: .destructive) { act(message, now: false) }
                    }
                    .swipeActions(edge: .leading) {
                        Button(store.t("Send now")) { act(message, now: true) }.tint(theme.controlStrong)
                    }
                    .contextMenu {
                        if Self.wordsEditable(message) {
                            Button { edit(message) } label: { Label(store.t("Editar"), systemImage: "pencil") }
                        }
                        Button { reschedule(message) } label: { Label(store.t("Schedule message"), systemImage: "calendar.badge.clock") }
                        Button { act(message, now: true) } label: { Label(store.t("Send now"), systemImage: "paperplane") }
                        Button(role: .destructive) {
                            chosen = message
                            deleting = true
                        } label: { Label(store.t("Delete"), systemImage: "trash") }
                    }
                }
            }
            .scrollContentBackground(.hidden)
            .background(theme.fill(theme.background))
            .navigationTitle(store.t("Scheduled messages"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button(store.t("Cerrar"), action: close).foregroundStyle(theme.controlStrongStyle)
                }
            }
        }
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
        .presentationCornerRadius(theme.modernSheetRadius)
    }
}

// MARK: a poll in a message

/// A poll as app.js pollNode draws it: the question, its picture, the answers (a tap votes; with several
/// answers they are marked and «Vote» sends them), the shares once it may show them, «Quiz · 12» or
/// «Poll · 12», and «Retract vote», the explanation, «Add answer» and «Close poll» when they apply.
@available(iOS 17.0, *)
struct TGPollBox: View {
    /// 5.1: not observed (TGRowLook).
    let store: TGStore
    let peer: Int64
    let message: TGMessage
    let poll: TGPoll
    let modern: Bool
    var ink: Color?
    var quiet: Color?
    var look = TGRowLook()
    @Environment(\.tgTheme) private var theme
    @State private var picked: Set<String> = []
    @State private var adding = false
    @State private var answer = ""
    @State private var closing = false

    private var conversation: TGConversation { store.conversation }
    private var text: Color { ink ?? theme.text }
    private var muted: Color { quiet ?? theme.muted }

    /// The answers in their order; a shuffled poll takes one of its own for this run of the app.
    private var answers: [TGPollAnswer] {
        guard poll.shuffle else { return poll.answers }
        return poll.answers.sorted { first, second in
            func place(_ answer: TGPollAnswer) -> Int {
                var hasher = Hasher()
                hasher.combine(message.id)
                hasher.combine(answer.option)
                return hasher.finalize()
            }
            return place(first) < place(second)
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: modern ? 8 : theme.emLength(0.3)) {
            if modern {
                Text(poll.question).accessibilityAddTraits(.isHeader).font(theme.font(.headline)).foregroundStyle(text).fixedSize(horizontal: false, vertical: true)
            } else {
                Text((poll.quiz ? "? " : "≡ ") + poll.question).font(theme.ems(1, bold: true)).foregroundStyle(ink ?? theme.strong)
                    .fixedSize(horizontal: false, vertical: true)
            }
            attachment(poll.attachedMedia, "attached")
            ForEach(answers) { row($0) }
            Text(store.t(poll.quiz ? "Quiz" : "Poll") + (poll.hiddenResults && !poll.closed ? "" : " · \(poll.total)"))
                .font(modern ? theme.font(.caption) : theme.ems(0.8)).foregroundStyle(muted)
            actions
            if (poll.settled || poll.creator), !poll.solution.isEmpty {
                Text(poll.solution).font(modern ? theme.font(.footnote) : theme.ems(0.88)).foregroundStyle(text)
                    .fixedSize(horizontal: false, vertical: true)
            }
            if poll.settled || poll.creator { attachment(poll.solutionMedia, "solution") }
        }
        // app.css .poll: a box in the line colour in «Clásico».
        .padding(modern ? 0 : theme.emLength(0.4))
        .overlay { if !modern { Rectangle().stroke(theme.line, lineWidth: 1) } }
        .padding(.vertical, modern ? 4 : theme.emLength(0.2))
        .frame(minWidth: modern ? 220 : nil, alignment: .leading)
        .alert(store.t("Add answer"), isPresented: $adding) {
            TextField(store.t("Answer"), text: $answer)
            Button(store.t("Add answer")) {
                let text = answer
                answer = ""
                Task { await conversation.addPollAnswer(message.id, text) }
            }
            Button(store.t("Cancelar"), role: .cancel) { answer = "" }
        }
        .alert(store.t("Close poll") + "?", isPresented: $closing) {
            Button(store.t("Close poll"), role: .destructive) { Task { await conversation.closePoll(message.id) } }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
    }

    /// A picture that goes with the question or the explanation (/media?…&poll=attached|solution).
    @ViewBuilder private func attachment(_ kind: String?, _ part: String) -> some View {
        if kind == "photo", store.inlineMedia {
            let url = store.mediaClient.resource("/media", ["peer": String(peer), "id": String(message.id), "thumb": "1", "poll": part])
            // A picture read before is there in the first frame; while one whose proportions are known comes again,
            // its placeholder has the picture's own box (the bare placeholder filled the largest one, then shrank).
            TGCachedPicture(url: url) { image in
                if let image {
                    Image(uiImage: image).resizable().scaledToFit()
                } else if let ratio = TGThumbnails.ratio(url) {
                    muted.opacity(0.15).aspectRatio(ratio, contentMode: .fit)
                } else {
                    muted.opacity(0.15)
                }
            }
            .frame(maxWidth: modern ? 260 : theme.emLength(18), maxHeight: modern ? 200 : theme.emLength(14))
            .clipShape(RoundedRectangle(cornerRadius: modern ? 10 : 0, style: .continuous))
            .accessibilityLabel(store.t("Attachment"))
        } else if let kind {
            Text((kind == "video" ? "▶ " : "▣ ") + store.t("Attachment")).font(modern ? theme.font(.footnote) : theme.ems(0.85))
                .foregroundStyle(muted)
        }
    }

    private func tap(_ answer: TGPollAnswer) {
        guard !poll.settled else { return }
        if poll.multiple {
            if picked.contains(answer.option) { picked.remove(answer.option) } else { picked.insert(answer.option) }
            TGHaptics.tap()
        } else {
            Task { await conversation.vote(message.id, [answer.option]) }
        }
    }

    @ViewBuilder private func row(_ answer: TGPollAnswer) -> some View {
        let share = poll.share(answer)
        let marked = answer.chosen || picked.contains(answer.option)
        Button { tap(answer) } label: {
            if modern {
                VStack(alignment: .leading, spacing: 4) {
                    HStack(spacing: 8) {
                        Image(systemName: answer.correct ? "checkmark.circle.fill" : marked ? "largecircle.fill.circle"
                              : poll.multiple ? "square" : "circle")
                            .foregroundStyle(answer.correct ? theme.strong : marked ? text : muted)
                        Text(answer.text).font(theme.font(.body)).foregroundStyle(text).multilineTextAlignment(.leading)
                            .frame(maxWidth: .infinity, alignment: .leading)
                        if poll.showsResults { Text("\(share)%").font(theme.font(.footnote, bold: true)).foregroundStyle(text) }
                    }
                    if poll.showsResults {
                        GeometryReader { box in
                            Capsule().fill(muted.opacity(0.2))
                                .overlay(alignment: .leading) {
                                    Capsule().fill(answer.correct ? theme.strong : text.opacity(0.75))
                                        .frame(width: box.size.width * CGFloat(share) / 100)
                                }
                        }
                        .frame(height: 4)
                    }
                }
                .padding(.vertical, 6).padding(.horizontal, 10)
                .background(text.opacity(picked.contains(answer.option) ? 0.14 : 0.06),
                            in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            } else {
                HStack(spacing: theme.emLength(0.4)) {
                    Text((marked ? "[x] " : "[ ] ") + answer.text).font(theme.ems(0.95)).foregroundStyle(text)
                        .multilineTextAlignment(.leading)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    if poll.showsResults { Text("\(share)%").font(theme.ems(0.85)).foregroundStyle(muted) }
                }
                .padding(.horizontal, theme.emLength(0.4))
                .padding(.vertical, theme.emLength(0.3))
                .background(alignment: .leading) {
                    // app.css .poll .answer .fill: the share in the selection colour.
                    if poll.showsResults {
                        GeometryReader { box in
                            theme.selected.frame(width: box.size.width * CGFloat(share) / 100)
                        }
                    }
                }
                .overlay(Rectangle().stroke(answer.correct || picked.contains(answer.option) ? theme.strong
                                            : answer.chosen ? text : theme.line, lineWidth: 1))
            }
        }
        .buttonStyle(.plain)
        // Once voted or closed the answers stay readable, only no longer buttons (a hold opens the message's menu).
        .allowsHitTesting(!poll.settled)
        .accessibilityAddTraits(poll.settled ? [] : .isButton)
        .accessibilityValue(poll.showsResults ? "\(share)%" : "")
        .accessibilityAddTraits(marked ? .isSelected : [])
    }

    /// «Vote» (several answers), «Retract vote», «Add answer» and «Close poll», as they apply.
    @ViewBuilder private var actions: some View {
        let vote = !poll.settled && poll.multiple
        let retract = poll.voted && !poll.closed && poll.revoting
        let add = !poll.closed && poll.openAnswers
        let close = !poll.closed && (message.out || poll.creator)
        if vote || retract || add || close {
            TGFlow(spacing: modern ? 8 : theme.emLength(0.3)) {
                if vote {
                    button(store.t("Vote"), primary: true) {
                        let options = poll.answers.map(\.option).filter(picked.contains)
                        guard !options.isEmpty else { return }
                        Task { if await conversation.vote(message.id, options) { picked = [] } }
                    }
                    .disabled(picked.isEmpty)
                }
                if retract { button(store.t("Retract vote")) { Task { await conversation.vote(message.id, []) } } }
                if add { button(store.t("Add answer")) { adding = true } }
                if close { button(store.t("Close poll"), danger: true) { closing = true } }
            }
        }
    }

    @ViewBuilder private func button(_ title: String, primary: Bool = false, danger: Bool = false,
                                     action: @escaping () -> Void) -> some View {
        if modern {
            Button(title, action: action)
                .font(theme.font(.subheadline, bold: primary))
                .foregroundStyle(danger ? theme.danger : text)
                .padding(.horizontal, 12).padding(.vertical, 6)
                .background(text.opacity(primary ? 0.18 : 0.08), in: Capsule())
                .buttonStyle(.plain)
        } else {
            TGButton(title, primary: primary, danger: danger, action: action)
        }
    }
}

// MARK: an article

/// «📰 Read article» under an article's preview (app.js: the comments-button style).
@available(iOS 17.0, *)
struct TGArticleButton: View {
    @ObservedObject var store: TGStore
    let message: TGMessage
    let modern: Bool
    var ink: Color?
    @Environment(\.tgTheme) private var theme

    var body: some View {
        Button { store.conversation.reading = message } label: {
            if modern {
                Label(store.t("Read article"), systemImage: "newspaper").font(theme.font(.subheadline, bold: true))
                    .foregroundStyle(ink ?? theme.strong)
            } else {
                Text("📰 " + store.t("Read article")).font(theme.ems(0.9)).foregroundStyle(ink ?? theme.control)
                    .padding(.vertical, theme.emLength(0.2))
            }
        }
        .buttonStyle(.plain)
    }
}

/// An article whole (app.js articleView): its photos one by one, its text, «Copy».
@available(iOS 17.0, *)
struct TGArticleSheet: View {
    @ObservedObject var store: TGStore
    let peer: Int64
    let message: TGMessage
    let modern: Bool
    let close: () -> Void
    @State private var text: String?
    @State private var photos = 0
    @State private var index = 0
    @Environment(\.tgTheme) private var theme

    private func copy() {
        UIPasteboard.general.string = text ?? ""
        store.toast = store.t("Copiado.")
    }

    @ViewBuilder private var carousel: some View {
        if photos > 0 {
            VStack(spacing: modern ? 8 : theme.emLength(0.3)) {
                TabView(selection: $index) {
                    ForEach(0..<photos, id: \.self) { place in
                        AsyncImage(url: store.mediaClient.resource("/media", ["peer": String(peer), "id": String(message.id),
                                                                         "thumb": "1", "photo": String(place)])) { phase in
                            if case .success(let image) = phase { image.resizable().scaledToFit() } else { TGSpinner() }
                        }
                        .tag(place)
                        .accessibilityLabel(store.t("Foto") + " \(place + 1)/\(photos)")
                    }
                }
                .tabViewStyle(.page(indexDisplayMode: .never))
                .frame(height: 220)
                HStack(spacing: theme.emLength(0.6)) {
                    if modern {
                        Button { withAnimation(theme.spring) { index -= 1 } } label: { Image(systemName: "chevron.left") }
                            .disabled(index == 0).accessibilityLabel(store.t("Previous page"))
                        Text("\(index + 1)/\(photos)").font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
                        Button { withAnimation(theme.spring) { index += 1 } } label: { Image(systemName: "chevron.right") }
                            .disabled(index == photos - 1).accessibilityLabel(store.t("Next page"))
                    } else {
                        TGSymbolButton("‹", label: store.t("Previous page")) { index -= 1 }.disabled(index == 0)
                        Text("\(index + 1)/\(photos)").font(theme.ems(0.85)).foregroundStyle(theme.muted)
                        TGSymbolButton("›", label: store.t("Next page")) { index += 1 }.disabled(index == photos - 1)
                    }
                }
                .foregroundStyle(theme.controlStrongStyle)
            }
        }
    }

    @ViewBuilder private var reading: some View {
        if let text {
            Text(text).font(modern ? theme.font(.body) : theme.ems(1)).foregroundStyle(theme.textStyle)
                .textSelection(.enabled)
                .frame(maxWidth: .infinity, alignment: .leading)
        } else {
            TGSpinner().frame(maxWidth: .infinity)
        }
    }

    var body: some View {
        Group {
            if modern {
                NavigationStack {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 14) {
                            carousel
                            reading
                        }
                        .padding(20)
                    }
                    .background(theme.fill(theme.background))
                    .navigationTitle(store.t("Article"))
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(store.t("Cerrar"), action: close).foregroundStyle(theme.controlStrongStyle)
                        }
                        ToolbarItem(placement: .primaryAction) {
                            Button(action: copy) { Image(systemName: "doc.on.doc") }
                                .accessibilityLabel(store.t("Copy")).disabled(text == nil)
                        }
                    }
                }
                .presentationDetents([.large])
                .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
                .presentationCornerRadius(theme.modernSheetRadius)
            } else {
                TGSheet(title: store.t("Article")) {
                    ScrollView {
                        VStack(alignment: .leading, spacing: theme.emLength(0.6)) {
                            carousel
                            reading
                        }
                        .padding(.horizontal, theme.emLength(0.4))
                    }
                    .frame(maxHeight: tgWindowHeight() * 0.6)
                    HStack(spacing: theme.emLength(0.4)) {
                        TGButton(store.t("Copy"), action: copy).disabled(text == nil)
                        TGButton(store.t("Cancelar"), action: close)
                    }
                    .frame(maxWidth: .infinity)
                    .padding(.top, theme.emLength(0.4))
                }
            }
        }
        .task {
            guard let article = await store.conversation.article(message.id) else { return close() }
            photos = article.photos
            text = article.text
        }
    }
}

@available(iOS 17.0, *)
extension View {
    /// The article being read, over the open chat (each design's screen raises it).
    func tgArticleReader(_ store: TGStore, _ conversation: TGConversation, peer: Int64, modern: Bool) -> some View {
        sheet(item: Binding(get: { conversation.reading }, set: { conversation.reading = $0 })) { message in
            TGArticleSheet(store: store, peer: peer, message: message, modern: modern) { conversation.reading = nil }
        }
    }
}
