// 4.1 point 15: your account as Telegram's «Edit profile» (name, bio and who sees it, birthday and who sees it,
// number, username, profile colour, personal channel, chat automation, «Add another account») and its
// «Change photo»: a picture from the library or the camera, «Use an emoji» or «Remove photo».
// The core's AccountEditor answers each call with the whole screen again (account_details).
import PhotosUI
import SwiftUI

/// What «Edit profile» shows and changes; each change goes to Telegram at once, except the name, bio and
/// username, which its ✓ saves together, as in Telegram.
@available(iOS 17.0, *)
@MainActor
final class TGAccountEditModel: ObservableObject {
    let store: TGStore
    private let owner: String?
    @Published private(set) var details: JSONValue?
    @Published var first = ""
    @Published var last = ""
    @Published var about = ""
    @Published var username = ""
    @Published private(set) var busy = false
    @Published private(set) var channels: [JSONValue]?
    /// 5.1: the channels could not be read: the menu offers «Retry» instead of «Cargando...» for good.
    @Published private(set) var channelsFailed = false
    /// 5.1: why the screen could not be loaded. Before, a failure left the form disabled under a spinner for good.
    @Published private(set) var failed: String?
    /// Telegram's profile colours (premium_settings), to draw the one in use.
    @Published private(set) var palettes: JSONValue?
    /// Bumped when the photo changes, so /account-avatar is read again.
    @Published private(set) var photoVersion = 0

    init(store: TGStore) {
        self.store = store
        owner = store.account
    }

    private var api: TGClient { store.client }
    private var account: JSONValue { owner.map { .string($0) } ?? .null }
    /// The account this screen was opened for is still the one in use.
    var current: Bool { store.account == owner }

    func text(_ key: String) -> String { details?[key]?.string ?? "" }

    var edited: Bool {
        details != nil && (first, last, about, username) != (text("first"), text("last"), text("about"), text("username"))
    }

    private func adopt(_ value: JSONValue?) {
        guard let value, value.object != nil, current else { return }
        let keep = details != nil && edited
        details = value
        if !keep { (first, last, about, username) = (text("first"), text("last"), text("about"), text("username")) }
    }

    /// One call; its error as Telegram gives it, nil when it failed or the account changed meanwhile.
    @discardableResult
    private func run(_ work: () async throws -> JSONValue) async -> JSONValue? {
        guard current else { return nil }
        busy = true
        defer { busy = false }
        do {
            let value = try await work()
            guard current else { return nil }
            adopt(value)
            return value
        } catch {
            // 5.1: nothing for a cancelled request (the screen closed); it said «Error».
            if current, let message = store.failureText(error) { store.toast = message }
            return nil
        }
    }

    func load() async {
        guard current else { return }
        failed = nil
        busy = true
        do {
            let value = try await api.accountDetails(account: account)
            busy = false
            guard current else { return }
            adopt(value)
            if details == nil { failed = store.t("Error") }
        } catch {
            busy = false
            guard current, !(error is CancellationError) else { return }
            let message = store.failureText(error) ?? store.t("Error")
            // With the screen shown a reload that fails only says so; without it, the screen does.
            if details == nil { failed = message } else { store.toast = message }
        }
        if palettes == nil, let value = try? await api.premiumSettings(), current { palettes = value }
    }

    /// The colours of a palette entry (name_colors or profile_colors) by its id.
    func palette(_ list: String, _ id: Int) -> [String] {
        palettes?[list]?.array?.first { $0["id"]?.int.map(Int.init) == id }?["colors"]?.array?.compactMap(\.string) ?? []
    }

    /// The ✓: name, bio and username together.
    func save() async -> Bool {
        guard edited else { return true }
        let saved = await run {
            try await api.saveAccount(first: .string(first), last: .string(last), about: .string(about),
                                      username: .string(username), account: account)
        }
        if saved != nil { store.toast = store.t("Saved."); TGHaptics.success() }
        return saved != nil
    }

    func setBirthday(_ date: Date?, year: Bool) async {
        if let date {
            let parts = Calendar(identifier: .gregorian).dateComponents([.year, .month, .day], from: date)
            await run {
                try await api.setBirthday(day: parts.day.map { .number(Double($0)) }, month: parts.month.map { .number(Double($0)) },
                                          year: year ? parts.year.map { .number(Double($0)) } : nil, account: account)
            }
        } else {
            await run { try await api.setBirthday(account: account) }
        }
    }

