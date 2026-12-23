// Telegram account and chat tools share one transport. Every button refers to
// this account, window and (where applicable) chat and forum topic.
import SwiftUI
import ImageIO

public enum TGCloudEntry: String, Identifiable, Sendable {
    case home, tools, privacy, websites, posts, stories, albums, business, calendar, identity, shortcuts, admin, stats
    case compose, effects, gif, tags, forum_timeline, forum_view, invites, moderation, protect, story_editor, friends, ttl
    public var id: String { rawValue }
    var title: String {
        switch self {
        case .home, .tools: "Telegram tools"
        case .privacy: "Privacy"
        case .websites: "Connected websites"
        case .posts: "Public posts"
        case .stories, .albums: "Story albums"
        case .business: "Telegram Business"
        case .calendar: "Media calendar"
        case .identity: "Send as"
        case .shortcuts: "Quick replies"
        case .admin: "Requests and recent actions"
        case .stats: "Statistics"
        case .compose: "Quote selection"
        case .effects: "Message effects"
        case .gif: "Saved GIFs"
        case .tags: "Member tags"
        case .forum_timeline, .forum_view: "View as messages"
        case .invites: "Invite links"
        case .moderation: "Moderation"
        case .protect: "Content protection"
        case .story_editor: "Edit story"
        case .friends: "Close friends"
        case .ttl: "Auto-delete messages"
        }
    }
    var icon: String {
        switch self {
        case .home, .tools: "square.grid.2x2"
        case .privacy: "hand.raised"
        case .websites: "globe"
        case .posts: "text.magnifyingglass"
        case .stories, .albums: "rectangle.stack.badge.play"
        case .business: "briefcase"
        case .calendar: "calendar"
        case .identity: "person.crop.circle"
        case .shortcuts: "text.bubble"
        case .admin: "person.badge.key"
        case .stats: "chart.xyaxis.line"
        case .compose: "text.quote"
        case .effects: "sparkles"
        case .gif: "bookmark"
        case .tags: "person.text.rectangle"
        case .forum_timeline, .forum_view: "bubble.left.and.bubble.right"
        case .invites: "link"
        case .moderation: "person.badge.shield.checkmark"
        case .protect: "lock.shield"
        case .story_editor: "pencil"
        case .friends: "star"
        case .ttl: "timer"
        }
    }

    static func tools(for chat: TGChat) -> [Self] {
        guard chat.kind != "secret" else { return [] }
        var entries: [Self] = [.calendar]
        if chat.canSendAs { entries.append(.identity) }
        if chat.kind == "user", !chat.isSelf, chat.id > 0 { entries.append(.shortcuts) }
        if chat.kind == "group" { entries.append(.tags) }
        if chat.canAdmin { entries += [.admin, .invites, .moderation] }
        if chat.kind == "user", !chat.isSelf, chat.id > 0 { entries.append(.protect) }
        if chat.canViewStats { entries.append(.stats) }
        return entries + [.tools]
    }
}

/// Keep server tokens out of editable fields. Paging and secondary actions
/// never inherit a partially edited form. Paid actions fail closed even if a
/// malformed response omitted the confirmation.
struct TGCloudAction: Identifiable {
    var id = UUID()
    let page: String
    let title: String
    let confirm: String
    let danger: Bool
    let refresh: Bool
    let replace: Bool
    var args: [String: JSONValue]

    init?(_ value: JSONValue?) {
        guard let page = value?["page"]?.string, !page.isEmpty,
              let name = value?["title"]?.string, !name.isEmpty else { return nil }
        self.page = page
        title = name
        confirm = value?["confirm"]?.string?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        if page == "post_paid" && confirm.isEmpty { return nil }
        danger = value?["danger"]?.bool == true
        refresh = value?["refresh"]?.bool == true
        replace = value?["replace"]?.bool == true
        args = value?["args"]?.object ?? [:]
    }

    init(_ entry: TGCloudEntry, args: [String: JSONValue]) {
        page = entry.rawValue
        title = entry.title
        confirm = ""
        danger = false
        refresh = false
        replace = false
        self.args = args
    }
}

/// Keep Telegram IDs as decimal strings. A partial or malformed list must never
/// replace a user's close friends, even if a stale server offers a submit button.
struct TGCloseFriends {
    struct Contact: Identifiable {
        let id: String
        let name: String
    }

    let contacts: [Contact]
    let selected: Set<String>
    private let submit: TGCloudAction?
    var canSave: Bool { submit != nil }

    init?(_ data: JSONValue) {
        let fields = data["fields"]?.array ?? []
        guard TGCloudAction(data["more"]) == nil, (data["buttons"]?.array ?? []).isEmpty else { return nil }
        var seen = Set<String>(), marked = Set<String>()
        var items: [Contact] = []
        items.reserveCapacity(fields.count)
        for field in fields {
            guard field["kind"] == "toggle", let key = field["key"]?.string,
                  let id = Int64(key), id > 0, String(id) == key, seen.insert(key).inserted,
                  let name = field["label"]?.string, !name.isEmpty, let on = field["value"]?.bool else { return nil }
            items.append(Contact(id: key, name: name))
            if on { marked.insert(key) }
        }
        contacts = items
        selected = marked
        if items.isEmpty {
            submit = nil
        } else {
            guard var action = TGCloudAction(data["submit"]), action.page == "friends_set",
                  let token = action.args["token"]?.string, !token.isEmpty else { return nil }
            action.args = ["token": .string(token)]
            submit = action
        }
    }

    func saving(_ chosen: Set<String>) -> TGCloudAction? {
        guard var action = submit else { return nil }
        // JSONValue also represents nil literals. Use Optional.none to omit unchecked rows.
        let ids = contacts.compactMap { contact -> JSONValue? in
            chosen.contains(contact.id) ? .string(contact.id) : .none
        }
        guard ids.count == chosen.count else { return nil }
        action.args["selected"] = .array(ids)
        return action
    }
}

