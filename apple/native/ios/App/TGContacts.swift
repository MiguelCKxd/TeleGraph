// 4.0 phase 3b: the contacts (app.js's contactsView), adding and editing a contact (contactForm),
// adding one by username (addByUsername) and creating groups and channels (newGroup, createCommunity).
// The model lives on the store, so the contacts screen, a profile and the list's menu ask for the same
// forms; the home presents them and, once one has gone, shows the chat or the profile it leads to.

import SwiftUI

/// A contact of Core.api_contacts.
@available(iOS 17.0, *)
public struct TGContact: Identifiable, Hashable, Sendable {
    public let id: Int64
    public let name: String
    let peerStyle: TGPeerStyle
    let emojiStatus: TGEmojiStatus?
    let nameEmoji: [TGDraftEmoji]
    public let first: String
    public let last: String
    public let phone: String
    public let username: String
    public let status: String

    init?(_ value: JSONValue) {
        guard let id = value["id"]?.int else { return nil }
        self.id = id
        name = value["name"]?.string ?? String(id)
        peerStyle = TGPeerStyle(value["peer_style"])
        emojiStatus = TGEmojiStatus(value)
        nameEmoji = TGDraftEmoji.placed(value["name_emojis"], in: name)
        first = value["first"]?.string ?? ""
        last = value["last"]?.string ?? ""
        phone = value["phone"]?.string ?? ""
        username = value["username"]?.string ?? ""
        status = value["status"]?.string ?? ""
    }

    /// Its chat, for opening it and for its photo when the list has it.
    var chat: TGChat {
        var chat = TGChat(id: id, name: name)
        chat.kind = "user"
        chat.peerStyle = peerStyle
        chat.emojiStatus = emojiStatus
        chat.nameEmoji = nameEmoji
        return chat
    }

    /// «@username · status», as the web's row.
    var detail: String {
        [username.isEmpty ? nil : "@" + username, status.isEmpty ? nil : status].compactMap { $0 }.joined(separator: " · ")
    }

    /// The web's search: the name or the @username, or three digits or more of the phone.
    func matches(_ query: String) -> Bool {
        var text = query.trimmingCharacters(in: .whitespaces).lowercased()
        if text.hasPrefix("@") { text.removeFirst() }
        guard !text.isEmpty else { return true }
        let digits = text.filter(\.isNumber)
        return name.lowercased().contains(text) || username.lowercased().contains(text)
            || (digits.count >= 3 && phone.contains(digits))
    }
}

/// A form of this phase, presented by the home.
@available(iOS 17.0, *)
public enum TGContactForm: Identifiable, Hashable {
    /// A new contact by phone (peer nil), or the person shown saved or edited.
    case contact(peer: Int64?, first: String, last: String, phone: String, adding: Bool)
    case username
    /// «Nuevo grupo» or «New channel» from the list's menu.
    case community(channel: Bool)
    /// A group with the contacts chosen in the list.
    case group(people: [Int64])

    public var id: String {
        switch self {
        case .contact(let peer, _, _, _, _): return "contact-\(peer ?? 0)"
        case .username: return "username"
        case .community(let channel): return channel ? "channel" : "community"
        case .group: return "group"
        }
    }
}

@available(iOS 17.0, *)
@MainActor
public final class TGContacts: ObservableObject {
    unowned let store: TGStore
    /// Sorted by name, as the core lists them; nil until they arrive.
    @Published public private(set) var items: [TGContact]? { didSet { shown = nil } }
    @Published public private(set) var failed: String?
    @Published private(set) var birthdays: [TGUpcomingBirthday] = []
    private var birthdayCheck: Date?
    private var birthdayToken: UUID?
    @Published public var query = "" { didSet { if query != oldValue { shown = nil } } }
    /// The contacts chosen for a group or a card; an empty set while «Nuevo grupo» waits for them.
    @Published public private(set) var selection: Set<Int64>?
    /// The form on screen; the home presents it.
    @Published public var form: TGContactForm?
    /// Bumped when a contact is added, changed or deleted: a profile on screen asks again.
    @Published public private(set) var revision = 0
    /// Where a form leads once it has gone (a new chat, a group, a person found by username).
    var opening: TGRoute?
    private var owner: String?
    private var ownerRevision = -1

    init(store: TGStore) {
        self.store = store
    }

    /// 5.1: every render of the screens filtered all the contacts again; kept until the contacts or the search change.
    private var shown: [TGContact]?

    public var visible: [TGContact] {
        if let shown { return shown }
        let rows = (items ?? []).filter { $0.matches(query) }
        shown = rows
        return rows
    }

    /// Another account, the lock or signing out: nothing of the previous one stays.
    func follow() {
        guard owner != store.account || ownerRevision != store.revision else { return }
        items = nil
        failed = nil
        birthdays = []
        birthdayToken = nil
        birthdayCheck = nil
        // 5.1: the same account going on (its saved chats, then ready) keeps a form being filled in: «Nuevo grupo»
        // opened during a start from the saved chats closed on its own, with what was typed, when the account was ready.
        let sameAccount = owner != nil && owner == store.account && !store.locked
        if !sameAccount {
            query = ""
            selection = nil
            form = nil
            opening = nil
        }
        owner = store.account
        ownerRevision = store.revision
    }

