// 4.0 phase 3m: what TGCommunity.swift draws, in «Clásico» and «Moderno»: the members of a group or channel by
// tab, searched and in pages; «Ajustes» and its forms (title, description, username, default permissions,
// adding members); what an administrator may do with a member (their rights and title, restricting, removing
// or banning them for a while). As native/android/App/TGCommunityViews.kt.
import PhotosUI
import SwiftUI

extension View {
    /// The sheets of a group's or channel's management over a screen, its questions, the system's photo
    /// picker for «Change photo», and where a choice goes (`open`) once its sheet has gone.
    @available(iOS 17.0, *)
    func tgCommunitySheets(_ store: TGStore, _ community: TGCommunity, modern: Bool,
                           open: @escaping (TGCommunityOpen) -> Void) -> some View {
        modifier(TGCommunitySheets(store: store, community: community, modern: modern, open: open))
    }
}

@available(iOS 17.0, *)
private struct TGCommunitySheets: ViewModifier {
    @ObservedObject var store: TGStore
    @ObservedObject var community: TGCommunity
    let modern: Bool
    let open: (TGCommunityOpen) -> Void
    @State private var photo: PhotosPickerItem?

    func body(content: Content) -> some View {
        content
            .tgChoiceSheet(store, item: $community.sheet, modern: modern, onDismiss: community.sheetGone) { sheet in
                TGCommunitySheetView(store: store, community: community, modern: modern, sheet: sheet)
            }
            // «Clásico» asks in TeleGraph's sheet, «Moderno» in the system's dialog.
            .sheet(item: Binding(get: { modern ? nil : community.question }, set: { community.question = $0 })) { question in
                TGSheet(title: question.text) {
                    TGSheetItem(store.t("Confirm"), danger: question.danger) {
                        community.question = nil
                        Task { await question.action() }
                    }
                    TGSheetItem(store.t("Cancelar")) { community.question = nil }
                }
            }
            .confirmationDialog(community.question?.text ?? "",
                                isPresented: Binding(get: { modern && community.question != nil },
                                                     set: { if !$0 { community.question = nil } }),
                                titleVisibility: .visible, presenting: community.question) { question in
                Button(store.t("Confirm"), role: question.danger ? .destructive : nil) { Task { await question.action() } }
                Button(store.t("Cancelar"), role: .cancel) {}
            }
            .photosPicker(isPresented: $community.picking, selection: $photo, matching: .images, preferredItemEncoding: .compatible)
            .onChange(of: photo) { _, chosen in
                guard let chosen else { return }
                photo = nil
                Task {
                    guard let picked = try? await chosen.loadTransferable(type: TGPickedFile.self) else {
                        store.toast = store.t("Error")
                        return
                    }
                    await community.picked(picked.url)
                    try? FileManager.default.removeItem(at: picked.url.deletingLastPathComponent())
                }
            }
            .onChange(of: community.open) { _, place in
                guard let place else { return }
                community.open = nil
                open(place)
            }
    }
}

/// What one sheet shows.
@available(iOS 17.0, *)
private struct TGCommunitySheetView: View {
    @ObservedObject var store: TGStore
    @ObservedObject var community: TGCommunity
    let modern: Bool
    let sheet: TGCommunitySheet