struct TGCloudFrame: Identifiable {
    let id = UUID()
    let request: TGCloudAction
    let response: JSONValue
    let friends: TGCloseFriends?
    var rows: [JSONValue]
    var more: TGCloudAction?
    var values: [String: JSONValue] = [:]
    var fields: [JSONValue] { response["fields"]?.array ?? [] }
    var storySelection: Bool {
        guard request.page == "story_edit" || request.page == "album_create" else { return false }
        return fields.contains { field in
            guard let key = field["key"]?.string else { return false }
            return values[key]?.bool == true
        }
    }

    var submit: TGCloudAction? {
        guard request.page != "friends", var action = TGCloudAction(response["submit"]) else { return nil }
        for field in fields {
            guard let key = field["key"]?.string, let value = values[key] else { continue }
            if request.page == "away", ["start", "end"].contains(key), values["mode"] != "custom" { continue }
            action.args[key] = value
        }
        return action
    }

    var reorderToken: String? {
        guard rows.count > 1, let token = response["reorder_token"]?.string, !token.isEmpty,
              rows.allSatisfy({ ($0["topic_id"]?.int ?? 0) > 0 }) else { return nil }
        return token
    }

    func reorder(_ proposed: [JSONValue]) -> TGCloudAction? {
        guard let reorderToken else { return nil }
        let original = rows.compactMap { $0["topic_id"]?.int }
        let ids = proposed.compactMap { $0["topic_id"]?.int }
        guard proposed.count == rows.count, ids.count == original.count, Set(original).count == original.count, ids != original,
              Set(ids) == Set(original) else { return nil }
        return TGCloudAction(["title": .string(request.title), "page": "forum_order", "replace": true,
                              "args": ["token": .string(reorderToken), "order": .array(ids.map { .number(Double($0)) })]])
    }

    // A month jump must keep the Saved Messages source but drop the previous page's cursor.
    func calendar(at date: Date) -> TGCloudAction? {
        guard response["month"]?.string != nil, let label = fields.first?["label"]?.string else { return nil }
        var args: [String: JSONValue] = ["month": .string(String(TGCloudDate.write(date).prefix(7)))]
        if let source = request.args["saved_peer"]?.int { args["saved_peer"] = .number(Double(source)) }
        return TGCloudAction(["page": "calendar", "title": .string(label), "args": .object(args), "replace": true])
    }

    init(request: TGCloudAction, response: JSONValue) {
        self.request = request
        self.response = response
        friends = request.page == "friends" ? TGCloseFriends(response) : nil
        rows = response["rows"]?.array ?? []
        more = TGCloudAction(response["more"])
        guard request.page != "friends" else { return }
        for field in fields {
            guard let key = field["key"]?.string else { continue }
            values[key] = field["value"] ?? (field["kind"]?.string == "toggle" ? false : "")
            // Use the same initial value in the form and in the outgoing request.
            if request.page == "away", key == "start" || key == "end", values[key]?.string?.isEmpty != false {
                let initial = Date().addingTimeInterval(key == "start" ? 3600 : 7200)
                values[key] = .string(TGCloudDate.clock().string(from: initial))
            }
        }
    }

    mutating func append(_ result: JSONValue) {
        let next = TGCloudAction(result["more"])
        more = next?.args == more?.args && next?.page == more?.page ? nil : next
        // A long topic may split a calendar day over two pages.
        for row in result["rows"]?.array ?? [] {
            if let day = row["day"]?.int, let index = rows.firstIndex(where: { $0["day"]?.int == day }),
               let old = Int(rows[index]["detail"]?.string ?? ""), let extra = Int(row["detail"]?.string ?? ""),
               old >= 0, extra >= 0, old <= Int.max - extra, var merged = rows[index].object {
                merged["detail"] = .string(String(old + extra))
                rows[index] = .object(merged)
            } else {
                rows.append(row)
            }
        }
    }
}

private enum TGCloudDate {
    static func calendar() -> Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.locale = .autoupdatingCurrent
        calendar.firstWeekday = Calendar.autoupdatingCurrent.firstWeekday
        return calendar
    }

    static func clock() -> DateFormatter {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.calendar = calendar()
        formatter.dateFormat = "yyyy-MM-dd HH:mm"
        return formatter
    }

    static func read(_ raw: String) -> Date? {
        let pieces = raw.split(separator: "-").compactMap { Int($0) }
        guard pieces.count == 3, (1...9999).contains(pieces[0]), (1...12).contains(pieces[1]),
              (1...31).contains(pieces[2]) else { return nil }
        let day = calendar().date(from: DateComponents(year: pieces[0], month: pieces[1], day: pieces[2], hour: 12))
        guard let day, write(day) == raw else { return nil }
        return day
    }

    static func write(_ value: Date) -> String {
        let parts = calendar().dateComponents([.year, .month, .day], from: value)
        return String(format: "%04d-%02d-%02d", parts.year ?? 0, parts.month ?? 0, parts.day ?? 0)
    }
}

@available(iOS 17.0, *)
@MainActor private final class TGCloudSession: ObservableObject {
    let store: TGStore
    let owner: String?
    let revision: Int
    let peer: Int64
    let topic: Int64?
    let initial: TGCloudAction
    @Published var current: TGCloudFrame?
    @Published var history: [TGCloudFrame] = []
    @Published var busy = false
    @Published var dialog: TGCloudAction?
    @Published var error: String?
    @Published var notice: String?
    @Published var finish = false
    @Published var completed: JSONValue?
    @Published var destination: JSONValue?
    private var work: Task<Void, Never>?
    private var active = true
    private var valid: Bool {
        active && owner != nil && store.revision == revision && store.account == owner && !store.locked && !Task.isCancelled
    }

    init(store: TGStore, entry: TGCloudEntry, peer: Int64, topic: Int64?, args: [String: JSONValue]) {
        self.store = store
        owner = store.account
        revision = store.revision
        self.peer = peer
        self.topic = topic
        initial = TGCloudAction(entry, args: args)
    }

    func close() {
        active = false
        work?.cancel()
        dialog = nil
    }