    /// What the screens' load follows: another account, or the same one after a lock, asks again.
    static func session(_ store: TGStore) -> String { "\(store.account ?? ""):\(store.revision)" }

    private func live(_ account: String, _ revision: Int) -> Bool {
        store.account == account && store.revision == revision && !store.locked
    }

    private func report(_ error: Error, _ account: String, _ revision: Int) {
        guard live(account, revision), !Task.isCancelled else { return }
        store.toast = store.failureText(error) ?? store.toast
        TGHaptics.error()
    }

    /// Birthdays have a much longer update interval than the contacts list.
    /// A failed optional fetch never hides contacts or blocks their navigation.
    func loadBirthdays() async {
        follow()
        guard let account = store.account, !store.locked, birthdayToken == nil else { return }
        if let checked = birthdayCheck, Date().timeIntervalSince(checked) < 6 * 3600,
           Calendar.current.isDateInToday(checked) { return }
        let token = UUID(), revision = store.revision
        birthdayToken = token
        defer { if token == birthdayToken { birthdayToken = nil } }
        guard let rows = try? await store.client.bound(to: account).birthdays(account: .string(account)).array,
              live(account, revision), token == birthdayToken, !Task.isCancelled else { return }
        var seen = Set<Int64>()
        let records = rows.compactMap(TGUpcomingBirthday.init).filter { seen.insert($0.id).inserted }
        birthdays = [0, 1, -1].flatMap { day in records.filter { $0.when == day } }
        birthdayCheck = Date()
    }

    public func load() async {
        follow()
        guard let account = store.account else { return }
        let revision = store.revision
        do {
            let answer = try await store.client.contacts()
            guard live(account, revision) else { return }
            items = answer.array?.compactMap(TGContact.init) ?? []
            failed = nil
        } catch {
            guard live(account, revision), !Task.isCancelled else { return }
            if items == nil { failed = store.failureText(error) ?? failed }
        }
    }

    // MARK: selection

    public func toggle(_ id: Int64) {
        var chosen = selection ?? []
        if chosen.contains(id) { chosen.remove(id) } else { chosen.insert(id) }
        selection = chosen.isEmpty ? nil : chosen
    }

    public func selectAll() { selection = Set(visible.map(\.id)) }

    public func clearSelection() { selection = nil }

    /// «Nuevo grupo»: with contacts chosen, its name; without, choose them in the list first.
    public func newGroup() {
        if let chosen = selection, !chosen.isEmpty {
            form = .group(people: (items ?? []).map(\.id).filter(chosen.contains))
        } else {
            store.toast = store.t("Selecciona participantes en la lista.")
            selection = []
        }
    }

    // MARK: actions

    /// add_contact: a new contact by phone, or the person shown saved; a new one's chat opens.
    public func save(peer: Int64?, first: String, last: String, phone: String) async -> Bool {
        guard let account = store.account else { return false }
        let revision = store.revision
        do {
            let answer = try await store.client.addContact(first: .string(first), last: .string(last), phone: .string(phone),
                                                           peer: peer.map { .number(Double($0)) })
            guard live(account, revision) else { return false }
            store.toast = store.t("Saved.")
            TGHaptics.success()
            changed()
            if peer == nil, let id = answer["id"]?.int {
                var chat = TGChat(id: id, name: [first, last].joined(separator: " ").trimmingCharacters(in: .whitespaces))
                chat.kind = "user"
                opening = .chat(store.chats.chat(id) ?? chat)
            }
            return true
        } catch {
            report(error, account, revision)
            return false
        }
    }

    public func delete(_ id: Int64) async {
        guard let account = store.account else { return }
        let revision = store.revision
        do {
            let answer = try await store.client.deleteContact(peer: .number(Double(id)))
            guard live(account, revision) else { return }
            if answer["queued"]?.bool == true { store.toast = store.t("Accion guardada; se enviara al volver la conexion.") }
            items?.removeAll { $0.id == id }
            if var chosen = selection { chosen.remove(id); selection = chosen.isEmpty ? nil : chosen }
            changed()
        } catch {
            report(error, account, revision)
        }
    }

    /// The person behind an @username, whose profile then opens (only people: not channels or groups).
    public func addByUsername(_ value: String) async -> Bool {
        guard let chat = await store.chats.resolve(value) else { return false }
        guard chat.kind == "user" else {
            store.toast = store.t("Choose a person, not a channel or group.")
            TGHaptics.error()
            return false
        }
        opening = .profile(chat)
        return true
    }

    /// create_group with the contacts chosen; its chat opens.
    public func createGroup(title: String, people: [Int64]) async -> Bool {
        guard let account = store.account else { return false }
        let revision = store.revision
        do {
            let answer = try await store.client.createGroup(title: .string(title), people: .array(people.map { .number(Double($0)) }))
            guard live(account, revision), var chat = TGChat(answer) else { return false }
            if chat.kind.isEmpty { chat.kind = "group" }
            if (answer["missing"]?.int ?? 0) > 0 { store.toast = store.t("Grupo creado; algunos usuarios no pudieron ser invitados.") }
            selection = nil
            opening = .chat(chat)
            return true
        } catch {
            report(error, account, revision)
            return false
        }
    }

