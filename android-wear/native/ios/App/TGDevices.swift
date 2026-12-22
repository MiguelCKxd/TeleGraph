// 4.0 phase 3o: «Dispositivos» of «Ajustes › Cuenta» (app.js devicesView, approveScanned, scanLogin and
// scanLoginPhoto): this device and the account's other Telegram sessions, what each accepts, ending one or all
// of them, how long an idle session lasts and signing another device in with a login QR code (the camera or a
// photo). «Clásico» and «Moderno»; as native/android/App/TGDevices.kt.
import PhotosUI
import SwiftUI

/// A Telegram session of the account (devices.py session_info).
public struct TGSession: Identifiable, Hashable, Sendable {
    public let id: String
    let current: Bool
    let device: String
    let app: String
    let details: String
    let active: Double?
    let created: Double?
    var calls: Bool
    var secretChats: Bool

    init(_ value: JSONValue) {
        id = value["hash"].map { $0.string ?? $0.int.map(String.init) ?? "" } ?? ""
        current = value["current"]?.bool ?? false
        device = value["device"]?.string ?? ""
        app = value["app"]?.string ?? ""
        let system = [value["platform"]?.string ?? "", value["system"]?.string ?? ""].filter { !$0.isEmpty }.joined(separator: " ")
        details = [app, system, value["place"]?.string ?? "", value["ip"]?.string ?? ""].filter { !$0.isEmpty }.joined(separator: " · ")
        active = value["active"]?.double
        created = value["created"]?.double
        calls = value["calls"]?.bool ?? false
        secretChats = value["secret_chats"]?.bool ?? false
    }

    /// What its card is headed with.
    var name: String { device.isEmpty ? app : device }
}

/// How long an idle session lasts, in days (devices_ttl).
private let tgSessionDays = [7, 30, 90, 183, 365]

@available(iOS 17.0, *)
@MainActor
final class TGDevices: ObservableObject {
    /// nil while the core answers.
    @Published private(set) var sessions: [TGSession]?
    /// 5.1: why the sessions could not be loaded. Before, a failure left «Cargando...» on screen for good.
    @Published private(set) var failed: String?
    @Published private(set) var ttl = 0
    @Published var question: TGSettingQuestion?
    @Published var picking = false
    let store: TGStore
    private let account: String?

    init(store: TGStore) {
        self.store = store
        account = store.account
    }

    private var api: TGClient { store.client }
    private func current() -> Bool { store.account == account && !store.locked }
    func t(_ key: String) -> String { store.t(key) }

    private func call(_ work: () async throws -> JSONValue) async -> JSONValue? {
        guard current() else { return nil }
        do {
            let result = try await work()
            guard current() else { return .none }
            return result
        } catch {
            if error is CancellationError { return nil }
            if current(), let message = store.failureText(error) {
                store.toast = message
                TGHaptics.error()
            }
            return nil
        }
    }

    func load() async {
        guard current() else { return }
        failed = nil
        do {
            let data = try await api.devices()
            guard current() else { return }
            guard let list = data["sessions"]?.array else { throw URLError(.cannotParseResponse) }
            sessions = list.map(TGSession.init)
            ttl = data["ttl_days"]?.int.map { Int($0) } ?? 0
        } catch {
            guard !(error is CancellationError), current() else { return }
            let message = store.failureText(error) ?? t("Error")
            // With the sessions on screen a refresh that fails only says so; without them, the screen does.
            if sessions == nil { failed = message } else { store.toast = message }
            TGHaptics.error()
        }
    }

    var mine: [TGSession] { sessions?.filter(\.current) ?? [] }
    var others: [TGSession] { sessions?.filter { !$0.current } ?? [] }

    /// «Last active» and «Signed in», as the system writes a date and time in the app's language.
    func when(_ stamp: Double?) -> String {
        guard let stamp, stamp > 0 else { return "—" }
        let locale = Locale(identifier: store.language.isEmpty ? "es" : store.language)
        return Date(timeIntervalSince1970: stamp).formatted(Date.FormatStyle(date: .numeric, time: .shortened).locale(locale))
    }