    func privacy(_ field: String, _ base: String) async {
        await run { try await api.setProfilePrivacy(field: .string(field), base: .string(base), account: account) }
    }

    func loadChannels() async {
        guard channels == nil, current else { return }
        channelsFailed = false
        do {
            let list = try await api.myChannels(account: account)
            guard current else { return }
            channels = list.array ?? []
        } catch {
            if current, !(error is CancellationError) { channelsFailed = true }
        }
    }

    func setChannel(_ id: String?) async {
        await run { try await api.setPersonalChannel(peer: id.map { .string($0) }, account: account) }
    }

    func setAutomation(_ bot: String?) async -> Bool {
        await run { try await api.setAutomation(username: bot.map { .string($0) }, account: account) } != nil
    }

    /// A picture from the library or the camera: uploaded to the core, then your photo.
    func setPhoto(_ file: URL) async {
        defer { try? FileManager.default.removeItem(at: file.deletingLastPathComponent()) }
        guard current else { return }
        let answer: JSONValue
        do { answer = try await store.client.upload(file, name: file.lastPathComponent.isEmpty ? "photo.jpg" : file.lastPathComponent) }
        catch { if let message = store.failureText(error) { store.toast = message }; return }
        guard let key = answer["result"]?["key"]?.string else { store.toast = store.t("Error"); return }
        if await run({ try await api.setMyPhoto(key: .string(key), account: account) }) == nil {
            _ = try? await api.discardFiles(keys: [.string(key)])
        } else {
            photoVersion += 1
        }
    }

    func setEmojiPhoto(_ emoji: String, _ background: [String], sticker: Bool = false) async -> Bool {
        let done = await run {
            try await api.setEmojiPhoto(emoji: .string(emoji), background: .array(background.map { .string($0) }),
                                        sticker: sticker ? .bool(true) : nil, account: account)
        } != nil
        if done { photoVersion += 1 }
        return done
    }

    func deletePhoto() async {
        if await run({ try await api.deleteMyPhoto(account: account) }) != nil { photoVersion += 1 }
    }

    /// «Who can see»: Everyone, Contacts only or Nobody (and whether it has exceptions).
    func base(_ field: String) -> (base: String, exceptions: Bool)? {
        guard let rule = details?["privacy"]?[field], let base = rule["base"]?.string else { return nil }
        return (base, rule["exceptions"]?.bool ?? false)
    }

    var birthday: Date? {
        guard let value = details?["birthday"], let day = value["day"]?.int, let month = value["month"]?.int else { return nil }
        var parts = DateComponents(year: value["year"]?.int.map { Int($0) } ?? 2000, month: Int(month), day: Int(day))
        parts.calendar = Calendar(identifier: .gregorian)
        return parts.date
    }

    var birthdayHasYear: Bool { details?["birthday"]?["year"]?.int != nil }
}

/// The privacy choices of a field, as Telegram's «Who can see my bio / birthday».
private let tgProfilePrivacyBases = ["Everyone", "Contacts only", "Nobody"]

/// «Edit profile», as Telegram on iOS: the photo and «Change photo», then each section with its note.
@available(iOS 17.0, *)
struct TGAccountEditScreen: View {
    @StateObject private var model: TGAccountEditModel
    let modern: Bool
    /// «Add another account».
    let addAccount: () -> Void
    @Environment(\.dismiss) private var dismiss
    @Environment(\.tgTheme) private var theme
    @State private var picked: PhotosPickerItem?
    @State private var choosingPicture = false
    @State private var camera = false
    @State private var emoji = false
    @State private var removing = false
    @State private var birthday = false
    @State private var automation = false
    /// «Profile color»: Telegram Premium's «Profile / Name» screen (point 16), over this one.
    @State private var styling = false

    init(store: TGStore, modern: Bool, addAccount: @escaping () -> Void) {
        _model = StateObject(wrappedValue: TGAccountEditModel(store: store))
        self.modern = modern
        self.addAccount = addAccount
    }

    private var store: TGStore { model.store }
    private func t(_ key: String) -> String { store.t(key) }
    /// The sections' notes: «Moderno»'s secondary colour, the system's in «Clásico».
    private var note: Color { modern ? theme.secondary : Color.secondary }

