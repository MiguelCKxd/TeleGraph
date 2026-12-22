import SwiftUI

/// 4.3 (punto 21): exceptions in the settings, as in Telegram.
/// * Privacy (Cuenta): every privacy setting with who may and the people always or never allowed, on Telegram's server.
/// * Automatic media download (Datos): photos, videos and files by contacts, other private chats, groups and channels.
/// * «Guardar en Fotos»: a chat's own exception, added from a list of chats, with its own photos, videos and size.

/// The privacy settings, in Telegram's order.
let tgPrivacyKeys = ["Phone number", "Last seen and online", "Profile photo", "Bio", "Birthday", "Forwarded messages",
                     "Calls", "Peer-to-peer calls", "Groups and channels", "Voice messages", "Find me by phone"]
let tgPrivacyBases = ["Everyone", "Contacts only", "Nobody"]
let tgAutoDownloadMedia: [(String, String)] = [("photos", "Photos"), ("videos", "Videos"), ("files", "Files")]
let tgAutoDownloadPeers: [(String, String)] = [("contacts", "Contactos"), ("private", "Other private chats"),
                                               ("groups", "Groups"), ("channels", "Channels")]

public struct TGPerson: Identifiable, Hashable, Sendable {
    public let id: Int64
    let name: String
}

/// A privacy setting as its form changes it.
public struct TGPrivacyRule: Hashable, Sendable {
    let key: String
    var base: String
    var allow: [TGPerson]
    var deny: [TGPerson]
    let allowChats: Int
    let denyChats: Int
    let everyoneOrContacts: Bool

    init(_ json: JSONValue) {
        key = json["key"]?.string ?? ""
        base = json["base"]?.string ?? "Nobody"
        func people(_ field: String) -> [TGPerson] {
            json[field]?.array?.compactMap { item in item["id"]?.int.map { TGPerson(id: $0, name: item["name"]?.string ?? "") } } ?? []
        }
        allow = people("allow")
        deny = people("deny")
        allowChats = json["allow_chats"]?.int.map { Int($0) } ?? 0
        denyChats = json["deny_chats"]?.int.map { Int($0) } ?? 0
        everyoneOrContacts = json["everyone_or_contacts"]?.bool ?? false
    }

    /// Telegram shows «Never allow» unless nobody may, and «Always allow» unless everyone may.
    var showsAllow: Bool { base != "Everyone" }
    var showsDeny: Bool { base != "Nobody" }
}

/// A chat's exception of «Guardar en Fotos» as its form changes it.
public struct TGAutoSaveException: Hashable, Sendable {
    let peer: Int64
    let name: String
    var photos: Bool
    var videos: Bool
    var size: Int
    /// False while it is being added.
    let existing: Bool
}

@available(iOS 17.0, *)
extension TGSettings {
    // MARK: privacy

    func loadPrivacy() async {
        if let list = await call({ try await api.privacyRules(account: owner) }), list.array != nil { privacyRules = list }
    }

    func privacySections() -> [TGSettingSection] {
        guard let items = privacyRules.array, !items.isEmpty else { return [] }
        let rows: [TGSettingRow] = tgPrivacyKeys.compactMap { key in
            guard let item = items.first(where: { $0["key"]?.string == key }) else { return nil }
            return .link(key: "pv:" + key, label: t(key), value: privacySummary(TGPrivacyRule(item)))
        }
        return [TGSettingSection(title: t("Privacy"), rows: rows)]
    }

    /// «Contacts only (−2, +1)», as Telegram's list.
    func privacySummary(_ rule: TGPrivacyRule) -> String {
        var counts: [String] = []
        let denied = (rule.showsDeny ? rule.deny.count + rule.denyChats : 0)
        let allowed = (rule.showsAllow ? rule.allow.count + rule.allowChats : 0)
        if denied > 0 { counts.append("−\(denied)") }
        if allowed > 0 { counts.append("+\(allowed)") }
        return t(rule.base) + (counts.isEmpty ? "" : " (" + counts.joined(separator: ", ") + ")")
    }

    func openPrivacy(_ key: String) {
        guard let item = privacyRules.array?.first(where: { $0["key"]?.string == key }) else { return }
        show(.privacy(TGPrivacyRule(item)))
    }

    /// «Add exception» of a list: the private chats not on either list; the form comes back with the person added.
    func pickPerson(_ rule: TGPrivacyRule, allow: Bool) {
        let taken = Set(rule.allow.map(\.id) + rule.deny.map(\.id))
        let people = store.chats.chats.filter { $0.kind == "user" && !$0.isSelf && !taken.contains($0.id) }
        show(.pick(name: "privacy", title: t(allow ? "Always allow" : "Never allow"), items: people.map { chat in
            TGSettingItem(text: chat.name) { [weak self] in
                var changed = rule
                let person = TGPerson(id: chat.id, name: chat.name)
                if allow { changed.allow.append(person) } else { changed.deny.append(person) }
                self?.show(.privacy(changed))
            }
        }))
    }

