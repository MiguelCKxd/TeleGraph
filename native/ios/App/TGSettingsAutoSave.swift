import SwiftUI

/// 4.3 (punto 22): Telegram's «Guardar en Fotos», synchronized with the account. Private chats, groups
/// and channels each save photos, videos (up to a size) or nothing; chats can have their own exception.
let tgAutoSaveKinds: [(String, String)] = [("users", "Private chats"), ("chats", "Groups"), ("broadcasts", "Channels")]
let tgAutoSaveSizes: [(Int, String)] = [(1 << 20, "1 MB"), (5 << 20, "5 MB"), (10 << 20, "10 MB"), (50 << 20, "50 MB"),
                                        (100 << 20, "100 MB"), (500 << 20, "500 MB"), (1 << 30, "1 GB"),
                                        (2 << 30, "2 GB"), (4 << 30, "4 GB")]
let tgAutoSaveDefaultSize = 100 << 20

@available(iOS 17.0, *)
extension TGSettings {
    func autoSaveSections() -> [TGSettingSection] {
        guard autoSave.object != nil else { return [] }
        let title = t("Save to Photos")
        var sections = tgAutoSaveKinds.map { kind, label -> TGSettingSection in
            let own = autoSave[kind]
            var rows: [TGSettingRow] = [
                .toggle(key: "as:\(kind)|photos", label: t("Photos"), on: own?["photos"]?.bool == true),
                .toggle(key: "as:\(kind)|videos", label: t("Videos"), on: own?["videos"]?.bool == true),
            ]
            if own?["videos"]?.bool == true {
                rows.append(sizeChoice("as:\(kind)|video_max_size", own))
            }
            return TGSettingSection(title: title + " · " + t(label), rows: rows)
        }
        let exceptions = autoSave["exceptions"]?.array ?? []
        // 4.3 (punto 21): each chat opens its own form; «Add exception» picks one more, as in Telegram.
        var rows: [TGSettingRow] = [.button(key: "a:auto_save_add", label: t("Add exception"))]
        rows += exceptions.compactMap { item in
            guard let peer = item["peer"]?.int else { return nil }
            let name = item["name"]?.string ?? ""
            return .link(key: "axe:\(peer)", label: name.isEmpty ? String(peer) : name, value: autoSaveSummary(item))
        }
        if !exceptions.isEmpty {
            rows.append(.button(key: "a:auto_save_clear", label: t("Delete all exceptions"), danger: true))
        }
        sections.append(TGSettingSection(title: title + " · " + t("Exceptions"), rows: rows))
        return sections
    }

    private func sizeChoice(_ key: String, _ own: JSONValue?) -> TGSettingRow {
        let size = own?["video_max_size"]?.int.map { Int($0) } ?? tgAutoSaveDefaultSize
        return .choice(key: key, label: t("Maximum video size"), value: String(size),
                       options: tgAutoSaveSizes.map { TGSettingOption(value: String($0.0), label: $0.1) }, numeric: true)
    }

    /// «Photos and videos · 100 MB», «Photos», «Never»…
    private func autoSaveSummary(_ item: JSONValue) -> String {
        let size = item["video_max_size"]?.int.map { Int($0) } ?? tgAutoSaveDefaultSize
        let limit = tgAutoSaveSizes.first { $0.0 == size }?.1 ?? ""
        switch (item["photos"]?.bool == true, item["videos"]?.bool == true) {
        case (true, true): return t("Photos and videos") + " · " + limit
        case (true, false): return t("Photos")
        case (false, true): return t("Videos") + " · " + limit
        default: return t("Never")
        }
    }

    func loadAutoSave() async {
        if let data = await call({ try await api.autoSave() }), data.object != nil { autoSave = data }
    }

    /// `as:<kind>|<field>` (one of the three groups); a chat's exception has its own form (TGSettingsExceptions).
    func setAutoSave(_ prefix: String, _ name: String, _ value: JSONValue) async -> Bool {
        if prefix == "ax" { return false }
        guard let split = name.lastIndex(of: "|") else { return false }
        let kind = String(name[..<split]), field = String(name[name.index(after: split)...])
        var own = autoSave[kind]?.object ?? [:]
        switch field {
        case "photos", "videos": own[field] = .bool(value.bool ?? false)
        case "video_max_size": own[field] = .number(Double(value.string.flatMap(Int.init) ?? value.int.map { Int($0) } ?? tgAutoSaveDefaultSize))
        default: return false
        }
        return await adoptAutoSave {
            try await self.api.setAutoSave(kind: .string(kind), photos: own["photos"] ?? .bool(false),
                                           videos: own["videos"] ?? .bool(false),
                                           videoMaxSize: own["video_max_size"] ?? .number(Double(tgAutoSaveDefaultSize)))
        }
    }

    func clearAutoSaveExceptions() {
        ask(TGSettingQuestion(text: t("Delete all exceptions?"), danger: true) { [weak self] in
            guard let self else { return }
            _ = await self.adoptAutoSave { try await self.api.clearAutoSaveExceptions() }
        })
    }

    private func adoptAutoSave(_ work: () async throws -> JSONValue) async -> Bool {
        guard let data = await call(work), data.object != nil else { return false }
        autoSave = data
        return true
    }
}