    var body: some View {
        NavigationStack {
            Form {
                header
                Section {
                    TextField(t("First name"), text: $model.first).textContentType(.givenName)
                    TextField(t("Last name"), text: $model.last).textContentType(.familyName)
                } footer: { Text(t("Enter your name and add an optional profile photo.")).foregroundStyle(note) }
                .tgAccountFormRows(modern: modern, theme: theme)
                Section {
                    TextField(t("Bio"), text: $model.about, axis: .vertical).lineLimit(1...6)
                        .onChange(of: model.about) { _, value in if value.count > 140 { model.about = String(value.prefix(140)) } }
                } footer: { privacyNote("about", "Bio") }
                .tgAccountFormRows(modern: modern, theme: theme)
                Section {
                    Button { birthday = true } label: {
                        row("birthday.cake.fill", .blue, t("Birthday"), value: birthdayText)
                    }
                } footer: { privacyNote("birthday", "Birthday") }
                .tgAccountFormRows(modern: modern, theme: theme)
                Section {
                    row("phone.fill", .green, t("Number"), value: phoneText)
                    NavigationLink {
                        TGAccountUsernameForm(model: model)
                    } label: {
                        row("at", .indigo, t("Username"), value: model.username.isEmpty ? "" : "@" + model.username)
                    }
                    Button { styling = true } label: {
                        HStack {
                            row("paintbrush.pointed.fill", .cyan, t("Profile color"), value: "")
                            styleSwatch
                        }
                    }
                    channelRow
                    TGAddProfileMusic(store: store) {}
                    Button { automation = true } label: {
                        row("wand.and.stars", .purple, t("Chat automation"),
                            value: model.details?["automation"]?["name"]?.string.flatMap { $0.isEmpty ? nil : $0 } ?? t("Off"))
                    }
                } footer: { Text(t("Add a bot to reply to messages on your behalf.")).foregroundStyle(note) }
                .tgAccountFormRows(modern: modern, theme: theme)
                Section {
                    Button(t("Add another account")) { dismiss(); addAccount() }.frame(maxWidth: .infinity)
                }
                .tgAccountFormRows(modern: modern, theme: theme)
            }
            .tgAccountFormLook(modern: modern, theme: theme)
            .disabled(model.details == nil)
            .overlay {
                if model.details == nil {
                    if let failed = model.failed {
                        // 5.1: why it failed and «Retry», not a spinner for good.
                        VStack(spacing: 12) {
                            Text(failed).multilineTextAlignment(.center)
                                .foregroundStyle(modern ? theme.secondary : theme.muted)
                            Button(t("Retry")) { Task { await model.load() } }
                                .buttonStyle(.bordered).tint(modern ? theme.controlStrong : theme.strong)
                        }
                        .padding(24)
                    } else {
                        ProgressView()
                    }
                }
            }
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button { dismiss() } label: { Image(systemName: "xmark") }.accessibilityLabel(t("Cancelar"))
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button {
                        Task { if await model.save() { dismiss() } }
                    } label: { Image(systemName: "checkmark") }
                    .accessibilityLabel(t("Guardar"))
                    .disabled(model.busy || model.first.trimmingCharacters(in: .whitespaces).isEmpty)
                }
            }
        }
        .task { await model.load() }
        .interactiveDismissDisabled(model.edited)
        .photosPicker(isPresented: $choosingPicture, selection: $picked, matching: .images, preferredItemEncoding: .compatible)
        .onChange(of: picked) { _, item in
            guard let item else { return }
            picked = nil
            Task {
                guard let file = try? await item.loadTransferable(type: TGPickedFile.self) else { store.toast = t("Error"); return }
                await model.setPhoto(file.url)
            }
        }
        .fullScreenCover(isPresented: $camera) {
            TGCameraPicker { url in
                camera = false
                if let url { Task { await model.setPhoto(url) } }
            }
            .ignoresSafeArea()
        }
        .sheet(isPresented: $emoji) { TGEmojiPhotoBuilder(model: model, modern: modern) }
        .sheet(isPresented: $birthday) { TGAccountBirthdayForm(model: model).presentationDetents([.medium]) }
        .sheet(isPresented: $automation) { TGAccountAutomationForm(model: model) }
        .sheet(isPresented: $styling, onDismiss: { Task { await model.load() } }) {
            TGProfileStyleScreen(store: store, modern: modern, field: "profile_color")
        }
        .confirmationDialog(t("Remove photo"), isPresented: $removing, titleVisibility: .visible) {
            Button(t("Remove photo"), role: .destructive) { Task { await model.deletePhoto() } }
        }
    }

    // MARK: the photo

    private var header: some View {
        Section {
            VStack(spacing: 12) {
                TGAccountPortrait(store: store, version: model.photoVersion, side: 96)
                Menu {
                    Button { choosingPicture = true } label: { Label(t("Choose photo"), systemImage: "photo.on.rectangle") }
                    if UIImagePickerController.isSourceTypeAvailable(.camera) {
                        Button { camera = true } label: { Label(t("Take photo"), systemImage: "camera") }
                    }
                    Button { emoji = true } label: { Label(t("Use an emoji"), systemImage: "face.smiling") }
                    if model.details?["photo"]?.bool == true {
                        Button(role: .destructive) { removing = true } label: { Label(t("Remove photo"), systemImage: "trash") }
                    }
                } label: {
                    Text(t("Change photo")).font(modern ? .body : theme.ems(1))
                }
            }
            .frame(maxWidth: .infinity)
            .listRowBackground(Color.clear)
        }
    }

    // MARK: rows

    private func row(_ symbol: String, _ tint: Color, _ title: String, value: String) -> some View {
        HStack(spacing: 12) {
            if modern {
                Image(systemName: symbol).font(.system(size: 15, weight: .semibold)).foregroundStyle(.white)
                    .frame(width: 29, height: 29).background(tint.gradient, in: RoundedRectangle(cornerRadius: 7))
            }
            Text(title).foregroundStyle(theme.textStyle).lineLimit(1).layoutPriority(1)
            Spacer(minLength: 8)
            if !value.isEmpty {
                Text(value).foregroundStyle(modern ? theme.secondary : theme.muted).lineLimit(1)
            }
        }
        .contentShape(Rectangle())
    }

    private var styleSwatch: some View {
        let style = model.details?["profile_style"]
        let id = style?["color"]?.int
        let colors = style?["colors"]?.array?.compactMap(\.string)
            ?? id.map { model.palette("profile_colors", Int($0)) } ?? []
        return TGSwatch(colors: colors, side: 26, chosen: false, round: modern)
    }

    @ViewBuilder private var channelRow: some View {
        let channel = model.details?["personal_channel"]
        Menu {
            if let list = model.channels {
                ForEach(Array(list.enumerated()), id: \.offset) { _, item in
                    Button(item["name"]?.string ?? "") { Task { await model.setChannel(item["id"]?.string) } }
                }
                if list.isEmpty { Text(t("You have no public channels")) }
                if channel != nil && channel != .null {
                    Button(t("Remove"), role: .destructive) { Task { await model.setChannel(nil) } }
                }
            } else if model.channelsFailed {
                // 5.1: a failed read showed «Cargando...» for good.
                Button(t("Retry")) { Task { await model.loadChannels() } }
            } else {
                Text(t("Cargando..."))
            }
        } label: {
            row("megaphone.fill", .orange, t("Personal channel"),
                value: channel?["name"]?.string.flatMap { $0.isEmpty ? nil : $0 } ?? t("Add"))
        }
        .task { await model.loadChannels() }
    }

    private var birthdayText: String {
        guard let date = model.birthday else { return t("Add") }
        let style = Date.FormatStyle(date: .abbreviated, time: .omitted)
        return model.birthdayHasYear ? date.formatted(style) : date.formatted(.dateTime.day().month(.abbreviated))
    }

    private var phoneText: String {
        let phone = model.text("phone")
        return phone.isEmpty ? "" : "+" + phone
    }

    /// «Everyone can see your bio. Change ›», with the three choices behind «Change».
    private func privacyNote(_ field: String, _ subject: String) -> some View {
        let current = model.base(field)
        // Whole sentences: in many languages «your» changes with what it is about.
        let bio = subject == "Bio"
        let who = switch current?.base {
        case "Contacts only": t(bio ? "Only your contacts can see your bio." : "Only your contacts can see your birthday.")
        case "Nobody": t(bio ? "Nobody can see your bio." : "Nobody can see your birthday.")
        default: t(bio ? "Everyone can see your bio." : "Everyone can see your birthday.")
        }
        return HStack(spacing: 4) {
            Text(who + (current?.exceptions == true ? " " + t("(with exceptions)") : "")).foregroundStyle(note)
            Menu {
                ForEach(tgProfilePrivacyBases, id: \.self) { base in
                    Button {
                        Task { await model.privacy(field, base) }
                    } label: {
                        if current?.base == base { Label(t(base), systemImage: "checkmark") } else { Text(t(base)) }
                    }
                }
            } label: {
                Text(t("Change") + " ›").font(.footnote).foregroundStyle(modern ? theme.controlStrong : theme.strong)
            }
            .disabled(current == nil)
        }
        .font(.footnote)
    }
}

