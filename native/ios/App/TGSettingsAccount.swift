// 4.0 phase 3o: «Cuenta» and «Telegram Premium» of Settings (app.js myProfileSection, accountsSection, lockSection,
// chooseSiriChats, premiumSection and chooseEmojiStatus): what their rows show and what they do. «Devices» is
// TGDevices.swift; TGSettingsAccountViews.swift draws the sheets. As native/android/App/TGSettingsAccount.kt.
import Foundation
import UIKit

/// The forms of the app lock (enableLock, changeLock, disableLock): what each field asks.
public struct TGPinForm: Hashable, Sendable {
    public enum Kind: String, Sendable { case enable, change, disable }
    let kind: Kind
    let title: String
    /// Each field's label and the hint inside it.
    let fields: [TGPinField]
    let action: String
    var note = ""
}

public struct TGPinField: Hashable, Sendable {
    let label: String
    var hint = ""
}

/// «Name color» or «Profile color»: Telegram's choices and the one in use (nil: the default).
public struct TGPalette: Hashable, Sendable {
    let field: String
    let title: String
    let options: [TGPaletteOption]
    let current: Int?
}

public struct TGPaletteOption: Hashable, Sendable, Identifiable {
    public let id: Int
    let colors: [String]
}

/// A chat of «Nombres de chats para Siri».
public struct TGSiriChat: Hashable, Sendable, Identifiable {
    public let id: Int64
    let name: String
    let selected: Bool
}

/// How long an emoji status lasts (chooseEmojiStatus): nil is forever.
private let tgStatusDurations: [(String, Int?)] = [("Forever", nil), ("For 1 hour", 3600), ("For 8 hours", 8 * 3600),
                                                   ("For 1 day", 86400), ("For 7 days", 7 * 86400)]

/// «Lock after» (Core.LOCK_DELAYS).
private let tgLockDelays: [(Int, String)] = [(0, "Immediately"), (60, "1 minute"), (300, "5 minutes"), (3600, "1 hour")]

/// What «Included in this app» lists (premiumSection).
private let tgPremiumIncluded = ["Automatic translation (Premium)", "Transcribe audio", "Custom emoji", "Custom reactions",
                                 "Read time", "Show folder tags (Premium)"]

/// my.telegram.org, where Telegram deletes an account (accountsSection).
private let tgDeleteAccountURL = URL(string: "https://my.telegram.org/auth?to=delete")!

/// What an account is called in a list: its alias with its number, or its number (accountsSection).
@available(iOS 17.0, *)
func tgAccountName(_ account: TGAccount) -> String {
    let label = account.label.isEmpty ? "…" : account.label
    return account.alias.isEmpty ? label : account.alias + " (" + label + ")"
}

/// A QR code read by the camera or in a photo (approveScanned): a Telegram login signs that device in with the
/// account in use, after a question; anything else says so.
@available(iOS 17.0, *)
@MainActor
func tgApproveScanned(_ store: TGStore, _ result: JSONValue, ask: (TGSettingQuestion) -> Void,
                      done: @escaping @MainActor () async -> Void = {}) {
    let text = result["text"]?.string ?? ""
    guard !text.isEmpty else { return }
    guard result["login"]?.bool == true else {
        store.toast = store.t("This is not a Telegram login code.")
        TGHaptics.error()
        return
    }
    let account = store.accounts.first { $0.current }
    let name = account.map { $0.alias.isEmpty ? $0.label : $0.alias } ?? ""
    let question = store.t("Sign in the device showing this code with {account}? Only scan codes from your own devices.")
        .replacingOccurrences(of: "{account}", with: name)
    let owner = store.account
    ask(TGSettingQuestion(text: question, danger: false) {
        guard store.account == owner, !store.locked else { return }
        do {
            _ = try await store.client.approveLogin(url: .string(text))
            guard store.account == owner else { return }
            store.toast = store.t("Device signed in.")
            TGHaptics.success()
            await done()
        } catch {
            if let message = store.failureText(error) {
                store.toast = message
                TGHaptics.error()
            }
        }
    })
}

