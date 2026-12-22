// 5.1.1: «Buscar en el chat» as Telegram does it: the chat's header gives way to a search field, the composer to a
// bar with «3 de 12», the arrows to the older and newer results, the list of results and the calendar, and the
// chat itself goes to each result and lights it. «Búsqueda clásica en el chat» (Ajustes) keeps the sheet of 5.1
// (TGChatSearchSheet). As native/android/App/TGChatSearch.kt.
import SwiftUI
import UIKit

/// What the search in the chat holds: its words, the messages found (the newest first) and which one is shown.
@available(iOS 17.0, *)
@MainActor
final class TGChatFinder: ObservableObject {
    /// The words in the field; each change searches again a moment after the last key.
    @Published var query = "" { didSet { if query != oldValue { schedule() } } }
    /// The messages found, the newest first.
    @Published private(set) var results: [TGMessage] = []
    /// Which of them the chat shows (0, the newest).
    @Published private(set) var index = 0
    /// A search is on its way.
    @Published private(set) var searching = false
    /// The words the results answer (empty before the first answer).
    @Published private(set) var searched = ""
    /// Why the last search failed.
    @Published private(set) var failure: String?
    /// The results as a list over the chat instead of one by one in it.
    @Published var listing = false
    /// The calendar, to go to a day.
    @Published var choosingDay = false
    /// Changes when the field should take the keyboard.
    @Published private(set) var focusRevision = 0

    weak var conversation: TGConversation?
    private var task: Task<Void, Never>?
    private var jumping: Task<Void, Never>?
    /// The message the last jump asked for: a jump still waiting for an earlier one is dropped when another came.
    private var target: Int64?
    /// The chat the search belongs to.
    private var peer: Int64?
    /// While the words are put in place without searching.
    private var quiet = false

    private var store: TGStore? { conversation?.store }
    private var words: String { query.trimmingCharacters(in: .whitespacesAndNewlines) }

    /// The message shown, if any.
    var current: TGMessage? { results.indices.contains(index) ? results[index] : nil }
    var hasOlder: Bool { index + 1 < results.count }
    var hasNewer: Bool { index > 0 && !results.isEmpty }
    /// The words were searched and nothing was found.
    var empty: Bool { !searching && failure == nil && !searched.isEmpty && searched == words && results.isEmpty }

    /// «3 de 12».
    func counter(_ store: TGStore) -> String {
        store.t("{current} of {total}")
            .replacingOccurrences(of: "{current}", with: "\(index + 1)")
            .replacingOccurrences(of: "{total}", with: "\(results.count)")
    }