    /// create_community: a group (maybe organised by topics) or a channel; its chat opens.
    public func createCommunity(title: String, about: String, channel: Bool, forum: Bool) async -> Bool {
        guard let account = store.account else { return false }
        let revision = store.revision
        do {
            let answer = try await store.client.createCommunity(title: .string(title), about: .string(about), channel: .bool(channel),
                                                                account: .string(account), forum: .bool(!channel && forum))
            guard live(account, revision), let chat = TGChat(answer) else { return false }
            opening = .chat(chat)
            return true
        } catch {
            report(error, account, revision)
            return false
        }
    }

    /// Something changed: the list asks again (when it has been shown) and a profile on screen too.
    private func changed() {
        revision += 1
        if items != nil { Task { await load() } }
    }
}

// MARK: navigation

/// 5.0: the closure in a box that compares equal: the homes make a new closure on every redraw, and a closure
/// never compares equal, so every screen that reads it was redrawn with them. The router is the same
/// in both columns, but the list replaces the detail stack and the detail column pushes onto it.
@available(iOS 17.0, *)
private struct TGNavigation: Equatable {
    let owner: ObjectIdentifier?
    let detail: Bool
    let go: (TGRoute) -> Void

    static func == (lhs: TGNavigation, rhs: TGNavigation) -> Bool {
        lhs.owner == rhs.owner && lhs.detail == rhs.detail
    }
}

@available(iOS 17.0, *)
private struct TGNavigateKey: EnvironmentKey {
    static var defaultValue: TGNavigation { TGNavigation(owner: nil, detail: false) { _ in } }
}

@available(iOS 17.0, *)
extension EnvironmentValues {
    fileprivate var tgNavigation: TGNavigation {
        get { self[TGNavigateKey.self] }
        set { self[TGNavigateKey.self] = newValue }
    }
    var tgNavigate: (TGRoute) -> Void { tgNavigation.go }
}

@available(iOS 17.0, *)
extension View {
    @MainActor func tgNavigation(_ router: TGHomeRouter, detail: Bool = false) -> some View {
        environment(\.tgNavigation, TGNavigation(owner: ObjectIdentifier(router), detail: detail) {
            router.go($0, fromMain: detail)
        })
    }
}

// MARK: Clásico

/// `#contactlist`: «< Contactos [+]», the selection bar while choosing, the search and the rows.
@available(iOS 17.0, *)
struct TGContactsScreen: View {
    @ObservedObject var store: TGStore
    /// 5.1: observed before, so every change of any chat re-rendered (and re-filtered) the whole contacts screen;
    /// it is only read for a row's chat (its photo) and to open one.
    let chats: TGChatList
    @ObservedObject var contacts: TGContacts
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    /// 4.0.1: a bottom tab's root has no «<».
    @Environment(\.tgTabRoot) private var tabRoot
    @Environment(\.tgNavigate) private var navigate
    @State private var adding = false
    @State private var menu: TGContact?
    @State private var choosing = false
    @State private var deleting: TGContact?
    /// 4.2: a login code read by «Add with QR code», asked about first.
    @State private var question: TGSettingQuestion?
    @State private var pressed: Int64?
    /// What a sheet's choice does once the sheet has gone.
    @State private var then: (() -> Void)?
    @FocusState private var focused: Bool

    init(store: TGStore, chats: TGChatList) {
        self.store = store
        self.chats = chats
        contacts = store.contacts
    }

