import PhotosUI
import SwiftUI

enum TGProfileEditor: Hashable, Identifiable {
    case introduction, businessHours, businessLocation, note, birthday, photo(suggest: Bool), removePhoto, appearance, tab(String)
    var id: Self { self }

    var title: String {
        switch self {
        case .introduction: "Business introduction"
        case .businessHours: "Business hours"
        case .businessLocation: "Business location"
        case .note: "Note (only you can see it)"
        case .birthday: "Suggest a birthday"
        case .photo(let suggest): suggest ? "Suggest a photo" : "Set a photo for this contact"
        case .removePhoto: "Remove the photo you set"
        case .appearance: "Apariencia"
        case .tab(let kind): TGCardAppearance.sections.first { $0.0 == kind }?.1 ?? kind
        }
    }
}

private func profileChannel(_ id: Int64, name: String) -> TGChat {
    var chat = TGChat(id: id, name: name)
    chat.kind = "channel"
    return chat
}

@available(iOS 17.0, *)
extension TGProfileModel {
    func visibleSections(_ profile: TGProfile) -> [String] {
        let gated = ["polls": "polls", "posts": "stories", "gifts": "stars_gifts", "links": "links"]
        return profile.card.visible("section").filter { key in
            if key == "saved", profile.secret { return false }
            if key == "similar", profile.kind != "channel" { return false }
            if key == "profile_music", profile.kind != "user" { return false }
            return gated[key].map { store.settings["advanced_features"]?[$0]?.bool != false } ?? true
        }
    }

    func reloadPhoto() async {
        avatarRevision += 1
        await load()
    }

    func loadPreview(channel: Int64, post: Int64) async {
        guard current, let value = try? await api.personalChannelPreview(peer: .number(Double(channel)), id: .number(Double(post))),
              !Task.isCancelled, current, profile?.personalChannel == channel, profile?.personalPost == post,
              value.object != nil else { return }
        profile?.channelPreview = value
    }
}

@available(iOS 17.0, *)
struct TGProfileChannel: View {
    @ObservedObject var model: TGProfileModel
    let channel: Int64
    let post: Int64?
    let open: (TGRoute) -> Void
    var body: some View {
        let store = model.store
        let label = store.t("Personal channel")
        let chat = store.chats.chat(channel) ?? profileChannel(channel, name: label)
        Button(label) { open(.profile(chat)) }
            .task(id: post) { if let post { await model.loadPreview(channel: channel, post: post) } }
        if let post {
            Group {
                if let preview = model.profile?.channelPreview {
                    Button {
                        open(.chat(chat))
                        Task { await store.conversation.jumpWhenOpen(channel, post) }
                    } label: {
                        TGProfilePreviewText(store: store, preview: preview)
                    }
                    .buttonStyle(.borderless)
                }
            }
        }
    }
}