    /// Opens with `words` (a #hashtag searches at once; with none, the field takes the keyboard).
    func begin(_ words: String, peer: Int64?) {
        clear()
        self.peer = peer
        quiet = true
        query = words
        quiet = false
        if words.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            focusRevision += 1
        } else {
            schedule(after: .zero)
        }
    }

    /// Closes: nothing more is searched or gone to.
    func end() {
        clear()
        peer = nil
    }

    private func clear() {
        task?.cancel()
        task = nil
        target = nil
        quiet = true
        query = ""
        quiet = false
        results = []
        index = 0
        searching = false
        searched = ""
        failure = nil
        listing = false
        choosingDay = false
    }

    /// «Buscar» on the keyboard: at once, without waiting for the pause.
    func submit() {
        guard words != searched || failure != nil else { return }
        schedule(after: .zero)
    }

    private func still(_ peer: Int64?) -> Bool {
        guard let conversation else { return false }
        return conversation.finding && conversation.peer == peer && self.peer == peer
    }

    private func schedule(after delay: Duration = .milliseconds(350)) {
        guard !quiet else { return }
        task?.cancel()
        let words = words
        failure = nil
        guard !words.isEmpty, let conversation else {
            task = nil
            searching = false
            results = []
            index = 0
            searched = ""
            listing = false
            return
        }
        searching = true
        let peer = peer
        task = Task { [weak self] in
            if delay > .zero {
                do { try await Task.sleep(for: delay) } catch { return }
            }
            do {
                let found = try await conversation.search(words)
                guard let self, !Task.isCancelled, self.still(peer), words == self.words else { return }
                self.answer(found, for: words)
            } catch {
                guard let self, !Task.isCancelled, self.still(peer), words == self.words else { return }
                self.searching = false
                self.results = []
                self.index = 0
                self.searched = words
                self.listing = false
                self.failure = conversation.store.failureText(error) ?? conversation.store.t("Sin conexion")
            }
        }
    }

    private func answer(_ found: [TGMessage], for words: String) {
        var seen = Set<Int64>()
        results = found.sorted { $0.id > $1.id }.filter { seen.insert($0.id).inserted }
        searched = words
        searching = false
        failure = nil
        index = 0
        if results.isEmpty {
            listing = false
            if let store { announce(store.t("No results")) }
        } else if !listing {
            go(0)
        } else if let store {
            announce(counter(store))
        }
    }

    /// Shows result `position` in the chat: brings it into view (the messages around it when they are not loaded)
    /// and lights it.
    func go(_ position: Int) {
        guard results.indices.contains(position), let conversation else { return }
        index = position
        let id = results[position].id
        target = id
        let previous = jumping
        jumping = Task { [weak self] in
            await previous?.value
            guard let self, self.target == id, conversation.finding else { return }
            await conversation.jump(id)
        }
        if let store { announce(counter(store)) }
    }

    /// The arrow up: the result before (older).
    func older() { if hasOlder { TGHaptics.tap(); go(index + 1) } }
    /// The arrow down: the result after (newer).
    func newer() { if hasNewer { TGHaptics.tap(); go(index - 1) } }

    /// A result chosen in the list: back to the chat, at it.
    func choose(_ position: Int) {
        listing = false
        go(position)
    }

    /// The calendar's day: its first message (app.js: a date alone goes to the date's own message).
    func jump(to day: Date) {
        choosingDay = false
        guard let conversation else { return }
        let peer = peer
        Task { [weak self] in
            do {
                let found = try await conversation.search("", day: day)
                guard let self, self.still(peer) else { return }
                guard let first = found.first else {
                    conversation.store.toast = conversation.store.t("No results")
                    return
                }
                self.listing = false
                self.target = first.id
                await conversation.jump(first.id)
            } catch {
                guard let self, self.still(peer) else { return }
                conversation.store.toast = conversation.store.failureText(error) ?? conversation.store.t("Sin conexion")
            }
        }
    }

    private func announce(_ text: String) {
        guard UIAccessibility.isVoiceOverRunning else { return }
        AccessibilityNotification.Announcement(text).post()
    }
}

@available(iOS 17.0, *)
extension TGConversation {
    /// «Buscar en el chat» from the chat's menu, its header or a #hashtag: Telegram's search in the chat itself, or
    /// with «Búsqueda clásica en el chat», the sheet of 5.1.
    func findInChat(_ query: String = "", classic: Bool) {
        if classic {
            tool = .search(query)
            return
        }
        guard peer != nil else { return }
        if selection != nil { clearSelection() }
        startFinding(query)
    }
}

/// Lets the keyboard go (the composer's field may still hold it while the search field comes).
@MainActor private func tgResignKeyboard() {
    UIApplication.shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
}

// MARK: the field in the header

/// The search field that stands in the chat's header while searching, with «Cancelar» beside it in Clásico (in
/// Moderno, the bar's own button).
@available(iOS 17.0, *)
struct TGChatFinderField: View {
    let store: TGStore
    @ObservedObject var finder: TGChatFinder
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @FocusState private var focused: Bool

    var body: some View {
        Group { if modern { modernField } else { classicField } }
            .onAppear { if finder.focusRevision > 0, finder.query.isEmpty { focus() } }
            .onChange(of: finder.focusRevision) { _, _ in focus() }
    }

    /// A moment after the field appears (the header is still changing), or the keyboard does not come.
    private func focus() {
        Task { @MainActor in
            try? await Task.sleep(for: .milliseconds(60))
            focused = true
        }
    }

    private var input: some View {
        TextField("", text: $finder.query, prompt: TGPrompt(store.t("Buscar en el chat"), theme))
            .focused($focused)
            .textInputAutocapitalization(.never)
            .autocorrectionDisabled()
            .submitLabel(.search)
            .onSubmit { finder.submit() }
            .foregroundStyle(theme.textStyle)
            .tint(modern ? theme.controlStrong : theme.text)
            .accessibilityLabel(store.t("Buscar en el chat"))
    }