@available(iOS 17.0, *)
extension TGSettings {
    private func field(_ key: String) -> String { me?[key]?.string ?? "" }

    /// What a tab asks the core for as it shows (or a search begins): «Cuenta» its profile and the lock,
    /// «Telegram Premium» its settings.
    func loadTab(_ tab: TGSettingsTab) async {
        guard !asking.contains(tab) else { return }
        asking.insert(tab)
        defer { asking.remove(tab) }
        switch tab {
        case .account:
            if me == nil, let profile = await call({ try await api.myProfile() }), profile.object != nil { me = profile }
            if let lock = try? await api.lockInfo(), current() { store.adopt(lock: lock) }
            await loadPrivacy()
        case .premium:
            if premium == nil, let data = await call({ try await api.premiumSettings() }), data.object != nil { premium = data }
        case .logos: await loadLogos()
        case .notifications:
            if let list = await call({ try await api.accountNotifications() })?.array { accountNotify = list }
        case .data:
            await loadAutoSave()
            await loadAutoDownload()
        default: break
        }
    }

    // MARK: what «Cuenta» and «Telegram Premium» show

    func accountSections() -> [TGSettingSection] {
        var sections = [TGSettingSection(title: t("My profile"), rows: [
            .button(key: "a:edit_account", label: t("Edit profile")),
            .field(key: "m:first", label: t("First name"), value: field("first"), placeholder: "", limit: 64),
            .field(key: "m:last", label: t("Last name"), value: field("last"), placeholder: "", limit: 64),
            .field(key: "m:username", label: t("Username"), value: field("username"), placeholder: "", limit: 32),
            .field(key: "m:about", label: t("Bio"), value: field("about"), placeholder: "", limit: 140),
        ])]
        var accounts: [TGSettingRow] = store.accounts.map { account in
            .link(key: "c:" + account.key, label: tgAccountName(account) + (account.failure.isEmpty ? "" : " · " + account.failure),
                  value: account.current ? "✓" : "")
        }
        accounts += [
            .button(key: "a:account_add", label: t("Añadir cuenta")),
            .button(key: "a:delete_account", label: t("Eliminar mi cuenta de Telegram")),
            .link(key: "a:devices", label: t("Devices"), value: ""),
            .button(key: "a:qr_code", label: t("QR code")),
            .button(key: "a:scan_qr", label: t("Scan QR code")),
        ]
        if store.accounts.count > 1 {
            accounts.append(.toggle(key: "s:ask_account_startup", label: t("Choose account at startup when several are saved"),
                                    on: bool("ask_account_startup", true)))
        }
        sections.append(TGSettingSection(title: t("Cuentas"), rows: accounts))
        let lock = store.lock
        var locking: [TGSettingRow] = []
        if lock.enabled {
            if lock.biometricAvailable {
                locking.append(.toggle(key: "k:biometric", label: t("Use device authentication"), on: lock.biometric))
            }
            locking += [
                .choice(key: "k:delay", label: t("Lock after"), value: String(lock.delay),
                        options: tgLockDelays.map { TGSettingOption(value: String($0.0), label: t($0.1)) }, numeric: true),
                .button(key: "a:lock_now", label: t("Lock now")),
                .button(key: "a:lock_change", label: t("Change app password")),
                .button(key: "a:lock_disable", label: t("Disable app lock"), danger: true),
            ]
        } else {
            locking.append(.button(key: "a:lock_enable", label: t("Enable app lock")))
        }
        sections.append(TGSettingSection(title: t("App lock"), rows: locking))
        sections += privacySections()  // 4.3 (punto 21).
        if platform == "iOS" {
            sections.append(TGSettingSection(title: "Siri", rows: [.button(key: "a:siri", label: t("Nombres de chats para Siri"))]))
        }
        return sections
    }

