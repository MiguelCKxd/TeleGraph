// 4.0 phase 3p: «Personalización» and «App logos» of Settings (app.js pages.customization, designsSection,
// nativeOptionsSection, appearanceSection's corners and backgrounds, effectsSection and logoSettings): what their
// rows show and what they do. «Todos los chats» opens the background sheets of TGWallpapers for every chat; the
// views are TGSettingsViews.kt's. No Compose here: the JVM test runs it. As native/ios/App/TGSettingsLook.swift.
package org.tgas.nativeui

import org.json.JSONArray
import org.json.JSONObject

/** App logos' catalogue (api_logo_catalogue): each variant's name, and the colours. */
data class TGLogoCatalogue(val variants: List<TGSettingOption>, val colors: List<String>)

/**
 * The designs that come with the app (designs.py BUILTIN): what the native menus and «Diseños» offer. «Web»
 * makes the app shell swap the window back to the web interface. (Here since phase 3p, out of TGTheme.kt's Compose.)
 */
data class TGDesign(val id: String, val name: String) {
    companion object {
        val BUILTIN = listOf(TGDesign("web", "Web"), TGDesign("classic", "Clásico"), TGDesign("modern", "Moderno"))
    }
}

/** Phase 3p: the screen a native design chosen in Settings opens again ([TGStore.reopen]). */
data class TGReopen(val design: String, val tab: TGSettingsTab, val until: Long = System.currentTimeMillis() + 10_000)

/** «Opciones de los diseños Clásico y Moderno» (native_ui.NATIVE_OPTIONS): the lists, then the switches. */
private val NATIVE_CHOICES = listOf(
    Triple("material", "Material de barras y menús", listOf("solid" to "Opaco", "translucent" to "Translúcido")),
    Triple("motion", "Velocidad de los movimientos", listOf("normal" to "Normal", "fast" to "Rápida", "gentle" to "Suave")),
)
private val NATIVE_FLAGS = listOf(Triple("haptics", "Vibración", true), Triple("floating_button", "Botón flotante", true),
    // 4.0.1: Telegram's folder tags and Modern's transparent bars. The bottom tabs are Appearance's «Navegación»
    // since 4.1 (one setting for every design).
    Triple("folder_tags", "Folder tags in the chat list", false),
    Triple("transparent", "Transparent mode (Modern)", false))

/** A group of effects (effectsSection): its title, its switches and its sizes with their most (core EFFECT_LIMITS). */
private class TGEffectGroup(val title: String, val flags: List<Pair<String, String>>, val sizes: List<Triple<String, String, Int>>)

private val EFFECT_GROUPS = listOf(
    TGEffectGroup("Message text", listOf("text_bold" to "Bold", "text_italic" to "Italic", "text_strike" to "Strikethrough",
        "text_uppercase" to "Capitals"),
        listOf(Triple("text_underline", "Underline", 32), Triple("text_shadow", "Shadow", 32), Triple("text_border", "Border", 16))),
    TGEffectGroup("Buttons", emptyList(), listOf(Triple("button_border", "Border", 48), Triple("button_shadow", "Shadow", 48))),
    TGEffectGroup("Panels and controls", emptyList(), listOf(Triple("menu_border", "Border", 48), Triple("menu_shadow", "Shadow", 48))),
)

/** The logo's colours, by key (logoSettings' paletteLabels). */
private val LOGO_COLOURS = mapOf("default" to "Default", "light" to "Light", "orange" to "Orange", "blue" to "Blue", "red" to "Red",
    "pink" to "Pink", "monochrome" to "Monochrome")

/** The logo of the default icon (native_logos.NATIVE_LOGOS['default']), for an appearance that names none. */
private val DEFAULT_LOGO = mapOf("variant" to "title-short", "color" to "default", "theme" to "dark")

private fun TGSettings.lookText(key: String): String = (look(key) as? String).orEmpty()
private fun TGSettings.part(key: String): JSONObject = state.value.look.optJSONObject(key) ?: JSONObject()
private fun JSONObject.int(key: String): Int? = (opt(key) as? kotlin.Number)?.toInt()

/** The design in use: «classic» or «modern» here. */
private val TGSettings.design: String get() = shell.state.value.look["design"] as? String ?: "classic"