    var body: some View {
        let t = store.t
        switch sheet.kind {
        case .manage, .choose, .link, .discussion, .member:
            if let menu = sheet.choices(store, community) {
                TGCommunityChoices(store: store, community: community, title: menu.title, modern: modern, items: menu.items)
            }
        case .text(let field, let title, let value, let limit):
            TGCommunityTextForm(store: store, community: community, modern: modern, field: field, title: title, value: value, limit: limit)
        case .permissions(let rows):
            TGCommunityRightsForm(store: store, community: community, modern: modern, title: t("Permissions"), action: t("Guardar"),
                                  rows: rows) { chosen, _, _ in await community.savePermissions(rows, chosen) }
        case .admin(let member, let details):
            TGCommunityRightsForm(store: store, community: community, modern: modern, title: t("Administrator permissions"),
                                  action: t("Guardar"), rows: details.adminRows(t), rank: details.basic ? nil : details.rank) { chosen, rank, _ in
                await community.saveAdmin(member, details, chosen, rank: rank ?? "")
            }
        case .restrict(let member, let details, let action, let durations):
            TGCommunityRightsForm(store: store, community: community, modern: modern,
                                  title: action == "ban" ? t("Ban member") + ": " + member.name : t("Apply member permissions"),
                                  action: t("Confirm"), rows: action == "restrict" ? details.permissions : [], durations: durations) { chosen, _, duration in
                await community.saveRestriction(member, details, action: action, chosen, duration: duration ?? .string(""))
            }
        case .invite(let contacts, let limit):
            TGCommunityInviteForm(store: store, community: community, modern: modern, contacts: contacts, limit: limit)
        }
    }
}

@available(iOS 17.0, *)
@MainActor
private extension TGCommunitySheet {
    func choices(_ store: TGStore, _ community: TGCommunity) -> TGSystemChoices? {
        let t = store.t
        switch kind {
        case .manage(let actions):
            return TGSystemChoices(title: community.info?.name ?? "", items: actions.map { action in
                TGSettingItem(text: t(action.rawValue), danger: action == .removePhoto) { await community.choose(action) }
            })
        case .choose(let field, let title, let options):
            return TGSystemChoices(title: title, items: options.map { option in
                TGSettingItem(text: option.label, chosen: option.chosen) { await community.set(field, option.value) }
            })
        case .link(let link):
            return TGSystemChoices(title: link, items: [TGSettingItem(text: t("Copy link")) { tgCopy(store, link) }])
        case .discussion(let data):
            return TGSystemChoices(title: t("Link discussion group"), items:
                    (data.existing == nil ? [] : [
                        TGSettingItem(text: t("Open linked group")) { community.openLinked(data) },
                        TGSettingItem(text: t("Unlink discussion group"), danger: true) { community.askLink(data, nil) },
                    ]) + data.others.map { group in TGSettingItem(text: group.name) { community.askLink(data, group) } })
        case .member(let member, let details, let actions):
            return TGSystemChoices(title: member.name + " · " + t(details.role), items: actions.map { action in
                TGSettingItem(text: t(action.rawValue), danger: action.danger) { community.act(member, details, action) }
            })
        case .text, .permissions, .invite, .admin, .restrict:
            return nil
        }
    }
}

/// A list of choices in a sheet; a choice closes it, then starts its work.
@available(iOS 17.0, *)
private struct TGCommunityChoices: View {
    @ObservedObject var store: TGStore
    @ObservedObject var community: TGCommunity
    let title: String
    let modern: Bool
    let items: [TGSettingItem]
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if modern {
            NavigationStack {
                List {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                        Button(role: item.danger ? .destructive : nil) { community.then(item.work) } label: {
                            HStack {
                                Text(item.text).frame(maxWidth: .infinity, alignment: .leading)
                                if item.chosen { Image(systemName: "checkmark").font(.body.weight(.semibold)).foregroundStyle(theme.controlStrongStyle) }
                            }
                            .contentShape(Rectangle())
                        }
                        .foregroundStyle(item.danger ? theme.danger : theme.text)
                        .accessibilityAddTraits(item.chosen ? .isSelected : [])
                    }
                    .listRowBackground(Rectangle().fill(theme.fill(theme.panel)))
                }
                .scrollContentBackground(.hidden)
                .background(theme.fill(theme.background))
                .font(theme.font(.body))
                .navigationTitle(title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button(store.t("Cancelar")) { community.sheet = nil }.foregroundStyle(theme.controlStrongStyle)
                    }
                }
            }
            .presentationDetents([.medium, .large])
            .presentationDragIndicator(.visible)
            .presentationBackground(theme.translucent ? AnyShapeStyle(.regularMaterial) : AnyShapeStyle(theme.background))
            .presentationCornerRadius(theme.modernSheetRadius)
        } else {
            TGSheet(title: title) {
                TGSheetScroll(maxHeight: tgWindowHeight() * 0.55) {
                    ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                        TGSheetItem((item.chosen ? "✓ " : "") + item.text, danger: item.danger) { community.then(item.work) }
                    }
                }
                TGSheetItem(store.t("Cancelar")) { community.sheet = nil }
            }
        }
    }
}