/// The account's photo from /account-avatar, over a neutral circle while it loads or when there is none.
/// 5.1: through the app's picture cache. It was an AsyncImage rebuilt for each version: nothing was kept, so every
/// time it showed (and after each change of photo) it blinked to the silhouette before the picture came back.
/// Now a picture read before shows at once, and a new version replaces the old one only once it has loaded.
@available(iOS 17.0, *)
struct TGAccountPortrait: View {
    @ObservedObject var store: TGStore
    let version: Int
    let side: CGFloat
    @State private var shown: (account: String?, image: UIImage)?
    @Environment(\.displayScale) private var scale

    var body: some View {
        let account = store.account
        let url = store.client.resource("/account-avatar", ["account": account ?? "", "v": String(version)])
        Group {
            if let image = TGPictureCache.cached(url, side: side, scale: scale) ?? (shown?.account == account ? shown?.image : nil) {
                Image(uiImage: image).resizable().scaledToFill()
            } else {
                Image(systemName: "person.fill").resizable().scaledToFit().padding(side * 0.24)
                    .foregroundStyle(.white).background(Color.gray.gradient)
            }
        }
        .frame(width: side, height: side)
        .clipShape(Circle())
        .task(id: TGPictureCache.Request(url: url, side: side, scale: scale)) {
            let image = await TGPictureCache.load(url, side: side, scale: scale)
            // nil: there is no photo (it was removed), or it could not be read: the silhouette.
            if !Task.isCancelled, store.account == account { shown = image.map { (account, $0) } }
        }
        .accessibilityHidden(true)
    }
}