    /// While the core answers it says so (the search finds its options once it has).
    func premiumSections(searching: Bool = false) -> [TGSettingSection] {
        guard let data = premium else {
            return searching ? [] : [TGSettingSection(title: t("Telegram Premium"), rows: [.note(key: "premium:loading", text: t("Cargando..."))])]
        }
        let premium = data["premium"]?.bool ?? false
        var rows: [TGSettingRow] = [.info(key: "premium:status", label: t("Telegram Premium"), value: premium ? "✓" : "—")]
        if !premium {
            rows.append(.note(key: "premium:note",
                              text: t("Some of these options need Telegram Premium; Telegram decides what your account can use.")))
        }
        let status = data["emoji_status"]?["id"]?.string ?? ""
        rows += [
            .button(key: "a:emoji_status", label: t("Emoji status"), value: status.isEmpty ? "—" : status),
            .swatch(key: "a:name_color", label: t("Name color"), colors: colors(data, "name_color")),
            .swatch(key: "a:profile_color", label: t("Profile color"), colors: colors(data, "profile_color")),
        ]
        var sections = [TGSettingSection(title: t("Telegram Premium"), rows: rows)]
        if let privacy = data["privacy"]?.object {
            func toggle(_ key: String, _ label: String) -> TGSettingRow {
                .toggle(key: "g:" + key, label: t(label), on: privacy[key]?.bool ?? false)
            }
            sections.append(TGSettingSection(title: t("Privacy"), rows: [
                toggle("hide_read_marks", "Hide read time"),
                toggle("new_noncontact_peers_require_premium", "Only contacts and Premium users can message me"),
                toggle("archive_and_mute_new_noncontact_peers", "Archive and mute new chats from non-contacts"),
            ]))
        }
        sections.append(TGSettingSection(title: t("Included in this app"), rows: [
            .note(key: "premium:included", text: tgPremiumIncluded.map(t).joined(separator: " · ")),
        ]))
        return sections
    }

    /// The colours of the name or profile colour in use; none for the default.
    private func colors(_ data: JSONValue, _ field: String) -> [String] {
        guard let id = data[field]?.int else { return [] }
        return data[field + "s"]?.array?.first { $0["id"]?.int == id }?["colors"]?.array?.compactMap(\.string) ?? []
    }

    // MARK: what their rows save

    /// One field of «My profile»: the four go together (save_my_profile), as the web's «Save».
    func saveProfile(_ name: String, _ value: String) async -> Bool {
        if me == nil {
            guard let profile = await call({ try await api.myProfile() }), profile.object != nil else { return false }
            me = profile
        }
        var values = ["first": field("first"), "last": field("last"), "about": field("about"), "username": field("username")]
        values[name] = value
        guard let saved = await call({
            try await api.saveMyProfile(first: .string(values["first"] ?? ""), last: .string(values["last"] ?? ""),
                                        about: .string(values["about"] ?? ""), username: .string(values["username"] ?? ""))
        }), saved.object != nil else { return false }
        me = saved
        store.toast = t("Saved.")
        TGHaptics.success()
        return true
    }

    /// «Use device authentication» or «Lock after».
    func lockOption(_ name: String, _ value: JSONValue) async -> Bool {
        let result = name == "biometric"
            ? await call { try await api.lockOptions(biometric: value) }
            : await call { try await api.lockOptions(delay: value) }
        guard let result, result.object != nil else { return false }
        store.adopt(lock: result)
        return true
    }

    /// One of Telegram's privacy options of «Telegram Premium».
    func privacy(_ name: String, _ on: Bool) async -> Bool {
        guard let result = await call({ try await api.globalPrivacy(changes: .object([name: .bool(on)])) }),
              result.object != nil else { return false }
        premium = result
        return true
    }