/// The title, the description (several lines) or the username, with «Guardar».
@available(iOS 17.0, *)
private struct TGCommunityTextForm: View {
    @ObservedObject var store: TGStore
    let community: TGCommunity
    let modern: Bool
    let field: String
    let title: String
    let limit: Int
    @State private var text: String

    init(store: TGStore, community: TGCommunity, modern: Bool, field: String, title: String, value: String, limit: Int) {
        self.store = store
        self.community = community
        self.modern = modern
        self.field = field
        self.title = title
        self.limit = limit
        _text = State(initialValue: value)
    }

    var body: some View {
        TGComposeForm(store: store, title: title, action: store.t("Guardar"), modern: modern,
                      ready: field != "title" || !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                      submit: { await community.save(field, text) }, close: { community.sheet = nil }) {
            TGComposeField(label: title, text: $text, modern: modern, lines: field == "about" ? 3...6 : 1...1)
                .textInputAutocapitalization(field == "username" ? .never : .sentences)
                .autocorrectionDisabled(field == "username")
                .onChange(of: text) { _, value in if value.count > limit { text = String(value.prefix(limit)) } }
        }
    }
}

/// A form of rights that are on or off (the default permissions, an administrator's rights, a member's
/// permissions) with «Select all» and «Desmarcar todos», maybe a title (`rank`) and how long (`durations`).
/// `submit` gets what each right is now, the title and the chosen duration.
@available(iOS 17.0, *)
private struct TGCommunityRightsForm: View {
    @ObservedObject var store: TGStore
    let community: TGCommunity
    let modern: Bool
    let title: String
    let action: String
    let rows: [TGRight]
    let rank: String?
    let durations: [TGCommunityChoice]
    let submit: ([String: Bool], String?, JSONValue?) async -> Bool
    @Environment(\.tgTheme) private var theme
    @State private var chosen: [String: Bool]
    @State private var title2: String
    @State private var duration: JSONValue?

    init(store: TGStore, community: TGCommunity, modern: Bool, title: String, action: String, rows: [TGRight], rank: String? = nil,
         durations: [TGCommunityChoice] = [], submit: @escaping ([String: Bool], String?, JSONValue?) async -> Bool) {
        self.store = store
        self.community = community
        self.modern = modern
        self.title = title
        self.action = action
        self.rows = rows
        self.rank = rank
        self.durations = durations
        self.submit = submit
        _chosen = State(initialValue: Dictionary(rows.map { ($0.key, $0.on) }, uniquingKeysWith: { first, _ in first }))
        _title2 = State(initialValue: rank ?? "")
        _duration = State(initialValue: durations.first { $0.chosen }?.value)
    }

    var body: some View {
        // What the account may not give stays as it is (a right it lacks and the member does not have).
        let free = rows.filter { $0.grantable || $0.on }
        TGComposeForm(store: store, title: title, action: action, modern: modern, ready: true,
                      submit: { await submit(chosen, rank == nil ? nil : title2, duration) }, close: { community.sheet = nil }) {
            if free.count >= 2 {
                TGCommunityBulk(store: store, modern: modern, all: { for row in free { chosen[row.key] = true } },
                                none: { for row in free { chosen[row.key] = false } })
            }
            ForEach(rows) { row in
                let enabled = row.grantable || row.on
                TGComposeToggle(label: row.label, isOn: Binding(get: { chosen[row.key] == true }, set: { chosen[row.key] = $0 }),
                                modern: modern)
                    .disabled(!enabled)
                    .allowsHitTesting(enabled)
                    .opacity(enabled ? 1 : 0.45)
            }
            if rank != nil {
                TGComposeField(label: store.t("Administrator title"), text: $title2, modern: modern)
                    .textInputAutocapitalization(.never)
                    .onChange(of: title2) { _, value in if value.count > 16 { title2 = String(value.prefix(16)) } }
            }
            if !durations.isEmpty {
                Text(store.t("Duration")).font(modern ? theme.font(.footnote) : theme.ems(0.9))
                    .foregroundStyle(modern ? theme.secondary : theme.muted)
                TGFlow(spacing: modern ? 8 : theme.emLength(0.3)) {
                    ForEach(durations, id: \.self) { choice in
                        TGCommunityChip(text: choice.label, selected: duration == choice.value, modern: modern) { duration = choice.value }
                    }
                }
            }
        }
    }
}