    private var clearButton: some View {
        Button {
            finder.query = ""
            focused = true
        } label: {
            Image(systemName: "xmark.circle.fill").foregroundStyle(modern ? theme.secondary : theme.muted)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(store.t("Quitar"))
        .transition(.opacity)
    }

    /// Moderno: the system's rounded search field, in the bar.
    private var modernField: some View {
        HStack(spacing: 6) {
            Image(systemName: "magnifyingglass").foregroundStyle(theme.secondaryStyle).accessibilityHidden(true)
            input.font(theme.font(.body))
            if !finder.query.isEmpty { clearButton }
        }
        .padding(.horizontal, 10)
        .frame(minHeight: 36)
        .background(theme.glassChat ? AnyShapeStyle(Color.clear) : AnyShapeStyle(theme.text.opacity(0.08)),
                    in: RoundedRectangle(cornerRadius: 10, style: .continuous))
        .modifier(TGFinderGlass(theme: theme))
        .frame(maxWidth: .infinity)
        .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.15), value: finder.query.isEmpty)
    }

    /// Clásico: TeleGraph's field (`input`) and «[ Cancelar ]».
    private var classicField: some View {
        HStack(spacing: theme.emLength(0.4)) {
            HStack(spacing: theme.emLength(0.3)) {
                input
                if !finder.query.isEmpty { clearButton }
            }
            .font(theme.ems(1))
            .padding(.horizontal, theme.emLength(0.6))
            .padding(.vertical, theme.emLength(0.4))
            .background(theme.fill(theme.panel), in: theme.buttonShape)
            .overlay(theme.buttonShape.stroke(focused ? theme.text : theme.line, lineWidth: 1))
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.15), value: focused)
            .frame(maxWidth: .infinity)
            TGButton(store.t("Cancelar")) {
                tgResignKeyboard()
                finder.conversation?.endFinding()
            }
        }
    }
}

/// With «Modo transparente» and «Translúcido», the field is glass, as the name's pill it stands in for.
@available(iOS 17.0, *)
private struct TGFinderGlass: ViewModifier {
    let theme: TGTheme
    func body(content: Content) -> some View {
        if theme.glassChat { content.tgGlass(theme, in: RoundedRectangle(cornerRadius: 10, style: .continuous)) } else { content }
    }
}

// MARK: the bar under the messages