    func back() {
        guard !busy, let page = history.popLast() else { return }
        error = nil
        notice = nil
        current = page
    }

    func value(_ key: String) -> Binding<JSONValue> {
        let page = current?.id
        return Binding(get: { self.current?.values[key] ?? .null }, set: {
            if self.current?.id == page, !self.busy { self.current?.values[key] = $0 }
        })
    }

    func perform(_ action: TGCloudAction, confirmed: Bool = false) {
        guard !busy, valid else { return }
        if !action.confirm.isEmpty, !confirmed {
            dialog = action
            return
        }
        busy = true
        error = nil
        notice = nil
        work = Task {
            defer { busy = false; work = nil }
            do {
                guard let response = try await request(action) else { return }
                if let text = response["notice"]?.string { notice = text }
                if action.page == "friends_set" {
                    guard response["done"]?.bool == true else { throw URLError(.cannotParseResponse) }
                    // Restore the exact parent frame. Refreshing story_editor would
                    // discard changes to the caption and audience in its draft.
                    if let previous = history.popLast() {
                        current = previous
                    } else {
                        completed = response
                        if let notice { store.toast = notice }
                        finish = true
                    }
                    return
                }
                if response["done"]?.bool == true {
                    completed = response
                    // A sent message is terminal even after a nested picker.
                    // Reloading the previous page could submit the message twice.
                    if response["sent"]?.bool == true || initial.page == "gif" {
                        if let notice { store.toast = notice }
                        finish = true
                        return
                    }
                }
                if let open = response["open"], let id = open["peer"]?.int, id != 0 {
                    destination = open
                    return
                }
                if let id = response["sender_id"]?.int, peer != 0 {
                    store.chats.sender(id, name: response["sender_name"]?.string ?? "", for: peer)
                } else if action.page == "identity", peer != 0,
                          let selected = response["rows"]?.array?.first(where: { $0["selected"]?.bool == true }),
                          let id = selected["avatar"]?.int {
                    store.chats.sender(id, name: selected["title"]?.string ?? "", for: peer)
                }
                if action.refresh || response["done"]?.bool == true {
                    if !action.refresh {
                        guard let previous = history.popLast() else {
                            if let notice { store.toast = notice }
                            finish = true
                            return
                        }
                        current = previous
                    }
                    // Refresh only a read screen. Never reissue a paid search,
                    // form submission or mutating action on back or dismissal.
                    guard let page = current, page.request.confirm.isEmpty, !page.request.danger,
                          page.request.page != "post_paid", let fresh = try await request(page.request) else { return }
                    current = TGCloudFrame(request: page.request, response: fresh)
                } else if current?.more?.id == action.id {
                    current?.append(response)
                    if let info = response["info"]?.string { notice = info }
                } else {
                    let applied = ["forum_order", "forum_move"].contains(action.page) ?
                        TGCloudAction(.forum_view, args: [:]) : action
                    let page = TGCloudFrame(request: applied, response: response)
                    if action.page == "friends", page.friends == nil { throw URLError(.cannotParseResponse) }
                    if let current, !action.replace {
                        // Side-by-side navigation switches siblings without stacking
                        // copies of the previous day or administration filter.
                        let siblings = current.request.page == "day" && action.page == "day" ||
                            ["requests", "log"].contains(current.request.page) && ["requests", "log"].contains(action.page)
                        if !siblings || history.isEmpty { history.append(current) }
                    }
                    let title = current?.values["title"]
                    current = page
                    if action.replace && action.page == "album_create", let title { current?.values["title"] = title }
                }
            } catch {
                if valid { self.error = store.failureText(error) ?? store.t("Error") }
            }
        }
    }

    private func request(_ action: TGCloudAction) async throws -> JSONValue? {
        guard valid, let owner else { return nil }
        var args = action.args
        if initial.args["compact"] == true, action.page != "friends", action.page != "friends_set" { args["compact"] = true }
        let result = try await store.client.bound(to: owner).telegramPanel(
            account: .string(owner), page: .string(action.page), peer: .number(Double(peer)),
            topicId: topic.map { .number(Double($0)) }, args: .object(args))
        // JSONValue can express nil as .null. Explicitly return Optional.none
        // for cancelled or stale replies so they cannot replace a live page.
        guard valid else { return .none }
        guard result.object != nil else { throw URLError(.cannotParseResponse) }
        return result
    }
}

@available(iOS 17.0, *)
private struct TGCloudThumb: View {
    let encoded: String
    @State private var image: UIImage?
    nonisolated static func decode(_ encoded: String) async -> UIImage? {
        let header = "data:image/jpeg;base64,"
        guard encoded.utf8.count < 24_576, encoded.hasPrefix(header), !Task.isCancelled,
              let bytes = Data(base64Encoded: String(encoded.dropFirst(header.count))),
              let source = CGImageSourceCreateWithData(bytes as CFData, nil) else { return nil }
        let options: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true,
                                       kCGImageSourceThumbnailMaxPixelSize: 136,
                                       kCGImageSourceShouldCacheImmediately: true]
        guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else { return nil }
        return UIImage(cgImage: image)
    }

    var body: some View {
        Color.secondary.opacity(0.1)
            .overlay { if let image { Image(uiImage: image).resizable().scaledToFill() } }
            .clipShape(RoundedRectangle(cornerRadius: 8))
            .accessibilityHidden(true)
            .task(id: encoded) {
                image = nil
                let decoded = await Self.decode(encoded)
                if !Task.isCancelled { image = decoded }
            }
    }
}