@available(iOS 17.0, *)
private struct TGProfilePreviewText: View {
    private struct Run: Identifiable {
        let id: String.Index
        let text: String
        let emoji: String?
    }
    let store: TGStore
    let preview: JSONValue
    private var text: String {
        let value = preview["text"]?.string ?? ""
        return value.isEmpty ? store.t("Go to message") : value
    }
    private var runs: [Run] {
        let value = text
        var position = value.startIndex
        var parts: [Run] = []
        guard store.settings["ascii_text"]?.bool != true else { return [] }
        for item in preview["emojis"]?.array ?? [] {
            guard let id = item[0]?.string, let alt = item[1]?.string, !alt.isEmpty,
                  let match = value.range(of: alt, range: position..<value.endIndex) else { continue }
            if position < match.lowerBound {
                parts.append(Run(id: position, text: String(value[position..<match.lowerBound]), emoji: nil))
            }
            parts.append(Run(id: match.lowerBound, text: alt, emoji: id))
            position = match.upperBound
        }
        if position < value.endIndex { parts.append(Run(id: position, text: String(value[position...]), emoji: nil)) }
        return parts
    }
    var body: some View {
        let parts = runs
        if !parts.contains(where: { $0.emoji != nil }) { Text(text) }
        else {
            TGFlow(spacing: 0) {
                ForEach(parts) { part in
                    if let id = part.emoji { TGStickerImage(store: store, id: id, emoji: part.text, side: 20) }
                    else { Text(part.text) }
                }
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(text)
        }
    }
}

@available(iOS 17.0, *)
struct TGProfileHeaderAvatar: View {
    @ObservedObject var model: TGProfileModel
    let chat: TGChat
    let band: TGProfileBand
    @Environment(\.tgTheme) private var theme
    var body: some View {
        let profile = model.profile
        let card = profile?.card ?? TGCardAppearance()
        Button { model.viewingPhotos = true } label: {
            ZStack {
                if card.text("accent").isEmpty {
                    let colors = TGChat.palette[chat.paletteIndex]
                    LinearGradient(colors: [Color(hex: colors.0), Color(hex: colors.1)], startPoint: .top, endPoint: .bottom)
                } else { Rectangle().fill(card.style("accent", fallback: theme.strong)) }
                Text(chat.initials).font(.system(size: card.avatar * 0.36, weight: .semibold)).foregroundStyle(.white)
                if (profile?.hasPhoto ?? (chat.photo != nil)), let account = model.account {
                    // 5.1: from the shared picture cache; `AsyncImage` showed the initials again on every visit.
                    TGCachedImage(url: model.api.resource("/avatar", ["peer": String(chat.id), "account_key": account,
                                  "p": (profile?.photoID ?? chat.photo ?? "") + "-" + String(model.avatarRevision)]),
                                  side: card.avatar) { Color.clear }
                }
            }
            .frame(width: card.avatar, height: card.avatar)
            .clipShape(RoundedRectangle(cornerRadius: card.round ? card.avatar / 2 : 0))
        }
        .buttonStyle(.plain)
        .disabled(profile == nil)
        .accessibilityLabel(model.store.t("Profile photo"))
        // Centre on the avatar even when the user has left-aligned the card.
        // The enclosing header clips the pattern without changing the tap target.
        .background {
            if let icon = band.icon {
                TGPeerPattern(store: model.store, icon: icon, color: band.ink ?? theme.strong, profile: true)
                    .frame(width: card.avatar * 4, height: card.avatar * 2.4)
            }
        }
    }
}

@available(iOS 17.0, *)
struct TGProfileTools: ViewModifier {
    @ObservedObject var model: TGProfileModel
    let modern: Bool
    let open: (TGRoute) -> Void
    @Environment(\.tgTheme) private var theme
    func body(content: Content) -> some View {
        content
            .sheet(item: $model.editor) { editor in
                NavigationStack {
                    Group {
                        switch editor {
                        case .appearance: TGEditCardAppearance(model: model)
                        case .introduction: TGBusinessIntro(model: model)
                        case .businessHours: TGBusinessEditor(model: model, location: false)
                        case .businessLocation: TGBusinessEditor(model: model, location: true)
                        case .tab(let kind): TGProfileTab(model: model, kind: kind) { chat in
                            model.editor = nil
                            open(.profile(chat))
                        }
                        default: TGContactEditor(model: model, editor: editor)
                        }
                    }
                    .navigationTitle(model.store.t(editor.title))
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button(model.store.t("Close")) { model.editor = nil }
                        }
                    }
                }
                .font(modern ? theme.font(.body) : theme.ems(1))
                .tint(theme.controlStrong)
            }
            .fullScreenCover(isPresented: $model.viewingPhotos) {
                TGProfileGallery(model: model, modern: modern)
            }
    }
}

@available(iOS 17.0, *)
private struct TGContactEditor: View {
    @ObservedObject var model: TGProfileModel
    let editor: TGProfileEditor
    @State private var note: String
    @State private var birthday = Date()
    @State private var photo: PhotosPickerItem?
    @State private var busy = false
    @Environment(\.dismiss) private var dismiss

    init(model: TGProfileModel, editor: TGProfileEditor) {
        self.model = model
        self.editor = editor
        _note = State(initialValue: model.profile?.note ?? "")
    }