    func times(_ session: TGSession) -> String {
        t("Last active: {time}").replacingOccurrences(of: "{time}", with: when(session.active)) + " · "
            + t("Signed in: {time}").replacingOccurrences(of: "{time}", with: when(session.created))
    }

    func daysLabel(_ days: Int) -> String { t("{days} days").replacingOccurrences(of: "{days}", with: String(days)) }
    var dayChoices: [Int] { tgSessionDays.contains(ttl) || ttl == 0 ? tgSessionDays : (tgSessionDays + [ttl]).sorted() }

    /// «Accept calls» or «Accept secret chats»: shown at once, put back if Telegram says no.
    /// 5.1: it was only applied once the core answered, so the switch jumped back and then flipped again.
    func flag(_ session: TGSession, calls: Bool? = nil, secretChats: Bool? = nil) async {
        guard let before = sessions?.first(where: { $0.id == session.id }) else { return }
        setFlags(session.id, calls: calls, secretChats: secretChats)
        let ok = await call {
            try await api.deviceFlags(hash: .string(session.id), calls: calls.map { .bool($0) }, secretChats: secretChats.map { .bool($0) })
        }
        guard ok == nil, let now = sessions?.first(where: { $0.id == session.id }) else { return }
        // Put back only what this change set and nothing has changed since.
        setFlags(session.id, calls: calls != nil && now.calls == calls ? before.calls : nil,
                 secretChats: secretChats != nil && now.secretChats == secretChats ? before.secretChats : nil)
    }

    private func setFlags(_ id: String, calls: Bool?, secretChats: Bool?) {
        guard calls != nil || secretChats != nil else { return }
        sessions = sessions?.map { item in
            guard item.id == id else { return item }
            var copy = item
            if let calls { copy.calls = calls }
            if let secretChats { copy.secretChats = secretChats }
            return copy
        }
    }

    func end(_ session: TGSession) {
        question = TGSettingQuestion(text: session.name + " — " + t("Sign this device out of Telegram?"), danger: true) { [weak self] in
            guard let self, await call({ try await self.api.deviceEnd(hash: .string(session.id)) }) != nil else { return }
            store.toast = t("Session ended.")
            await load()
        }
    }

    func endOthers() {
        question = TGSettingQuestion(text: t("Sign out every other device? Only this one stays signed in."), danger: true) { [weak self] in
            guard let self, await call({ try await self.api.devicesEndOthers() }) != nil else { return }
            store.toast = t("Session ended.")
            await load()
        }
    }

    func setTTL(_ days: Int) async {
        guard days != ttl, await call({ try await api.devicesTtl(days: .number(Double(days))) }) != nil else { return }
        ttl = days
    }

    /// «Scan QR code»: the system's scanner, then the question.
    func scan() async {
        guard let result = await call({ try await api.scanQr() }), result.object != nil else { return }
        tgApproveScanned(store, result, ask: { [weak self] in self?.question = $0 }) { [weak self] in await self?.load() }
    }

    /// «From a photo»: the picture the system's picker gave, staged in the core and read there.
    func photo(_ file: URL) async {
        guard current() else { return }
        let answer: JSONValue
        do {
            answer = try await api.upload(file, name: file.lastPathComponent.isEmpty ? "photo.jpg" : file.lastPathComponent)
        } catch {
            if let message = store.failureText(error) { store.toast = message }
            return
        }
        guard let key = answer["result"]?["key"]?.string else {
            store.toast = t("Error")
            return
        }
        guard current() else {
            _ = try? await api.discardFiles(keys: .array([.string(key)]))
            return
        }
        guard let result = await call({ try await api.scanQrPhoto(key: .string(key)) }) else { return }
        if (result["text"]?.string ?? "").isEmpty {
            store.toast = t("No QR code found in this photo.")
            TGHaptics.error()
            return
        }
        tgApproveScanned(store, result, ask: { [weak self] in self?.question = $0 }) { [weak self] in await self?.load() }
    }
}