@available(iOS 17.0, *)
private struct TGCloudMonth: View {
    let date: Date
    let rows: [JSONValue]
    let run: (TGCloudAction) -> Void
    var frame: TGCloudFrame?
    @State private var selecting = false
    @State private var target = Date()
    @Environment(\.tgTheme) private var theme
    var body: some View {
        let calendar = TGCloudDate.calendar()
        let start = (calendar.component(.weekday, from: date) - calendar.firstWeekday + 7) % 7
        let days = calendar.range(of: .day, in: .month, for: date)?.count ?? 31
        let weekdays = calendar.veryShortStandaloneWeekdaySymbols
        VStack(spacing: 10) {
            let month = date.formatted(Date.FormatStyle(calendar: calendar).year().month(.wide))
            if let frame, let earliest = TGCloudDate.read("2013-01-01"), let action = frame.calendar(at: target) {
                Button {
                    target = min(date, Date())
                    selecting = true
                } label: {
                    Label(month, systemImage: "chevron.down")
                        .font(.headline).frame(minHeight: 44)
                }
                .buttonStyle(.borderless)
                .accessibilityAddTraits(.isHeader)
                .popover(isPresented: $selecting) {
                    VStack {
                        DatePicker(action.title, selection: $target, in: earliest...Date(), displayedComponents: .date)
                            .environment(\.calendar, calendar).datePickerStyle(.graphical)
                        Button(action.title) {
                            selecting = false
                            if let jump = frame.calendar(at: target) { run(jump) }
                        }.buttonStyle(.borderedProminent)
                    }
                    .padding()
                    .presentationDetents([.medium, .large])
                }
            } else {
                Text(month).font(.headline).accessibilityAddTraits(.isHeader)
            }
            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 3), count: 7), spacing: 3) {
                ForEach(0..<7, id: \.self) { i in
                    Text(weekdays[(i + calendar.firstWeekday - 1) % 7]).foregroundStyle(theme.secondaryStyle)
                }
                ForEach(0..<(start + days), id: \.self) { i in
                    let day = i - start + 1
                    if day <= 0 { Color.clear.frame(height: 1) }
                    else if let row = rows.first(where: { $0["day"]?.int == Int64(day) }),
                            let action = TGCloudAction(row["action"]) {
                        Button { run(action) } label: {
                            VStack(spacing: 1) {
                                Text(String(day)).font(.callout.bold())
                                Text(row["detail"]?.string ?? "").font(.caption2)
                            }
                            .lineLimit(1).minimumScaleFactor(0.6)
                            .frame(maxWidth: .infinity, minHeight: 46)
                            .foregroundStyle(row["thumb"]?.string == nil ? theme.text : Color.white)
                            .background {
                                if let thumb = row["thumb"]?.string {
                                    TGCloudThumb(encoded: thumb).overlay(Color.black.opacity(0.6))
                                } else { theme.controlStrong.opacity(0.18) }
                            }
                            .clipShape(RoundedRectangle(cornerRadius: 8))
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel(row["title"]?.string ?? action.title)
                        .accessibilityValue(row["detail"]?.string ?? "")
                    } else { Text(String(day)).foregroundStyle(theme.muted).accessibilityHidden(true) }
                }
            }
        }
    }
}

@available(iOS 17.0, *)
private struct TGCloudField: View {
    let field: JSONValue
    @Binding var value: JSONValue
    private var moment: Binding<Date> {
        let formatter = TGCloudDate.clock()
        return Binding(get: { formatter.date(from: text.wrappedValue) ?? Date() },
                       set: { text.wrappedValue = formatter.string(from: $0) })
    }
    private var text: Binding<String> {
        Binding(get: { value.string ?? value.int.map(String.init) ?? "" }, set: { value = .string($0) })
    }

    var body: some View {
        let label = field["label"]?.string ?? ""
        if label.hasSuffix(" · YYYY-MM-DD HH:MM") {
            DatePicker(String(label.dropLast(" · YYYY-MM-DD HH:MM".count)), selection: moment)
                .environment(\.calendar, TGCloudDate.calendar())
        } else { standard(label) }
    }

    @ViewBuilder private func standard(_ label: String) -> some View {
        switch field["kind"]?.string {
        case "toggle":
            Toggle(label, isOn: Binding(get: { value.bool == true }, set: { value = .bool($0) }))
        case "choice":
            Picker(label, selection: text) {
                let options = field["options"]?.array ?? []
                ForEach(options.indices, id: \.self) { index in
                    Text(options[index]["title"]?.string ?? "").tag(options[index]["value"]?.string ?? "")
                }
            }
            .pickerStyle(.menu)
        case "date":
            DatePicker(label, selection: Binding(get: { TGCloudDate.read(text.wrappedValue) ?? Date() },
                                                  set: { text.wrappedValue = TGCloudDate.write($0) }),
                       displayedComponents: .date)
                .environment(\.calendar, TGCloudDate.calendar())
        default:
            let kind = field["kind"]?.string
            VStack(alignment: .leading, spacing: 6) {
                Text(label).font(.footnote).foregroundStyle(.secondary)
                TextField(label, text: text, axis: kind == "multiline" ? .vertical : .horizontal)
                    .lineLimit(1...10)
                    .keyboardType(kind == "number" ? .numbersAndPunctuation : .default)
                    .autocorrectionDisabled().textInputAutocapitalization(.never)
                    .accessibilityIdentifier("telegram.field." + (field["key"]?.string ?? ""))
            }
        }
    }
}

@available(iOS 17.0, *)
@MainActor func tgCloudSettings(_ settings: TGSettings, _ store: TGStore) -> [TGCloudEntry] {
    let entries: [TGCloudEntry] = [.privacy, .business, .stories, .home, .ttl, .friends, .story_editor]
    let text = settings.query.trimmingCharacters(in: .whitespacesAndNewlines)
    if text.isEmpty { return settings.tab == .account ? entries : [] }
    return entries.filter { store.panelText($0.title).localizedStandardContains(text) }
}

@available(iOS 17.0, *)
private struct TGCloseFriendsForm: View {
    let store: TGStore
    let picker: TGCloseFriends
    let info: String
    let busy: Bool
    let cancel: () -> Void
    let submit: (TGCloudAction) -> Void
    @Environment(\.tgTheme) private var theme
    @State private var chosen: Set<String>