    /// An account's alias (aliasPrompt); empty takes it away.
    func alias(_ key: String, _ value: String) async -> Bool {
        guard let list = await call({ try await api.alias(key: .string(key), alias: .string(value)) }), list.array != nil else { return false }
        store.adopt(accounts: list)
        return true
    }

    // MARK: what their buttons do

    func accountAct(_ key: String) async {
        switch key {
        case "a:account_add": _ = await call { try await api.accountAdd() }
        case "a:delete_account":
            show(.actions(name: "delete-account", title: t("Eliminar mi cuenta de Telegram"), items: [
                TGSettingItem(text: t("Continuar en Telegram para confirmar la eliminación definitiva"), danger: true) {
                    self.store.expectExternal()
                    await UIApplication.shared.open(tgDeleteAccountURL)
                },
            ]))
        case "a:devices": route = .devices
        case "a:qr_code": store.qrCode = TGQRRequest(peer: nil)
        case "a:scan_qr":
            guard let result = await call({ try await api.scanQr() }), result.object != nil else { return }
            tgApproveScanned(store, result, ask: ask)
        case "a:lock_enable":
            show(.pin(TGPinForm(kind: .enable, title: t("Enable app lock"),
                                fields: [TGPinField(label: t("PIN o contraseña")), TGPinField(label: t("Repetir"))],
                                action: t("Enable app lock"),
                                note: t("Remember this password. It is separate from your Telegram password and cannot be recovered."))))
        case "a:lock_change":
            show(.pin(TGPinForm(kind: .change, title: t("Change app password"),
                                fields: [TGPinField(label: t("PIN o contraseña")), TGPinField(label: t("Change app password"), hint: "••••"),
                                         TGPinField(label: t("Repetir"))],
                                action: t("Guardar"))))
        case "a:lock_disable":
            show(.pin(TGPinForm(kind: .disable, title: t("Disable app lock"), fields: [TGPinField(label: t("PIN o contraseña"))],
                                action: t("Disable app lock"))))
        case "a:lock_now":
            // The core says so with its lock event, and the lock screen comes over everything.
            _ = await call { try await api.lockNow() }
        case "a:siri": await siri()
        case "a:emoji_status": emojiStatus()
        case "a:edit_account": show(.accountEditor)
        case "a:name_color", "a:profile_color": profileStyle(String(key.dropFirst(2)))
        default:
            if key.hasPrefix("c:") { accountMenu(String(key.dropFirst(2))) }
        }
    }

    /// What can be done with an account (accountsSection): use it, move it up, its alias, sign it out.
    private func accountMenu(_ key: String) {
        guard let index = store.accounts.firstIndex(where: { $0.key == key }) else { return }
        let account = store.accounts[index]
        var items: [TGSettingItem] = []
        if !account.current {
            items.append(TGSettingItem(text: t("Usar")) { [weak self] in await self?.store.select(account) })
        }
        if index > 0 {
            items.append(TGSettingItem(text: t("Subir")) { [weak self] in await self?.moveUp(key) })
        }
        items.append(TGSettingItem(text: t("Alias")) { [weak self] in
            guard let self else { return }
            show(.prompt(TGSettingPrompt(key: "alias:" + key, title: t("Alias"), value: account.alias,
                                         placeholder: t("Nombre visible solo en este dispositivo"), limit: 64)))
        })
        items.append(TGSettingItem(text: t("Cerrar sesion"), danger: true) { [weak self] in
            guard let self else { return }
            ask(TGSettingQuestion(text: t("¿Cerrar la sesion de esta cuenta en este dispositivo?"), danger: true) { [weak self] in
                guard let self else { return }
                _ = await call { try await self.api.logout(key: .string(key)) }
            })
        })
        show(.actions(name: "account-" + key, title: tgAccountName(account), items: items))
    }

    private func moveUp(_ key: String) async {
        var keys = store.accounts.map(\.key)
        guard let index = keys.firstIndex(of: key), index > 0 else { return }
        keys.swapAt(index - 1, index)
        guard let list = await call({ try await api.accountReorder(keys: .array(keys.map { .string($0) })) }), list.array != nil else { return }
        store.adopt(accounts: list)
    }