    /// «Guardar» of a privacy setting.
    func savePrivacy(_ rule: TGPrivacyRule) async -> Bool {
        let people = { (list: [TGPerson]) in JSONValue.array(list.map { .number(Double($0.id)) }) }
        guard let saved = await call({
            try await api.setPrivacyRule(key: .string(rule.key), base: .string(rule.base), allow: people(rule.allow),
                                         deny: people(rule.deny), account: owner)
        }), saved.object != nil else { return false }
        if var list = privacyRules.array, let index = list.firstIndex(where: { $0["key"]?.string == rule.key }) {
            list[index] = saved
            privacyRules = .array(list)
        }
        store.toast = t("Saved.")
        TGHaptics.success()
        return true
    }

    // MARK: automatic media download

    func loadAutoDownload() async {
        if let data = await call({ try await api.autoDownload(account: owner) }), data.object != nil { autoDownload = data }
    }

    func autoDownloadSections() -> [TGSettingSection] {
        guard autoDownload.object != nil else { return [] }
        let title = t("Automatic media download")
        let on = autoDownload["enabled"]?.bool ?? true
        var sections = [TGSettingSection(title: title, rows: [
            .toggle(key: "ad:enabled", label: title, on: on),
            .button(key: "a:auto_download_reset", label: t("Restablecer")),
        ])]
        guard on else { return sections }
        for (media, label) in tgAutoDownloadMedia {
            let own = autoDownload[media]
            var rows: [TGSettingRow] = tgAutoDownloadPeers.map { peer, name in
                .toggle(key: "ad:\(media)|\(peer)", label: t(name), on: own?[peer]?.bool == true)
            }
            if let size = own?["max_size"]?.int {
                rows.append(.choice(key: "ad:\(media)|max_size", label: t(media == "videos" ? "Maximum video size" : "Maximum file size"),
                                    value: String(size), options: tgAutoSaveSizes.map { TGSettingOption(value: String($0.0), label: $0.1) },
                                    numeric: true))
            }
            sections.append(TGSettingSection(title: title + " · " + t(label), rows: rows))
        }
        return sections
    }

    /// `ad:enabled` or `ad:<media>|<contacts, private, groups, channels or max_size>`.
    func setAutoDownload(_ name: String, _ value: JSONValue) async -> Bool {
        let result: JSONValue?
        if name == "enabled" {
            result = await call { try await api.setAutoDownload(name: .string("enabled"), value: .bool(value.bool ?? true), account: owner) }
        } else {
            guard let split = name.lastIndex(of: "|") else { return false }
            let media = String(name[..<split]), field = String(name[name.index(after: split)...])
            let sent: JSONValue = field == "max_size"
                ? .number(Double(value.string.flatMap(Int.init) ?? value.int.map { Int($0) } ?? 0))
                : .bool(value.bool ?? false)
            result = await call { try await api.setAutoDownload(name: .string(field), value: sent, account: owner, media: .string(media)) }
        }
        guard let result, result.object != nil else { return false }
        autoDownload = result
        return true
    }

    func resetAutoDownload() async {
        if let data = await call({ try await api.resetAutoDownload(account: owner) }), data.object != nil {
            autoDownload = data
            store.toast = t("Saved.")
        }
    }

    // MARK: exceptions of «Guardar en Fotos»

    /// «Add exception»: the chats that have none yet.
    func pickAutoSaveChat() {
        let taken = Set((autoSave["exceptions"]?.array ?? []).compactMap { $0["peer"]?.int })
        let chats = store.chats.chats.filter { !taken.contains($0.id) }
        show(.pick(name: "auto-save", title: t("Add exception"), items: chats.map { chat in
            TGSettingItem(text: chat.name) { [weak self] in
                self?.show(.autoSaveException(TGAutoSaveException(peer: chat.id, name: chat.name, photos: true, videos: true,
                                                                  size: tgAutoSaveDefaultSize, existing: false)))
            }
        }))
    }

    func editAutoSaveException(_ peer: Int64) {
        guard let item = autoSave["exceptions"]?.array?.first(where: { $0["peer"]?.int == peer }) else { return }
        let name = item["name"]?.string ?? ""
        show(.autoSaveException(TGAutoSaveException(peer: peer, name: name.isEmpty ? String(peer) : name,
                                                    photos: item["photos"]?.bool == true, videos: item["videos"]?.bool == true,
                                                    size: item["video_max_size"]?.int.map { Int($0) } ?? tgAutoSaveDefaultSize,
                                                    existing: true)))
    }

    func saveAutoSaveException(_ exception: TGAutoSaveException) async -> Bool {
        guard let data = await call({
            try await api.setAutoSaveException(peer: .number(Double(exception.peer)), photos: .bool(exception.photos),
                                               videos: .bool(exception.videos), videoMaxSize: .number(Double(exception.size)))
        }), data.object != nil else { return false }
        autoSave = data
        return true
    }

    func removeAutoSaveException(_ peer: Int64) {
        then { [weak self] in
            guard let self, let data = await call({ try await self.api.removeAutoSaveException(peer: .number(Double(peer))) }),
                  data.object != nil else { return }
            autoSave = data
            TGHaptics.success()
        }
    }

