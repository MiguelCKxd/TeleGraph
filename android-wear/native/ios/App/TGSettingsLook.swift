// 4.0 phase 3p: «Personalización» and «App logos» of Settings (app.js pages.customization, designsSection,
// nativeOptionsSection, appearanceSection's corners and backgrounds, effectsSection and logoSettings): what their
// rows show and what they do. «Todos los chats» opens the background sheets of TGWallpapers for every chat; the
// views are TGSettingsViews.swift's. As native/android/App/TGSettingsLook.kt.
import Foundation

/// App logos' catalogue (api_logo_catalogue): each variant's name, and the colours.
public struct TGLogoCatalogue: Hashable, Sendable {
    let variants: [TGSettingOption]
    let colors: [String]
}

/// «Opciones de los diseños Clásico y Moderno» (native_ui.NATIVE_OPTIONS): the lists, then the switches.
private let tgNativeChoices: [(String, String, [(String, String)])] = [
    ("material", "Material de barras y menús", [("solid", "Opaco"), ("translucent", "Translúcido")]),
    ("motion", "Velocidad de los movimientos", [("normal", "Normal"), ("fast", "Rápida"), ("gentle", "Suave")]),
]
private let tgNativeFlags = [("haptics", "Vibración", true), ("floating_button", "Botón flotante", true),
                             // 4.0.1: Telegram's folder tags and Modern's transparent bars. The bottom tabs are
                             // Appearance's «Navegación» since 4.1 (one setting for every design).
                             ("folder_tags", "Folder tags in the chat list", false),
                             ("transparent", "Transparent mode (Modern)", false)]

/// The effects (effectsSection): each group's title, its switches and its sizes with their most (core EFFECT_LIMITS).
private let tgEffectGroups: [(String, [(String, String)], [(String, String, Int)])] = [
    ("Message text", [("text_bold", "Bold"), ("text_italic", "Italic"), ("text_strike", "Strikethrough"), ("text_uppercase", "Capitals")],
     [("text_underline", "Underline", 32), ("text_shadow", "Shadow", 32), ("text_border", "Border", 16)]),
    ("Buttons", [], [("button_border", "Border", 48), ("button_shadow", "Shadow", 48)]),
    ("Panels and controls", [], [("menu_border", "Border", 48), ("menu_shadow", "Shadow", 48)]),
]

/// The logo's colours, by key (logoSettings' paletteLabels).
private let tgLogoColours = ["default": "Default", "light": "Light", "orange": "Orange", "blue": "Blue", "red": "Red",
                             "pink": "Pink", "monochrome": "Monochrome"]

/// The logo of the default icon (native_logos.NATIVE_LOGOS['default']), for an appearance that names none.
private let tgDefaultLogo = ["variant": "title-short", "color": "default", "theme": "dark"]

@available(iOS 17.0, *)
extension TGSettings {
    private func lookText(_ key: String) -> String { look[key]?.string ?? "" }
    private var native: [String: JSONValue] { look["native"]?.object ?? [:] }
    private var effects: [String: JSONValue] { look["effects"]?.object ?? [:] }

    // MARK: what «Personalización» shows

    func customizationSections() -> [TGSettingSection] {
        let designs = TGSettingSection(title: "", rows: [
            .choice(key: "d:design", label: t("Diseños"), value: store.theme.design,
                    options: TGDesign.builtin.map { TGSettingOption(value: $0.id, label: t($0.name)) }),
            .note(key: "d:note", text: t("Pronto podrás crear, guardar, nombrar y compartir tus propios diseños.")),
        ])
        var options: [TGSettingRow] = tgNativeChoices.map { key, label, choices in
            .choice(key: "n:" + key, label: t(label), value: native[key]?.string ?? choices[0].0,
                    options: choices.map { TGSettingOption(value: $0.0, label: t($0.1)) })
        }
        options += tgNativeFlags.map { key, label, fallback in .toggle(key: "n:" + key, label: t(label), on: native[key]?.bool ?? fallback) }
        options.append(.note(key: "n:note", text: t("Solo en los diseños Clásico y Moderno. Todos los demás ajustes de apariencia y personalización se aplican a todos los diseños.")))
        let main = TGSettingSection(title: "", rows: [
            .link(key: "a:logos", label: t("App logos"), value: ""),
            .toggle(key: "l:native_dialogs", label: t("Usar más diálogos del sistema"), on: look["native_dialogs"]?.bool == true),
            .toggle(key: "s:reduce_animations", label: t("Disable all animations"), on: bool("reduce_animations"),
                    note: t("Animated emoji, stickers, transitions and effects stay still, so the app runs smoothly on slower devices. Off by default.")),
        ])
        let most = values["radius_max"]?.int.map { Int($0) } ?? 48
        let corners = TGSettingSection(title: t("Corners"), rows: [("bubble_radius", "Bubble corners"), ("button_radius", "Button corners"),
                                                                   ("menu_radius", "Menu corners")].map { key, label in
            .number(key: "s:" + key, label: t(label), value: values[key]?.int.map { Int($0) } ?? 0, min: 0, max: most, nonzeroMin: 0)
        })
        let menus = TGSettingSection(title: t("Action menus"), rows: TGMenuSurface.allCases.map { surface in
            .link(key: "a:" + surface.rawValue, label: surface.title(store), value: "")
        })
        return [designs, TGSettingSection(title: t("Opciones de los diseños Clásico y Moderno"), rows: options), main, menus, corners,
                TGSettingSection(title: t("Backgrounds"), rows: backgrounds())]
            + effectSections()
            + [TGSettingSection(title: "", rows: [.button(key: "a:reset:customization", label: t("Restablecer ajustes de personalización"))])]
    }

