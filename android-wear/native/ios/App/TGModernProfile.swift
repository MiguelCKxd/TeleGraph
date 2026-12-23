import SwiftUI

/// The profile in the Moderno design: the photo, name and status centred over the profile's colour,
/// round actions under them, then grouped lists of details, shared media and leave or block.
@available(iOS 17.0, *)
struct TGModernProfileScreen: View {
    @ObservedObject var store: TGStore
    @ObservedObject var chats: TGChatList
    @ObservedObject var contacts: TGContacts
    let seed: TGChat
    /// Opened from this chat: no «Abrir chat».
    let fromChat: Bool
    @StateObject private var model: TGProfileModel
    @Environment(\.tgTheme) private var theme
    @Environment(\.tgNavigate) private var navigate
    @Environment(\.dismiss) private var dismiss
    @State private var section = "info"
    @State private var shared: String?
    @State private var savedJump: TGProfileMessageJump?
    @State private var muting = false
    @State private var leaving = false
    @State private var blocking = false
    @State private var deleting = false
    @State private var common: TGCommonChats?
    /// The group chosen among those in common, opened once the sheet has gone.
    @State private var chosen: TGChat?
    /// Phase 3m: the group's or channel's «Ajustes», and its members when they show.
    @StateObject private var community: TGCommunity
    @State private var membersOf: TGCommunityInfo?

    init(store: TGStore, chats: TGChatList, seed: TGChat, fromChat: Bool = false) {
        self.store = store
        self.chats = chats
        contacts = store.contacts
        self.seed = seed
        self.fromChat = fromChat
        _model = StateObject(wrappedValue: TGProfileModel(store: store, peer: seed.id))
        _community = StateObject(wrappedValue: TGCommunity(store: store, peer: seed.id))
    }

    private var chat: TGChat { chats.chat(seed.id) ?? seed }
    private var name: String { chat.isSelf ? store.t("Saved Messages") : model.profile?.name ?? chat.name }
    private var card: TGCardAppearance { model.profile?.card ?? TGCardAppearance() }