    var body: some View {
        let t = model.store.t
        let photoLabel = t("Foto")
        Form {
            switch editor {
            case .note:
                TextEditor(text: $note).frame(minHeight: 100).accessibilityLabel(t(editor.title))
                    .onChange(of: note) { _, value in if value.utf16.count > 4096 { note = String(decoding: value.utf16.prefix(4096), as: UTF16.self) } }
            case .birthday:
                DatePicker(t("Birthday"), selection: $birthday, in: ...Date(), displayedComponents: .date)
            case .photo(let suggest):
                PhotosPicker(selection: $photo, matching: .images, preferredItemEncoding: .compatible) {
                    Label(photoLabel, systemImage: "photo")
                }
                if photo != nil {
                    Text(t(suggest ? "Suggest this photo to {name}? They decide whether to use it." : "Set this photo for {name}? Only you will see it.")
                        .replacingOccurrences(of: "{name}", with: model.profile?.name ?? ""))
                }
            case .removePhoto: Text(t(editor.title) + "?")
            default: EmptyView()
            }
            if busy { ProgressView() }
            Button(t(submitTitle), role: editor == .removePhoto ? .destructive : nil) { Task { await submit() } }
                .disabled(busy || needsPhoto)
        }
        .interactiveDismissDisabled(busy)
    }

    private var needsPhoto: Bool { if case .photo = editor { return photo == nil }; return false }
    private var submitTitle: String {
        switch editor { case .birthday, .photo(true): "Suggest"; case .removePhoto: "Confirm"; default: "Save" }
    }
    private func submit() async {
        guard !busy, model.current else { return }
        busy = true
        defer { busy = false }
        let api = model.api, peer = model.number
        switch editor {
        case .note:
            guard await model.answer({ try await api.contactNote(peer: peer, text: .string(note)) }) != nil else { return }
            model.profile?.note = note
        case .birthday:
            let date = Calendar(identifier: .gregorian).dateComponents([.year, .month, .day], from: birthday)
            guard let day = date.day, let month = date.month, let year = date.year,
                  await model.answer({ try await api.suggestBirthday(peer: peer, day: .number(Double(day)),
                        month: .number(Double(month)), year: .number(Double(year))) }) != nil else { return }
            model.store.toast = model.store.t("Birthday suggested.")
        case .photo(let suggest):
            guard let photo, let picked = try? await photo.loadTransferable(type: TGPickedFile.self) else {
                model.store.toast = model.store.t("Error"); return
            }
            defer { try? FileManager.default.removeItem(at: picked.url.deletingLastPathComponent()) }
            guard model.current, model.editor == editor else { return }
            let upload: JSONValue
            do { upload = try await api.upload(picked.url, name: picked.url.lastPathComponent) }
            catch { if model.current { model.store.toast = model.store.failureText(error) }; return }
            guard let key = upload["result"]?["key"]?.string else {
                if model.current { model.store.toast = model.store.t("Error") }; return
            }
            guard model.current, model.editor == editor,
                  await model.answer({ try await api.contactPhoto(peer: peer, key: .string(key), suggest: .bool(suggest)) }) != nil else {
                _ = try? await api.discardFiles(keys: [.string(key)]); return
            }
            model.store.toast = model.store.t(suggest ? "Photo suggested." : "Photo saved.")
            if !suggest { await model.reloadPhoto() }
        case .removePhoto:
            guard await model.answer({ try await api.contactPhoto(peer: peer) }) != nil else { return }
            model.store.toast = model.store.t("Photo removed.")
            await model.reloadPhoto()
        default: return
        }
        if model.current, model.editor == editor { dismiss() }
    }
}

/// A profile's own tab (gifts, posts, profile music, similar channels): in Moderno, a sheet with the system's list;
/// in Clásico (phase 5a), under the profile's tab row with TeleGraph's rows, as on Android and the web.
@available(iOS 17.0, *)
struct TGProfileTab: View {
    struct Entry: Identifiable {
        let id = UUID()
        let value: JSONValue
    }
    @ObservedObject var model: TGProfileModel
    let kind: String
    var classic = false
    let open: (TGChat) -> Void
    @State private var rows: [Entry] = []
    @State private var next: JSONValue? = 0
    @State private var loading = false
    @State private var failure: String?
    @Environment(\.tgTheme) private var theme
    var store: TGStore { model.store }