/// Clásico's colours and font on the system's form; Moderno's colours (the user's own) on it in «Moderno».
@available(iOS 17.0, *)
extension View {
    /// 5.1: a section's rows on «Moderno»'s panel colour (a form's own colour otherwise).
    func tgAccountFormRows(modern: Bool, theme: TGTheme) -> some View {
        listRowBackground(modern ? theme.panel : nil)
    }

    @ViewBuilder func tgAccountFormLook(modern: Bool, theme: TGTheme) -> some View {
        if modern {
            // 5.1: the form was left as the system draws it, ignoring the colours chosen for «Moderno».
            self.scrollContentBackground(.hidden).background(theme.backdrop.ignoresSafeArea())
                .foregroundStyle(theme.textStyle).tint(theme.controlStrong)
        } else {
            self.scrollContentBackground(.hidden).background(theme.backgroundStyle).font(theme.ems(1)).tint(theme.strong)
        }
    }
}

/// «Username»: the field with Telegram's rule, saved with the screen's ✓.
@available(iOS 17.0, *)
private struct TGAccountUsernameForm: View {
    @ObservedObject var model: TGAccountEditModel

    var body: some View {
        Form {
            Section {
                TextField(model.store.t("Username"), text: $model.username)
                    .textInputAutocapitalization(.never).autocorrectionDisabled()
                    .onChange(of: model.username) { _, value in
                        let clean = String(value.trimmingCharacters(in: .whitespaces).drop(while: { $0 == "@" }).prefix(32))
                        if clean != value { model.username = clean }
                    }
            } footer: {
                Text(model.store.t("You can choose a username on Telegram. People will be able to find you by it and contact you without knowing your phone number. You can use a–z, 0–9 and underscores; minimum length is 5 characters."))
            }
        }
        .navigationTitle(model.store.t("Username"))
    }
}

/// «Birthday»: the date (with or without the year), «Remove birthday».
@available(iOS 17.0, *)
private struct TGAccountBirthdayForm: View {
    @ObservedObject var model: TGAccountEditModel
    @Environment(\.dismiss) private var dismiss
    @State private var date: Date
    @State private var year: Bool

    init(model: TGAccountEditModel) {
        self.model = model
        _date = State(initialValue: model.birthday ?? Calendar.current.date(byAdding: .year, value: -20, to: Date()) ?? Date())
        _year = State(initialValue: model.birthday == nil || model.birthdayHasYear)
    }