// ---- what «Personalización» shows

internal fun TGSettings.customizationSections(): List<TGSettingSection> {
    val designs = TGSettingSection("", listOf(
        TGSettingRow.Choice("d:design", t("Diseños"), design, TGDesign.BUILTIN.map { TGSettingOption(it.id, t(it.name)) }),
        TGSettingRow.Note("d:note", t("Pronto podrás crear, guardar, nombrar y compartir tus propios diseños.")),
    ))
    val native = part("native")
    val options = NATIVE_CHOICES.map { (key, label, choices) ->
        TGSettingRow.Choice("n:$key", t(label), (native.opt(key) as? String) ?: choices[0].first,
            choices.map { TGSettingOption(it.first, t(it.second)) })
    } + NATIVE_FLAGS.map { (key, label, fallback) -> TGSettingRow.Toggle("n:$key", t(label), native.opt(key) as? Boolean ?: fallback) } +
        TGSettingRow.Note("n:note", t("Solo en los diseños Clásico y Moderno. Todos los demás ajustes de apariencia y personalización se aplican a todos los diseños."))
    val main = TGSettingSection("", listOf(
        TGSettingRow.Link("a:logos", t("App logos"), ""),
        TGSettingRow.Toggle("l:native_dialogs", t("Usar más diálogos del sistema"), look("native_dialogs") == true),
        TGSettingRow.Toggle("s:reduce_animations", t("Disable all animations"), bool("reduce_animations"),
            t("Animated emoji, stickers, transitions and effects stay still, so the app runs smoothly on slower devices. Off by default.")),
    ))
    val most = (value("radius_max") as? kotlin.Number)?.toInt() ?: 48
    val corners = TGSettingSection(t("Corners"), listOf("bubble_radius" to "Bubble corners", "button_radius" to "Button corners",
        "menu_radius" to "Menu corners").map { (key, label) ->
        TGSettingRow.Number("s:$key", t(label), (value(key) as? kotlin.Number)?.toInt() ?: 0, 0, most, nonzeroMin = 0)
    })
    return listOf(designs, TGSettingSection(t("Opciones de los diseños Clásico y Moderno"), options), main,
        TGSettingSection(t("Action menus"), TGActionMenu.entries.map { menu ->
            TGSettingRow.Button("a:" + menu.field, t(menu.title))
        }), corners,
        TGSettingSection(t("Backgrounds"), backgrounds())) + effectSections() +
        TGSettingSection("", listOf(TGSettingRow.Button("a:reset:customization", t("Restablecer ajustes de personalización"))))
}

/** «Fondos»: every chat's background, following Telegram's, and the interface's picture with its brightness. */
private fun TGSettings.backgrounds(): List<TGSettingRow> {
    val rows = mutableListOf<TGSettingRow>(
        TGSettingRow.Link("a:chat_themes", t("Telegram chat themes"), ""),
        TGSettingRow.Link("a:wallpaper_all", t("All chats in this app"), ""),
        TGSettingRow.Toggle("b:follow", t("Use Telegram chat backgrounds when available"),
            part("chat_wallpapers").opt("_follow") == true),
        TGSettingRow.Button("a:background_image", t("Interface background image")),
    )
    if (lookText("background").isNotEmpty()) {
        val dim = state.value.look.int("dim") ?: 55
        rows += TGSettingRow.Button("a:background_remove", t("Remove"), danger = true)
        rows += TGSettingRow.Number("b:brightness", t("Brightness"), 100 - dim, 0, 100, nonzeroMin = 0)
    }
    rows += TGSettingRow.Toggle("l:background_sync", t("Sync the background with my other TG-ASCII devices"), look("background_sync") == true)
    rows += TGSettingRow.Note("b:note", t("Chat backgrounds: ⋯ in each chat › Chat background. They can stay on this device, appear on all your devices, or also for the other person."))
    return rows
}