    var body: some View {
        if kind == "profile_music" { TGProfileMusic(model: model, classic: classic) }
        else if classic { inline } else { sheet }
    }

    private var inline: some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.5)) {
            ForEach(rows) { row in content(row.value) }
            if loading {
                Text(store.t("Cargando...")).font(theme.ems(0.9)).foregroundStyle(theme.muted)
            } else if let failure {
                Text(failure).font(theme.ems(0.9)).foregroundStyle(theme.danger)
                TGButton(store.t("Reintentar")) { Task { await load() } }
            } else if rows.isEmpty, next == nil {
                Text(store.t("No results.")).font(theme.ems(0.9)).foregroundStyle(theme.muted)
            }
            if !loading, failure == nil, next != nil { TGButton(store.t("More")) { Task { await load() } } }
        }
        .padding(.horizontal, theme.emLength(0.6))
        .padding(.vertical, theme.emLength(0.4))
        .frame(maxWidth: .infinity, alignment: .leading)
        // 5.1: only the first page by itself: every return to the tab appended the next page unasked.
        .task { if rows.isEmpty { await load() } }
    }

    private var sheet: some View {
        List {
            ForEach(rows) { row in content(row.value) }
            if loading { ProgressView() }
            if let failure { Text(failure) }
            if !loading, next != nil {
                Button(store.t(failure != nil ? "Reintentar" : "More")) { Task { await load() } }
            }
            if rows.isEmpty, !loading, next == nil { Text(store.t("No results.")) }
        }.task { if rows.isEmpty { await load() } }
    }

    @ViewBuilder private func content(_ row: JSONValue) -> some View {
        if classic { classicRow(row) }
        else if kind == "similar", let id = row["id"]?.int {
            let chat = profileChannel(id, name: row["name"]?.string ?? String(id))
            Button { open(chat) } label: {
                HStack { TGModernChatAvatar(store: store, chat: chat, size: 36)
                    VStack(alignment: .leading) { Text(chat.name); Text(store.t(row["member"]?.bool == true ? "Joined" : "Channel")).font(.caption) } }
            }
        } else {
            HStack {
                if kind == "gifts", let sticker = row["sticker"]?.string {
                    TGStickerImage(store: store, id: sticker, emoji: "🎁", side: 32, api: model.api)
                }
                VStack(alignment: .leading) {
                    Text(label(row))
                    if let stamp = row["date"]?.int { Text(TGProfile.dateText(stamp, language: store.language)).font(.caption) }
                }
                if let seconds = row["duration"]?.int, seconds > 0 {
                    Spacer()
                    Text(String(format: "%lld:%02lld", seconds / 60, seconds % 60))
                }
            }
        }
    }

    /// Clásico's row: TeleGraph's avatar, text and muted second line (Android's TGProfileTab).
    @ViewBuilder private func classicRow(_ row: JSONValue) -> some View {
        if kind == "similar", let id = row["id"]?.int {
            let chat = profileChannel(id, name: row["name"]?.string ?? String(id))
            Button { open(chat) } label: {
                HStack(spacing: theme.emLength(0.6)) {
                    TGChatAvatar(store: store, chat: chat, size: 40)
                    VStack(alignment: .leading) {
                        Text(chat.name).font(theme.ems(1)).foregroundStyle(theme.textStyle)
                        Text(store.t(row["member"]?.bool == true ? "Joined" : "Channel")).font(theme.ems(0.84)).foregroundStyle(theme.muted)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
        } else {
            HStack(spacing: theme.emLength(0.4)) {
                if kind == "gifts", let sticker = row["sticker"]?.string {
                    TGStickerImage(store: store, id: sticker, emoji: "🎁", side: 40, api: model.api)
                }
                VStack(alignment: .leading) {
                    Text(label(row)).font(theme.ems(1)).foregroundStyle(theme.textStyle)
                    if let stamp = row["date"]?.int {
                        Text(TGProfile.dateText(stamp, language: store.language)).font(theme.ems(0.84)).foregroundStyle(theme.muted)
                    }
                }
                if let seconds = row["duration"]?.int, seconds > 0 {
                    Spacer()
                    Text(String(format: "%lld:%02lld", seconds / 60, seconds % 60)).font(theme.ems(0.9)).foregroundStyle(theme.muted)
                }
            }
        }
    }

    private func label(_ row: JSONValue) -> String {
        if kind == "gifts" {
            var pieces = [row["title"]?.string.flatMap { $0.isEmpty ? nil : $0 } ?? store.t("Gift")]
            if let from = row["from"]?.string, !from.isEmpty { pieces.append(from) }
            if let stars = row["stars"]?.int, stars > 0 { pieces.append("★ " + String(stars)) }
            return pieces.joined(separator: " · ")
        }
        if kind == "profile_music" {
            let parts = [row["performer"]?.string, row["title"]?.string].compactMap { $0 }.filter { !$0.isEmpty }
            return "♪ " + (parts.isEmpty ? store.t("Audio") : parts.joined(separator: " – "))
        }
        return (row["kind"]?.string == "video" ? "▶ " : "▣ ") + (row["caption"]?.string.flatMap { $0.isEmpty ? nil : $0 } ?? store.t("Story"))
    }

    private func load() async {
        guard let cursor = next, !loading, model.current else { return }
        loading = true
        failure = nil
        defer { loading = false }
        do {
            let result = try await model.api.profileTab(peer: model.number, kind: .string(kind), offset: cursor)
            guard model.current, !Task.isCancelled else { return }
            rows.append(contentsOf: (result["items"]?.array ?? []).map(Entry.init))
            let token = result["next"]
            next = token == cursor || token == .null ? nil : token
        } catch { if model.current { failure = store.failureText(error) } }
    }
}

@available(iOS 17.0, *)
private struct TGProfileGallery: View {
    private struct Photo: Identifiable {
        let id: String
        let offset: Int64
        let video: Bool
        let current: Bool
    }
    @ObservedObject var model: TGProfileModel
    let modern: Bool
    @Environment(\.dismiss) private var dismiss
    @State private var photos: [Photo] = []
    @State private var selected = ""
    @State private var next: Int64? = 0
    @State private var loading = false
    @State private var exporting = false
    @State private var failure: String?
    @State private var zoomed = false
    @State private var bars = true
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    var store: TGStore { model.store }

    // 5.1: the bars float over the photo and fade, as in Telegram; laid out above and below it, hiding them made
    // the photo jump to a new size under the finger.
    var body: some View {
        pages
            .overlay(alignment: .top) { topBar }
            .overlay(alignment: .bottom) { bottomBar }
            .animation(reduceMotion ? nil : .easeInOut(duration: 0.2), value: bars)
            .foregroundStyle(.white).tint(.white).background(.black)
            .task { await load() }
            .onChange(of: selected) { _, value in
                zoomed = false
                if photos.last?.id == value, next != nil, failure == nil { Task { await load() } }
            }
    }

    private var pages: some View {
        ZStack {
            Color.black.ignoresSafeArea()
            if photos.isEmpty {
                VStack {
                    if loading || next == 0 && failure == nil { ProgressView() }
                    else if failure == nil { Text(store.t("No photo.")) }
                }
            } else {
                TabView(selection: $selected) {
                    ForEach(photos) { item in
                        Group {
                            if item.video {
                                TGViewerVideo(store: store, url: url(item, thumb: false), poster: url(item, thumb: true),
                                              active: selected == item.id, loop: true, modern: modern,
                                              chrome: bars, inset: 64, external: nil) { bars.toggle() }
                            } else {
                                TGViewerPhoto(store: store, thumb: url(item, thumb: true), full: url(item, thumb: false),
                                              zoomed: $zoomed, modern: modern) { bars.toggle() }
                            }
                        }.tag(item.id)
                    }
                }.tabViewStyle(.page(indexDisplayMode: .never))
                .ignoresSafeArea()
            }
        }
    }

    @ViewBuilder private var topBar: some View {
        if bars {
            HStack {
                Button(store.t("Close")) { dismiss() }
                Spacer()
                Text(model.profile?.name ?? store.t("Profile photo")).lineLimit(1)
                Spacer()
                if let item = photos.first(where: { $0.id == selected }) {
                    Menu {
                        Button(store.t("Guardar en archivos")) { Task { await export(item, "save") } }
                        Button(store.t("Guardar en galería")) { Task { await export(item, "save_gallery") } }
                        Button(store.t("Compartir")) { Task { await export(item, "share") } }
                    } label: { Image(systemName: "square.and.arrow.up").accessibilityLabel(store.t("Compartir")) }
                    .disabled(exporting)
                }
            }
            .padding()
            .background(LinearGradient(colors: [.black.opacity(0.55), .clear], startPoint: .top, endPoint: .bottom)
                .ignoresSafeArea())
            .transition(.opacity)
        }
    }

    private var bottomBar: some View {
        VStack {
            if bars, let i = photos.firstIndex(where: { $0.id == selected }) {
                pager(at: i).padding().transition(.opacity)
            }
            if let failure { Text(failure); Button(store.t("Reintentar")) { Task { await load() } } }
        }
        .frame(maxWidth: .infinity)
        .background(LinearGradient(colors: [.clear, .black.opacity(0.55)], startPoint: .top, endPoint: .bottom)
            .ignoresSafeArea()
            .opacity(bars || failure != nil ? 1 : 0))
    }

    /// The «‹ 2 / 5 ›» bar under the photo; on its own so the body stays quick to type-check.
    private func pager(at index: Int) -> some View {
        let last = index + 1 == photos.count
        return HStack {
            Button { if index > 0 { selected = photos[index - 1].id } } label: { Image(systemName: "chevron.left") }
                .accessibilityLabel(store.t("Previous page")).disabled(index == 0)
            Text("\(index + 1) / \(photos.count)")
            Button { Task { await showPhoto(after: index) } } label: { Image(systemName: "chevron.right") }
                .accessibilityLabel(store.t("Next page")).disabled(last && (next == nil || loading))
        }
    }

    private func showPhoto(after index: Int) async {
        if index + 1 == photos.count { await load() }
        if photos.indices.contains(index + 1) { selected = photos[index + 1].id }
    }

    private func load() async {
        guard model.current, let owner = model.account, let offset = next, !loading else { return }
        loading = true
        failure = nil
        defer { loading = false }
        do {
            if store.connection == "offline" { next = nil }
            else {
                let page = try await model.api.profilePhotos(peer: model.number, account: .string(owner), offset: .number(Double(offset)))
                guard model.current, !Task.isCancelled else { return }
                var seen = Set(photos.map(\.id))
                for row in page["items"]?.array ?? [] {
                    if let id = row["id"]?.string, seen.insert(id).inserted {
                        photos.append(Photo(id: id, offset: row["offset"]?.int ?? offset, video: row["kind"]?.string == "video", current: false))
                    }
                }
                next = page["next"]?.int.flatMap { $0 > offset ? $0 : nil }
            }
        } catch { if model.current { failure = store.failureText(error) } }
        guard model.current, !Task.isCancelled, offset == 0 else { return }
        if let profile = model.profile, profile.hasPhoto {
            let id = profile.photoID ?? "current"
            if !photos.contains(where: { $0.id == id }), profile.photoID != nil || photos.isEmpty {
                photos.insert(Photo(id: id, offset: 0, video: false, current: true), at: 0)
            }
        }
        if selected.isEmpty { selected = photos.first?.id ?? "" }
    }

    private func url(_ item: Photo, thumb: Bool) -> URL {
        let owner = model.account ?? ""
        if item.current {
            return model.api.resource("/avatar", ["peer": String(model.peer), "account_key": owner,
                "big": thumb ? "0" : "1", "p": item.id + "-" + String(model.avatarRevision)])
        }
        return model.api.resource("/profile-photo", ["peer": String(model.peer), "account": owner, "photo": item.id,
                                       "offset": String(item.offset), "thumb": thumb ? "1" : "0"])
    }

    private func export(_ item: Photo, _ action: String) async {
        guard !exporting, let owner = model.account else { return }
        exporting = true
        defer { exporting = false }
        let result = await model.answer {
            try await model.api.openProfilePhoto(peer: model.number, account: .string(owner), action: .string(action),
                                                    photo: item.current ? nil : .string(item.id), offset: .number(Double(item.offset)))
        }
        if let result, result["opened"]?.bool != true { store.toast = store.t("Could not open the file.") }
    }
}

/// Shared section order and availability. Media and the four paged tabs open their own view.
@available(iOS 17.0, *)
struct TGProfileSections: View {
    /// The profile's own tabs: in Clásico they open under the row; in Moderno, in a sheet.
    static let tabs: Set<String> = ["gifts", "posts", "profile_music", "similar"]
    @ObservedObject var model: TGProfileModel
    let profile: TGProfile
    @Binding var section: String
    var classic = false
    let shared: (String) -> Void
    @Environment(\.tgTheme) private var theme
    var body: some View {
        let sections = model.visibleSections(profile)
        let names = Dictionary(uniqueKeysWithValues: TGCardAppearance.sections)
        let current = sections.contains(section) ? section : "settings"
        if classic { row(sections, names: names, current: current) } else { menu(sections, names: names, current: current) }
    }

    /// Phase 5a: Clásico's `.tabs`, as Android's and the web's: the chosen one framed in the text colour and bold.
    private func row(_ sections: [String], names: [String: String], current: String) -> some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: theme.emLength(0.2)) {
                    ForEach(sections, id: \.self) { key in
                        let selected = key == current
                        Button {
                            if key == "settings" || key == "info" || Self.tabs.contains(key) { section = key } else { shared(key) }
                        } label: {
                            Text(model.store.t(names[key] ?? key)).font(theme.ems(1, bold: selected))
                                .foregroundStyle(selected ? theme.strong : theme.muted)
                                .tgReservingWidth(of: Text(model.store.t(names[key] ?? key)).font(theme.ems(1, bold: true)))
                                .padding(.horizontal, theme.emLength(0.6))
                                .padding(.vertical, theme.emLength(0.25))
                                .overlay(theme.buttonShape.stroke(selected ? theme.text : .clear, lineWidth: 1))
                                .frame(minHeight: 44)
                                .contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        .accessibilityAddTraits(selected ? .isSelected : [])
                        .id(key)
                    }
                }
                .padding(.horizontal, theme.emLength(0.5))
            }
            .onAppear { proxy.scrollTo(current, anchor: .center) }
            .onChange(of: current) { _, key in
                withAnimation(theme.reduceMotion ? nil : .easeOut(duration: 0.2)) { proxy.scrollTo(key, anchor: .center) }
            }
        }
        .tgSeparator(theme, style: "solid", color: theme.line)
    }

    private func menu(_ sections: [String], names: [String: String], current: String) -> some View {
        Menu {
            ForEach(sections, id: \.self) { key in
                Button {
                    switch key {
                    case "settings", "info": section = key
                    case _ where Self.tabs.contains(key): model.editor = .tab(key)
                    default: shared(key)
                    }
                } label: {
                    if key == current { Label(model.store.t(names[key] ?? key), systemImage: "checkmark") }
                    else { Text(model.store.t(names[key] ?? key)) }
                }
            }
        } label: {
            Label(model.store.t(names[current] ?? current), systemImage: "chevron.up.chevron.down")
                .frame(maxWidth: .infinity, alignment: .leading)
                .contentShape(Rectangle())
        }
    }
}

@available(iOS 17.0, *)
struct TGProfileContactControls: View {
    @ObservedObject var model: TGProfileModel
    let profile: TGProfile
    let modern: Bool
    var body: some View {
        if profile.person {
            if profile.contact && profile.birthday.isEmpty { action(.birthday, "birthday.cake") }
            if !profile.hasPhoto { action(.photo(suggest: true), "photo") }
            action(.photo(suggest: false), "person.crop.square")
            if profile.personalPhoto { action(.removePhoto, "trash") }
        }
    }

    @ViewBuilder private func action(_ editor: TGProfileEditor, _ symbol: String) -> some View {
        if modern {
            Button { model.editor = editor } label: { Label(model.store.t(editor.title), systemImage: symbol) }
        } else { TGSheetItem(model.store.t(editor.title)) { model.editor = editor } }
    }
}