    /// A form of the app lock was sent: false keeps it open (the passwords differ, or the core said no).
    func pin(_ form: TGPinForm, _ typed: [String]) async -> Bool {
        func mismatch() -> Bool {
            store.toast = t("The passwords do not match.")
            TGHaptics.error()
            return false
        }
        let result: JSONValue?
        switch form.kind {
        case .enable:
            guard typed.count == 2 else { return false }
            if typed[0] != typed[1] { return mismatch() }
            result = await call { try await api.lockSet(pin: .string(typed[0])) }
        case .change:
            guard typed.count == 3 else { return false }
            if typed[1] != typed[2] { return mismatch() }
            result = await call { try await api.lockSet(pin: .string(typed[1]), current: .string(typed[0])) }
        case .disable:
            guard let pin = typed.first else { return false }
            result = await call { try await api.lockRemove(pin: .string(pin)) }
        }
        guard let result, result.object != nil else { return false }
        store.adopt(lock: result)
        if form.kind == .change { store.toast = t("Saved.") }
        TGHaptics.success()
        return true
    }

    /// «Nombres de chats para Siri»: the account's chats, those Siri knows ticked.
    private func siri() async {
        guard let list = await call({ try await api.siriChats(account: owner) })?.array else { return }
        show(.siri(list.compactMap { item in
            item["id"]?.int.map { TGSiriChat(id: $0, name: item["name"]?.string ?? "", selected: item["selected"]?.bool ?? false) }
        }))
    }

    /// Its «Guardar».
    func saveSiri(_ chosen: Set<Int64>) async -> Bool {
        let peers = JSONValue.array(chosen.sorted().map { .number(Double($0)) })
        return await call({ try await api.siriChats(account: owner, peers: peers) }) != nil
    }

    /// «Emoji status»: the custom emoji at once, or first whether to change or remove the one in use.
    private func emojiStatus() {
        let status = premium?["emoji_status"]?["id"]?.string ?? ""
        if status.isEmpty {
            show(.emojiStatus)
            return
        }
        show(.actions(name: "emoji-status", title: t("Emoji status"), items: [
            TGSettingItem(text: t("Choose")) { [weak self] in self?.show(.emojiStatus) },
            TGSettingItem(text: t("Remove"), danger: true) { [weak self] in await self?.setStatus(nil, nil) },
        ]))
    }

    /// A custom emoji was chosen: for how long.
    func statusChosen(_ id: String) {
        show(.actions(name: "status-duration", title: t("Emoji status"), items: tgStatusDurations.map { label, seconds in
            TGSettingItem(text: t(label)) { [weak self] in await self?.setStatus(id, seconds) }
        }))
    }

    private func setStatus(_ id: String?, _ seconds: Int?) async {
        guard let result = await call({
            try await api.setEmojiStatus(id: id.map { .string($0) }, duration: seconds.map { .number(Double($0)) })
        }), result.object != nil else { return }
        premium = result
        TGHaptics.success()
    }

    /// 4.1 (point 16): «Name color» and «Profile color» open Telegram's «Profile / Name» screen; once it goes,
    /// «Telegram Premium» shows what was applied there.
    private func profileStyle(_ field: String) {
        show(.profileStyle(field))
        // 5.1: after it goes. `then` closed the screen it had just opened, so it never appeared.
        afterSheet { [weak self] in
            guard let self, let data = await self.call({ try await self.api.premiumSettings() }), data.object != nil else { return }
            self.premium = data
        }
    }

    /// One of them chosen, or nil for the default.
    func setColor(_ field: String, _ id: Int?) async {
        guard let result = await call({ try await api.setColor(field: .string(field), color: id.map { .number(Double($0)) }) }),
              result.object != nil else { return }
        premium = result
        TGHaptics.success()
    }
}