/** The effects: the message text's switches, then each size with its colour ("" follows the theme). */
private fun TGSettings.effectSections(): List<TGSettingSection> {
    val effects = part("effects")
    return EFFECT_GROUPS.mapIndexed { index, group ->
        val rows = group.flags.map { (key, label) -> TGSettingRow.Toggle("e:$key", t(label), effects.opt(key) == true) }.toMutableList<TGSettingRow>()
        for ((key, label, most) in group.sizes) {
            val name = t(label) + " (px)"
            rows += TGSettingRow.Number("e:$key", name, effects.int(key) ?: 0, 0, most, nonzeroMin = 0)
            rows += TGSettingRow.Colour("e:${key}_color", name + " · " + t("Color"), (effects.opt(key + "_color") as? String).orEmpty(), "text")
        }
        if (index == EFFECT_GROUPS.lastIndex) {
            rows += TGSettingRow.Note("e:note", t("Zero disables the effect. Empty colors follow the theme. Text outlines and shadows apply to messages; controls keep their native interactions."))
        }
        TGSettingSection(t(group.title), rows)
    }
}

// ---- what «App logos» shows

/** The logo in use: its variant, colour and theme. */
private val TGSettings.savedLogo: Map<String, String>
    get() {
        val saved = part("brand_logo")
        return DEFAULT_LOGO.mapValues { (key, fallback) -> (saved.opt(key) as? String)?.takeIf { it.isNotEmpty() } ?: fallback }
    }

internal fun TGSettings.logoSections(): List<TGSettingSection> {
    val now = state.value
    // Local Home icons stay accessible even when the network catalogue is unavailable.
    val personal = TGSettingSection("", listOf(TGSettingRow.Link("a:home_icons", t("Custom app icon"), "")))
    val logos = now.logos ?: return listOf(personal, TGSettingSection("", listOf(
        if (now.logosFailed) TGSettingRow.Button("a:logo_retry", t("Reintentar")) else TGSettingRow.Note("o:loading", t("Cargando...")),
    )))
    val draft = now.logoDraft ?: savedLogo
    val colours = logos.colors.map { TGSettingOption(it, t(LOGO_COLOURS[it] ?: it)) }
    val themes = listOf(TGSettingOption("dark", t("Oscuro")), TGSettingOption("light", t("Claro")))
    fun name(options: List<TGSettingOption>, value: String?) = options.firstOrNull { it.value == value }?.label
    val saved = savedLogo
    val photo = lookText("brand_photo").isNotEmpty()
    val selected = if (photo) t("Image") else listOf(name(logos.variants, saved["variant"]) ?: "Tg-Gr",
        name(colours, saved["color"]) ?: t("Default"), t(if (saved["theme"] == "light") "Claro" else "Oscuro")).joinToString(" · ")
    val rows = mutableListOf(
        TGSettingRow.Choice("o:variant", "TeleGraph", draft["variant"].orEmpty(), logos.variants),
        TGSettingRow.Choice("o:color", t("Color"), draft["color"].orEmpty(), colours),
        TGSettingRow.Choice("o:theme", t("Tema"), draft["theme"].orEmpty(), themes),
        TGSettingRow.Picture("o:preview", name(logos.variants, draft["variant"]) ?: "TeleGraph", "/logo", draft + ("face" to "3")),
        TGSettingRow.Button("a:logo_apply", t("Apply")),
        TGSettingRow.Info("o:selected", t("Selected"), selected),
        TGSettingRow.Button("a:logo_image", t("Image")),
    )
    if (photo) rows += TGSettingRow.Button("a:logo_remove", t("Remove"), danger = true)
    return listOf(personal, TGSettingSection("", rows))
}

/** The catalogue, once. */
internal suspend fun TGSettings.loadLogos(quiet: Boolean = false) {
    if (state.value.logos != null) return
    // 5.1: fetched ahead for a search, it does not turn «Reintentar» back into «Cargando...».
    if (!quiet) update { it.copy(logosFailed = false) }
    val data = ask(quiet) { api.logoCatalogue() as? JSONObject }
    if (data == null) {
        update { it.copy(logosFailed = current()) }
        return
    }
    val pairs = data.optJSONArray("variants") ?: JSONArray()
    val variants = (0 until pairs.length()).mapNotNull { index ->
        val pair = pairs.optJSONArray(index) ?: return@mapNotNull null
        val key = pair.optString(0).ifEmpty { return@mapNotNull null }
        TGSettingOption(key, pair.optString(1).ifEmpty { key })
    }
    val colors = data.optJSONArray("colors") ?: JSONArray()
    update { it.copy(logos = TGLogoCatalogue(variants, (0 until colors.length()).map { colors.optString(it) })) }
}