    /// «Fondos»: every chat's background, following Telegram's, and the interface's picture with its brightness.
    private func backgrounds() -> [TGSettingRow] {
        var rows: [TGSettingRow] = [
            .link(key: "a:chat_themes", label: t("Telegram chat themes"), value: ""),
            .link(key: "a:wallpaper_all", label: t("All chats in this app"), value: ""),
            .toggle(key: "b:follow", label: t("Use Telegram chat backgrounds when available"),
                    on: look["chat_wallpapers"]?["_follow"]?.bool == true),
            .button(key: "a:background_image", label: t("Interface background image")),
        ]
        if !lookText("background").isEmpty {
            let dim = look["dim"]?.int.map { Int($0) } ?? 55
            rows += [
                .button(key: "a:background_remove", label: t("Remove"), danger: true),
                .number(key: "b:brightness", label: t("Brightness"), value: 100 - dim, min: 0, max: 100, nonzeroMin: 0),
            ]
        }
        rows += [
            .toggle(key: "l:background_sync", label: t("Sync the background with my other TG-ASCII devices"),
                    on: look["background_sync"]?.bool == true),
            .note(key: "b:note", text: t("Chat backgrounds: ⋯ in each chat › Chat background. They can stay on this device, appear on all your devices, or also for the other person.")),
        ]
        return rows
    }

    /// The effects: the message text's switches, then each size with its colour ("" follows the theme).
    private func effectSections() -> [TGSettingSection] {
        tgEffectGroups.enumerated().map { index, group in
            let (title, flags, sizes) = group
            var rows: [TGSettingRow] = flags.map { key, label in .toggle(key: "e:" + key, label: t(label), on: effects[key]?.bool == true) }
            for (key, label, most) in sizes {
                let name = t(label) + " (px)"
                rows.append(.number(key: "e:" + key, label: name, value: effects[key]?.int.map { Int($0) } ?? 0, min: 0, max: most, nonzeroMin: 0))
                rows.append(.colour(key: "e:" + key + "_color", label: name + " · " + t("Color"),
                                    value: effects[key + "_color"]?.string ?? "", fallback: "text"))
            }
            if index == tgEffectGroups.count - 1 {
                rows.append(.note(key: "e:note", text: t("Zero disables the effect. Empty colors follow the theme. Text outlines and shadows apply to messages; controls keep their native interactions.")))
            }
            return TGSettingSection(title: t(title), rows: rows)
        }
    }

    // MARK: what «App logos» shows

    /// The logo in use: its variant, colour and theme.
    private var savedLogo: [String: String] {
        var logo = tgDefaultLogo
        for key in logo.keys { if let value = look["brand_logo"]?[key]?.string, !value.isEmpty { logo[key] = value } }
        return logo
    }

    func logoSections() -> [TGSettingSection] {
        let icons = TGSettingSection(title: "", rows: [
            .link(key: "a:home_icons", label: t("Custom app icon"), value: "")
        ])
        guard let logos else {
            return [icons, TGSettingSection(title: "", rows: [logosFailed
                ? .button(key: "a:logo_retry", label: t("Reintentar"))
                : .note(key: "o:loading", text: t("Cargando..."))])]
        }
        let draft = logoDraft ?? savedLogo
        let colours = logos.colors.map { TGSettingOption(value: $0, label: t(tgLogoColours[$0] ?? $0)) }
        let themes = [TGSettingOption(value: "dark", label: t("Oscuro")), TGSettingOption(value: "light", label: t("Claro"))]
        func name(_ options: [TGSettingOption], _ value: String?) -> String? { options.first { $0.value == value }?.label }
        let saved = savedLogo
        let selected = lookText("brand_photo").isEmpty
            ? [name(logos.variants, saved["variant"]) ?? "Tg-Gr", name(colours, saved["color"]) ?? t("Default"),
               t(saved["theme"] == "light" ? "Claro" : "Oscuro")].joined(separator: " · ")
            : t("Image")
        var rows: [TGSettingRow] = [
            .choice(key: "o:variant", label: "TeleGraph", value: draft["variant"] ?? "", options: logos.variants),
            .choice(key: "o:color", label: t("Color"), value: draft["color"] ?? "", options: colours),
            .choice(key: "o:theme", label: t("Tema"), value: draft["theme"] ?? "", options: themes),
            .picture(key: "o:preview", label: name(logos.variants, draft["variant"]) ?? "TeleGraph", path: "/logo",
                     query: draft.merging(["face": "3"]) { $1 }),
            .button(key: "a:logo_apply", label: t("Apply")),
            .info(key: "o:selected", label: t("Selected"), value: selected),
            .button(key: "a:logo_image", label: t("Image")),
        ]
        if !lookText("brand_photo").isEmpty { rows.append(.button(key: "a:logo_remove", label: t("Remove"), danger: true)) }
        return [icons, TGSettingSection(title: "", rows: rows)]
    }