/// «Dispositivos»: TeleGraph's bar and dashed sections in «Clásico», the system's bar and grouped cards in «Moderno».
@available(iOS 17.0, *)
struct TGDevicesScreen: View {
    @ObservedObject var store: TGStore
    let modern: Bool
    @StateObject private var devices: TGDevices
    @Environment(\.tgTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @State private var photo: PhotosPickerItem?

    init(store: TGStore, modern: Bool) {
        self.store = store
        self.modern = modern
        _devices = StateObject(wrappedValue: TGDevices(store: store))
    }

    var body: some View {
        Group {
            if modern { modernBody } else { classicBody }
        }
        .task { await devices.load() }
        .tgSettingQuestion(store, modern: modern, question: $devices.question)
        .photosPicker(isPresented: $devices.picking, selection: $photo, matching: .images, preferredItemEncoding: .compatible)
        .onChange(of: photo) { _, chosen in
            guard let chosen else { return }
            photo = nil
            Task {
                guard let picked = try? await chosen.loadTransferable(type: TGPickedFile.self) else {
                    store.toast = store.t("Error")
                    return
                }
                await devices.photo(picked.url)
                try? FileManager.default.removeItem(at: picked.url.deletingLastPathComponent())
            }
        }
    }

    // MARK: «Clásico»

    private var classicBody: some View {
        ZStack {
            theme.backdrop.ignoresSafeArea()
            TGBackdrop(store: store)
            VStack(spacing: 0) {
                TGBar {
                    TGSymbolButton("<", label: store.t("Volver")) { dismiss() }
                    TGBarTitle(store.t("Devices"))
                }
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 0) {
                        classicSection("") { TGCloudLink(store: store, entry: .websites) }
                        if devices.sessions == nil {
                            if let failed = devices.failed {
                                // 5.1: why it failed and «Retry», not «Cargando...» for good.
                                VStack(spacing: theme.emLength(0.4)) {
                                    TGEmpty(text: failed)
                                    TGButton(store.t("Retry"), primary: true) { Task { await devices.load() } }
                                }
                                .frame(maxWidth: .infinity, minHeight: 120)
                            } else {
                                TGEmpty(text: store.t("Cargando..."), busy: true).frame(minHeight: 120)
                            }
                        } else {
                            classicSection(store.t("This device")) { ForEach(devices.mine) { classicCard($0) } }
                            classicSection(store.t("Other sessions")) {
                                if devices.others.isEmpty {
                                    Text(store.t("No other sessions.")).font(theme.ems(0.9)).foregroundStyle(theme.muted)
                                } else {
                                    ForEach(devices.others) { classicCard($0) }
                                    TGButton(store.t("End all other sessions"), danger: true) { devices.endOthers() }
                                }
                            }
                            classicSection("") {
                                HStack(spacing: theme.emLength(0.4)) {
                                    Text(store.t("End inactive sessions after")).font(theme.ems(0.95)).foregroundStyle(theme.textStyle)
                                        .frame(maxWidth: .infinity, alignment: .leading)
                                    ttlMenu {
                                        Text(devices.daysLabel(devices.ttl) + " ▾").font(theme.ems(0.95)).foregroundStyle(theme.textStyle)
                                            .padding(.horizontal, theme.emLength(0.5)).padding(.vertical, theme.emLength(0.25))
                                            .overlay(theme.buttonShape.stroke(theme.line, lineWidth: 1))
                                            .frame(minHeight: 44)
                                    }
                                }
                            }
                            classicSection("") {
                                Text(store.t("Scan the login QR code shown on another device to sign it in with this account."))
                                    .font(theme.ems(0.82)).foregroundStyle(theme.muted).fixedSize(horizontal: false, vertical: true)
                                HStack(spacing: theme.emLength(0.3)) {
                                    TGButton(store.t("Scan QR code"), primary: true) { Task { await devices.scan() } }
                                    TGButton(store.t("From a photo")) { devices.picking = true }
                                }
                            }
                        }
                    }
                    .padding(.bottom, theme.emLength(2))
                }
            }
        }
        .toolbar(.hidden, for: .navigationBar)
    }

    private func classicSection<Content: View>(_ title: String, @ViewBuilder _ content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.45)) {
            if !title.isEmpty {
                Text(title).font(theme.ems(0.95, bold: true)).foregroundStyle(theme.accentFill(theme.strong)).accessibilityAddTraits(.isHeader)
                    .tgTextAlignment(theme, .sheet)
            }
            content()
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, theme.emLength(0.8))
        .padding(.vertical, theme.emLength(0.6))
        .tgSeparator(theme, style: "dashed", color: theme.line)
    }

    private func classicCard(_ session: TGSession) -> some View {
        VStack(alignment: .leading, spacing: theme.emLength(0.2)) {
            Text(session.name.isEmpty ? store.t("Devices") : session.name).font(theme.ems(1, bold: true))
                .foregroundStyle(session.current ? theme.strong : theme.text)
            if !session.details.isEmpty {
                Text(session.details).font(theme.ems(0.82)).foregroundStyle(theme.muted).fixedSize(horizontal: false, vertical: true)
            }
            Text(devices.times(session)).font(theme.ems(0.82)).foregroundStyle(theme.muted).fixedSize(horizontal: false, vertical: true)
            if !session.current {
                classicToggle(store.t("Accept calls"),
                              Binding(get: { session.calls }, set: { on in Task { await devices.flag(session, calls: on) } }))
                classicToggle(store.t("Accept secret chats"),
                              Binding(get: { session.secretChats }, set: { on in Task { await devices.flag(session, secretChats: on) } }))
                TGButton(store.t("End session"), danger: true) { devices.end(session) }
            }
        }
        .padding(.vertical, theme.emLength(0.3))
    }

    private func classicToggle(_ label: String, _ isOn: Binding<Bool>) -> some View {
        HStack(spacing: theme.emLength(0.4)) {
            Text(label).font(theme.ems(0.95)).foregroundStyle(theme.textStyle).frame(maxWidth: .infinity, alignment: .leading)
                .fixedSize(horizontal: false, vertical: true)
            TGToggle(isOn: isOn, label: label)
        }
    }

    @ViewBuilder private func ttlChoice(_ days: Int) -> some View {
        let text: String = devices.daysLabel(days)
        let on: Bool = days == devices.ttl
        if on { SwiftUI.Label(text, systemImage: "checkmark") } else { Text(text) }
    }

    private func ttlMenu<Label: View>(@ViewBuilder _ label: () -> Label) -> some View {
        Menu {
            ForEach(devices.dayChoices, id: \.self) { days in
                Button { Task { await devices.setTTL(days) } } label: { ttlChoice(days) }
            }
        } label: { label() }
        .accessibilityLabel(store.t("End inactive sessions after") + ": " + devices.daysLabel(devices.ttl))
    }

    // MARK: «Moderno»

    private var modernBody: some View {
        // 5.1: the list is there while loading too, so a failure can be pulled to refresh (or retried) instead of
        // leaving «Cargando...» for good.
        List {
            Section { TGCloudLink(store: store, entry: .websites) }
                .listRowBackground(theme.panel)
            if devices.sessions == nil {
                Section { modernStatus }
                    .listRowBackground(Color.clear)
            } else {
                sessionSections
                ttlSection
                scanSection
            }
        }
        .listStyle(.insetGrouped)
        .scrollContentBackground(.hidden)
        .refreshable { await devices.load() }
        .background(theme.backdrop.ignoresSafeArea())
        .navigationTitle(store.t("Devices"))
        .navigationBarTitleDisplayMode(.inline)
        .tgBarBackground(theme)
    }

    /// While there are no sessions: loading, or why they could not be loaded and «Retry».
    @ViewBuilder private var modernStatus: some View {
        if let failed = devices.failed {
            VStack(spacing: 12) {
                Text(failed).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle).multilineTextAlignment(.center)
                Button(store.t("Retry")) { Task { await devices.load() } }
                    .buttonStyle(.bordered).tint(theme.controlStrong).font(theme.font(.body, bold: true))
            }
            .frame(maxWidth: .infinity, minHeight: 120)
        } else {
            HStack(spacing: 10) {
                ProgressView().tint(theme.secondary)
                Text(store.t("Cargando...")).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle)
            }
            .frame(maxWidth: .infinity, minHeight: 120)
        }
    }

    private func header(_ text: String) -> some View {
        Text(text).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle).textCase(nil)
    }

    @ViewBuilder private var sessionSections: some View {
        Section { ForEach(devices.mine) { modernCard($0) } } header: { header(store.t("This device")) }
        Section {
            if devices.others.isEmpty {
                Text(store.t("No other sessions.")).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle)
                    .listRowBackground(theme.panel)
            } else {
                ForEach(devices.others) { modernCard($0) }
            }
        } header: { header(store.t("Other sessions")) }
        if !devices.others.isEmpty {
            Section {
                Button(role: .destructive) { devices.endOthers() } label: {
                    Text(store.t("End all other sessions")).font(theme.font(.body)).foregroundStyle(theme.danger)
                }
                .listRowBackground(theme.panel)
            }
        }
    }

    private var ttlSection: some View {
        Section {
            ttlMenu {
                HStack(spacing: 12) {
                    Text(store.t("End inactive sessions after")).font(theme.font(.body)).foregroundStyle(theme.textStyle)
                        .multilineTextAlignment(.leading)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    Text(devices.daysLabel(devices.ttl)).font(theme.font(.body)).foregroundStyle(theme.secondaryStyle)
                    Image(systemName: "chevron.up.chevron.down").font(.footnote.weight(.semibold)).foregroundStyle(theme.muted)
                }
                .contentShape(Rectangle())
            }
            .listRowBackground(theme.panel)
        }
    }

    private var scanSection: some View {
        Section {
            Button { Task { await devices.scan() } } label: {
                Label(store.t("Scan QR code"), systemImage: "qrcode.viewfinder").font(theme.font(.body)).foregroundStyle(theme.controlStrongStyle)
            }
            .listRowBackground(theme.panel)
            Button { devices.picking = true } label: {
                Label(store.t("From a photo"), systemImage: "photo").font(theme.font(.body)).foregroundStyle(theme.controlStrongStyle)
            }
            .listRowBackground(theme.panel)
        } footer: {
            Text(store.t("Scan the login QR code shown on another device to sign it in with this account."))
                .font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
        }
    }

    private func modernCard(_ session: TGSession) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 10) {
                Image(systemName: tgDeviceSymbol(session)).font(.title3).foregroundStyle(theme.controlStrongStyle).frame(width: 28)
                VStack(alignment: .leading, spacing: 2) {
                    Text(session.name.isEmpty ? store.t("Devices") : session.name).font(theme.font(.body, bold: true))
                        .foregroundStyle(theme.textStyle)
                    if !session.details.isEmpty {
                        Text(session.details).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            Text(devices.times(session)).font(theme.font(.footnote)).foregroundStyle(theme.secondaryStyle)
                .fixedSize(horizontal: false, vertical: true)
            if !session.current {
                Toggle(isOn: Binding(get: { session.calls }, set: { on in Task { await devices.flag(session, calls: on) } })) {
                    Text(store.t("Accept calls")).font(theme.font(.body)).foregroundStyle(theme.textStyle)
                }
                .tint(theme.controlStrong)
                Toggle(isOn: Binding(get: { session.secretChats }, set: { on in Task { await devices.flag(session, secretChats: on) } })) {
                    Text(store.t("Accept secret chats")).font(theme.font(.body)).foregroundStyle(theme.textStyle)
                }
                .tint(theme.controlStrong)
                Button(role: .destructive) { devices.end(session) } label: {
                    Text(store.t("End session")).font(theme.font(.body)).foregroundStyle(theme.danger)
                }
                .buttonStyle(.borderless)
            }
        }
        .padding(.vertical, 4)
        .listRowBackground(theme.panel)
    }
}

/// A symbol for the kind of device a session runs on.
private func tgDeviceSymbol(_ session: TGSession) -> String {
    let text = (session.device + " " + session.details).lowercased()
    if text.contains("web") || text.contains("browser") || text.contains("chrome") || text.contains("safari")
        || text.contains("firefox") { return "globe" }
    if text.contains("ipad") || text.contains("tablet") { return "ipad" }
    if text.contains("iphone") || text.contains("android") || text.contains("ios") { return "iphone" }
    if text.contains("watch") { return "applewatch" }
    if text.contains("mac") || text.contains("windows") || text.contains("linux") || text.contains("desktop") { return "laptopcomputer" }
    return "desktopcomputer"
}