// ---- what a row does

/** Saves what a key of phase 3p says; false for a prefix that is not one of them. */
internal suspend fun TGSettings.lookSet(prefix: String, name: String, value: Any): Boolean = when (prefix) {
    "d" -> {
        val id = value as? String
        if (id != null && id != design) {
            // The other native design opens Settings here again; the web one shows its own.
            shell.reopen = TGReopen(id, TGSettingsTab.CUSTOMIZATION)
            shell.setDesign(id)
        }
        true
    }
    // Chats presents the inverse of the native preference shared with earlier versions.
    "n" -> saveLook(JSONObject().put("native", if (name == "keep_picker") JSONObject().put("close_picker", value != true)
        else JSONObject().put(name, value)))
    "e" -> saveLook(JSONObject().put("effects", JSONObject().put(name, value)))
    "b" -> when (name) {
        "brightness" -> saveLook(JSONObject().put("dim", 100 - ((value as? kotlin.Number)?.toInt() ?: 45)))
        "follow" -> {
            val owner = account
            val result = if (owner == null) null else call { api.followChatWallpapers(account = owner, enabled = value) }?.getOrNull()
            if (result != null) adopt(result)
            result != null
        }
        else -> false
    }
    "o" -> {
        update { it.copy(logoDraft = (it.logoDraft ?: savedLogo) + (name to (value as? String).orEmpty())) }
        true
    }
    else -> false
}

/** A button of phase 3p; false for another one. */
internal suspend fun TGSettings.lookAct(key: String): Boolean {
    when (key) {
        "a:logos" -> select(TGSettingsTab.LOGOS)
        "a:logo_retry" -> loadLogos()
        "a:chat_themes" -> shell.wallpapers.openThemes(tgAllChats(t("All chats in this app")))
        "a:wallpaper_all" -> shell.wallpapers.open(tgAllChats(t("All chats in this app")))
        "a:background_image" -> show(TGSettingsSheet.Actions("background", t("Background"), listOf(
            TGSettingItem(t("Only on this device")) { pick("background:") },
            TGSettingItem(t("On all my TG-ASCII devices")) { pick("background:devices") },
        )))
        "a:background_remove" -> call { api.clearBackground() }?.getOrNull()?.let { adopt(it) }
        "a:logo_apply" -> {
            val draft = state.value.logoDraft ?: savedLogo
            if (saveLook(JSONObject().put("brand_logo", JSONObject(draft)).put("apply_native_logo", true))) {
                update { it.copy(logoDraft = null) }
                shell.play(TGHaptic.SUCCESS)
            }
        }
        "a:logo_image" -> pick("logo")
        "a:logo_remove" -> saveLook(JSONObject().put("brand_photo", ""))
        else -> return false
    }
    return true
}

/** One picture from the system's picker (the core raises it: `pick_files`), for [target]. */
private suspend fun TGSettings.pick(target: String) {
    if (state.value.picking) return
    update { it.copy(picking = true) }
    val keys = try {
        call { TGAttachment.list(api.pickFiles(kind = "gallery")).map { it.key } }?.getOrNull()
    } finally {
        update { it.copy(picking = false) }
    }
    val key = keys?.firstOrNull() ?: return
    val extra = if (current()) keys.drop(1) else keys
    if (extra.isNotEmpty()) runCatching { api.discardFiles(keys = JSONArray(extra)) }
    if (current()) picked(target, key)
}

/**
 * A picture staged in the core under [key] becomes the logo ([target] «logo») or the interface's background
 * («background:» on this device, «background:devices» on all of them).
 */
internal suspend fun TGSettings.picked(target: String, key: String) {
    val result = if (target == "logo") {
        call { api.setLogoPhoto(key = key, account = owner) }?.getOrNull()
    } else {
        shell.showToast(t("Cargando..."))
        call { api.setBackground(key = key, target = "interface", sync = target.removePrefix("background:"), account = owner) }?.getOrNull()
    }
    if (result == null) return
    adopt(result)
    shell.play(TGHaptic.SUCCESS)
}
