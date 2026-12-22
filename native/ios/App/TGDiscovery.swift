import SwiftUI

/// A cursor belongs to the entire query, including the calendar range and archive.
struct TGGlobalFilter: Hashable, Sendable {
    static let kinds = [("all", "All"), ("photos", "Photos"), ("video", "Videos"), ("files", "Files"),
                        ("music", "Music"), ("voice", "Voice messages"), ("links", "Links"),
                        ("gifs", "GIF"), ("round", "Video messages"), ("polls", "Polls")]
    static let scopes = [("all", "All"), ("users", "Private chats"), ("groups", "Groups"), ("channels", "Channels")]
    var kind = "all"
    var scope = "all"
    var start: Date?
    var end: Date?
    var archived = false
    var active: Bool { self != Self() }
    var valid: Bool { minDate == 0 || maxDate == 0 || minDate <= maxDate }
    var minDate: Int64 { start.map { Int64(Calendar.current.startOfDay(for: $0).timeIntervalSince1970) } ?? 0 }
    var maxDate: Int64 {
        guard let end, let day = Calendar.current.dateInterval(of: .day, for: end) else { return 0 }
        return Int64(day.end.timeIntervalSince1970) - 1
    }
    func accepts(_ text: String) -> Bool {
        let term = text.trimmingCharacters(in: .whitespacesAndNewlines)
        return valid && (term.count >= 2 || (term.isEmpty && kind != "all"))
    }

    @available(iOS 17.0, *)
    @MainActor func summary(_ store: TGStore) -> String {
        var labels: [String] = []
        if kind != "all", let type = Self.kinds.first(where: { $0.0 == kind }) { labels.append(store.t(type.1)) }
        if scope != "all", let type = Self.scopes.first(where: { $0.0 == scope }) { labels.append(store.t(type.1)) }
        if archived { labels.append(store.t("Archived only")) }
        if let start { labels.append(store.t("From date") + " " + start.formatted(date: .numeric, time: .omitted)) }
        if let end { labels.append(store.t("To date") + " " + end.formatted(date: .numeric, time: .omitted)) }
        return labels.isEmpty ? store.t("Search filters") : labels.joined(separator: " · ")
    }
}

@available(iOS 17.0, *)
private struct TGPostSearchScope: View {
    @ObservedObject var store: TGStore

    var body: some View {
        if store.stage == .ready, !store.locked, let owner = store.account,
           store.accounts.contains(where: { $0.key == owner && $0.current && $0.premium }) {
            TGPostSearchPicker(store: store).id(owner)
        }
    }
}

@available(iOS 17.0, *)
private struct TGPostSearchPicker: View {
    let store: TGStore
    @State private var selectedScope: TGCloudEntry?

    var body: some View {
        Picker(store.t("Buscar"), selection: $selectedScope) {
            Text(store.t("Chats")).tag(TGCloudEntry?.none)
            Text(store.t("Public posts")).tag(TGCloudEntry?.some(.posts))
        }
        .pickerStyle(.segmented)
        .accessibilityIdentifier("global.scope")
        .tgCloud(store, $selectedScope)
    }
}

@available(iOS 17.0, *)
struct TGGlobalFilters: View {
    @ObservedObject var chats: TGChatList
    @Environment(\.tgTheme) private var theme
    @State private var draft = TGGlobalFilter()
    @State private var editing = false
    @State private var revision = 0