    /// The catalogue, once.
    func loadLogos() async {
        guard logos == nil else { return }
        logosFailed = false
        guard let data = await call({ try await api.logoCatalogue() }), data.object != nil else {
            logosFailed = current()
            return
        }
        let variants = (data["variants"]?.array ?? []).compactMap { pair -> TGSettingOption? in
            guard let key = pair.array?.first?.string else { return nil }
            return TGSettingOption(value: key, label: pair.array?.dropFirst().first?.string ?? key)
        }
        logos = TGLogoCatalogue(variants: variants, colors: (data["colors"]?.array ?? []).compactMap(\.string))
    }

    // MARK: what a row does

    /// Saves what a key of phase 3p says; false for a prefix that is not one of them.
    func lookSet(_ prefix: String, _ name: String, _ value: JSONValue) async -> Bool {
        switch prefix {
        case "d":
            guard let id = value.string, id != store.theme.design else { return true }
            // The other native design opens Settings here again; the web one shows its own.
            store.reopen = TGReopen(design: id, route: .settings(TGSettingsTab.customization.rawValue))
            await store.setDesign(id)
            return true
        // Chats presents the inverse of the native preference shared with earlier versions.
        case "n" where name == "keep_picker":
            return await saveLook(.object(["native": .object(["close_picker": .bool(value.bool != true)])]))
        case "n": return await saveLook(.object(["native": .object([name: value])]))
        case "e": return await saveLook(.object(["effects": .object([name: value])]))
        case "b" where name == "brightness":
            return await saveLook(.object(["dim": .number(Double(100 - (value.int.map { Int($0) } ?? 45)))]))
        case "b" where name == "follow":
            guard let owner = account,
                  let result = await call({ try await api.followChatWallpapers(account: .string(owner), enabled: value) }) else { return false }
            await adopt(look: result)
            return true
        case "o":
            var draft = logoDraft ?? savedLogo
            draft[name] = value.string ?? ""
            logoDraft = draft
            return true
        default: return false
        }
    }

    /// A button of phase 3p; false for another one.
    func lookAct(_ key: String) async -> Bool {
        switch key {
        case "a:logos": select(.logos)
        case "a:logo_retry": await loadLogos()
        case "a:chat_themes": store.wallpapers.open(TGChat.allChats(t("All chats in this app")), themes: true)
        case "a:wallpaper_all": store.wallpapers.open(TGChat.allChats(t("All chats in this app")))
        case "a:background_image":
            show(.actions(name: "background", title: t("Background"), items: [
                TGSettingItem(text: t("Only on this device")) { [weak self] in self?.pick("background:") },
                TGSettingItem(text: t("On all my TG-ASCII devices")) { [weak self] in self?.pick("background:devices") },
            ]))
        case "a:background_remove":
            if let result = await call({ try await api.clearBackground() }) { await adopt(look: result) }
        case "a:logo_apply":
            let draft = logoDraft ?? savedLogo
            let logo = JSONValue.object(draft.mapValues { .string($0) })
            if await saveLook(.object(["brand_logo": logo, "apply_native_logo": .bool(true)])) {
                logoDraft = nil
                TGHaptics.success()
            }
        case "a:home_icons": show(.homeIcons)
        case "a:logo_image": pick("logo")
        case "a:logo_remove": await saveLook(.object(["brand_photo": .string("")]))
        default: return false
        }
        return true
    }

    private func pick(_ target: String) {
        pickingFor = target
        picking = true
    }

    /// The picture the system's picker gave: staged in the core, then the interface's background or the logo.
    func picked(_ file: URL) async {
        guard current() else { return }
        let target = pickingFor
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
        let result: JSONValue?
        if target == "logo" {
            result = await call { try await api.setLogoPhoto(key: .string(key), account: owner) }
        } else {
            store.toast = t("Cargando...")
            result = await call { try await api.setBackground(key: .string(key), target: .string("interface"),
                                                              sync: .string(String(target.dropFirst("background:".count))), account: owner) }
        }
        guard let result else { return }
        await adopt(look: result)
        TGHaptics.success()
    }
}