/// «Select all» and «Desmarcar todos» (bulkButtons).
@available(iOS 17.0, *)
private struct TGCommunityBulk: View {
    @ObservedObject var store: TGStore
    let modern: Bool
    let all: () -> Void
    let none: () -> Void
    @Environment(\.tgTheme) private var theme

    var body: some View {
        TGFlow(spacing: modern ? 8 : theme.emLength(0.3)) {
            TGCommunityChip(text: store.t("Select all"), selected: false, modern: modern, action: all)
            TGCommunityChip(text: store.t("Desmarcar todos"), selected: false, modern: modern, action: none)
        }
    }
}

/// One of several choices: TeleGraph's button («✓» when chosen) or a capsule in «Moderno».
@available(iOS 17.0, *)
private struct TGCommunityChip: View {
    let text: String
    let selected: Bool
    let modern: Bool
    let action: () -> Void
    @Environment(\.tgTheme) private var theme

    var body: some View {
        if modern {
            Button(action: action) {
                Text(text).font(theme.font(.subheadline, bold: selected))
                    .foregroundStyle(selected ? theme.background : theme.controlStrong)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 7)
                    .background(selected ? theme.controlStrong : theme.controlStrong.opacity(0.1), in: Capsule())
            }
            .buttonStyle(.plain)
            .accessibilityAddTraits(selected ? .isSelected : [])
        } else {
            TGButton((selected ? "✓ " : "") + text, primary: selected, action: action)
                .accessibilityAddTraits(selected ? .isSelected : [])
        }
    }
}

/// «Add members»: the contacts, searched, one or up to fifty of them (inviteCommunityMembers).
@available(iOS 17.0, *)
private struct TGCommunityInviteForm: View {
    @ObservedObject var store: TGStore
    let community: TGCommunity
    let modern: Bool
    let contacts: [TGContact]
    let limit: Int
    @Environment(\.tgTheme) private var theme
    @State private var query = ""
    @State private var chosen: Set<Int64> = []

    /// The words of a search, without case or accents (app.js searchText).
    private static func words(_ text: String) -> [String] {
        text.folding(options: [.caseInsensitive, .diacriticInsensitive], locale: nil).split(whereSeparator: \.isWhitespace).map(String.init)
    }

    private var shown: [TGContact] {
        let wanted = Self.words(query)
        return contacts.filter { contact in
            let text = Self.words(contact.name + " " + contact.username).joined(separator: " ")
            return wanted.allSatisfy { text.contains($0) }
        }
    }

    var body: some View {
        let shown = shown
        TGComposeForm(store: store, title: store.t("Add members"), action: store.t("Confirm"), modern: modern, ready: !chosen.isEmpty,
                      submit: { await community.addMembers(contacts.map(\.id).filter { chosen.contains($0) }) },
                      close: { community.sheet = nil }) {
            TGComposeField(label: store.t("Search contacts"), text: $query, modern: modern)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
            if limit > 1 {
                TGCommunityBulk(store: store, modern: modern, all: {
                    for contact in shown where chosen.count < limit { chosen.insert(contact.id) }
                }, none: { chosen.removeAll() })
            }
            if shown.isEmpty {
                Text(store.t("Sin resultados.")).font(modern ? theme.font(.body) : theme.ems(0.9)).foregroundStyle(theme.muted)
            }
            ForEach(Array(shown.prefix(100))) { contact in
                TGComposeToggle(label: contact.name, isOn: Binding(get: { chosen.contains(contact.id) }, set: { on in
                    if !on {
                        chosen.remove(contact.id)
                    } else if limit == 1 {
                        chosen = [contact.id]
                    } else if chosen.count < limit {
                        chosen.insert(contact.id)
                    }
                }), modern: modern)
            }
        }
    }
}