    var body: some View {
        let store = chats.store
        let filter = chats.globalFilter
        VStack(alignment: .leading, spacing: 2) {
            TGPostSearchScope(store: store)
            HStack {
                Button {
                    draft = filter
                    revision = store.revision
                    editing = true
                } label: {
                    Label(filter.summary(store), systemImage: filter.active ? "line.3.horizontal.decrease.circle.fill" : "line.3.horizontal.decrease.circle")
                        .lineLimit(2).frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
                        .contentShape(Rectangle())
                }
                .accessibilityIdentifier("global.filters")
                if filter.active {
                    Button { chats.filterGlobal(TGGlobalFilter()) } label: {
                        Image(systemName: "xmark.circle.fill").frame(width: 44, height: 44)
                    }
                    .accessibilityLabel(store.t("Reset"))
                }
            }
            .font(theme.modern ? theme.font(.subheadline, bold: true) : theme.ems(0.95, bold: true))
            .buttonStyle(.plain)
            .foregroundStyle(theme.controlStrongStyle)
            if filter.active && !filter.accepts(chats.query) {
                Text(store.t("Type at least two characters or choose a media type."))
                    .font(theme.modern ? theme.font(.caption) : theme.ems(0.86))
                    .foregroundStyle(theme.secondaryStyle)
                    .padding(.bottom, 6)
            }
        }
        .padding(.horizontal, 12)
        .sheet(isPresented: $editing) {
            NavigationStack {
                Form {
                    Section {
                        Picker(store.t("Media type"), selection: $draft.kind) {
                            ForEach(TGGlobalFilter.kinds, id: \.0) { type, label in Text(store.t(label)).tag(type) }
                        }
                        .accessibilityIdentifier("global.kind")
                        Picker(store.t("Chat type"), selection: $draft.scope) {
                            ForEach(TGGlobalFilter.scopes, id: \.0) { type, label in Text(store.t(label)).tag(type) }
                        }
                        Toggle(store.t("Archived only"), isOn: $draft.archived)
                    }
                    Section {
                        date(store.t("From date"), value: $draft.start)
                        date(store.t("To date"), value: $draft.end)
                    }
                    Button(store.t("Reset")) { draft = TGGlobalFilter() }.disabled(!draft.active)
                }
                .navigationTitle(store.t("Search filters"))
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { editing = false } }
                    ToolbarItem(placement: .confirmationAction) {
                        Button(store.t("Done")) {
                            if revision == store.revision, !store.locked { chats.filterGlobal(draft) }
                            editing = false
                        }
                        .disabled(!draft.valid)
                    }
                }
            }
            .tint(theme.controlStrong)
            .presentationDetents([.medium, .large])
        }
    }

    private func date(_ title: String, value: Binding<Date?>) -> some View {
        let minimum = Date(timeIntervalSince1970: 0)
        return Group {
            Toggle(title, isOn: Binding(get: { value.wrappedValue != nil }, set: {
                value.wrappedValue = $0 ? Date() : nil
            }))
            if let selected = value.wrappedValue {
                DatePicker(title, selection: Binding(get: { selected }, set: { value.wrappedValue = $0 }),
                           in: minimum...Date(), displayedComponents: .date)
                    .labelsHidden()
                    .accessibilityLabel(title)
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGGlobalNext: View {
    @ObservedObject var chats: TGChatList
    let page: TGSearchResults
    @Environment(\.tgTheme) private var theme
    var body: some View {
        Group {
            if page.failed {
                Button(chats.store.t("Retry")) { chats.requestGlobalPage(retry: true) }
                    .frame(maxWidth: .infinity, minHeight: 44)
            } else if !page.next.isEmpty {
                Button(chats.store.t("Cargar más")) { chats.requestGlobalPage() }
                    .frame(maxWidth: .infinity, minHeight: 44)
                    .task(id: page.next) { if !page.messages.isEmpty { chats.requestGlobalPage() } }
            }
        }
        .buttonStyle(.plain)
        .foregroundStyle(theme.controlStrongStyle)
        .disabled(chats.searching || chats.loadingGlobalPage)
        .overlay { if chats.loadingGlobalPage { ProgressView().frame(maxWidth: .infinity, alignment: .trailing) } }
    }
}

@available(iOS 17.0, *)
struct TGPollBadge: View {
    let store: TGStore
    let count: Int
    var mention = false
    @Environment(\.tgTheme) private var theme
    var body: some View {
        Image(systemName: mention ? "at" : "chart.bar.fill")
            .font(theme.modern ? theme.font(.caption, bold: true) : theme.ems(0.9, bold: true))
            .foregroundStyle(theme.background)
            .padding(4).background(theme.strong, in: Circle())
            .accessibilityLabel(store.t(mention ? "Mentions" : "Unread poll votes"))
            .accessibilityValue(String(count))
    }
}

struct TGUpcomingBirthday: Identifiable, Hashable, Sendable {
    let id: Int64
    let name: String
    let day: Int
    let month: Int
    let year: Int?
    let when: Int

    init?(_ value: JSONValue) {
        guard let peer = value["id"]?.int, peer > 0, let day = value["day"]?.int, (1...31).contains(day),
              let month = value["month"]?.int, (1...12).contains(month), let when = value["when"]?.int,
              (-1...1).contains(when) else { return nil }
        id = peer
        name = value["name"]?.string ?? ""
        self.day = Int(day)
        self.month = Int(month)
        self.when = Int(when)
        year = value["year"]?.int.flatMap { (1...9999).contains($0) ? Int($0) : nil }
    }

    @available(iOS 17.0, *)
    @MainActor func caption(_ store: TGStore) -> String {
        let label = store.t(when == 0 ? "Hoy" : when == 1 ? "Tomorrow" : "Ayer")
        var calendar = Calendar(identifier: .gregorian)
        calendar.locale = TGJoined.locale(store.language)
        guard let date = calendar.date(from: DateComponents(year: year ?? 2000, month: month, day: day)) else { return label }
        var style = Date.FormatStyle(date: .omitted, time: .omitted, locale: calendar.locale ?? .current, calendar: calendar)
            .day().month(.abbreviated)
        if year != nil { style = style.year() }
        return label + " · " + date.formatted(style)
    }
}

@available(iOS 17.0, *)
struct TGBirthdays: View {
    let store: TGStore
    let birthdays: [TGUpcomingBirthday]
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate

    var body: some View {
        if !birthdays.isEmpty {
            VStack(alignment: .leading, spacing: 4) {
                Label(store.t("Birthdays"), systemImage: "birthday.cake")
                    .font(theme.modern ? theme.font(.subheadline, bold: true) : theme.ems(1, bold: true))
                    .foregroundStyle(theme.titleStyle)
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 12) {
                        ForEach(birthdays) { birthday in
                            let chat = store.chats.chat(birthday.id) ?? TGChat(id: birthday.id, name: birthday.name)
                            Button { navigate(.profile(chat)) } label: {
                                HStack(spacing: 8) {
                                    if theme.modern { TGModernChatAvatar(store: store, chat: chat, size: 38) }
                                    else { TGChatAvatar(store: store, chat: chat, size: theme.emLength(2.4)) }
                                    VStack(alignment: .leading, spacing: 3) {
                                        Text(birthday.name).lineLimit(1).foregroundStyle(theme.titleStyle)
                                            .font(theme.modern ? theme.font(.body, bold: true) : theme.ems(1, bold: true))
                                        Text(birthday.caption(store)).lineLimit(1)
                                            .font(theme.modern ? theme.font(.caption) : theme.ems(0.85))
                                            .foregroundStyle(birthday.when == 0 ? theme.controlStrong : theme.secondary)
                                    }
                                }
                                .frame(maxWidth: 250, minHeight: 44, alignment: .leading)
                                .contentShape(Rectangle())
                            }
                            .buttonStyle(.plain)
                            .accessibilityIdentifier("birthdays.\(birthday.id)")
                        }
                    }
                }
            }
            .padding(.vertical, 8)
            .padding(.horizontal, theme.modern ? 0 : 12)
        }
    }
}