    var body: some View {
        let t = model.store.t
        NavigationStack {
            Form {
                DatePicker(t("Birthday"), selection: $date, in: ...Date(), displayedComponents: .date).datePickerStyle(.wheel)
                Toggle(t("Show the year"), isOn: $year)
                if model.birthday != nil {
                    Button(t("Remove birthday"), role: .destructive) {
                        Task { await model.setBirthday(nil, year: false); dismiss() }
                    }
                }
            }
            .navigationTitle(t("Birthday"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(t("Cancelar")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(t("Guardar")) { Task { await model.setBirthday(date, year: year); dismiss() } }.disabled(model.busy)
                }
            }
        }
    }
}

/// «Chat automation»: the bot that replies on your behalf, or none (Telegram Business; Telegram says when not).
@available(iOS 17.0, *)
private struct TGAccountAutomationForm: View {
    @ObservedObject var model: TGAccountEditModel
    @Environment(\.dismiss) private var dismiss
    @State private var bot = ""

    var body: some View {
        let t = model.store.t
        let current = model.details?["automation"]
        NavigationStack {
            Form {
                if let current, current != .null {
                    Section {
                        Text((current["name"]?.string ?? "") + ((current["username"]?.string).map { $0.isEmpty ? "" : "  @" + $0 } ?? ""))
                        Button(t("Remove bot"), role: .destructive) { Task { if await model.setAutomation(nil) { dismiss() } } }
                    }
                }
                Section {
                    TextField(t("Bot username"), text: $bot).textInputAutocapitalization(.never).autocorrectionDisabled()
                } footer: { Text(t("Add a bot to reply to messages on your behalf.")) }
            }
            .navigationTitle(t("Chat automation"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(t("Cancelar")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(t("Guardar")) { Task { if await model.setAutomation(bot) { dismiss() } } }
                        .disabled(model.busy || bot.trimmingCharacters(in: .whitespaces).count < 5)
                }
            }
        }
    }
}

/// «Use an emoji»: an emoji or sticker over one of Telegram's gradients, previewed as the photo will look.
@available(iOS 17.0, *)
struct TGEmojiPhotoBuilder: View {
    @ObservedObject var model: TGAccountEditModel
    let modern: Bool
    @Environment(\.dismiss) private var dismiss
    @State private var backgrounds: [[String]] = []
    @State private var emoji: [TGStickerDoc] = []
    @State private var background = 0
    @State private var chosen: TGStickerDoc?
    @State private var more = false
    /// 4.1: Telegram's second tab, stickers over the same gradients (gifts have no such photo in Telegram).
    @State private var stickersTab = false
    @State private var stickers: [TGStickerDoc] = []
    @State private var stickersLoaded = false
    /// What is chosen is a sticker (it goes with its pack), not a custom emoji.
    @State private var chosenSticker = false
    /// 5.1: the backgrounds and emoji have come (an empty list is an answer too), or could not be read; and the
    /// same for the stickers. A failure used to leave the spinner turning for good.
    @State private var emojiLoaded = false
    @State private var emojiFailed = false
    @State private var stickersFailed = false

    private var store: TGStore { model.store }