    var body: some View {
        ZStack {
            theme.backdrop.ignoresSafeArea()
            TGBackdrop(store: store)
            VStack(spacing: 0) {
                TGBar {
                    if !tabRoot { TGSymbolButton("<", label: store.t("Volver")) { dismiss() } }
                    TGBarTitle(store.t("Contactos"))
                    TGConnectionStatus(store: store) { Task { await chats.reconnect() } }
                    TGSymbolButton("+", label: store.t("Actions")) { adding = true }
                }
                if let chosen = contacts.selection { selectionBar(chosen) }
                searchBox
                list
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        // 5.1: once for the screen, so another account (or a lock) emptied the contacts and an answer still on its
        // way was dropped, leaving «Cargando...» for good. Now asked again for each account and session.
        .task(id: TGContacts.session(store)) { await contacts.load() }
        .task(id: TGContacts.session(store)) { await contacts.loadBirthdays() }
        .tgOnScenePhase(initial: false) { if $0 == .active { Task { await contacts.loadBirthdays() } } }
        .confirmationDialog(question?.text ?? "", isPresented: Binding(get: { question != nil }, set: { if !$0 { question = nil } }),
                            titleVisibility: .visible, presenting: question) { asked in
            Button(store.t("Confirm")) { Task { await asked.action() } }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
        .sheet(isPresented: $adding, onDismiss: run) {
            TGSheet(title: store.t("Contactos")) {
                TGSheetItem(store.t("Add contact")) { choose { contacts.form = .contact(peer: nil, first: "", last: "", phone: "", adding: true) } }
                TGSheetItem(store.t("Add by username")) { choose { contacts.form = .username } }
                TGSheetItem(store.t("Add with QR code")) { choose { scanPerson() } }
                TGSheetItem(store.t("Nuevo grupo")) { choose { contacts.newGroup() } }
                TGSheetItem(store.t("Cancelar")) { adding = false }
            }
        }
        .sheet(item: $menu, onDismiss: run) { contact in
            TGSheet(title: contact.name) {
                TGSheetItem(store.t("Open chat")) { choose { openChat(contact) } }
                TGSheetItem(store.t("Contact card")) { choose { navigate(.profile(chats.chat(contact.id) ?? contact.chat)) } }
                TGSheetItem(store.t("Select")) { choose { contacts.toggle(contact.id) } }
                TGSheetItem(store.t("Share contact")) { choose { store.sharing.show(.contacts([contact.id])) } }
                TGSheetItem(store.t("Edit contact")) {
                    choose { contacts.form = .contact(peer: contact.id, first: contact.first, last: contact.last, phone: contact.phone, adding: false) }
                }
                TGSheetItem(store.t("Delete contact"), danger: true) { choose { deleting = contact } }
                TGSheetItem(store.t("Cancelar")) { menu = nil }
            }
        }
        .sheet(isPresented: $choosing, onDismiss: run) {
            TGSheet(title: store.t("Selected") + ": \(contacts.selection?.count ?? 0)") {
                ForEach(theme.menuOrder(.contactSelection).visible, id: \.self) { id in
                    switch id {
                    case "select_all":
                        TGSheetItem(store.t("Select all")) { choose { contacts.selectAll() } }
                    case "share":
                        TGSheetItem(store.t("Share contact")) {
                            choose {
                                store.sharing.show(.contacts((contacts.selection ?? []).sorted()))
                                contacts.clearSelection()
                            }
                        }
                    case "new_group":
                        TGSheetItem(store.t("Nuevo grupo con seleccionados")) { choose { contacts.newGroup() } }
                    case "profile":
                        if let only = contacts.selection, only.count == 1, let id = only.first,
                           let contact = contacts.items?.first(where: { $0.id == id }) {
                            TGSheetItem(store.t("Contact card")) { choose { navigate(.profile(chats.chat(id) ?? contact.chat)) } }
                        }
                    default: EmptyView()
                    }
                }
                TGSheetItem(store.t("Cancelar")) { choosing = false }
            }
        }
        .sheet(item: $deleting) { contact in
            TGSheet(title: store.t("Delete contact") + ": " + contact.name + "?") {
                TGSheetItem(store.t("Confirm"), danger: true) {
                    deleting = nil
                    Task { await contacts.delete(contact.id) }
                }
                TGSheetItem(store.t("Cancelar")) { deleting = nil }
            }
        }
    }

    /// A sheet's choice: the sheet goes, then the choice happens.
    private func choose(_ action: @escaping () -> Void) {
        then = action
        adding = false
        menu = nil
        choosing = false
    }

    private func run() {
        let action = then
        then = nil
        action?()
    }

    private func openChat(_ contact: TGContact) {
        navigate(.chat(chats.chat(contact.id) ?? contact.chat))
    }

    /// 4.2: «Add with QR code»: the camera reads a person's code and their card opens.
    private func scanPerson() {
        Task { await tgScanQR(store, ask: { question = $0 }) { chat in navigate(.profile(chat)) } }
    }

    private func openCard(_ contact: TGContact) {
        navigate(.profile(chats.chat(contact.id) ?? contact.chat))
    }

    /// `.selection-bar`: how many, «Select all», «Desmarcar todos», «Actions» and «x».
    private func selectionBar(_ chosen: Set<Int64>) -> some View {
        TGFlow(spacing: theme.emLength(0.3)) {
            Text(store.t("Selected") + ": \(chosen.count)").font(theme.ems(0.9)).foregroundStyle(theme.textStyle)
                .frame(minHeight: theme.emLength(2.2))
            if theme.menuOrder(.contactSelection).visible.contains("select_all") {
                TGButton(store.t("Select all")) { contacts.selectAll() }
            }
            TGButton(store.t("Desmarcar todos")) { contacts.clearSelection() }
            TGButton(store.t("Actions"), primary: true) { choosing = true }
            TGSymbolButton("x", label: store.t("Cancelar")) { contacts.clearSelection() }
        }
        .padding(.horizontal, theme.emLength(0.6))
        .padding(.vertical, theme.emLength(0.4))
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.barStyle)
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    private var searchBox: some View {
        HStack(spacing: 0) {
            TextField("", text: $contacts.query, prompt: TGPrompt(store.t("Search contacts"), theme))
                .focused($focused)
                .submitLabel(.search)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
            if !contacts.query.isEmpty {
                Button { contacts.query = "" } label: {
                    Text("×").font(theme.ems(1.2)).foregroundStyle(theme.muted).frame(minWidth: 28, minHeight: 28)
                }
                .buttonStyle(.plain)
                .accessibilityLabel(store.t("Cerrar"))
            }
        }
        .tgField(focused: focused)
        .padding(.horizontal, theme.emLength(0.6))
        .padding(.vertical, theme.emLength(0.5))
        .background(theme.barStyle)
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    private var list: some View {
        let rows = contacts.visible
        return List {
            if rows.isEmpty {
                TGEmpty(text: contacts.failed ?? store.t(contacts.items == nil ? "Cargando..." : "Sin resultados."),
                        busy: contacts.items == nil && contacts.failed == nil)
                    .frame(minHeight: 120)
                    .contactRow()
            }
            if contacts.selection == nil && contacts.query.isEmpty && !contacts.birthdays.isEmpty {
                TGBirthdays(store: store, birthdays: contacts.birthdays)
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)
            }
            ForEach(rows) { contact in row(contact) }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .scrollDismissesKeyboard(.immediately)
        .environment(\.defaultMinListRowHeight, 1)
        .refreshable { await contacts.load() }
    }

    private func row(_ contact: TGContact) -> some View {
        let chosen = contacts.selection?.contains(contact.id)
        return HStack(spacing: theme.emLength(0.6)) {
            if let chosen {
                Text(chosen ? "☑" : "☐").font(theme.ems(1.1)).foregroundStyle(chosen ? theme.strong : theme.muted)
            }
            if theme.presentation.listAvatars {
                TGChatAvatar(store: store, chat: chats.chat(contact.id) ?? contact.chat, size: theme.emLength(2.4))
            }
            VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
                TGInlineLabel(store: store, text: contact.name, emoji: contact.nameEmoji, status: contact.emojiStatus).font(theme.ems(1, weight: theme.presentation.titleWeight)).foregroundStyle(theme.titleStyle(overriding: store.peerPalette.apply(contact.peerStyle).nameColor(dark: theme.dark, enabled: theme.presentation.peerColors))).lineLimit(1)
                if !contact.detail.isEmpty {
                    Text(contact.detail).font(theme.ems(0.9)).foregroundStyle(theme.secondaryStyle).lineLimit(1)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .padding(theme.emLength(0.7))
        .background(chosen == true || pressed == contact.id ? theme.selected : .clear)
        .tgSeparator(theme)
        .contentShape(Rectangle())
        .onTapGesture {
            // 4.2: a tap opens the person's card, as Telegram (Miguel: «que se abra su tarjeta de contacto, no el chat»).
            if contacts.selection != nil { contacts.toggle(contact.id) } else { openCard(contact) }
        }
        .onLongPressGesture(minimumDuration: theme.presentation.gestures.hold(0.45)) {
            TGHaptics.tap()
            menu = contact
        } onPressingChanged: { pressing in
            pressed = pressing ? contact.id : nil
        }
        .tgSecondaryClick { menu = contact }
        .contactRow()
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(chosen == true ? [.isButton, .isSelected] : .isButton)
        .accessibilityAction(named: store.t("Actions")) { menu = contact }
    }
}

@available(iOS 17.0, *)
private extension View {
    /// A list row that is only what it draws.
    func contactRow() -> some View {
        listRowInsets(EdgeInsets()).listRowSeparator(.hidden).listRowBackground(Color.clear)
    }
}

// MARK: Moderno

/// The contacts in the Moderno design: the system's search field, «+» with the ways to add, a context
/// menu on each person, and a bar at the bottom while choosing people for a group.
@available(iOS 17.0, *)
struct TGModernContactsScreen: View {
    @ObservedObject var store: TGStore
    /// 5.1: not observed, as in «Clásico»: any chat's change re-rendered and re-filtered every contact.
    let chats: TGChatList
    @ObservedObject var contacts: TGContacts
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate
    @Environment(\.tgHero) private var hero
    @State private var deleting: TGContact?
    /// 4.2: a login code read by «Add with QR code», asked about first.
    @State private var question: TGSettingQuestion?

    init(store: TGStore, chats: TGChatList) {
        self.store = store
        self.chats = chats
        contacts = store.contacts
    }

    var body: some View {
        let rows = contacts.visible
        List {
            if rows.isEmpty {
                HStack(spacing: 10) {
                    if contacts.items == nil && contacts.failed == nil { ProgressView() }
                    Text(contacts.failed ?? store.t(contacts.items == nil ? "Cargando..." : "Sin resultados."))
                        .foregroundStyle(theme.secondaryStyle)
                }
                .frame(maxWidth: .infinity, minHeight: 120)
                .listRowBackground(Color.clear)
                .listRowSeparator(.hidden)
            }
            // 4.2: Telegram's «Add with QR code», above the contacts.
            if contacts.selection == nil && contacts.query.isEmpty {
                Button { scanPerson() } label: {
                    Label(store.t("Add with QR code"), systemImage: "qrcode").foregroundStyle(theme.controlStrongStyle)
                }
                .listRowBackground(Color.clear)
            }
            if contacts.selection == nil && contacts.query.isEmpty && !contacts.birthdays.isEmpty {
                TGBirthdays(store: store, birthdays: contacts.birthdays)
                    .listRowBackground(Color.clear)
                    .listRowSeparator(.hidden)
            }
            ForEach(rows) { contact in row(contact) }
        }
        .listStyle(.plain)
        .scrollContentBackground(.hidden)
        .background(theme.backdrop.ignoresSafeArea())
        .font(theme.font(.body))
        .tint(theme.controlStrong)
        .searchable(text: $contacts.query, placement: .navigationBarDrawer(displayMode: .always), prompt: store.t("Search contacts"))
        .navigationTitle(store.t("Contactos"))
        .navigationBarTitleDisplayMode(.inline)
        .tgBarBackground(theme)
        .toolbar { toolbar }
        .safeAreaInset(edge: .bottom) {
            if let chosen = contacts.selection { selectionBar(chosen) }
        }
        .animation(theme.spring, value: contacts.selection == nil)
        .refreshable { await contacts.load() }
        // 5.1: asked again for each account and session (see TGContactsScreen).
        .task(id: TGContacts.session(store)) { await contacts.load() }
        .task(id: TGContacts.session(store)) { await contacts.loadBirthdays() }
        .tgOnScenePhase(initial: false) { if $0 == .active { Task { await contacts.loadBirthdays() } } }
        .confirmationDialog(question?.text ?? "", isPresented: Binding(get: { question != nil }, set: { if !$0 { question = nil } }),
                            titleVisibility: .visible, presenting: question) { asked in
            Button(store.t("Confirm")) { Task { await asked.action() } }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
        .confirmationDialog(store.t("Delete contact") + ": " + (deleting?.name ?? "") + "?",
                            isPresented: Binding(get: { deleting != nil }, set: { if !$0 { deleting = nil } }),
                            titleVisibility: .visible, presenting: deleting) { contact in
            Button(store.t("Delete contact"), role: .destructive) { Task { await contacts.delete(contact.id) } }
            Button(store.t("Cancelar"), role: .cancel) {}
        }
    }

    @ToolbarContentBuilder
    private var toolbar: some ToolbarContent {
        ToolbarItem(placement: .topBarTrailing) {
            Menu {
                Button { contacts.form = .contact(peer: nil, first: "", last: "", phone: "", adding: true) } label: {
                    Label(store.t("Add contact"), systemImage: "person.crop.circle.badge.plus")
                }
                Button { contacts.form = .username } label: { Label(store.t("Add by username"), systemImage: "at") }
                Button { scanPerson() } label: { Label(store.t("Add with QR code"), systemImage: "qrcode") }
                Button { contacts.newGroup() } label: { Label(store.t("Nuevo grupo"), systemImage: "person.3") }
            } label: {
                Image(systemName: "plus").accessibilityLabel(store.t("Actions"))
            }
        }
    }

    /// 4.2: «Add with QR code»: the camera reads a person's code and their card opens.
    private func scanPerson() {
        Task { await tgScanQR(store, ask: { question = $0 }) { chat in navigate(.profile(chat)) } }
    }

    private func row(_ contact: TGContact) -> some View {
        let chosen = contacts.selection?.contains(contact.id)
        return Button {
            if contacts.selection != nil {
                TGHaptics.tap()
                contacts.toggle(contact.id)
            } else {
                // 4.2: the card, zooming out of the photo (Miguel: «que se abra su tarjeta de contacto, no el chat»).
                hero?.mark(contact.id)
                navigate(.profile(chats.chat(contact.id) ?? contact.chat))
            }
        } label: {
            HStack(spacing: 12) {
                if let chosen {
                    Image(systemName: chosen ? "checkmark.circle.fill" : "circle")
                        .font(.title3).foregroundStyle(chosen ? theme.controlStrong : theme.secondary)
                        .transition(.scale.combined(with: .opacity))
                }
                TGModernChatAvatar(store: store, chat: chats.chat(contact.id) ?? contact.chat, size: 42)
                    .tgHeroSource(hero, contact.id)
                VStack(alignment: .leading, spacing: 2) {
                    TGInlineLabel(store: store, text: contact.name, emoji: contact.nameEmoji, status: contact.emojiStatus).font(theme.font(.body, bold: true)).foregroundStyle(theme.titleStyle(overriding: store.peerPalette.apply(contact.peerStyle).nameColor(dark: theme.dark, enabled: theme.presentation.peerColors))).lineLimit(1)
                    if !contact.detail.isEmpty {
                        Text(contact.detail).font(theme.font(.subheadline)).foregroundStyle(theme.secondaryStyle).lineLimit(1)
                    }
                }
                Spacer(minLength: 0)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .listRowBackground(chosen == true ? theme.selected : Color.clear)
        .listRowSeparatorTint(theme.line)
        .contextMenu {
            Button { navigate(.chat(chats.chat(contact.id) ?? contact.chat)) } label: { Label(store.t("Open chat"), systemImage: "bubble.left") }
            Button { hero?.mark(contact.id); navigate(.profile(chats.chat(contact.id) ?? contact.chat)) } label: {
                Label(store.t("Contact card"), systemImage: "person.crop.circle")
            }
            Button { contacts.toggle(contact.id) } label: { Label(store.t("Select"), systemImage: "checkmark.circle") }
            Button { store.sharing.showSoon(.contacts([contact.id])) } label: {
                Label(store.t("Share contact"), systemImage: "square.and.arrow.up")
            }
            Button {
                contacts.form = .contact(peer: contact.id, first: contact.first, last: contact.last, phone: contact.phone, adding: false)
            } label: { Label(store.t("Edit contact"), systemImage: "pencil") }
            Button(role: .destructive) { deleting = contact } label: { Label(store.t("Delete contact"), systemImage: "trash") }
        }
        .swipeActions(edge: .trailing) {
            Button(role: .destructive) { deleting = contact } label: { Label(store.t("Delete contact"), systemImage: "trash") }
        }
        .accessibilityAddTraits(chosen == true ? .isSelected : [])
    }

    /// While choosing: how many, the group with them, select all and cancel.
    private func selectionBar(_ chosen: Set<Int64>) -> some View {
        VStack(spacing: 10) {
            HStack {
                Text(store.t("Selected") + ": \(chosen.count)").font(theme.font(.subheadline, bold: true)).foregroundStyle(theme.textStyle)
                Spacer()
                if theme.menuOrder(.contactSelection).visible.first == "select_all" {
                    Button(store.t("Select all")) { contacts.selectAll() }
                }
                Button(store.t("Cancelar")) { contacts.clearSelection() }
            }
            .font(theme.font(.subheadline))
            let ids = theme.menuOrder(.contactSelection).visible
            ForEach(ids.dropFirst(ids.first == "select_all" ? 1 : 0), id: \.self) { id in
                switch id {
                case "select_all": Button(store.t("Select all")) { contacts.selectAll() }
                case "new_group":
                    Button(store.t("Nuevo grupo con seleccionados")) { contacts.newGroup() }
                        .buttonStyle(TGModernPrimaryButtonStyle())
                        .disabled(chosen.isEmpty)
                case "share":
                    Button(store.t("Share contact")) { shareSelection(chosen) }
                        .font(theme.font(.subheadline))
                        .disabled(chosen.isEmpty)
                default: EmptyView()
                }
            }
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 12)
        .background(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.panel))
        .transition(.move(edge: .bottom).combined(with: .opacity))
    }

    private func shareSelection(_ chosen: Set<Int64>) {
        guard contacts.selection == chosen, !chosen.isEmpty else { return }
        store.sharing.show(.contacts(chosen.sorted()))
        contacts.clearSelection()
    }
}

// MARK: forms

/// The forms of this phase in both designs: «+-- Add contact --+» with labelled fields and «[Save]» in
/// Clásico; a rounded sheet with the system's fields in Moderno.
@available(iOS 17.0, *)
struct TGContactFormSheet: View {
    @ObservedObject var store: TGStore
    @ObservedObject var contacts: TGContacts
    let form: TGContactForm
    let modern: Bool
    @Environment(\.tgTheme) private var theme
    @State private var first: String
    @State private var last: String
    @State private var phone: String
    @State private var title = ""
    @State private var about = ""
    @State private var forum = false
    @State private var username = "@"
    @State private var busy = false
    /// Why the last try failed: the app's short message would stay under this sheet, so it shows here.
    @State private var problem: String?
    @FocusState private var focused: Int?

    init(store: TGStore, contacts: TGContacts, form: TGContactForm, modern: Bool) {
        self.store = store
        self.contacts = contacts
        self.form = form
        self.modern = modern
        if case .contact(_, let first, let last, let phone, _) = form {
            _first = State(initialValue: first)
            _last = State(initialValue: last)
            _phone = State(initialValue: phone.isEmpty ? "" : "+" + phone.drop { $0 == "+" })
        } else {
            _first = State(initialValue: "")
            _last = State(initialValue: "")
            _phone = State(initialValue: "")
        }
    }

    private var heading: String {
        switch form {
        case .contact(_, _, _, _, let adding): return store.t(adding ? "Add contact" : "Edit contact")
        case .username: return store.t("Add by username")
        case .community(let channel): return store.t(channel ? "New channel" : "Nuevo grupo")
        case .group: return store.t("Nuevo grupo")
        }
    }

    private var action: String {
        switch form {
        case .contact: return store.t("Save")
        case .username: return store.t("Continuar")
        case .community, .group: return store.t("Create")
        }
    }

    private var ready: Bool {
        guard !busy else { return false }
        switch form {
        case .contact(let peer, _, _, _, _):
            return !(first + last).trimmingCharacters(in: .whitespaces).isEmpty
                && (peer != nil || phone.filter(\.isNumber).count >= 5)
        case .username: return username.trimmingCharacters(in: .whitespaces).count >= 2 && username != "@"
        case .community, .group: return !title.trimmingCharacters(in: .whitespaces).isEmpty
        }
    }

    /// Each field: its label, its text and its keyboard.
    private var fields: [(Int, String, Binding<String>, UIKeyboardType)] {
        switch form {
        case .contact:
            return [(0, store.t("First name"), $first, .default), (1, store.t("Last name"), $last, .default),
                    (2, store.t("Phone number"), $phone, .phonePad)]
        case .username:
            return [(0, "@username", $username, .URL)]
        case .community(let channel):
            return [(0, store.t(channel ? "Title" : "Nombre del grupo:"), $title, .default), (1, store.t("Description"), $about, .default)]
        case .group:
            return [(0, store.t("Nombre del grupo:"), $title, .default)]
        }
    }

    private var forumOption: Bool {
        if case .community(let channel) = form { return !channel }
        return false
    }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        // 5.1: not swiped away while «Create» or «Save» runs (the group was made anyway and opened later, unasked).
        .interactiveDismissDisabled(busy)
        .task {
            // After the sheet has risen: focusing during its animation may leave the keyboard down.
            try? await Task.sleep(nanoseconds: 450_000_000)
            focused = 0
        }
        .onChange(of: [first, last, phone, title, username]) { problem = nil }
    }

    @ViewBuilder
    private var problemNote: some View {
        if let problem {
            Text(problem)
                .font(modern ? theme.font(.footnote) : theme.ems(0.9))
                .foregroundStyle(theme.danger)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isStaticText)
        }
    }

    private var classicBody: some View {
        TGSheet(title: heading) {
            VStack(alignment: .leading, spacing: theme.emLength(0.6)) {
                ForEach(fields, id: \.0) { index, label, text, keyboard in
                    TGLabeledField(label: label) {
                        TextField("", text: text)
                            .keyboardType(keyboard)
                            .textInputAutocapitalization(keyboard == .URL ? .never : .words)
                            .autocorrectionDisabled()
                            .tgField(focused: focused == index)
                            .focused($focused, equals: index)
                            .submitLabel(index == fields.count - 1 ? .done : .next)
                            .onSubmit { if index == fields.count - 1 { submit() } else { focused = index + 1 } }
                            .disabled(busy)
                            // 5.1: VoiceOver names the field (it said «text field»).
                            .accessibilityLabel(label)
                    }
                }
                if forumOption {
                    HStack(spacing: theme.emLength(0.5)) {
                        TGToggle(isOn: $forum, label: store.t("Organizar el grupo por temas"))
                        Text(store.t("Organizar el grupo por temas")).font(theme.ems(0.9)).foregroundStyle(theme.textStyle)
                            .onTapGesture { forum.toggle() }
                    }
                }
                problemNote
                HStack(spacing: theme.emLength(0.4)) {
                    if busy { TGSpinner(color: theme.strong) }
                    TGButton(action, primary: true, action: submit).disabled(!ready)
                    TGButton(store.t("Cancelar")) { contacts.form = nil }
                }
                .frame(maxWidth: .infinity)
            }
            .padding(.horizontal, theme.emLength(0.4))
        }
    }

    private var modernBody: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text(heading).font(theme.font(.title3, bold: true)).foregroundStyle(theme.accentFill(theme.strong))
                    .tgTextAlignment(theme, .sheet)
                if theme.presentation.placement(.sheet) == .auto { Spacer() }
                Button(store.t("Cancelar")) { contacts.form = nil }.foregroundStyle(theme.controlStrongStyle)
            }
            ForEach(fields, id: \.0) { index, label, text, keyboard in
                TextField("", text: text, prompt: Text(label).foregroundStyle(theme.secondaryStyle))
                    .font(theme.font(.body)).foregroundStyle(theme.textStyle)
                    .keyboardType(keyboard)
                    .textInputAutocapitalization(keyboard == .URL ? .never : .words)
                    .autocorrectionDisabled()
                    .padding(12)
                    .tgModernField(theme)
                    .focused($focused, equals: index)
                    .submitLabel(index == fields.count - 1 ? .done : .next)
                    .onSubmit { if index == fields.count - 1 { submit() } else { focused = index + 1 } }
                    .disabled(busy)
                    .accessibilityLabel(label)
            }
            if forumOption {
                Toggle(store.t("Organizar el grupo por temas"), isOn: $forum).tint(theme.controlStrong)
                    .font(theme.font(.body)).foregroundStyle(theme.textStyle)
            }
            problemNote
            Button(action: submit) {
                if busy { ProgressView().tint(theme.background) } else { Text(action) }
            }
            .buttonStyle(TGModernPrimaryButtonStyle())
            .disabled(!ready)
        }
        .padding(20)
        .frame(maxHeight: .infinity, alignment: .top)
        .presentationDetents([.medium, .large])
        .presentationDragIndicator(.visible)
        .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.panel))
        .presentationCornerRadius(theme.modernSheetRadius)
    }

    private func submit() {
        guard ready else { return }
        busy = true
        problem = nil
        store.toast = nil
        store.status.held += 1
        Task {
            let done: Bool
            switch form {
            case .contact(let peer, _, _, _, _):
                done = await contacts.save(peer: peer, first: first.trimmingCharacters(in: .whitespaces),
                                           last: last.trimmingCharacters(in: .whitespaces), phone: phone)
            case .username:
                done = await contacts.addByUsername(username)
            case .community(let channel):
                done = await contacts.createCommunity(title: title.trimmingCharacters(in: .whitespaces), about: about,
                                                      channel: channel, forum: forum)
            case .group(let people):
                done = await contacts.createGroup(title: title.trimmingCharacters(in: .whitespaces), people: people)
            }
            busy = false
            if done { contacts.form = nil } else if let toast = store.toast {
                problem = toast
                store.toast = nil
            }
            store.status.held -= 1
        }
    }
}