    var body: some View {
        let band = TGProfileBand(profile: model.profile, chat: chat, palette: store.peerPalette, dark: theme.dark, peerColors: theme.presentation.peerColors)
        let colors = band.colors
        List {
            Section { header(band) }
                .listRowBackground(Color.clear)
                .listRowInsets(EdgeInsets())
            if let profile = model.profile {
                Section { actions(profile) }
                    .listRowBackground(Color.clear)
                    .listRowInsets(EdgeInsets())
                TGProfileHighlights(model: model, profile: profile)
                Section { TGProfileSections(model: model, profile: profile, section: $section) { shared = $0 } }
                    .listRowBackground(theme.panel)
                if section == "info" && model.visibleSections(profile).contains("info") { info(profile) }
                else {
                    Section {
                        Button { Task { await store.notifications.chat(chat.id, name: name) } } label: {
                            Label(store.t("Notifications"), systemImage: "bell")
                        }
                    }.listRowBackground(theme.panel)
                }
                if !profile.secret {
                    Section {
                        TGCloudLink(store: store, entry: .calendar, peer: chat.id, fromChat: fromChat)
                        ForEach(TGCloudEntry.tools(for: chat).filter { [.tags, .protect, .invites, .moderation].contains($0) }) { entry in
                            TGCloudLink(store: store, entry: entry, peer: chat.id, fromChat: fromChat)
                        }
                        if !profile.bot, profile.kind != "group" || chat.canSendAs {
                            TGCloudLink(store: store, entry: .albums, peer: chat.id, fromChat: fromChat)
                        }
                        if chat.canAdmin || profile.manage?.manages == true {
                            TGCloudLink(store: store, entry: .admin, peer: chat.id, fromChat: fromChat)
                        }
                        if profile.canViewStats {
                            TGCloudLink(store: store, entry: .stats, peer: chat.id, fromChat: fromChat)
                        }
                    }.listRowBackground(theme.panel)
                }
                management(profile)
                // Phase 3k: a secret chat with this person, or this secret chat's key.
                if profile.startsSecret || profile.secret {
                    Section {
                        if profile.startsSecret {
                            Button {
                                Task { if let started = await store.secrets.start(chat) { go(.chat(started)) } }
                            } label: { Label(store.t("Iniciar chat secreto"), systemImage: "lock").foregroundStyle(theme.textStyle) }
                        }
                        if profile.secret {
                            Button { Task { await store.secrets.show(profile.secretChat) } } label: {
                                Label(store.t("Clave de cifrado y autodestrucción"), systemImage: "lock").foregroundStyle(theme.textStyle)
                            }
                        }
                    }
                    .listRowBackground(theme.panel)
                }
                Section {
                    TGProfileContactControls(model: model, profile: profile, modern: true)
                }
                .listRowBackground(theme.panel)
                lasting(profile)
            } else if let failed = model.failed {
                Section { Text(failed).foregroundStyle(theme.secondaryStyle) }.listRowBackground(theme.panel)
            }
        }
        .frame(maxWidth: card.width)
        .frame(maxWidth: .infinity)
        .modifier(TGProfileTools(model: model, modern: true, open: go))
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .font(theme.font(.body))
        .tint(theme.controlStrong)
        .background {
            ZStack(alignment: .top) {
                theme.backdrop
                if !colors.isEmpty {
                    Rectangle().fill(TGTheme.paint(colors, animated: band.animated))
                        .frame(height: max(330, card.avatar + 230))
                        .mask(LinearGradient(colors: [.black, .black, .clear], startPoint: .top, endPoint: .bottom))
                        .transition(.opacity)
                }
            }
            .ignoresSafeArea()
            .animation(theme.reduceMotion ? nil : .easeOut(duration: 0.25), value: colors.isEmpty)
        }
        .modifier(TGColorStopClock(enabled: card.hasMotion && !theme.reduceMotion))
        .navigationBarTitleDisplayMode(.inline)
        .refreshable { await model.load() }
        .task {
            let model = model
            community.changed = { [weak model] in await model?.load() }
            await model.load()
        }
        .onChange(of: contacts.revision) { Task { await model.load() } }
        .navigationDestination(item: $shared) { kind in
            TGModernSharedScreen(store: store, peer: chat.id, name: name, kind: kind,
                           sections: model.profile.map { model.visibleSections($0) } ?? []) { peer, id, topic in
                let destination = chat.id == peer ? chat : (store.chats.chat(peer)
                    ?? TGChat(id: peer, name: store.t("Saved Messages"), isSelf: true))
                savedJump = TGProfileMessageJump(chat: destination, message: id, topic: topic, revision: store.revision)
                shared = nil
            }
            .onDisappear {
                guard let jump = savedJump else { return }
                savedJump = nil
                jump.open(store: store, fromChat: fromChat ? chat.id : nil, dismiss: dismiss, navigate: navigate)
            }
        }
        .navigationDestination(item: $membersOf) { info in TGModernMembersScreen(store: store, chats: chats, chat: chat, info: info) }
        .tgCommunitySheets(store, community, modern: true) { place in
            switch place {
            case .chat(let target): go(.chat(chats.chat(target.id) ?? target))
            case .profile(let person): go(.profile(chats.chat(person.id) ?? person))
            }
        }
        .sheet(item: $common, onDismiss: {
            if let chat = chosen { go(.chat(chats.chat(chat.id) ?? chat)) }
            chosen = nil
        }) { list in
            NavigationStack {
                List {
                    if list.chats.isEmpty { Text(store.t("Sin resultados.")).foregroundStyle(theme.secondaryStyle) }
                    ForEach(list.chats) { item in
                        Button {
                            chosen = item
                            common = nil
                        } label: {
                            HStack(spacing: 12) {
                                TGModernChatAvatar(store: store, chat: chats.chat(item.id) ?? item, size: 40)
                                Text(item.name).foregroundStyle(theme.titleStyle).lineLimit(1)
                                Spacer(minLength: 0)
                            }
                            .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                    }
                    .listRowBackground(theme.panel)
                }
                .scrollContentBackground(.hidden)
                .background(theme.backgroundStyle)
                .navigationTitle(store.t("Groups in common"))
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) { Button(store.t("Cancelar")) { common = nil } }
                }
            }
            .font(theme.font(.body))
            .tint(theme.controlStrong)
            .presentationDetents([.medium, .large])
            .presentationCornerRadius(theme.modernSheetRadius)
        }
    }

    /// Another chat: over a chat's own profile, the profile goes first, so the two chat screens do not
    /// open their conversations at once.
    private func go(_ route: TGRoute) {
        guard fromChat else { return navigate(route) }
        dismiss()
        Task {
            try? await Task.sleep(nanoseconds: 450_000_000)
            navigate(route)
        }
    }

    /// Phase 3m: the members and «Ajustes» of a group or channel.
    @ViewBuilder
    private func management(_ profile: TGProfile) -> some View {
        if let manage = profile.manage, manage.viewMembers || manage.manages {
            Section {
                if manage.viewMembers {
                    Button { membersOf = manage } label: {
                        HStack {
                            Label(store.t("Members"), systemImage: "person.2").foregroundStyle(theme.textStyle)
                            Spacer()
                            if let count = profile.members, count > 0 {
                                Text(count.formatted()).foregroundStyle(theme.secondaryStyle)
                            }
                            Image(systemName: "chevron.forward").font(.footnote.weight(.semibold)).foregroundStyle(theme.muted)
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
                if manage.manages {
                    Button { community.manage(manage) } label: {
                        HStack {
                            Label(store.t("Ajustes"), systemImage: "gearshape").foregroundStyle(theme.textStyle)
                            Spacer()
                            Image(systemName: "chevron.forward").font(.footnote.weight(.semibold)).foregroundStyle(theme.muted)
                        }
                        .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
            }
            .listRowBackground(theme.panel)
        }
    }

    private func header(_ band: TGProfileBand) -> some View {
        let ink = band.ink
        let status = model.profile == nil ? store.t("Cargando...")
            : model.profile?.deleted == true ? store.t("Deleted account") : model.profile?.status ?? ""
        return VStack(alignment: card.centered ? .center : .leading, spacing: card.padding / 2) {
            TGProfileHeaderAvatar(model: model, chat: chat, band: band)
                .shadow(color: .black.opacity(band.colors.isEmpty ? 0 : 0.2), radius: 8, y: 3)
                .padding(.bottom, 6)
            // 4.3 (point 17): the emoji status apart from the name, so a tap on it opens its pack.
            let badge = model.profile?.emojiStatus ?? chat.emojiStatus
            HStack(spacing: 6) {
                if let icon = model.profile.map({ $0.verificationIcon }) ?? chat.verificationIcon {
                    TGVerificationIcon(store: store, id: icon)
                }
                TGInlineLabel(store: store, text: name, emoji: model.profile?.nameEmoji ?? chat.nameEmoji,
                              status: TGStatusPackButton.live(badge, store) == nil ? badge : nil)
                    .font(theme.font(.title2, bold: true)).foregroundStyle(ink == nil ? theme.titleStyle : card.style("text", fallback: ink ?? theme.title))
                    .multilineTextAlignment(.center)
                    .onTapGesture { tgCopy(store, name) }
                    .accessibilityAddTraits(.isButton)
                    .accessibilityHint(store.t("Copy"))
                TGStatusPackButton(store: store, status: badge, font: theme.font(.title2), side: 26, modern: true)
            }
            if !status.isEmpty {
                Text(status).font(theme.font(.subheadline)).foregroundStyle(ink == nil ? theme.secondaryStyle : card.style("text", fallback: ink ?? theme.secondary)).opacity(ink == nil ? 1 : 0.8)
                    .contentTransition(.opacity)
                    .animation(theme.spring, value: status)
            }
            if let badges = model.profile?.badges, !badges.isEmpty {
                HStack(spacing: 6) {
                    ForEach(badges, id: \.self) { label in
                        Text(store.t(label)).font(theme.font(.caption, bold: true))
                            .foregroundStyle(label == "Scam" || label == "Fake" || label == "Block" ? theme.danger : ink ?? theme.strong)
                            .padding(.horizontal, 8).padding(.vertical, 3)
                            .background((ink ?? theme.strong).opacity(0.14), in: Capsule())
                    }
                }
                .padding(.top, 2)
            }
        }
        .frame(maxWidth: .infinity, alignment: card.centered ? .center : .leading)
        .padding(card.padding)
        .clipped()
        .overlay { Rectangle().strokeBorder(card.style("border_color", fallback: theme.line), lineWidth: CGFloat(card.number("border_width", 0))) }
    }

    /// Round actions as Telegram's profile: mute, join, copy the link.
    private func actions(_ profile: TGProfile) -> some View {
        // Account for both the app font scale and Dynamic Type. A narrow
        // profile can drop a column instead of abbreviating the action.
        let minimumWidth = min(210, max(122, theme.em * 7.75))
        return LazyVGrid(columns: [GridItem(.adaptive(minimum: minimumWidth))], spacing: 8) {
            ForEach(profile.card.visible("action"), id: \.self) { key in
                switch key {
                case "message" where !fromChat && !chat.isSelf:
                    tile(store.t("Abrir chat"), "bubble.left") { navigate(.chat(chat)) }
                // Phase 3s: «Call» and «Video call», when calls work here and the person takes them.
                case "call" where store.calls.dials(profile) && profile.phoneCalls:
                    tile(store.t("Call"), "phone") { Task { await store.calls.start(profile.id, video: false) } }
                case "video_call" where store.calls.dials(profile) && profile.videoCalls:
                    tile(store.t("Video call"), "video") { Task { await store.calls.start(profile.id, video: true) } }
                case "edit_contact" where profile.person:
                    tile(store.t(profile.contact ? "Edit contact" : "Add contact"), "person.crop.circle.badge.plus") { model.contactForm() }
                case "share" where profile.person:
                    tile(store.t("Share contact"), "square.and.arrow.up") { store.sharing.show(.contacts([profile.id])) }
                    // 4.2: Telegram's QR code to add this person (your own, on your card).
                    tile(store.t("QR code"), "qrcode") { store.qrCode = TGQRRequest(peer: profile.isSelf ? nil : profile.id) }
                case "notifications":
                    tile(store.t("Notifications"), "bell") { Task { await store.notifications.chat(chat.id, name: name) } }
                case "add_username": tile(store.t("Add by username"), "at") { contacts.form = .username }
                case "membership" where profile.community && (profile.canJoin || !profile.member):
                    tile(store.t("Unirse"), "person.badge.plus") { Task { await model.join() } }
                case "edit_self" where profile.isSelf: tile(store.t("Editar mi perfil"), "pencil") { go(.settings("account")) }
                case "profile_design" where profile.isSelf: tile(store.t("Diseño del perfil"), "paintpalette") { go(.settings("premium")) }
                case "refresh": tile(store.t("Actualizar"), "arrow.clockwise") { Task { await model.load() } }
                case "manage": tile(store.t("Ajustes"), "gearshape") { section = "settings" }
                default: EmptyView()
                }
            }
            tile(store.t("Apariencia"), "paintbrush") { model.editor = .appearance }
            tile(store.t(chat.muted ? "Activar sonido" : "Silenciar"), chat.muted ? "bell" : "bell.slash") {
                if chat.muted { Task { await chats.mute(chat, false) } } else { muting = true }
            }
            .confirmationDialog(store.t("Silenciar") + ": " + name, isPresented: $muting, titleVisibility: .visible) {
                ForEach([("For 1 hour", 3600), ("For 8 hours", 8 * 3600), ("For 1 day", 86400), ("For 7 days", 7 * 86400)], id: \.1) { item in
                    Button(store.t(item.0)) { Task { await chats.mute(chat, true, duration: item.1) } }
                }
                Button(store.t("Forever")) { Task { await chats.mute(chat, true) } }
                Button(store.t("Cancelar"), role: .cancel) {}
            }
            if let link = profile.links.first ?? (profile.shareLink.isEmpty ? nil : profile.shareLink) {
                tile(store.t("Link"), "link") { tgCopy(store, link) }
            }
        }
    }

    private func tile(_ title: String, _ symbol: String, action: @escaping () -> Void) -> some View {
        Button {
            TGHaptics.tap()
            action()
        } label: {
            VStack(spacing: 5) {
                Image(systemName: symbol).font(.title3)
                    .frame(minHeight: theme.em * 1.65)
                Text(title).font(theme.font(.caption))
                    .multilineTextAlignment(.center)
                    .lineLimit(nil)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(minHeight: theme.em * 1.95)
                    .padding(.horizontal, 4)
            }
            .foregroundStyle(theme.controlStrongStyle)
            .padding(.vertical, 6)
            .frame(maxWidth: .infinity, minHeight: 58)
            .background(theme.panel, in: RoundedRectangle(cornerRadius: 12, style: .continuous))
            .contentShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
        }
        .buttonStyle(.plain)
    }

    @ViewBuilder
    private func info(_ profile: TGProfile) -> some View {
        Section {
            ForEach(profile.usernames, id: \.self) { row(store.t("Nombre de usuario"), "@" + $0) }
            if !profile.phone.isEmpty { row(store.t("Telefono internacional"), "+" + profile.phone.drop { $0 == "+" }) }
            if !profile.about.isEmpty {
                VStack(alignment: .leading, spacing: 3) {
                    Group {
                        if profile.aboutEmoji.isEmpty { Text(LocalizedStringKey(profile.about)) }
                        else { TGInlineLabel(store: store, text: profile.about, emoji: profile.aboutEmoji) }
                    }.foregroundStyle(theme.textStyle)
                    Text(store.t(profile.kind == "user" ? "Biografia" : "Description"))
                        .font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
                }
                .padding(.vertical, 2)
                .contextMenu {
                    Button { tgCopy(store, profile.about) } label: { Label(store.t("Copy"), systemImage: "doc.on.doc") }
                }
            }
            if !profile.birthday.isEmpty { row(store.t("Birthday"), profile.birthday) }
            if let stamp = profile.savedContactAt {
                row(store.t("Saved in your contacts"), TGProfile.dateText(stamp, language: store.language), copies: false)
            }
            if let stamp = profile.firstMessageAt {
                row(store.t("First retained message"), TGProfile.dateText(stamp, language: store.language), copies: false)
            }
            if let key = profile.mutualContactKey { row(store.t("Contactos"), store.t(key), copies: false) }
            if profile.person, let joined = profile.joined {
                row(store.t("Joined Telegram"), joined.text(language: store.language), copies: false)
            }
            if let members = profile.members, members > 0 {
                row(store.t("Members"), members.formatted() + (profile.online > 0 ? " · \(profile.online) " + store.t("Online") : ""),
                    copies: false)
            }
            if profile.admins > 0 { row(store.t("Administrators"), String(profile.admins), copies: false) }
            if profile.person && profile.common > 0 {
                Button {
                    Task { if let found = await model.commonChats() { common = TGCommonChats(chats: found) } }
                } label: {
                    HStack {
                        Label(store.t("Groups in common"), systemImage: "person.3").foregroundStyle(theme.textStyle)
                        Spacer()
                        Text(String(profile.common)).foregroundStyle(theme.secondaryStyle)
                        Image(systemName: "chevron.forward").font(.footnote.weight(.semibold)).foregroundStyle(theme.muted)
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
            }
            ForEach(profile.links, id: \.self) { row(store.t("Link"), $0) }
            if !profile.shareLink.isEmpty && !profile.links.contains(profile.shareLink) { row(store.t("Link"), profile.shareLink) }
            if let channel = profile.personalChannel {
                TGProfileChannel(model: model, channel: channel, post: profile.personalPost, open: go)
            }
            if profile.person && profile.contact {
                Button { model.editor = .note } label: {
                    VStack(alignment: .leading) {
                        Text(profile.note.isEmpty ? "+" : profile.note)
                        Text(store.t("Note (only you can see it)")).font(.footnote).foregroundStyle(theme.secondaryStyle)
                    }
                }
            }
            if let ident = profile.telegramID { row("Telegram ID", String(ident)) }
        }
        .listRowBackground(theme.panel)
    }

    /// A detail: its value over its name, small; a tap copies it.
    private func row(_ label: String, _ value: String, copies: Bool = true) -> some View {
        Button { if copies { tgCopy(store, value) } } label: {
            VStack(alignment: .leading, spacing: 3) {
                Text(value).foregroundStyle(copies ? theme.controlStrong : theme.text).multilineTextAlignment(.leading)
                Text(label).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
            }
            .padding(.vertical, 2)
            .frame(maxWidth: .infinity, alignment: .leading)
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(!copies)
        .accessibilityElement(children: .combine)
        .accessibilityHint(copies ? store.t("Copy") : "")
    }

    @ViewBuilder
    private func lasting(_ profile: TGProfile) -> some View {
        let leaves = profile.community && profile.canLeave && profile.member
        if leaves || profile.person {
            Section {
                if profile.person && profile.contact {
                    Button(role: .destructive) { deleting = true } label: {
                        Label(store.t("Delete contact"), systemImage: "person.crop.circle.badge.minus")
                    }
                    .foregroundStyle(theme.danger)
                    .confirmationDialog(store.t("Delete contact") + ": " + profile.name + "?", isPresented: $deleting,
                                        titleVisibility: .visible) {
                        Button(store.t("Delete contact"), role: .destructive) { Task { await contacts.delete(profile.id) } }
                        Button(store.t("Cancelar"), role: .cancel) {}
                    }
                }
                if leaves {
                    Button(role: .destructive) { leaving = true } label: {
                        Label(store.t("Leave"), systemImage: "rectangle.portrait.and.arrow.right")
                    }
                    .confirmationDialog(store.t("Leave") + ": " + profile.name + "?", isPresented: $leaving, titleVisibility: .visible) {
                        Button(store.t("Confirm"), role: .destructive) { Task { await model.leave() } }
                        Button(store.t("Cancelar"), role: .cancel) {}
                    }
                }
                if profile.person {
                    Button(role: profile.blocked ? nil : .destructive) {
                        if profile.blocked { Task { await model.block(false) } } else { blocking = true }
                    } label: {
                        Label(store.t(profile.blocked ? "Unblock" : "Block"), systemImage: profile.blocked ? "hand.raised.slash" : "hand.raised")
                    }
                    .foregroundStyle(profile.blocked ? theme.controlStrong : theme.danger)
                    .confirmationDialog(store.t("Block") + ": " + profile.name + "?", isPresented: $blocking, titleVisibility: .visible) {
                        Button(store.t("Confirm"), role: .destructive) { Task { await model.block(true) } }
                        Button(store.t("Cancelar"), role: .cancel) {}
                    }
                }
            }
            .listRowBackground(theme.panel)
        }
    }

    static func symbol(_ kind: String) -> String {
        ["photos": "photo.on.rectangle", "files": "doc", "audio": "music.note", "voice": "waveform", "links": "link",
         "gifs": "play.square.stack", "polls": "chart.bar.xaxis"][kind] ?? "square.grid.2x2"
    }
}

/// Shared media in the Moderno design: underlined tabs, a segmented filter of photos and videos,
/// a grid of three thumbnails a row as Telegram's, or a list of files, songs and links.
@available(iOS 17.0, *)
struct TGModernSharedScreen: View {
    @ObservedObject var store: TGStore
    let name: String
    @StateObject private var model: TGSharedModel
    @Environment(\.tgTheme) private var theme
    @Environment(\.openURL) private var openURL
    @Namespace private var underline
    @State private var viewer: TGViewerRequest?

    let openMessage: (Int64, Int64, Int64?) -> Void

    init(store: TGStore, peer: Int64, name: String, kind: String, sections: [String], openMessage: @escaping (Int64, Int64, Int64?) -> Void) {
        self.openMessage = openMessage
        self.store = store
        self.name = name
        _model = StateObject(wrappedValue: TGSharedModel(store: store, peer: peer, kind: kind, sections: sections))
    }

    var body: some View {
        VStack(spacing: 0) {
            tabs
            if model.visual {
                Picker(store.t("Media type"), selection: Binding(get: { model.kind }, set: { kind in Task { await model.select(kind) } })) {
                    ForEach(TGSharedModel.filters, id: \.0) { kind, label in Text(store.t(label)).tag(kind) }
                }
                .pickerStyle(.segmented)
                .padding(.horizontal, 16)
                .padding(.vertical, 8)
            }
            content.frame(maxHeight: .infinity, alignment: .top)
        }
        .background(theme.backdrop.ignoresSafeArea())
        .navigationTitle(store.t("Shared media"))
        .toolbar {
            if model.visual, let chat = store.chats.chat(model.peer), chat.kind != "secret" {
                ToolbarItem(placement: .topBarTrailing) {
                    TGCloudLink(store: store, entry: .calendar, peer: model.peer, compact: true, jump: openMessage)
                }
            }
        }
        .navigationBarTitleDisplayMode(.inline)
        .tgBarBackground(theme)
        .task { if model.items == nil { await model.select(model.kind) } }
        .fullScreenCover(item: $viewer) { request in
            TGViewer(store: store, request: request, modern: true) { tgPresentViewer($viewer, nil) }.environment(\.tgTheme, theme)
        }
    }

    private var tabs: some View {
        let chosen = model.visual ? "photos" : model.kind
        return ScrollViewReader { proxy in
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 18) {
                ForEach(model.choices, id: \.0) { kind, label in
                    let on = kind == model.kind || (kind == "photos" && model.visual)
                    Button {
                        guard !on else { return }
                        TGHaptics.tap()
                        Task { await model.select(kind) }
                    } label: {
                        VStack(spacing: 5) {
                            Text(store.t(label)).font(theme.font(.subheadline, bold: on))
                                .foregroundStyle(on ? theme.titleStyle : theme.secondaryStyle)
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
                    .id(kind)
                }
            }
            .padding(.horizontal, 16)
            .animation(theme.reduceMotion ? nil : theme.spring, value: model.kind)
        }
        .onAppear { proxy.scrollTo(chosen, anchor: .center) }
        .onChange(of: chosen) { _, kind in
            withAnimation(theme.reduceMotion ? nil : theme.spring) { proxy.scrollTo(kind, anchor: .center) }
        }
        }
        .padding(.top, 6)
    }

    private var retryPage: some View {
        Button(store.t("Retry")) { Task { await model.more() } }
            .buttonStyle(TGModernSecondaryButtonStyle())
            .frame(minHeight: 44)
    }

    @ViewBuilder private var content: some View {
        if model.kind == "saved" {
            TGSavedHistory(store: store, peer: model.peer, modern: true) { openMessage($0, $1, nil) }
                .id("\(model.peer)/\(store.revision)")
        } else if let items = model.items {
            if items.isEmpty {
                ContentUnavailableView(store.t("Sin resultados."), systemImage: TGModernProfileScreen.symbol(model.kind))
                    .foregroundStyle(theme.secondaryStyle)
            } else if model.grid {
                ScrollView {
                    LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 2), count: 3), spacing: 2) {
                        ForEach(items) { item in
                            TGSharedCell(store: store, peer: model.peer, message: item, modern: true)
                                .onTapGesture { tgPresentViewer($viewer, model.viewer(item, title: name)) }
                                .accessibilityAddTraits(.isButton)
                                .onAppear { if !model.failed, item.id == items.last?.id { Task { await model.more() } } }
                        }
                    }
                    if model.loading { ProgressView().tint(theme.muted).padding(12) }
                    else if model.failed { retryPage.padding(12) }
                }
            } else {
                List {
                    ForEach(items) { item in
                        row(item)
                            .listRowBackground(theme.panel)
                            .onAppear { if !model.failed, item.id == items.last?.id { Task { await model.more() } } }
                    }
                    if model.loading { ProgressView().tint(theme.muted).frame(maxWidth: .infinity).listRowBackground(Color.clear) }
                    else if model.failed { retryPage.listRowBackground(Color.clear) }
                }
                .listStyle(.insetGrouped)
                .scrollContentBackground(.hidden)
            }
        } else if model.failed {
            // 5.1: as in Clásico, «Retry» when the first page did not arrive (it was a spinner for good).
            ContentUnavailableView {
                Label(store.t("Error"), systemImage: "exclamationmark.triangle")
            } actions: {
                Button(store.t("Retry")) { Task { await model.select(model.kind) } }
                    .buttonStyle(TGModernSecondaryButtonStyle())
            }
            .foregroundStyle(theme.secondaryStyle)
        } else {
            ProgressView().tint(theme.muted).frame(maxWidth: .infinity, maxHeight: .infinity)
                .accessibilityLabel(store.t("Cargando..."))
        }
    }

    private func row(_ item: TGMessage) -> some View {
        let link = model.kind == "links" ? item.firstLink : nil
        return Button {
            if let link { openURL(link.scheme == nil ? URL(string: "https://" + link.absoluteString) ?? link : link) }
            else if item.fileBox { model.open(item) }
        } label: {
            HStack(spacing: 12) {
                Image(systemName: item.voice ? "waveform" : TGModernProfileScreen.symbol(model.kind))
                    .font(.body).foregroundStyle(theme.background)
                    .frame(width: 40, height: 40)
                    .background(theme.modernBadgeStyle, in: RoundedRectangle(cornerRadius: 9, style: .continuous))
                VStack(alignment: .leading, spacing: 2) {
                    Text(link.map { $0.host() ?? $0.absoluteString } ?? item.sharedTitle).font(theme.font(.body, bold: true))
                        .foregroundStyle(theme.textStyle).lineLimit(1)
                    Text(link != nil ? item.sharedTitle : item.sharedDetail).font(theme.font(.subheadline))
                        .foregroundStyle(theme.secondaryStyle).lineLimit(1)
                }
                Spacer(minLength: 0)
                Text(TGChatTime.short(item.date)).font(theme.font(.caption)).foregroundStyle(theme.secondaryStyle)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .disabled(link == nil && !item.fileBox)
        .accessibilityElement(children: .combine)
    }
}