    /// The buttons of these screens; false for any other.
    func exceptionAct(_ key: String) async -> Bool {
        if key.hasPrefix("pv:") {
            openPrivacy(String(key.dropFirst(3)))
        } else if key.hasPrefix("axe:"), let peer = Int64(key.dropFirst(4)) {
            editAutoSaveException(peer)
        } else if key == "a:auto_save_add" {
            pickAutoSaveChat()
        } else if key == "a:auto_download_reset" {
            await resetAutoDownload()
        } else {
            return false
        }
        return true
    }
}

/// A privacy setting: who may, and the people always or never allowed (each with «Remove» and «Add exception»).
@available(iOS 17.0, *)
struct TGPrivacyForm: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let modern: Bool
    @State private var rule: TGPrivacyRule
    @Environment(\.tgTheme) private var theme

    init(store: TGStore, settings: TGSettings, rule: TGPrivacyRule, modern: Bool) {
        self.store = store
        self.settings = settings
        self.modern = modern
        _rule = State(initialValue: rule)
    }

    var body: some View {
        let t = store.t
        let bases = tgPrivacyBases.filter { !(rule.everyoneOrContacts && $0 == "Nobody") }
            .map { TGSettingOption(value: $0, label: t($0)) }
        TGComposeForm(store: store, title: t(rule.key), action: t("Guardar"), modern: modern, ready: true,
                      submit: { await settings.savePrivacy(rule) }, close: settings.dismiss) {
            TGSettingRadio(label: t(rule.key), options: bases, chosen: $rule.base, modern: modern)
            if rule.showsDeny { people(t("Never allow"), allow: false) }
            if rule.showsAllow { people(t("Always allow"), allow: true) }
        }
    }

    @ViewBuilder private func people(_ title: String, allow: Bool) -> some View {
        let t = store.t
        let list = allow ? rule.allow : rule.deny
        let chats = allow ? rule.allowChats : rule.denyChats
        Text(title + (list.isEmpty && chats == 0 ? "" : " · \(list.count + chats)"))
            .font(modern ? theme.font(.footnote) : theme.ems(0.9)).foregroundStyle(modern ? theme.secondary : theme.muted)
            .padding(.top, 8)
        ForEach(list) { person in
            HStack {
                Text(person.name).foregroundStyle(theme.textStyle).frame(maxWidth: .infinity, alignment: .leading)
                if modern {
                    Button(t("Remove"), role: .destructive) { remove(person, allow: allow) }.foregroundStyle(theme.danger)
                } else {
                    TGButton(t("Remove")) { remove(person, allow: allow) }
                }
            }
            .font(modern ? theme.font(.body) : theme.ems(0.95))
        }
        if modern {
            Button(t("Add exception")) { settings.pickPerson(rule, allow: allow) }.foregroundStyle(theme.controlStrongStyle)
        } else {
            TGButton(t("Add exception")) { settings.pickPerson(rule, allow: allow) }
        }
    }

    private func remove(_ person: TGPerson, allow: Bool) {
        if allow { rule.allow.removeAll { $0.id == person.id } } else { rule.deny.removeAll { $0.id == person.id } }
    }
}

/// A chat's exception of «Guardar en Fotos»: photos, videos up to a size, and «Remove» once it exists.
@available(iOS 17.0, *)
struct TGAutoSaveExceptionForm: View {
    @ObservedObject var store: TGStore
    let settings: TGSettings
    let modern: Bool
    @State private var exception: TGAutoSaveException
    @State private var size: String
    @Environment(\.tgTheme) private var theme

    init(store: TGStore, settings: TGSettings, exception: TGAutoSaveException, modern: Bool) {
        self.store = store
        self.settings = settings
        self.modern = modern
        _exception = State(initialValue: exception)
        _size = State(initialValue: String(exception.size))
    }

    var body: some View {
        let t = store.t
        TGComposeForm(store: store, title: exception.name, action: t("Guardar"), modern: modern, ready: true, submit: {
            var chosen = exception
            chosen.size = Int(size) ?? tgAutoSaveDefaultSize
            return await settings.saveAutoSaveException(chosen)
        }, close: settings.dismiss) {
            TGComposeToggle(label: t("Photos"), isOn: $exception.photos, modern: modern)
            TGComposeToggle(label: t("Videos"), isOn: $exception.videos, modern: modern)
            if exception.videos {
                TGSettingRadio(label: t("Maximum video size"),
                               options: tgAutoSaveSizes.map { TGSettingOption(value: String($0.0), label: $0.1) },
                               chosen: $size, modern: modern)
            }
            if exception.existing {
                if modern {
                    Button(t("Remove"), role: .destructive) { settings.removeAutoSaveException(exception.peer) }
                        .foregroundStyle(theme.danger).padding(.top, 8)
                } else {
                    TGButton(t("Remove"), danger: true) { settings.removeAutoSaveException(exception.peer) }
                }
            }
        }
    }
}