    init(store: TGStore, picker: TGCloseFriends, info: String, busy: Bool,
         cancel: @escaping () -> Void, submit: @escaping (TGCloudAction) -> Void) {
        self.store = store
        self.picker = picker
        self.info = info
        self.busy = busy
        self.cancel = cancel
        self.submit = submit
        _chosen = State(initialValue: picker.selected)
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.modern ? 14 : theme.emLength(0.6)) {
                if !info.isEmpty {
                    Text(verbatim: info)
                        .font(theme.modern ? theme.font(.footnote) : theme.ems(0.9))
                        .foregroundStyle(theme.modern ? theme.secondary : theme.text)
                        .fixedSize(horizontal: false, vertical: true)
                }
                TGNamedSelectionRows(store: store, items: picker.contacts, name: \.name, chosen: $chosen, modern: theme.modern)
            }
            .padding(theme.modern ? 20 : 14)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .disabled(busy)
        .scrollDismissesKeyboard(.interactively)
        .background(theme.backdrop.ignoresSafeArea())
        .navigationTitle(store.panelText("Close friends"))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .cancellationAction) {
                Button(store.t("Cancelar"), action: cancel).disabled(busy)
            }
            ToolbarItem(placement: .confirmationAction) {
                if busy { ProgressView() }
                else {
                    Button(store.t("Guardar")) {
                        if let action = picker.saving(chosen) { submit(action) }
                    }.disabled(!picker.canSave)
                }
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGCloudPanel: View {
    @ObservedObject var store: TGStore
    let entry: TGCloudEntry
    let completed: ((JSONValue) -> Void)?
    let open: (JSONValue) -> Void
    @StateObject private var session: TGCloudSession
    @State private var storyDestination: TGStoryDestination?
    @StateObject private var stories: TGStories
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss

    init(store: TGStore, entry: TGCloudEntry, peer: Int64, topic: Int64?, args: [String: JSONValue],
         completed: ((JSONValue) -> Void)? = nil, open: @escaping (JSONValue) -> Void) {
        self.completed = completed
        self.store = store
        self.entry = entry
        self.open = open
        _session = StateObject(wrappedValue: TGCloudSession(store: store, entry: entry, peer: peer, topic: topic, args: args))
        _stories = StateObject(wrappedValue: TGStories(store: store))
    }

    private var page: some View {
        Group {
            if let frame = session.current {
                layout(frame).id(frame.id).disabled(session.busy)
            } else if !session.busy {
                Button(store.t("Retry")) { session.perform(session.initial) }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(theme.backdrop.ignoresSafeArea())
        .overlay { if session.busy { ProgressView().padding().background(.regularMaterial, in: Circle()) } }
        .navigationTitle(session.current?.response["title"]?.string ?? store.panelText(entry.title))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            if !session.history.isEmpty {
                ToolbarItem(placement: .topBarLeading) {
                    Button { session.back() } label: { Label(store.t("Volver"), systemImage: "chevron.backward") }
                        .disabled(session.busy)
                }
            }
            ToolbarItem(placement: .topBarTrailing) {
                Button { end() } label: { Label(store.t("Cerrar"), systemImage: "xmark") }
            }
        }
    }

    var body: some View {
        NavigationStack {
            if let frame = session.current, let friends = frame.friends {
                TGCloseFriendsForm(store: store, picker: friends, info: frame.response["info"]?.string ?? "",
                                   busy: session.busy, cancel: {
                    if session.history.isEmpty { end() } else { session.back() }
                }, submit: { action in
                    if session.current?.id == frame.id { session.perform(action) }
                })
                .id(frame.id)
            } else { page }
        }
        .interactiveDismissDisabled(session.current?.friends != nil && (session.busy || !session.history.isEmpty))
        .tint(theme.controlStrong)
        .onAppear { if session.current == nil, !session.busy { session.perform(session.initial) } }
        .onDisappear { if !stories.viewing { session.close() } }
        .onChange(of: store.revision) { end() }
        .onChange(of: store.account) { end() }
        .onChange(of: store.locked) { if store.locked { end() } }
        .onChange(of: session.completed) { _, value in
            if let value, store.account == session.owner, store.revision == session.revision, !store.locked {
                completed?(value)
                session.completed = nil
            }
        }
        .onChange(of: session.finish) { if session.finish { end() } }
        .onChange(of: session.destination) { _, value in
            guard let value else { return }
            session.destination = nil
            if value["story"]?.int != nil {
                if !stories.showAlbum(value) { session.error = store.t("Error") }
            } else {
                open(value)
                end()
            }
        }
        .alert(store.t("Error"), isPresented: Binding(get: { session.error != nil }, set: { if !$0 { session.error = nil } })) {
            Button(store.t("Cerrar"), role: .cancel) {}
        } message: { Text(verbatim: session.error ?? "") }
        .alert(session.dialog?.title ?? "", isPresented: Binding(
            get: { session.dialog != nil }, set: { if !$0 { session.dialog = nil } }
        ), presenting: session.dialog) { request in
            Button(request.title, role: request.danger ? .destructive : nil) { session.perform(request, confirmed: true) }
            Button(store.t("Cancelar"), role: .cancel) {}
        } message: { request in Text(verbatim: request.confirm) }
        .fullScreenCover(isPresented: $stories.viewing, onDismiss: {
            defer { storyDestination = nil }
            guard let target = storyDestination, target.valid(stories) else { return }
            let chat = target.chat
            open(["peer": .number(Double(chat.id)), "name": .string(chat.name),
                  "kind": .string(chat.kind), "profile": .bool(target.profile)])
            end()
        }) {
            TGStoryViewer(store: store, stories: stories, modern: theme.modern) { storyDestination = $0 }
            .environment(\.tgTheme, theme)
        }
    }

    private func end() {
        session.close()
        if stories.viewing { stories.close() }
        dismiss()
    }

    @ViewBuilder private func layout(_ frame: TGCloudFrame) -> some View {
        if let parent = session.history.last,
           (parent.request.page == "admin" && ["log", "requests"].contains(frame.request.page)) ||
                (parent.response["month"]?.string != nil && frame.request.page == "day") {
            GeometryReader { area in
                HStack(spacing: 0) {
                    if area.size.width >= 700 {
                        leading(parent).frame(width: min(390, area.size.width * 0.46))
                        Divider()
                    }
                    content(frame)
                }
            }
        } else { content(frame) }
    }

    @ViewBuilder private func leading(_ parent: TGCloudFrame) -> some View {
        if let month = parent.response["month"]?.string, let date = TGCloudDate.read(month + "-01") {
            ScrollView {
                TGCloudMonth(date: date, rows: parent.rows, run: { session.perform($0) }).padding()
            }
        } else {
            List {
                ForEach(parent.rows.indices, id: \.self) { i in
                    row(parent.rows[i]).listRowBackground(theme.panel)
                }
            }
            .scrollContentBackground(.hidden)
        }
    }

    private func content(_ frame: TGCloudFrame) -> some View {
        let data = frame.response
        let fields = frame.fields
        let buttons = data["buttons"]?.array ?? []
        return List {
            if let notice = session.notice {
                Text(verbatim: notice).foregroundStyle(theme.controlStrongStyle)
                    .listRowBackground(theme.panel)
            }
            if let info = data["info"]?.string, !info.isEmpty {
                Text(verbatim: info).font(theme.modern ? theme.font(.footnote) : theme.ems(0.9))
                    .foregroundStyle(theme.secondaryStyle).textSelection(.enabled).listRowBackground(theme.panel)
            }
            if let link = data["qr"]?.string, link.hasPrefix("https://t.me/"), let url = URL(string: link) {
                TGCloudInviteCode(url: url).listRowBackground(theme.panel)
            }
            if !fields.isEmpty || frame.submit != nil {
                Section {
                    ForEach(fields.indices, id: \.self) { i in
                        if let key = fields[i]["key"]?.string,
                           frame.request.page != "away" || !["start", "end"].contains(key) || frame.values["mode"] == "custom" {
                            TGCloudField(field: fields[i], value: session.value(key))
                        }
                    }
                    if let submit = frame.submit { button(submit) }
                }
                .listRowBackground(theme.panel)
            }
            if !buttons.isEmpty {
                Section {
                    ForEach(buttons.indices, id: \.self) { i in
                        if let action = TGCloudAction(buttons[i]) {
                            button(action).disabled(action.replace && frame.storySelection)
                        }
                    }
                }
                .listRowBackground(theme.panel)
            }
            if let month = data["month"]?.string, let date = TGCloudDate.read(month + "-01") {
                TGCloudMonth(date: date, rows: frame.rows, run: { session.perform($0) }, frame: frame)
                    .listRowBackground(theme.panel)
                    .listRowInsets(EdgeInsets(top: 14, leading: 6, bottom: 14, trailing: 6))
                if frame.rows.isEmpty { Text(store.t("Sin resultados.")).listRowBackground(theme.panel) }
            } else if frame.reorderToken != nil {
                Section {
                    ForEach(frame.rows, id: \.self) { value in row(value) }
                        .onMove { source, destination in
                            var ordered = frame.rows
                            ordered.move(fromOffsets: source, toOffset: destination)
                            guard let action = frame.reorder(ordered), session.current?.id == frame.id else { return }
                            session.perform(action)
                        }
                }
                .listRowBackground(theme.panel)
            } else if !frame.rows.isEmpty {
                Section {
                    ForEach(frame.rows.indices, id: \.self) { index in
                        row(frame.rows[index])
                    }
                }
                .listRowBackground(theme.panel)
            } else if buttons.isEmpty && fields.isEmpty && data["info"] == nil {
                Text(store.t("Sin resultados.")).listRowBackground(theme.panel)
            }
            if let more = frame.more { button(more).listRowBackground(theme.panel) }
        }
        .font(theme.modern ? theme.font(.body) : theme.ems(1))
        .foregroundStyle(theme.textStyle)
        .scrollContentBackground(.hidden)
        .scrollDismissesKeyboard(.interactively)
    }

    private func button(_ action: TGCloudAction) -> some View {
        Button(action.title, role: action.danger ? .destructive : nil) { session.perform(action) }
            .foregroundStyle(action.danger ? Color.red : theme.controlStrong)
            .accessibilityIdentifier("telegram.action." + action.page)
    }

    private func row(_ value: JSONValue) -> some View {
        let actions = value["actions"]?.array ?? []
        return HStack(spacing: 8) {
            if let action = TGCloudAction(value["action"]) {
                Button { session.perform(action) } label: {
                    HStack {
                        label(value)
                        Image(systemName: "chevron.forward").font(.caption).foregroundStyle(theme.secondaryStyle)
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityHint(action.title)
            } else { label(value) }
            if !actions.isEmpty {
                Menu {
                    ForEach(actions.indices, id: \.self) { i in
                        if let action = TGCloudAction(actions[i]) { button(action) }
                    }
                } label: {
                    Image(systemName: "ellipsis.circle").frame(minWidth: 44, minHeight: 44)
                }
                .buttonStyle(.borderless)
                .accessibilityLabel(store.t("More options"))
            }
        }
    }

    private func label(_ value: JSONValue) -> some View {
        let title = value["title"]?.string ?? ""
        return HStack(spacing: 10) {
            if let thumb = value["thumb"]?.string {
                TGCloudThumb(encoded: thumb).frame(width: 46, height: 46)
            } else if let peer = value["avatar"]?.int, peer != 0 {
                let chat = store.chats.chat(peer) ?? TGChat(id: peer, name: title)
                if theme.modern { TGModernChatAvatar(store: store, chat: chat, size: 38) }
                else { TGChatAvatar(store: store, chat: chat, size: 32) }
            } else if let emoji = value["emoji"]?.string {
                Text(verbatim: emoji).font(.title2)
            }
            VStack(alignment: .leading, spacing: 4) {
                Text(verbatim: title).foregroundStyle(theme.textStyle)
                if let detail = value["detail"]?.string, !detail.isEmpty {
                    Text(verbatim: detail).font(theme.modern ? theme.font(.subheadline) : theme.ems(0.88))
                        .foregroundStyle(theme.secondaryStyle)
                }
                if let number = value["value"]?.double, number.isFinite {
                    ProgressView(value: max(0, min(1, number))).progressViewStyle(.linear)
                }
            }
            .frame(maxWidth: .infinity, minHeight: 42, alignment: .leading)
            if value["selected"]?.bool == true {
                Image(systemName: "checkmark").foregroundStyle(theme.controlStrongStyle)
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(value["selected"]?.bool == true ? .isSelected : [])
    }
}

@available(iOS 17.0, *)
private struct TGCloudSize: ViewModifier {
    @Environment(\.horizontalSizeClass) private var size

    @ViewBuilder func body(content: Content) -> some View {
        if #available(iOS 18.0, *), size == .regular {
            content.presentationSizing(.page)
        } else { content }
    }
}

@available(iOS 17.0, *)
private struct TGCloudPresenter: ViewModifier {
    let store: TGStore
    @Binding var entry: TGCloudEntry?
    let peer: Int64
    let topic: Int64?
    let saved: Int64?
    let arguments: [String: JSONValue]
    let completed: ((JSONValue) -> Void)?
    let fromChat: Bool
    let jump: ((Int64, Int64, Int64?) -> Void)?
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate
    @Environment(\.dismiss) private var dismiss
    @State private var next: JSONValue?
    @State private var revision = -1

    func body(content: Content) -> some View {
        content.sheet(item: $entry, onDismiss: follow) { item in
            let args: [String: JSONValue] = saved.map { ["saved_peer": .number(Double($0))] } ?? arguments
            TGCloudPanel(store: store, entry: item, peer: peer, topic: topic, args: args, completed: completed) {
                next = $0
                revision = store.revision
            }
            .environment(\.tgTheme, theme)
            .modifier(TGCloudSize())
        }
    }

    private func follow() {
        defer { next = nil }
        guard let next, let id = next["peer"]?.int, id != 0, store.revision == revision,
              let owner = store.account, !store.locked else { return }
        let message = next["id"]?.int
        if let message, let jump { jump(id, message, next["topic_id"]?.int); return }
        let profile = next["profile"]?.bool == true
        let root = next["topic_id"]?.int
        let current = (peer != 0 || fromChat) && !profile && store.conversation.peer == id
            && store.conversation.topic?.id == root
        if fromChat { dismiss() }
        Task { @MainActor [revision] in
            if fromChat { try? await Task.sleep(for: .milliseconds(450)) }
            guard store.revision == revision, store.account == owner, !store.locked else { return }
            if !current {
                var chat = store.chats.chat(id) ?? TGChat(id: id, name: next["name"]?.string ?? String(id))
                if let kind = next["kind"]?.string { chat.kind = kind }
                if profile { navigate(.profile(chat)); return }
                if let root {
                    do {
                        let data = try await store.client.bound(to: owner).forumTopicInfo(peer: .number(Double(id)),
                                                topicId: .number(Double(root)), account: .string(owner))
                        guard store.revision == revision, store.account == owner, !store.locked,
                              let topic = TGForumTopic(data), topic.id == root else { return }
                        navigate(.topic(chat, topic))
                    } catch {
                        if store.revision == revision { store.toast = store.failureText(error) }
                        return
                    }
                } else { navigate(.chat(chat)) }
            }
            if let message { await store.conversation.jumpWhenOpen(id, message, topicID: root) }
        }
    }
}

@available(iOS 17.0, *)
extension View {
    func tgCloud(_ store: TGStore, _ entry: Binding<TGCloudEntry?>, peer: Int64 = 0, topic: Int64? = nil,
                 args: [String: JSONValue] = [:], completed: ((JSONValue) -> Void)? = nil,
                 saved: Int64? = nil, fromChat: Bool = false, jump: ((Int64, Int64, Int64?) -> Void)? = nil) -> some View {
        modifier(TGCloudPresenter(store: store, entry: entry, peer: peer, topic: topic,
                                  saved: saved, arguments: args, completed: completed, fromChat: fromChat, jump: jump))
    }
}

@available(iOS 17.0, *)
struct TGCloudLink: View {
    let store: TGStore
    let entry: TGCloudEntry
    var peer: Int64 = 0
    var fromChat = false
    var compact = false
    var arguments: [String: JSONValue] = [:]
    var saved: Int64?
    var jump: ((Int64, Int64, Int64?) -> Void)?
    @State private var panel: TGCloudEntry?
    @Environment(\.tgTheme) private var theme
    var body: some View {
        Button { panel = entry } label: {
            if compact {
                Image(systemName: entry.icon).frame(minWidth: 44, minHeight: 44)
            } else if theme.modern {
                Label(store.panelText(entry.title), systemImage: entry.icon)
                    .frame(maxWidth: .infinity, minHeight: 42, alignment: .leading)
                    .contentShape(Rectangle())
            } else {
                Text(verbatim: "> " + store.panelText(entry.title))
                    .font(theme.ems(1))
                    .frame(maxWidth: .infinity, minHeight: 42, alignment: .leading)
                    .contentShape(Rectangle())
            }
        }
        .accessibilityLabel(store.panelText(entry.title))
        .accessibilityIdentifier("telegram." + entry.rawValue)
        .tgCloud(store, $panel, peer: peer, args: arguments, saved: saved, fromChat: fromChat, jump: jump)
    }
}

@available(iOS 17.0, *)
struct TGCloudComposer: View {
    let store: TGStore
    let chat: TGChat
    let text: String
    @Environment(\.tgTheme) private var theme
    @State private var panel: TGCloudEntry?
    var body: some View {
        if chat.kind == "user", !chat.isSelf, chat.id > 0, text.hasPrefix("/"), !text.contains("\n") {
            TGCloudLink(store: store, entry: .shortcuts, peer: chat.id)
                .foregroundStyle(theme.controlStrongStyle)
                .padding(.horizontal, 12)
                .background(theme.fill(theme.panel), in: Capsule())
        }
    }
}

/// The composer only offers identities returned by Telegram for this chat.
/// The advanced panel remains responsible for one-off sending and tools.
@available(iOS 17.0, *)
struct TGComposerSender: View {
    let store: TGStore
    let chat: TGChat
    let conversation: TGConversation
    @Binding var anonymousSession: UUID?
    @Environment(\.tgTheme) private var theme
    @State private var choices: [Author] = []
    @State private var selection: Int64?
    @State private var showing = false
    @State private var busy = false
    @State private var request = UUID()

    private struct Author: Identifiable {
        let id: Int64
        let title: String
        let detail: String
        let action: TGCloudAction
        init?(_ row: JSONValue) {
            guard let id = row["avatar"]?.int, id != 0, let title = row["title"]?.string,
                  let action = TGCloudAction(row["action"]), action.page == "identity",
                  action.args["picker"]?.bool == true, action.args["token"]?.string != nil else { return nil }
            self.id = id
            self.title = title
            detail = row["detail"]?.string ?? ""
            self.action = action
        }
    }

    private var active: UUID? {
        guard chat.canSendAs, chat.kind != "secret", !store.locked,
              let account = store.account, account == conversation.account, chat.id == conversation.peer,
              conversation.canReply, !conversation.preview, conversation.discussion == nil,
              conversation.editing == nil else { return nil }
        return conversation.readingSession
    }

    var body: some View {
        let session = active
        ZStack {
            if let session, let author = choices.first(where: { $0.id == selection }) {
                Button { showing.toggle() } label: {
                    ZStack {
                        if showing {
                            Image(systemName: "xmark").font(.body.bold()).foregroundStyle(.white)
                                .frame(width: 32, height: 32).background(theme.strong, in: Circle())
                        } else {
                            avatar(author)
                        }
                    }
                    .frame(width: 40, height: 44).contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel(store.t("Send as"))
                .accessibilityValue(Text(verbatim: author.title))
                .accessibilityIdentifier("TG.composer.sendAs")
                .popover(isPresented: $showing, arrowEdge: .bottom) {
                    picker(session).presentationCompactAdaptation(.popover)
                }
            } else {
                Color.clear.frame(width: 0, height: 0)
            }
        }
        .task(id: session) {
            request = UUID()
            showing = false
            choices = []
            selection = nil
            busy = false
            anonymousSession = nil
            guard let session else { return }
            await fetch(session)
        }
        .onChange(of: chat.senderID) { _, id in
            if !busy, let id, choices.contains(where: { $0.id == id }) {
                selection = id
                anonymousSession = chat.kind == "group" && id == chat.id ? active : nil
            }
        }
        .onDisappear { request = UUID(); showing = false }
    }

    private func avatar(_ author: Author) -> some View {
        var person = store.chats.chat(author.id) ?? TGChat(id: author.id, name: author.title)
        person.isSelf = false
        if person.photo == nil { person.photo = "" }
        return TGModernChatAvatar(store: store, chat: person, size: 32)
    }

    private func picker(_ session: UUID) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 2) {
                Text(store.t("Send as")).textCase(.uppercase).font(.caption)
                    .foregroundStyle(.secondary).padding(.bottom, 5)
                ForEach(choices) { author in
                    Button {
                        guard !busy else { return }
                        if author.id == selection { showing = false; return }
                        busy = true
                        Task { await fetch(session, choosing: author) }
                    } label: {
                        HStack(spacing: 12) {
                            avatar(author).padding(2)
                                .overlay(Circle().stroke(author.id == selection ? theme.strong : Color.clear, lineWidth: 1.5))
                            VStack(alignment: .leading, spacing: 2) {
                                Text(verbatim: author.title).font(.body).lineLimit(1)
                                Text(verbatim: author.detail).font(.caption).foregroundStyle(.secondary).lineLimit(2)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                        }.frame(minHeight: 52).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain).disabled(busy)
                    .accessibilityAddTraits(author.id == selection ? .isSelected : [])
                }
                if busy { ProgressView() }
            }
            .padding(16)
        }
        .scrollBounceBehavior(.basedOnSize)
        .frame(idealWidth: 266, maxWidth: 290,
               idealHeight: min(390, CGFloat(choices.count) * 67 + 65), maxHeight: 390)
    }

    @MainActor private func fetch(_ session: UUID, choosing author: Author? = nil) async {
        guard let owner = store.account, session == active else { return }
        let revision = store.revision, nonce = UUID()
        request = nonce
        let topic = conversation.topic?.id
        func current() -> Bool {
            !Task.isCancelled && request == nonce && session == active && owner == store.account &&
                revision == store.revision && topic == conversation.topic?.id
        }
        defer { if request == nonce { busy = false } }
        do {
            let result: JSONValue
            if let author {
                conversation.invalidateAuthors()
                result = try await store.client.bound(to: owner).telegramPanel(
                    account: .string(owner), page: .string("identity"), peer: .number(Double(chat.id)),
                    topicId: topic.map { .number(Double($0)) }, args: .object(author.action.args))
            } else {
                result = try await conversation.availableAuthors()
            }
            guard current() else { return }
            let rows = (result["rows"]?.array ?? []).compactMap(Author.init)
            showing = false
            guard rows.count > 1, Set(rows.map(\.id)).count == rows.count,
                  let selected = result["sender_id"]?.int, let person = rows.first(where: { $0.id == selected }) else {
                choices = []
                anonymousSession = nil
                return
            }
            choices = rows
            selection = selected
            anonymousSession = chat.kind == "group" && selected == chat.id ? session : nil
            if author != nil { store.chats.sender(selected, name: person.title, for: chat.id) }
        } catch {
            guard current(), author != nil else { return }
            showing = false
            choices = []
            anonymousSession = nil
            store.toast = store.failureText(error) ?? store.t("Error")
            // Refresh expired action tokens. Never resend a mutation automatically.
            await fetch(session)
        }
    }
}