/// The bar that stands for the composer while searching: the calendar, the list, «3 de 12» and the arrows.
@available(iOS 17.0, *)
struct TGChatFinderBar: View {
    let store: TGStore
    @ObservedObject var finder: TGChatFinder
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        Group { if modern { modernBar } else { classicBar } }
            .sheet(isPresented: $finder.choosingDay) {
                TGChatFinderCalendar(store: store, finder: finder, modern: modern)
            }
    }

    /// «3 de 12», «No hay resultados», why it failed, or the spinner while searching.
    @ViewBuilder private var status: some View {
        Group {
            if finder.searching {
                Group {
                    if modern {
                        ProgressView().controlSize(.small).tint(theme.secondary)
                    } else {
                        TGSpinner(color: theme.muted, size: 0.9)
                    }
                }
                .accessibilityLabel(store.t("Cargando..."))
            } else if let failure = finder.failure {
                Text(failure).foregroundStyle(theme.danger)
            } else if finder.empty {
                Text(store.t("No results")).foregroundStyle(modern ? theme.secondary : theme.muted)
            } else if !finder.results.isEmpty {
                Text(finder.counter(store)).foregroundStyle(modern ? theme.text : theme.text)
                    .monospacedDigit()
                    .contentTransition(.numericText())
            }
        }
        .lineLimit(1)
        .minimumScaleFactor(0.7)
        .animation(theme.reduceMotion ? nil : .snappy(duration: 0.2), value: finder.index)
    }

    // Moderno: symbols, 44-point targets, the system's bar material, as the composer.
    private var modernBar: some View {
        HStack(spacing: 0) {
            HStack(spacing: 0) {
                symbol("calendar", store.t("Jump to date")) { finder.choosingDay = true }
                if !finder.results.isEmpty {
                    symbol(finder.listing ? "text.bubble" : "list.bullet",
                           store.t(finder.listing ? "Show results in the chat" : "Show results as a list")) {
                        withAnimation(theme.reduceMotion ? nil : .easeInOut(duration: 0.2)) { finder.listing.toggle() }
                    }
                    .transition(.opacity)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            status.font(theme.font(.subheadline)).layoutPriority(1)
            HStack(spacing: 0) {
                symbol("chevron.up", store.t("Previous result"), action: finder.older).disabled(!finder.hasOlder)
                symbol("chevron.down", store.t("Next result"), action: finder.newer).disabled(!finder.hasNewer)
            }
            .frame(maxWidth: .infinity, alignment: .trailing)
        }
        .padding(.horizontal, 8).padding(.vertical, 4)
        .modifier(TGFinderBarGlass(theme: theme))
        .padding(.horizontal, theme.glassChat ? 8 : 0).padding(.vertical, theme.glassChat ? 6 : 0)
        .background(theme.glassBars ? AnyShapeStyle(Color.clear) : theme.barFill)
        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
        .animation(theme.reduceMotion ? nil : .easeInOut(duration: 0.2), value: finder.results.isEmpty)
    }

    private func symbol(_ name: String, _ label: String, action: @escaping () -> Void) -> some View {
        Button(action: action) {
            Image(systemName: name)
                .font(.system(size: 19, weight: .regular))
                .frame(width: 44, height: 44)
                .contentShape(Rectangle())
        }
        .buttonStyle(.borderless)
        .foregroundStyle(theme.controlStrongStyle)
        .accessibilityLabel(label)
    }

    // Clásico: TeleGraph's buttons («[▦]», «[≣]», «[▲]», «[▼]», or their icons) over the composer's line.
    private var classicBar: some View {
        HStack(spacing: theme.emLength(0.3)) {
            HStack(spacing: theme.emLength(0.3)) {
                TGSymbolButton("▦", label: store.t("Jump to date")) { finder.choosingDay = true }
                if !finder.results.isEmpty {
                    TGButton("≣", primary: finder.listing, symbol: "≣",
                             label: store.t(finder.listing ? "Show results in the chat" : "Show results as a list")) {
                        withAnimation(theme.reduceMotion ? nil : .easeInOut(duration: 0.2)) { finder.listing.toggle() }
                    }
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            status.font(theme.ems(0.95)).layoutPriority(1)
            HStack(spacing: theme.emLength(0.3)) {
                TGSymbolButton("▲", label: store.t("Previous result"), action: finder.older).disabled(!finder.hasOlder)
                    .opacity(finder.hasOlder ? 1 : 0.4)
                TGSymbolButton("▼", label: store.t("Next result"), action: finder.newer).disabled(!finder.hasNewer)
                    .opacity(finder.hasNewer ? 1 : 0.4)
            }
            .frame(maxWidth: .infinity, alignment: .trailing)
        }
        .frame(minHeight: theme.presentation.buttonHeight)
        .padding(theme.emLength(0.4))
        .tgTopLine(theme.line)
        .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
    }
}

/// With «Modo transparente» and «Translúcido», the bar is an island of glass over the chat, as the composer's field.
@available(iOS 17.0, *)
private struct TGFinderBarGlass: ViewModifier {
    let theme: TGTheme
    func body(content: Content) -> some View {
        if theme.glassChat { content.tgGlass(theme, in: Capsule()) } else { content }
    }
}

// MARK: the results as a list

/// The results over the chat: who wrote each, when, and its words; a tap goes to it in the chat.
@available(iOS 17.0, *)
struct TGChatFinderResults: View {
    let store: TGStore
    @ObservedObject var finder: TGChatFinder
    let modern: Bool
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if finder.listing, !finder.results.isEmpty {
            Group { if modern { modernList } else { classicList } }
                .transition(.opacity)
        }
    }

    private func who(_ message: TGMessage) -> String {
        message.out ? store.t("Tú") : message.sender
    }

    /// The time for today's messages, the day for the others («Ayer», «14 de marzo»).
    private func when(_ message: TGMessage) -> String {
        guard let seconds = message.date else { return message.time }
        if Calendar.current.isDateInToday(Date(timeIntervalSince1970: seconds)) { return message.clock(store) }
        return TGClock.day(seconds, store)
    }

    private func words(_ message: TGMessage) -> String {
        let quote = message.quote(store)
        return quote.isEmpty ? "…" : String(quote.prefix(200))
    }

    private var modernList: some View {
        ScrollViewReader { proxy in
            List {
                ForEach(Array(finder.results.enumerated()), id: \.element.id) { position, message in
                    Button { finder.choose(position) } label: {
                        VStack(alignment: .leading, spacing: 2) {
                            HStack(alignment: .firstTextBaseline) {
                                Text(who(message)).font(theme.font(.subheadline, bold: true)).foregroundStyle(theme.textStyle)
                                    .lineLimit(1)
                                Spacer(minLength: 8)
                                Text(when(message)).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
                                    .lineLimit(1)
                            }
                            TGInlineLabel(store: store, text: words(message), emoji: message.emoji)
                                .font(theme.font(.subheadline)).foregroundStyle(theme.secondaryStyle).lineLimit(2)
                        }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .listRowBackground(position == finder.index ? theme.selected : Color.clear)
                    .accessibilityElement(children: .combine)
                    .accessibilityAddTraits(position == finder.index ? [.isButton, .isSelected] : .isButton)
                    .id(message.id)
                }
            }
            .listStyle(.plain)
            .scrollContentBackground(.hidden)
            .scrollDismissesKeyboard(.immediately)
            .background(theme.fill(theme.background))
            .onAppear { if let current = finder.current { proxy.scrollTo(current.id, anchor: .center) } }
        }
    }

    private var classicList: some View {
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(spacing: 0) {
                    ForEach(Array(finder.results.enumerated()), id: \.element.id) { position, message in
                        Button { finder.choose(position) } label: {
                            VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
                                HStack(alignment: .firstTextBaseline) {
                                    Text(who(message)).font(theme.ems(0.9, bold: true)).foregroundStyle(theme.accentFill(theme.strong)).lineLimit(1)
                                    Spacer(minLength: theme.emLength(0.5))
                                    Text(when(message)).font(theme.ems(0.8)).foregroundStyle(theme.muted).lineLimit(1)
                                }
                                TGInlineLabel(store: store, text: words(message), emoji: message.emoji)
                                    .font(theme.ems(0.95)).foregroundStyle(theme.textStyle).lineLimit(2)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .padding(.horizontal, theme.emLength(0.7))
                            .padding(.vertical, theme.emLength(0.5))
                            .background(position == finder.index ? theme.selected : .clear)
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(TGItemPressStyle())
                        .tgSeparator(theme, style: theme.presentation.separators, color: theme.line)
                        .accessibilityElement(children: .combine)
                        .accessibilityAddTraits(position == finder.index ? [.isButton, .isSelected] : .isButton)
                        .id(message.id)
                    }
                }
            }
            .scrollDismissesKeyboard(.immediately)
            .background(theme.fill(theme.background))
            .onAppear { if let current = finder.current { proxy.scrollTo(current.id, anchor: .center) } }
        }
    }
}

// MARK: the calendar

/// «Ir a una fecha»: a day of the chat, up to today; choosing one goes to its first message.
@available(iOS 17.0, *)
private struct TGChatFinderCalendar: View {
    let store: TGStore
    @ObservedObject var finder: TGChatFinder
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var day = Date()
    @State private var started = false

    private var locale: Locale { Locale(identifier: store.language.isEmpty ? "es" : store.language) }

    private var picker: some View {
        DatePicker(store.t("Jump to date"), selection: Binding(get: { day }, set: { value in
            let changed = !Calendar.current.isDate(value, inSameDayAs: day)
            day = value
            // A tap on a day goes there at once, as Telegram's calendar (turning the month changes nothing).
            if changed { finder.jump(to: Calendar.current.startOfDay(for: value)) }
        }), in: ...Date(), displayedComponents: .date)
            .datePickerStyle(.graphical)
            .labelsHidden()
            .tint(modern ? theme.controlStrong : theme.strong)
            .environment(\.locale, locale)
            .onAppear {
                guard !started else { return }
                started = true
                if let seconds = finder.current?.date { day = Date(timeIntervalSince1970: seconds) }
            }
    }

    var body: some View {
        if modern {
            NavigationStack {
                ScrollView { picker.padding(.horizontal, 12) }
                    .background(theme.fill(theme.background))
                    .navigationTitle(store.t("Jump to date"))
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(store.t("Cancelar")) { finder.choosingDay = false }.foregroundStyle(theme.controlStrongStyle)
                        }
                        ToolbarItem(placement: .confirmationAction) {
                            Button(store.t("Buscar")) { finder.jump(to: Calendar.current.startOfDay(for: day)) }
                                .bold().foregroundStyle(theme.controlStrongStyle)
                        }
                    }
            }
            .presentationDetents([.medium, .large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: store.t("Jump to date")) {
                picker.padding(.horizontal, theme.emLength(0.4))
                TGButton(store.t("Buscar"), primary: true) { finder.jump(to: Calendar.current.startOfDay(for: day)) }
                    .padding(.bottom, theme.emLength(0.3))
                TGSheetItem(store.t("Cancelar")) { finder.choosingDay = false }
            }
        }
    }
}