    var body: some View {
        let t = store.t
        NavigationStack {
            ScrollView {
                VStack(spacing: 20) {
                    ZStack {
                        Circle().fill(gradient(backgrounds.indices.contains(background) ? backgrounds[background] : []))
                        if let chosen, let id = chosen.docID { TGStickerImage(store: store, id: id, emoji: chosen.emoji, side: 100) }
                    }
                    .frame(width: 150, height: 150)
                    .padding(.top, 12)
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 12) {
                            ForEach(backgrounds.indices, id: \.self) { index in
                                Button { background = index } label: {
                                    Circle().fill(gradient(backgrounds[index])).frame(width: 40, height: 40)
                                        .overlay(Circle().stroke(Color.primary, lineWidth: background == index ? 3 : 0).padding(-4))
                                }
                                .buttonStyle(.plain)
                                .accessibilityLabel(t("Background") + " \(index + 1)")
                                .accessibilityAddTraits(background == index ? .isSelected : [])
                            }
                        }
                        .padding(.horizontal)
                        .padding(.vertical, 6)
                    }
                    Picker("", selection: $stickersTab) {
                        Text(t("Custom emoji")).tag(false)
                        Text(t("Stickers")).tag(true)
                    }
                    .pickerStyle(.segmented)
                    .padding(.horizontal)
                    // 5.1: a document can come twice (recent and in its set); repeated ids in a lazy grid draw the
                    // wrong cells or crash. Each document once, identified by its id.
                    let shown = Self.unique(stickersTab ? stickers : emoji)
                    LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 8), count: stickersTab ? 5 : 6), spacing: 8) {
                        ForEach(shown, id: \.docID) { doc in
                            Button { choose(doc, sticker: stickersTab) } label: {
                                TGStickerImage(store: store, id: doc.docID ?? "", emoji: doc.emoji, side: stickersTab ? 56 : 44)
                                    .padding(4)
                                    .background(chosen?.docID == doc.docID ? Color.accentColor.opacity(0.25) : .clear, in: RoundedRectangle(cornerRadius: 10))
                            }
                            .buttonStyle(.plain)
                            .accessibilityLabel(doc.emoji)
                            .accessibilityAddTraits(chosen?.docID == doc.docID ? .isSelected : [])
                        }
                    }
                    .padding(.horizontal)
                    Button(t(stickersTab ? "More" : "More emoji")) { more = true }
                    if stickersTab ? stickersFailed : emojiFailed {
                        VStack(spacing: 8) {
                            Text(t("Error")).foregroundStyle(.secondary)
                            Button(t("Retry")) {
                                Task { if stickersTab { await loadStickers() } else { await loadOptions() } }
                            }
                            .buttonStyle(.bordered)
                        }
                    } else if stickersTab ? !stickersLoaded : !emojiLoaded {
                        ProgressView()
                    }
                }
            }
            .navigationTitle(t("Use an emoji"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(t("Cancelar")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button(t("Set")) {
                        guard let id = chosen?.docID, backgrounds.indices.contains(background) else { return }
                        let colours = backgrounds[background]
                        let sticker = chosenSticker
                        Task { if await model.setEmojiPhoto(id, colours, sticker: sticker) { dismiss() } }
                    }
                    .disabled(chosen == nil || model.busy)
                }
            }
        }
        .task { await loadOptions() }
        .task(id: stickersTab) {
            // The recent stickers, as the tab of Telegram's builder; the rest come from «More».
            guard stickersTab, !stickersLoaded else { return }
            await loadStickers()
        }
        .sheet(isPresented: $more) {
            let sticker = stickersTab
            TGStickerSheet(store: store, conversation: store.conversation, custom: !sticker, reactTo: nil, modern: modern,
                           then: { work in more = false; work() },
                           pick: { id in if let doc = TGStickerDoc(.object(["id": .string(id)])) { choose(doc, sticker: sticker) } },
                           pickTitle: store.t("Use an emoji"))
        }
    }

    /// The documents with an id, each once.
    private static func unique(_ docs: [TGStickerDoc]) -> [TGStickerDoc] {
        var seen = Set<String>()
        return docs.filter { $0.docID.map { seen.insert($0).inserted } ?? false }
    }

    /// The gradients and the emoji (what is already here is not asked again).
    private func loadOptions() async {
        emojiFailed = false
        do {
            if backgrounds.isEmpty {
                let options = try await store.client.emojiPhotoOptions()
                backgrounds = options["backgrounds"]?.array?.map { $0.array?.compactMap(\.string) ?? [] } ?? []
            }
            if !emojiLoaded {
                let list = try await store.client.emojiPhotoEmoji(account: store.account.map { .string($0) })
                emoji = TGStickerDoc.list(list)
                emojiLoaded = true
                if chosen == nil { chosen = emoji.first }
            }
        } catch {
            if !(error is CancellationError) { emojiFailed = true }
        }
    }

    private func loadStickers() async {
        stickersFailed = false
        do {
            stickers = TGStickerDoc.list(try await store.client.stickerDocuments())
            stickersLoaded = true
        } catch {
            if !(error is CancellationError) { stickersFailed = true }
        }
    }

    private func choose(_ doc: TGStickerDoc, sticker: Bool) {
        // One picked in «More» comes as its id alone: the loaded one keeps its emoji for the preview.
        chosen = (stickers + emoji).first { $0.docID == doc.docID } ?? doc
        chosenSticker = sticker
    }

    private func gradient(_ colours: [String]) -> LinearGradient {
        LinearGradient(colors: (colours.isEmpty ? ["#5a7fff", "#2ca0f2"] : colours).map { Color(hex: $0) },
                       startPoint: .topLeading, endPoint: .bottomTrailing)
    }
}