// MARK: the members (communityMembers)

/// The members in «Clásico»: «< Members», the tabs, the search, the rows and «Más» (app.js's sheet, as a screen).
@available(iOS 17.0, *)
struct TGMembersScreen: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let chat: TGChat
    let info: TGCommunityInfo
    @StateObject private var members: TGMembers
    @StateObject private var community: TGCommunity
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgNavigate) private var navigate
    @FocusState private var focused: Bool
    /// A member's profile, pushed over the list.
    @State private var person: TGChat?

    init(store: TGStore, chats: TGChatList, chat: TGChat, info: TGCommunityInfo) {
        self.store = store
        self.chats = chats
        self.chat = chat
        self.info = info
        _members = StateObject(wrappedValue: TGMembers(store: store, peer: chat.id, tabs: info.memberTabs))
        _community = StateObject(wrappedValue: TGCommunity(store: store, peer: chat.id))
    }

    var body: some View {
        ZStack {
            theme.backdrop.ignoresSafeArea()
            VStack(spacing: 0) {
                TGBar {
                    TGSymbolButton("<", label: store.t("Volver")) { dismiss() }
                    TGBarTitle(store.t("Members"), sub: chats.chat(chat.id)?.name ?? chat.name)
                }
                tabs
                if members.searches { searchBox }
                list
            }
        }
        .toolbar(.hidden, for: .navigationBar)
        .task {
            community.info = info
            let members = members
            community.changed = { [weak members] in members?.reload(wait: 0) }
            if members.items == nil { members.reload(wait: 0) }
        }
        .tgCommunitySheets(store, community, modern: false) { place in
            switch place {
            case .profile(let person): self.person = chats.chat(person.id) ?? person
            case .chat(let target): navigate(.chat(chats.chat(target.id) ?? target))
            }
        }
        .navigationDestination(item: $person) { person in TGProfileScreen(store: store, chats: chats, seed: person) }
    }

    /// `.tabs`: the chosen one framed in the text colour and bold, the rest quiet.
    private var tabs: some View {
        ScrollViewReader { proxy in
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: theme.emLength(0.2)) {
                ForEach(members.tabs, id: \.0) { mode, label in
                    let selected = mode == members.mode
                    Button {
                        focused = false
                        members.select(mode)
                    } label: {
                        Text(store.t(label)).font(theme.ems(1, bold: selected))
                            .foregroundStyle(selected ? theme.strong : theme.muted)
                            .tgReservingWidth(of: Text(store.t(label)).font(theme.ems(1, bold: true)))
                            .padding(.horizontal, theme.emLength(0.6))
                            .padding(.vertical, theme.emLength(0.25))
                            .overlay(theme.buttonShape.stroke(selected ? theme.text : .clear, lineWidth: 1))
                            .frame(minHeight: 44)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(selected ? .isSelected : [])
                    .id(mode)
                }
            }
            .padding(.horizontal, theme.emLength(0.5))
        }
        .onChange(of: members.mode) { _, mode in
            withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { proxy.scrollTo(mode, anchor: .center) }
        }
        }
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    private var searchBox: some View {
        HStack(spacing: 0) {
            TextField("", text: $members.query, prompt: TGPrompt(store.t("Buscar"), theme))
                .focused($focused)
                .submitLabel(.search)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
            if !members.query.isEmpty {
                Button { members.query = "" } label: {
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
        ScrollView {
            LazyVStack(spacing: 0) {
                if let items = members.items {
                    if items.isEmpty && members.failed == nil && !members.loading { TGEmpty(text: store.t("Sin resultados.")).frame(minHeight: 120) }
                    ForEach(items) { member in row(member) }
                } else {
                    TGEmpty(text: store.t("Cargando..."), busy: true).frame(minHeight: 120)
                }
                if let failed = members.failed {
                    VStack(alignment: .leading, spacing: theme.emLength(0.4)) {
                        Text(failed).font(theme.ems(0.9)).foregroundStyle(theme.danger)
                        TGButton(store.t("Reintentar")) { members.retry() }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(theme.emLength(0.8))
                }
                if members.more && members.failed == nil {
                    Group {
                        if members.loading { TGSpinner(color: theme.strong) } else { TGButton(store.t("Más")) { members.loadMore() } }
                    }
                    .padding(theme.emLength(0.6))
                }
            }
        }
        .scrollDismissesKeyboard(.interactively)
    }

    /// A member: the photo, the name and «role · title · status».
    private func row(_ member: TGMember) -> some View {
        let line = member.line(store.t)
        return Button {
            focused = false
            Task { await community.member(member, manages: info.managesMembers) }
        } label: {
            HStack(spacing: theme.emLength(0.6)) {
                if theme.presentation.listAvatars {
                    TGChatAvatar(store: store, chat: chats.chat(member.id) ?? member.chat, size: theme.emLength(2.4))
                }
                VStack(alignment: .leading, spacing: theme.emLength(0.15)) {
                    Text(member.name).font(theme.ems(1, weight: theme.presentation.titleWeight)).foregroundStyle(theme.titleStyle).lineLimit(1)
                    if !line.isEmpty { Text(line).font(theme.ems(0.9)).foregroundStyle(theme.secondaryStyle).lineLimit(1) }
                }
                Spacer(minLength: 0)
            }
            .padding(theme.emLength(0.7))
            .contentShape(Rectangle())
        }
        .buttonStyle(TGItemPressStyle())
        .tgSeparator(theme, style: "dashed", color: theme.line)
        .accessibilityElement(children: .combine)
    }
}

/// The members in «Moderno»: tabs with an underline, a rounded search and rows with their photo; the next
/// page comes when the end shows.
@available(iOS 17.0, *)
struct TGModernMembersScreen: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    let chat: TGChat
    let info: TGCommunityInfo
    @StateObject private var members: TGMembers
    @StateObject private var community: TGCommunity
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate
    @Namespace private var underline
    @FocusState private var focused: Bool
    @State private var person: TGChat?

    init(store: TGStore, chats: TGChatList, chat: TGChat, info: TGCommunityInfo) {
        self.store = store
        self.chats = chats
        self.chat = chat
        self.info = info
        _members = StateObject(wrappedValue: TGMembers(store: store, peer: chat.id, tabs: info.memberTabs))
        _community = StateObject(wrappedValue: TGCommunity(store: store, peer: chat.id))
    }

    var body: some View {
        VStack(spacing: 0) {
            tabs
            if members.searches { searchBox }
            list.frame(maxHeight: .infinity, alignment: .top)
        }
        .background(theme.backdrop.ignoresSafeArea())
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .principal) {
                VStack(spacing: 0) {
                    Text(store.t("Members")).accessibilityAddTraits(.isHeader).font(theme.font(.headline, bold: true)).foregroundStyle(theme.titleStyle)
                    Text(chats.chat(chat.id)?.name ?? chat.name).font(theme.font(.caption)).foregroundStyle(theme.secondaryStyle).lineLimit(1)
                }
            }
        }
        .tgBarBackground(theme)
        .task {
            community.info = info
            let members = members
            community.changed = { [weak members] in members?.reload(wait: 0) }
            if members.items == nil { members.reload(wait: 0) }
        }
        .tgCommunitySheets(store, community, modern: true) { place in
            switch place {
            case .profile(let person): self.person = chats.chat(person.id) ?? person
            case .chat(let target): navigate(.chat(chats.chat(target.id) ?? target))
            }
        }
        .navigationDestination(item: $person) { person in TGModernProfileScreen(store: store, chats: chats, seed: person) }
    }

    private var tabs: some View {
        ScrollViewReader { proxy in
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 18) {
                ForEach(members.tabs, id: \.0) { mode, label in
                    let on = mode == members.mode
                    Button {
                        guard !on else { return }
                        TGHaptics.tap()
                        focused = false
                        members.select(mode)
                    } label: {
                        VStack(spacing: 5) {
                            Text(store.t(label)).font(theme.font(.subheadline, bold: on)).foregroundStyle(on ? theme.titleStyle : theme.secondaryStyle)
                                .tgReservingWidth(of: Text(store.t(label)).font(theme.font(.subheadline, bold: true)))
                            ZStack {
                                Capsule().fill(.clear).frame(height: 3)
                                if on { Capsule().fill(theme.accentFill(theme.strong)).frame(height: 3).matchedGeometryEffect(id: "underline", in: underline) }
                            }
                        }
                        .fixedSize()
                    }
                    .buttonStyle(.plain)
                    .accessibilityAddTraits(on ? [.isSelected] : [])
                    .id(mode)
                }
            }
            .padding(.horizontal, 16)
            .animation(theme.reduceMotion ? nil : theme.spring, value: members.mode)
        }
        .onChange(of: members.mode) { _, mode in
            withAnimation(theme.reduceMotion ? nil : theme.spring) { proxy.scrollTo(mode, anchor: .center) }
        }
        }
        .padding(.top, 6)
    }

    private var searchBox: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass").foregroundStyle(theme.muted)
            TextField("", text: $members.query, prompt: Text(store.t("Buscar")).foregroundStyle(theme.muted))
                .focused($focused)
                .submitLabel(.search)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .font(theme.font(.body))
                .foregroundStyle(theme.textStyle)
            if !members.query.isEmpty {
                Button { members.query = "" } label: { Image(systemName: "xmark.circle.fill").foregroundStyle(theme.muted) }
                    .buttonStyle(.plain)
                    .accessibilityLabel(store.t("Cerrar"))
            }
        }
        .padding(.horizontal, 12)
        .frame(minHeight: 40)
        .tgModernField(theme)
        .padding(.horizontal, 16)
        .padding(.vertical, 8)
    }

    @ViewBuilder private var list: some View {
        if let items = members.items {
            List {
                if items.isEmpty && members.failed == nil && !members.loading {
                    Text(store.t("Sin resultados.")).foregroundStyle(theme.secondaryStyle).frame(maxWidth: .infinity)
                        .listRowBackground(Color.clear)
                }
                ForEach(items) { member in
                    row(member)
                        .listRowBackground(theme.panel)
                        .onAppear { if member.id == items.last?.id { members.loadMore() } }
                }
                if let failed = members.failed {
                    VStack(spacing: 8) {
                        Text(failed).font(theme.font(.footnote)).foregroundStyle(theme.danger)
                        Button(store.t("Reintentar")) { members.retry() }.bold().foregroundStyle(theme.controlStrongStyle)
                    }
                    .frame(maxWidth: .infinity)
                    .listRowBackground(Color.clear)
                }
                if members.loading && (members.more || items.isEmpty) {
                    ProgressView().tint(theme.muted).frame(maxWidth: .infinity).listRowBackground(Color.clear)
                }
            }
            .listStyle(.insetGrouped)
            .scrollContentBackground(.hidden)
            .scrollDismissesKeyboard(.interactively)
        } else {
            ProgressView().tint(theme.muted).frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private func row(_ member: TGMember) -> some View {
        let line = member.line(store.t)
        return Button {
            focused = false
            Task { await community.member(member, manages: info.managesMembers) }
        } label: {
            HStack(spacing: 12) {
                TGModernChatAvatar(store: store, chat: chats.chat(member.id) ?? member.chat, size: 42)
                VStack(alignment: .leading, spacing: 2) {
                    Text(member.name).font(theme.font(.body, bold: true)).foregroundStyle(theme.titleStyle).lineLimit(1)
                    if !line.isEmpty { Text(line).font(theme.font(.subheadline)).foregroundStyle(theme.secondaryStyle).lineLimit(1) }
                }
                Spacer(minLength: 0)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityElement(children: .combine)
    }
}
