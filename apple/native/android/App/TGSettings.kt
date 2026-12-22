// 4.0 phase 3n: «Ajustes» (app.js settingsView) for both native designs: its sections and its search, what each
// row shows and saves (Core.api_settings and api_appearance) and the sheets it opens: the default reaction,
// checking notifications, both histories and the app's data. Telegram's notification settings (and each chat's)
// are [TGNotifications], which the chat list and the profiles also open. Phase 3o: «Cuenta» and «Telegram
// Premium» (TGSettingsAccount.kt) and «Dispositivos» (TGDevices.kt). Phase 3p: «Personalización» and «App logos»
// (TGSettingsLook.kt). No Compose here: the JVM test runs it. As native/ios/App/TGSettings.swift.
package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.sync.withLock
import org.json.JSONArray
import org.json.JSONObject

/** Per-role overrides are relative to the global preference, including contact card roles. */
data class TGColorMotion(val global: Boolean = false, val csv: String = "") {
    private val exceptions = csv.split(',').filter { it.isNotBlank() }.toSet()
    fun on(key: String) = global xor (key in exceptions)
    fun changing(key: String, on: Boolean): String =
        (if (global == on) exceptions - key else exceptions + key).sorted().joinToString(",")

    companion object {
        fun read(source: JSONObject) = TGColorMotion(source.optBoolean("animate_color_stops"), source.optString("color_motion_exceptions"))
    }
}

/** The sections of Settings (app.js SETTINGS_SECTIONS), in its order. */
enum class TGSettingsTab(val key: String, val label: String) {
    APPEARANCE("appearance", "Apariencia"),
    CUSTOMIZATION("customization", "Customization"),
    CHATS("chats", "Chats"),
    NOTIFICATIONS("notifications", "Notifications"),
    ACCOUNT("account", "Cuenta"),
    PREMIUM("premium", "Telegram Premium"),
    LOGOS("logos", "App logos"),
    ACCESSIBILITY("accessibility", "Accessibility"),
    ADVANCED("advanced", "Funciones complejas"),
    DATA("data", "App data"),
}

/** «Política de privacidad» of «Acerca de» (app.js opens the same page). */
const val TG_PRIVACY_URL = "https://github.com/MiguelCKxd/TeleGraph/blob/main/PRIVACIDAD.md"

/** Shared limits for both designs. Android already supplies the app's normal double tap and drag thresholds. */
internal enum class TGGestureSetting(val key: String, val label: String, val unit: String, val range: IntRange, val system: Boolean = false) {
    Double("double_tap_ms", "Double tap interval", "ms", 150..700),
    Hold("long_press_ms", "Long press duration", "ms", 200..1500, system = true),
    Drag("drag_threshold", "Drag detection distance", "dp", 2..48),
    Swipe("swipe_threshold", "Swipe action distance", "%", 30..180);

    fun value(raw: Int) = if (raw in range || raw == -1 && system) raw else 0
}

/** One choice of a list: the value it saves and what it says. */
data class TGSettingOption(val value: String, val label: String)

/**
 * A row of Settings. Its [key] says what it changes: `s:` a setting (api_settings), `l:` the appearance
 * (api_appearance), `p:` «Composición de la interfaz», `f:` a complex feature, `a:` an action; phase 3o: `m:` my
 * profile, `k:` the app lock, `g:` Telegram's privacy, `c:` an account and `alias:` its alias; phase 3p: `d:` the
 * design, `n:` an option of the native designs, `e:` an effect, `b:` the backgrounds and `o:` the logo being chosen.
 */
sealed class TGSettingRow {
    abstract val key: String
    abstract val label: String
    /** The muted text under it. */
    open val note: String get() = ""
    /** What it shows besides its label, which the search reads too. */
    open val shown: String get() = ""

    /** 5.1: [waiting] while what it shows is still being asked for: drawn in its place, greyed, and not tappable. */
    data class Toggle(override val key: String, override val label: String, val on: Boolean, override val note: String = "",
                      val waiting: Boolean = false) : TGSettingRow()

    data class Choice(override val key: String, override val label: String, val value: String, val options: List<TGSettingOption>,
                      val numeric: Boolean = false, override val note: String = "", val waiting: Boolean = false) : TGSettingRow() {
        override val shown: String get() = options.firstOrNull { it.value == value }?.label ?: value
    }

    /** A number with a slider up to [sliderMax] and typed up to [max]; above zero, at least [nonzeroMin]. */
    data class Number(override val key: String, override val label: String, val value: Int, val min: Int, val max: Int,
                      val sliderMax: Int = max, val nonzeroMin: Int = min) : TGSettingRow() {
        override val shown: String get() = value.toString()
    }

    /** A colour (#rrggbb) or "" for the theme's own, [fallback] (a TGTheme colour: text, bg, strong, panel...). */
    data class Colour(override val key: String, override val label: String, val value: String, val fallback: String) : TGSettingRow() {
        override val shown: String get() = value
        // The compatibility rows open the same editor with its last stop selected.
        val paletteKey: String get() = when (key) {
            "s:accent_end_color", "s:bubble_in_end_color", "s:bubble_out_end_color" -> key.replace("_end_color", "_color")
            else -> key
        }
        val end: Boolean get() = key != paletteKey
    }

    data class Field(override val key: String, override val label: String, val value: String, val placeholder: String,
                     val limit: Int) : TGSettingRow() {
        override val shown: String get() = value.ifEmpty { placeholder }
    }

    data class Button(override val key: String, override val label: String, val value: String = "", val danger: Boolean = false) : TGSettingRow() {
        override val shown: String get() = value
    }

    data class Info(override val key: String, override val label: String, val value: String) : TGSettingRow() {
        override val shown: String get() = value
    }

    data class Note(override val key: String, val text: String) : TGSettingRow() {
        override val label: String get() = ""
        override val shown: String get() = text
    }

    /** Phase 3o: a line that leads somewhere (an account, «Devices»), with what it shows on the right. */
    data class Link(override val key: String, override val label: String, val value: String) : TGSettingRow() {
        override val shown: String get() = value
    }

    /** Phase 3o: one of Telegram's colours (#rrggbb, up to three), or none for the default. */
    data class Swatch(override val key: String, override val label: String, val colors: List<String>) : TGSettingRow()

    /** Phase 3p: a picture of the core ([path] with [query]): the logo being chosen. */
    data class Picture(override val key: String, override val label: String, val path: String, val query: Map<String, String>) : TGSettingRow()
}

/** 5.1: a row drawn in its place while its value is still being asked for. */
internal val TGSettingRow.waitingRow: Boolean
    get() = (this as? TGSettingRow.Toggle)?.waiting == true || (this as? TGSettingRow.Choice)?.waiting == true

/** A group of rows, maybe with a title (app.js section). */
data class TGSettingSection(val title: String, val rows: List<TGSettingRow>)

/** What the search found: a section of [tab] with the rows that matched. */
data class TGSettingMatch(val tab: TGSettingsTab, val section: TGSettingSection)

/** A line of «Comprobar notificaciones»: plain, muted or an error. */
data class TGStatusLine(val text: String, val kind: String = "")

/** An entry of the notification or download history. */
data class TGHistoryRow(
    val id: Long?,
    val title: String,
    val line: String,
    val peer: Long? = null,
    val messageId: Long? = null,
    val available: Boolean = false,
    val located: Boolean = false,
    val saved: String = "",
    /** 4.1: what the entry was: the message of a notification, or the chat a file came from. */
    val content: String = "",
    /** 4.1: the downloaded photo or video's thumbnail, or the kind of file («photo», «video», «audio»…, «bell»). */
    val thumbnail: String? = null,
    val symbol: String? = null,
)

/** The sheet over Settings. */
sealed class TGSettingsSheet {
    /** A list's choices (the language, the theme, the swipes...). */
    data class Choose(val row: TGSettingRow.Choice) : TGSettingsSheet()

    /** A text or a number typed in: the app's name, the list's title, a size. */
    data class Prompt(val key: String, val title: String, val value: String, val placeholder: String, val limit: Int,
                      val numeric: Boolean = false, val min: Int = 0, val max: Int = 0) : TGSettingsSheet()

    data class Colour(val row: TGSettingRow.Colour) : TGSettingsSheet()

    /** «Default reaction»: the standard ones and the custom emoji used lately. */
    data class Reaction(val standard: List<String>, val custom: List<String>, val current: String) : TGSettingsSheet()

    /** «Comprobar notificaciones»: its lines, null while it asks. */
    data class Status(val lines: List<TGStatusLine>?) : TGSettingsSheet()

    /** One of the histories ([kind]: notifications or downloads), maybe choosing entries to delete. */
    data class History(val kind: String, val rows: List<TGHistoryRow>, val selecting: Boolean = false,
                       val chosen: Set<Long> = emptySet()) : TGSettingsSheet()

    /** «Delete by period» of a history. */
    data class Period(val kind: String) : TGSettingsSheet()

    /** «Ir a la descarga»: where a download of the history is now. */
    data class Download(val row: TGHistoryRow) : TGSettingsSheet()

    /** A question before something that cannot be undone. */
    class Confirm(val text: String, val danger: Boolean, val action: suspend () -> Unit) : TGSettingsSheet()

    /** Phase 3o: a list of choices (an account's, how long an emoji status lasts...); [name] tells them apart. */
    class Actions(val name: String, val title: String, val items: List<TGSettingItem>) : TGSettingsSheet()

    /** Phase 3o: turning the app lock on, changing its password or turning it off. */
    data class Pin(val form: TGPinForm) : TGSettingsSheet()

    /** Phase 3o: «Name color» or «Profile color». */
    data class Palette(val palette: TGPalette) : TGSettingsSheet()

    /** Phase 3o: «Nombres de chats para Siri». */
    data class Siri(val chats: List<TGSiriChat>) : TGSettingsSheet()

    /** Phase 3o: the custom emoji of «Emoji status». */
    data object EmojiStatus : TGSettingsSheet()

    /** 4.1: «Edit profile», as Telegram's. */
    data object AccountEditor : TGSettingsSheet()

    /** 4.1 (point 16): Telegram Premium's «Profile / Name» screen, open on [field] (profile_color or name_color). */
    data class ProfileStyle(val field: String) : TGSettingsSheet()

    /** 4.2 (point 3): Telegram's «Chat folders». */
    data object Folders : TGSettingsSheet()

    data object News : TGSettingsSheet()
    data object TabOrder : TGSettingsSheet()
    data object ListHeader : TGSettingsSheet()
    data class Menu(val field: String, val initial: String) : TGSettingsSheet()

    /** 4.3 (punto 21): a chat or person to add as an exception, with a search field. 5.1: cancelling it shows [back]
     *  again (the privacy form with the changes not saved yet, which were lost before), or nothing. */
    class Pick(val name: String, val title: String, val items: List<TGSettingItem>, val back: TGSettingsSheet? = null) : TGSettingsSheet()

    /** 4.3 (punto 21): a privacy setting with its exceptions. */
    data class Privacy(val rule: TGPrivacyRule) : TGSettingsSheet()

    /** 4.3 (punto 21): a chat's own «Guardar en la galería». */
    data class AutoSaveException(val exception: TGAutoSaveException) : TGSettingsSheet()
}

/** A choice of a sheet: its text, red when it cannot be undone, ticked when chosen; [work] starts once the sheet has gone. */
class TGSettingItem(val text: String, val danger: Boolean = false, val chosen: Boolean = false, val work: suspend () -> Unit) {
    /** 5.1: what the row stands for (a chat's id), so a long list keeps each row's place while its search changes. */
    var id: Any? = null
        private set

    fun id(value: Any): TGSettingItem = apply { id = value }
}

/** The complex features (app.js MOBILE_FEATURES): key, label and note. */
private val FEATURES = listOf(
    Triple("media_originals", "Original media in the viewer", "Show photos at the highest quality available from Telegram, without recompression. Previews stay small. Uses more data and memory."),
    Triple("native_liquid_glass", "Native Liquid Glass", "Use native Apple glass controls on iOS 26 or later. Respects Reduce Transparency and Reduce Motion. Off by default."),
    Triple("polls", "Encuestas y cuestionarios", "Crear, votar y consultar resultados."),
    Triple("checklists", "Listas de tareas", "Crear y editar listas compartidas; requiere Premium para crearlas."),
    Triple("contacts", "Compartir contactos", "Elegir los datos de contacto que se enviarán."),
    Triple("articles", "Artículos", "Crear y abrir publicaciones largas."),
    Triple("stars_gifts", "Estrellas y regalos", "Catálogo, regalos, reacciones de pago y enlaces oficiales de compra."),
    Triple("links", "Enlaces, menciones y etiquetas", "Abrir enlaces de Telegram, perfiles y búsquedas de hashtags."),
    Triple("stories", "Historias y publicaciones del perfil", "Consultar y publicar historias sólo al abrir su sección."),
    Triple("chat_translation", "Traducción de chats", "Traducir el historial del chat seleccionado con Telegram Premium."),
    Triple("call_history", "Registro de llamadas", "Consultar el historial de llamadas al abrir su pestaña."),
    Triple("calls", "Calls and video", "Enable calls in Complex features. Microphone and camera start only when you call or answer."),
    Triple("chat_list_activity", "Activity in the chat list", "Shows ● when a contact is online and ··· while someone is typing, between the chat name and its unread counter."),
    Triple("contact_list_details", "Contact list details", "Shows profile photo, activity status and Premium emoji status in the contact list."),
    Triple("keep_loaded", "Keep more loaded", "TeleGraph works like an installed messaging app: profile photos, recent messages, previews and contact details stay ready on this device and screens open from them at once. Only what is really new is asked again. Uses more storage and memory."),
    Triple("preload_startup", "Prepare content at startup", "Once the chat list loads, profile photos, the latest messages of your first chats, their previews and emoji are prepared in the background. Uses more data and battery at startup."),
)

/** The settings that are on until turned off (tg_ascii.preferences DEFAULTS). */
private val ON_BY_DEFAULT = setOf("notifications", "notify_preview", "notify_sound", "animated_emoji", "inline_media", "photo_previews",
    "offline_copy", "bubbles")

/** Off unless turned on (app.js FEATURES_OFF); the rest are on unless turned off. */
private val FEATURES_OFF = setOf("keep_loaded", "preload_startup", "media_originals", "native_liquid_glass")

/** «Composición de la interfaz» (presentation.py DEFAULTS), for what the appearance file leaves out. */
private val PRESENTATION_DEFAULTS: Map<String, Any> = mapOf(
    "controls" to "brackets", "navigation" to "menu", "header_alignment" to "left", "separators" to "dashed",
    "story_alignment" to "center", "chat_swipe_mode" to "actions",
    "align_list_name" to "auto", "align_list_preview" to "auto", "align_message" to "auto", "align_composer" to "auto",
    "align_chat_header" to "auto", "align_news" to "auto", "align_menu" to "auto", "align_sheet" to "auto",
    "list_title_mode" to "app", "list_status" to true, "header_stories" to false, "story_open_profile" to false, "account_menu_status" to "badge",
    "separator_inset" to 0, "separator_intensity" to 10, "row_height" to 0, "avatar_size" to 0, "title_weight" to 700, "show_online" to true,
    "private_sender_names" to true, "bubble_border" to true, "bubble_tails" to false, "bubble_width" to 88, "list_title" to "",
    "primary_action" to "menu", "text_decoration" to true, "message_font_size" to 0, "header_font_size" to 0,
    "name_font_size" to 0, "preview_font_size" to 0, "metadata_font_size" to 0, "message_line_height" to 0,
    "message_gap" to 0, "message_padding_x" to 0, "message_padding_y" to 0, "button_height" to 44, "preview_lines" to 2,
    "bubble_alignment" to "direction", "list_avatars" to true, "list_times" to true, "list_badges" to true, "compact_list" to false,
    "list_size" to 100, "list_avatar_size" to 100, "archive_row" to true, "margin_bands" to "none",
    "classic_chat_search" to false,
    "default_photo_quality" to "sd", "default_video_quality" to "original",
    "format_position" to "below", "format_visibility" to "selection",
    "chat_top_gradient" to false,
    "top_gradient" to false, "pinned_background" to false, "telegram_blur" to false, "peer_colors" to true, "news_peer_colors" to true,
    "tab_badge_shape" to "auto",
    "tab_style" to "current", "tab_search" to false, "tab_labels" to true, "tab_order" to "",
)

// 5.1: compiled once; the search built two of them for every row of every section on each keystroke.
private val SEARCH_MARKS = Regex("\\p{M}+")
private val SEARCH_SPACES = Regex("\\s+")

/** The words of a search, without case or accents (app.js searchText). */
internal fun tgSearchWords(text: String): List<String> =
    java.text.Normalizer.normalize(text.lowercase(), java.text.Normalizer.Form.NFD).replace(SEARCH_MARKS, "")
        .split(SEARCH_SPACES).filter { it.isNotEmpty() }

/** «Ajustes»: what it shows, its search and the sheet over it. [platform] is «Android» or «iOS». */
class TGSettings(private val store: TGStore, private val platform: String = "Android") {
    data class State(
        /** The core's settings (settings_snapshot). */
        val values: JSONObject = JSONObject(),
        /** The appearance file (Core.appearance). */
        val look: JSONObject = JSONObject(),
        val languages: List<TGSettingOption> = emptyList(),
        val cache: String = "",
        val tab: TGSettingsTab = TGSettingsTab.APPEARANCE,
        val query: String = "",
        val sheet: TGSettingsSheet? = null,
        val loaded: Boolean = false,
        /** 5.1: the first load failed (it was an endless «Cargando...»): the screen offers «Retry». */
        val failed: Boolean = false,
        /** «Comprobar notificaciones» or a history is asking the core. */
        val busy: Boolean = false,
        /** Phase 3o: «My profile» (api_my_profile), once asked. */
        val me: JSONObject? = null,
        /** 4.3 (punto 23): every signed-in account with its own notification settings. */
        val accountNotify: List<JSONObject> = emptyList(),
        /** 4.3 (punto 22): the account's «Guardar en la galería», as Telegram's server has it. */
        val autoSave: JSONObject? = null,
        /** 4.3 (punto 21): the account's privacy settings and its «Automatic media download». */
        val privacyRules: JSONArray? = null,
        val autoDownload: JSONObject? = null,
        /** Phase 3o: «Telegram Premium» (api_premium_settings), once asked. */
        val premium: JSONObject? = null,
        /** Phase 3o: where Settings sends the screen («devices», or a page for the system); the screen clears it. */
        val route: String? = null,
        /** Phase 3p: App logos' catalogue (api_logo_catalogue), once asked, and the logo chosen before «Apply». */
        val logos: TGLogoCatalogue? = null,
        val logosFailed: Boolean = false,
        val logoDraft: Map<String, String>? = null,
        /** Phase 3p: the system's photo picker is up (the core raises it). */
        val picking: Boolean = false,
    )

    private val mutable = MutableStateFlow(State())
    val state: StateFlow<State> = mutable.asStateFlow()
    internal val api get() = store.client.api
    internal val account = store.state.value.account
    internal val owner: Any get() = account ?: JSONObject.NULL
    internal val t: (String) -> String = store::t
    internal val shell: TGStore get() = store
    internal val device: String get() = platform
    /** Phase 3o: the tabs whose data is being asked for. */
    internal val asking = mutableSetOf<TGSettingsTab>()
    /** 5.1: a screen over the list rather than the Settings bottom tab (an account switch opens it again). */
    var pushed = false

    internal fun current(): Boolean = store.state.value.let { it.account == account && !it.locked }
    internal fun update(change: (State) -> State) = mutable.update(change)

    fun dismiss() = mutable.update { it.copy(sheet = null) }
    internal fun show(sheet: TGSettingsSheet) = mutable.update { it.copy(sheet = sheet) }

    /** Phase 3o: the screen went where [State.route] said. */
    fun routed() = mutable.update { it.copy(route = null) }

    /** One call to the core, or null once it has said what failed. */
    internal suspend fun <T> call(work: suspend () -> T): Result<T>? {
        if (!current()) return null
        return try {
            val result = work()
            if (current()) Result.success(result) else null
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current()) {
                store.showToast((error as? TGClientError.Core)?.message ?: t("Error"))
                store.play(TGHaptic.ERROR)
            }
            null
        }
    }

    /** The settings, the appearance, the languages and the cache's size. */
    suspend fun load(tab: TGSettingsTab? = null) {
        if (tab != null) mutable.update { it.copy(tab = tab) }
        mutable.update { it.copy(failed = false) }
        val values = call { api.settings() as? JSONObject }?.getOrNull() ?: run {
            if (current()) mutable.update { it.copy(failed = !it.loaded) }
            return
        }
        val look = call { api.appearance(account = account) as? JSONObject }?.getOrNull() ?: JSONObject()
        mutable.update { it.copy(values = values.withPending(look = false), look = look.withPending(look = true), loaded = true) }
        loadTab(mutable.value.tab)
        refreshLanguages()
        refreshCache()
    }

    private suspend fun refreshLanguages() {
        val language = text("language")
        val languages = runCatching { api.languages() as? JSONArray }.getOrNull()
        if (languages != null && current() && language == text("language")) {
            mutable.update {
                it.copy(languages = (0 until languages.length()).mapNotNull { index ->
                    languages.optJSONArray(index)?.let { pair -> TGSettingOption(pair.optString(0), pair.optString(1)) }
                })
            }
        }
    }

    private suspend fun refreshCache() {
        val size = runCatching { api.cacheSize() as? String }.getOrNull() ?: return
        if (current()) mutable.update { it.copy(cache = size) }
    }

    fun select(tab: TGSettingsTab) {
        mutable.update { it.copy(tab = tab, query = "") }
        store.launch { loadTab(tab) }
    }

    fun search(query: String) {
        mutable.update { it.copy(query = query) }
        // Phase 3o: what «Cuenta» and «Telegram Premium» show comes from the core, so a search asks for it too.
        val state = mutable.value
        if (state.loaded && query.isNotEmpty() && (state.me == null || state.premium == null || state.logos == null)) {
            store.launch {
                loadTab(TGSettingsTab.ACCOUNT)
                loadTab(TGSettingsTab.PREMIUM)
                loadTab(TGSettingsTab.LOGOS)
            }
        }
    }

    // ---- what each section shows (settingsView's pages)

    internal fun value(key: String): Any? = mutable.value.values.opt(key)?.takeIf { it != JSONObject.NULL }
    internal fun bool(key: String, fallback: Boolean = false): Boolean = (value(key) as? Boolean) ?: fallback
    private fun text(key: String): String = (value(key) as? String).orEmpty()
    private fun number(key: String, fallback: Int): Int = (value(key) as? kotlin.Number)?.toInt()?.takeIf { it != 0 } ?: fallback
    internal fun look(key: String): Any? = mutable.value.look.opt(key)?.takeIf { it != JSONObject.NULL }

    private val presentation: JSONObject get() = mutable.value.look.optJSONObject("presentation") ?: JSONObject()
    // Compose asks for these rows before the first appearance reply, and again while searching.
    // Older files can omit any new key. Never throw while a control is looking up its initial value.
    private fun shown(key: String): Any? = presentation.opt(key)?.takeIf { it != JSONObject.NULL } ?: PRESENTATION_DEFAULTS[key]

    private fun toggle(key: String, label: String, note: String = "") = TGSettingRow.Toggle("s:$key", t(label), bool(key, key in ON_BY_DEFAULT), note)

    /** The sections of [tab]; while [searching], «Telegram Premium» lists its options without asking. */
    fun sections(tab: TGSettingsTab, searching: Boolean = false): List<TGSettingSection> = when (tab) {
        TGSettingsTab.APPEARANCE -> appearance()
        TGSettingsTab.CUSTOMIZATION -> customizationSections()
        TGSettingsTab.CHATS -> listOf(TGSettingSection("", chats()), translationSection())
        TGSettingsTab.NOTIFICATIONS -> listOf(TGSettingSection("", notifications())) + accountNotifications()
        TGSettingsTab.ACCOUNT -> accountSections()
        TGSettingsTab.PREMIUM -> premiumSections(searching)
        TGSettingsTab.LOGOS -> logoSections()
        TGSettingsTab.ACCESSIBILITY -> listOf(gestureSection())
        TGSettingsTab.ADVANCED -> listOf(TGSettingSection("", advanced()))
        TGSettingsTab.DATA -> data(searching)
    }

    private fun appearance(): List<TGSettingSection> {
        val fonts = mutableListOf("" to t("Default"), "courier" to "Courier", "sans" to "Sans", "serif" to "Serif", "system" to t("Sistema"),
            "rounded" to "Rounded", "humanist" to "Trebuchet / Roboto", "classic" to "Palatino", "book" to "Georgia", "mono" to "Monospace")
        val apple = listOf("sf" to "SF Pro", "sf_rounded" to "SF Pro Rounded", "sf_mono" to "SF Mono", "new_york" to "New York",
            "sf_compact" to "SF Compact")
        val android = listOf("condensed" to "Roboto Condensed", "light" to "Roboto Light", "medium" to "Roboto Medium",
            "noto_serif" to "Noto Serif", "typewriter" to "Cutive Mono", "casual" to "Coming Soon", "handwriting" to "Dancing Script",
            "smallcaps" to "Carrois Gothic SC")
        fonts += if (platform == "iOS") apple else android
        // A choice made on another device stays selected and named here.
        val font = (look("font") as? String).orEmpty()
        if (fonts.none { it.first == font }) (apple + android).firstOrNull { it.first == font }?.let { fonts += it }
        val colour = { key: String, label: String, fallback: String -> TGSettingRow.Colour("s:$key", t(label), text(key), fallback) }
        val sections = TGSplitSections(presentation.optString("split_sections"))
        val main = TGSettingSection("", listOfNotNull(
            TGSettingRow.Choice("s:language", t("Idioma"), text("language"), mutable.value.languages),
            TGSettingRow.Field("s:app_display_name", t("Nombre visible de la app"), text("app_display_name"), "TeleGraph", 64),
            TGSettingRow.Button("a:reset_name", t("Restablecer nombre")),
            TGSettingRow.Choice("s:theme", t("Tema"), text("theme").ifEmpty { "dark" }, listOf(
                TGSettingOption("dark", t("Oscuro")), TGSettingOption("light", t("Claro")), TGSettingOption("system", t("Sistema")))),
            TGSettingRow.Number("s:font_size", t("Tamaño de letra"), number("font_size", 10), number("font_min", 8), number("font_max", 40)),
            TGSettingRow.Toggle("p:animate_color_stops", t("Animate custom gradients"), presentation.optBoolean("animate_color_stops")),
            colour("text_color", "Text color", "text"),
            colour("background_color", "Background color", "bg"),
            colour("accent_color", "Accent color", "strong"),
            colour("accent_end_color", "Accent gradient end", "strong"),
            colour("bubble_in_color", "Color de burbujas recibidas", "panel"),
            colour("bubble_in_end_color", "Incoming bubble gradient end", "panel"),
            TGSettingRow.Toggle("l:adaptive_incoming", t("Adapt incoming bubbles to wallpaper"),
                look("adaptive_incoming") == true, t("Light themes keep incoming bubbles opaque.")),
            if (look("adaptive_incoming") == true) TGSettingRow.Choice("l:incoming_source", t("Incoming bubble color source"),
                (TGIncomingMode.parse(look("incoming_source")) ?: TGIncomingMode.AUTO).code,
                TGIncomingMode.entries.map { TGSettingOption(it.code, it.title(t)) }) else null,
            colour("bubble_out_color", "Color de burbujas enviadas", "selected"),
            colour("bubble_out_end_color", "Outgoing bubble gradient end", "selected"),
            TGSettingRow.Choice("l:font", t("Typeface"), font, fonts.map { TGSettingOption(it.first, it.second) }),
            toggle("bubbles", "Burbujas"),
            TGSettingRow.Choice("l:layout", t("View"), (look("layout") as? String) ?: "auto", listOf(
                TGSettingOption("auto", t("Automatic")), TGSettingOption("single", t("Single view")), TGSettingOption("double", t("Double view")))),
            TGSettingRow.Choice("p:split_sections", t("Double view by section"), if (sections.all) "" else sections.custom(),
                listOf(TGSettingOption("", t("All sections")), TGSettingOption(sections.custom(), t("Choose sections"))),
                note = t("Chats always uses double view when it is on.")),
        ) + (if (sections.all) emptyList() else TGSplitSections.optional.map { (id, label) ->
            TGSettingRow.Toggle("split:$id", t(label), sections.allows(id))
        }) + TGSettingRow.Button("a:reset_panels", t("Reset panel sizes")))
        return listOf(main) + composition() + TGSettingSection("", listOf(
            TGSettingRow.Button("a:reset:appearance", t("Restablecer ajustes de apariencia"))))
    }

    /** «Composición de la interfaz» (presentation.js settings), group by group. */
    private fun composition(): List<TGSettingSection> {
        val choose = { key: String, label: String, values: List<Pair<String, String>> ->
            TGSettingRow.Choice("p:$key", t(label), shown(key)?.toString() ?: values.firstOrNull()?.first.orEmpty(), values.map { TGSettingOption(it.first, t(it.second)) })
        }
        val number = { key: String, label: String, min: Int, max: Int, nonzeroMin: Int ->
            // 5.1.1: a size of the first 5.1.1 builds, stored by name, is shown as its percentage until it is moved.
            val unset = if (key == "list_size") mapOf("smallest" to 70, "smaller" to 85, "larger" to 120, "largest" to 140)
                .getOrDefault(shown(key) as? String ?: "", 100) else if (key == "list_avatar_size") 100 else 0
            TGSettingRow.Number("p:$key", t(label), (shown(key) as? kotlin.Number)?.toInt() ?: unset, min, max, nonzeroMin = nonzeroMin)
        }
        val toggle = { key: String, label: String -> TGSettingRow.Toggle("p:$key", t(label), shown(key) as? Boolean ?: false) }
        val colour = { key: String, label: String, fallback: String ->
            TGSettingRow.Colour("p:$key", t(label), (presentation.opt(key) as? String).orEmpty(), fallback)
        }
        val positions = listOf("left" to "Left", "center" to "Centered", "right" to "Right")
        val alignment = listOf("auto" to "Automatic") + positions
        return listOf(
            TGSettingSection(t("Composición de la interfaz") + " · " + t("Texto y legibilidad"), listOf(
                TGSettingRow.Note("p:note_sizes", t("Cero hereda el tamaño general. Los tamaños independientes no cambian la fuente elegida.")),
                number("message_font_size", "Tamaño de mensajes (px)", 0, 72, 8),
                number("header_font_size", "Tamaño de cabecera (px)", 0, 72, 8),
                number("name_font_size", "Tamaño de nombres (px)", 0, 64, 8),
                number("preview_font_size", "Tamaño de previsualización (px)", 0, 48, 8),
                number("metadata_font_size", "Tamaño de metadatos (px)", 0, 40, 8),
                number("message_line_height", "Interlineado de mensajes (%)", 0, 240, 100),
                number("title_weight", "Grosor de títulos", 400, 800, 400),
            )),
            TGSettingSection(t("Text and element alignment"), listOf(
                choose("align_list_name", "Chat names", alignment),
                choose("align_list_preview", "Chat previews", alignment),
                choose("align_message", "Message text", alignment),
                choose("align_composer", "Message field", alignment),
                choose("align_chat_header", "Conversation title", alignment),
                choose("align_news", "News text", alignment),
                choose("align_menu", "Menu items", alignment),
                choose("align_sheet", "Panel titles", alignment),
            )),
            TGSettingSection(t("Navegación y controles"), listOf(
                choose("controls", "Estilo de controles", listOf("brackets" to "Entre corchetes", "plain" to "Sin corchetes", "icons" to "Iconos")),
                choose("navigation", "Navegación", listOf("menu" to "Menú", "tabs" to "Pestañas inferiores")),
                TGSettingRow.Button("a:tab_order", t("Tab order"), ""),
                TGSettingRow.Button("a:list_header", t("Chat list header buttons"), ""),
                choose("tab_style", "Bottom bar style", listOf("current" to "Default", "telegram" to "Telegram", "custom" to "Custom")),
                toggle("tab_search", "Search bubble"),
                toggle("tab_labels", "Show tab labels"),
                colour("tab_color", "Tab color", "strong"),
                choose("list_title_mode", "Título de la lista de chats", listOf("app" to "App name", "chats" to "Chats",
                    "account" to "Account name", "custom" to "Custom text")),
            ) + (if (shown("list_title_mode") == "custom") listOf(
                TGSettingRow.Field("p:list_title", t("Custom text"), (shown("list_title") as? String).orEmpty(),
                    text("app_display_name").ifEmpty { "TeleGraph" }, 80),
            ) else emptyList()) + listOf(
                toggle("list_status", "Show my emoji status in the chat list header"),
                toggle("header_stories", "Stories in the chat list header"),
                choose("story_alignment", "Expanded story alignment", positions),
                toggle("story_open_profile", "Open profile instead of chat when tapping a story author"),
                TGSettingRow.Choice("p:account_menu_status", t("Cuentas") + " · " + t("Menú"), shown("account_menu_status")?.toString() ?: "badge", listOf(
                    TGSettingOption("badge", t("Foto") + " + " + t("Emoji status")),
                    TGSettingOption("unicode", t("Foto") + " + " + t("Emoji") + " (Unicode)"),
                    TGSettingOption("photo", t("Foto")))),
                choose("primary_action", "Acción de cabecera", listOf("menu" to "Menú", "compose" to "Nuevo chat")),
                choose("header_alignment", "Alineación de cabecera", listOf("left" to "Izquierda", "center" to "Centrada")),
                number("button_height", "Altura mínima de botones (px)", 44, 80, 44),
                toggle("show_online", "Mostrar estado en línea de la conexión"),
                toggle("text_decoration", "Decoración de títulos y menús"),
            )),
            TGSettingSection(t("Chats tab counter"), listOf(
                choose("tab_badge_shape", "Counter shape", listOf("auto" to "Automatic", "capsule" to "Pill",
                    "rounded" to "Rounded square", "square" to "Square", "number" to "Number only")),
                colour("tab_badge_color", "Counter background", "strong"),
                colour("tab_badge_text_color", "Counter number", "bg"),
            )),
            TGSettingSection(t("Lista de chats"), listOf(
                // 5.1.1 (2): the three that shape a row, together and first: chat size and photo size in percent of
                // Telegram's (100 % is Telegram's), and the lines under the name; the text adapts to fit them.
                number("list_size", "Chat size (%)", 70, 150, 70),
                number("list_avatar_size", "Photo size (%)", 70, 150, 70),
                number("preview_lines", "Líneas de previsualización", 1, 4, 1),
                number("row_height", "Altura mínima de chats (px)", 0, 160, 0),
                choose("separators", "Separadores de chats", listOf("dashed" to "Discontinuos", "solid" to "Continuos", "none" to "Ninguno")),
                colour("separator_color", "Color de separadores", "chatSeparator"),
                number("separator_intensity", "Chat separator intensity (%)", 0, 100, 0),
                number("separator_inset", "Margen de separadores (px)", 0, 160, 0),
                toggle("list_avatars", "Fotos en la lista de chats"),
                toggle("list_times", "Horas en la lista de chats"),
                toggle("list_badges", "Contadores en la lista de chats"),
                // 5.1.1 (2): the «Archivados» row over the list (it can also be hidden from its own menu).
                toggle("archive_row", "Archived chats in the chat list"),
                toggle("pinned_background", "Gray background for pinned chats"),
                toggle("top_gradient", "Top gradient"),
                toggle("telegram_blur", "Telegram blur"),
                toggle("peer_colors", "Show peer colors"),
                toggle("news_peer_colors", "Use channel colors in News"),
            )),
            TGSettingSection(t("Mensajes y burbujas"), listOf(
                toggle("chat_top_gradient", "Chat header gradient"),
                choose("bubble_alignment", "Alineación de burbujas", listOf("direction" to "Según remitente", "start" to "Todas al inicio",
                    "end" to "Todas al final", "center" to "Centradas")),
                number("bubble_width", "Ancho máximo de burbujas (%)", 50, 100, 50),
                number("message_gap", "Separación entre mensajes (px)", 0, 48, 0),
                number("message_padding_x", "Relleno horizontal de mensajes (px)", 0, 40, 0),
                number("message_padding_y", "Relleno vertical de mensajes (px)", 0, 32, 0),
                toggle("private_sender_names", "Nombres de remitentes en chats privados"),
                toggle("bubble_border", "Bordes de burbujas"),
                toggle("bubble_tails", "Bubble tails"),
                // 5.1.1: the search the app had until 5.1 (a sheet) instead of Telegram's, in the chat itself.
                toggle("classic_chat_search", "Classic in-chat search"),
            )),
            TGSettingSection(t("Media quality"), listOf(
                choose("default_photo_quality", "Default photo quality", TGAttachment.QUALITIES),
                choose("default_video_quality", "Default video quality", listOf(
                    "original" to "Original", "480" to "480p", "720" to "720p", "1080" to "1080p")),
            )),
            TGSettingSection(t("Formatting"), listOfNotNull(
                choose("format_position", "Format bar position", listOf("menu" to "Selection menu only",
                    "above" to "Above the message field", "below" to "Below the message field")),
                if (shown("format_position") == "menu") null else choose("format_visibility", "Show format bar", listOf(
                    "always" to "Always", "keyboard" to "When the message field has focus",
                    "typing" to "From the first character", "selection" to "Only when selecting text")),
            )),
            TGSettingSection(t("Colores de interfaz y mensajes"), listOf(
                colour("title_color", "Color de títulos", "strong"),
                colour("missed_call_color", "Missed call color", "missedCall"),
                colour("secondary_color", "Color secundario", "muted"),
                colour("panel_color", "Color de paneles", "panel"),
                colour("badge_color", "Color de contadores", "text"),
                colour("control_color", "Color de controles", "text"),
                colour("incoming_text_color", "Texto de mensajes recibidos", "text"),
                colour("outgoing_text_color", "Texto de mensajes enviados", "text"),
                colour("incoming_metadata_color", "Metadatos de mensajes recibidos", "muted"),
                colour("outgoing_metadata_color", "Metadatos de mensajes enviados", "muted"),
                TGSettingRow.Note("p:note_bubbles", t("Los fondos de las burbujas se cambian con los colores de Apariencia.")),
                TGSettingRow.Note("p:note_device", t("Cero mantiene el tamaño habitual. Estas opciones solo cambian el aspecto en este dispositivo.")),
                TGSettingRow.Button("a:reset_presentation", t("Restablecer composición")),
            )),
        )
    }

    /** The swipe actions (mobile_controls.js swipeOptions). */
    private fun swipes(): List<TGSettingOption> = listOf("menu" to "Menú del chat", "read" to "Marcar como leído o no leído",
        "archive" to "Archivar o desarchivar", "mute" to "Silenciar", "pin" to "Fijar o desfijar", "folders" to "Add to folder",
        "profile" to "Profile", "none" to "Sin acción").map { TGSettingOption(it.first, t(it.second)) }

    // Android owns the back edge. Its gesture area is intentionally absent from these app controls.
    private fun gestureSection(): TGSettingSection {
        val rows = buildList<TGSettingRow> {
            for (item in TGGestureSetting.entries) {
                val saved = item.value(presentation.optInt(item.key))
                val mode = when (saved) { -1 -> "system"; 0 -> "app"; else -> "custom" }
                add(TGSettingRow.Choice("gesture:" + item.key, t(item.label), mode, listOfNotNull(
                    TGSettingOption("app", t("App default")),
                    if (item.system) TGSettingOption("system", t("System default")) else null,
                    TGSettingOption("custom", t("Custom")),
                )))
                if (saved > 0) add(TGSettingRow.Number("p:" + item.key, t(item.label) + " (" + item.unit + ")",
                    saved, item.range.first, item.range.last))
            }
            add(TGSettingRow.Note("a:gesture_note", t("Applies to gestures handled by TeleGraph. System controls keep their own settings.")))
            add(TGSettingRow.Button("a:reset_gestures", t("Reset gestures")))
        }
        return TGSettingSection(t("Gesture sensitivity"), rows)
    }

    private fun translationChoice(target: TGTranslationTarget): TGSettingRow.Choice {
        val usual = store.conversation.translationLanguages.map { TGSettingOption(it.first, it.second) }
        val choices = (usual + mutable.value.languages).mapNotNull { item ->
            TGTranslationTarget.code(item.value)?.let { code -> TGSettingOption(code, item.label) }
        }.distinctBy { it.value }
        return TGSettingRow.Choice("p:translation_language", t("Idioma"),
            target.language.takeIf { target.mode == "fixed" }.orEmpty(), choices)
    }

    private fun translationSection(): TGSettingSection {
        val target = TGTranslationTarget(presentation)
        return TGSettingSection(t("Translation"), listOfNotNull(
            TGSettingRow.Choice("p:translation_mode", t("Translation language"), target.mode, listOf(
                TGSettingOption("ask", t("Ask every time")),
                TGSettingOption("auto", t("Automatic (app language)")),
                TGSettingOption("fixed", t("Always translate to…")),
            )),
            if (target.mode == "fixed") translationChoice(target) else null,
            TGSettingRow.Choice("p:translation_scope", t("Automatic translation"), target.direction, listOf(
                TGSettingOption("all", t("Translate entire chat")),
                TGSettingOption("sent", t("Translate sent messages only")),
                TGSettingOption("received", t("Translate received messages only")),
            )),
        ))
    }

    private fun chats(): List<TGSettingRow> = listOf(
        // 4.2: Telegram's folder editor, first, as Telegram's «Chat folders».
        TGSettingRow.Button("a:chat_folders", t("Folders"), ""),
        TGSettingRow.Button("a:news", t("News settings"), ""),
        TGSettingRow.Button("a:default_reaction", t("Default reaction"), text("quick_reaction").ifEmpty { "👍" }),
        toggle("bubbles", "Burbujas"),
        toggle("ascii_text", "Mostrar el texto solo en ASCII"),
        toggle("local_pins", "Unlimited local pins (device only)"),
        toggle("show_seconds", "Mostrar segundos en la hora"),
        toggle("animated_emoji", "Animated emoji"),
        TGSettingRow.Toggle("n:keep_picker", t("Keep the emoji and sticker picker open"),
            mutable.value.look.optJSONObject("native")?.optBoolean("close_picker", true) == false),
        toggle("inline_media", "Show media previews inside chats"),
        toggle("photo_previews", "Previsualizar las fotos"),
        TGSettingRow.Choice("p:chat_swipe_mode", t("Swipe on the chat list"), shown("chat_swipe_mode") as? String ?: "actions",
            listOf(TGSettingOption("actions", t("Chat actions")), TGSettingOption("folders", t("Switch folders")),
                TGSettingOption("mixed", t("Mixed") + " (iOS)"), TGSettingOption("telegram_android", "Telegram (Android)"))),
        TGSettingRow.Choice("l:swipe_right", t("Al deslizar un chat hacia la derecha"), (look("swipe_right") as? String) ?: "read", swipes()),
        TGSettingRow.Choice("l:swipe_left", t("Al deslizar un chat hacia la izquierda"), (look("swipe_left") as? String) ?: "menu", swipes()),
        toggle("offline_copy", "Guardar una copia para usar sin conexion"),
    )

    private fun notifications(): List<TGSettingRow> = listOfNotNull(
        toggle("notifications", "Notificaciones"),
        toggle("notify_preview", "Preview"),
        toggle("notify_sound", "Play a sound"),
        toggle("notify_active", "Notify for the open chat"),
        TGSettingRow.Button("a:check_notifications", t("Comprobar notificaciones")),
        TGSettingRow.Button("a:notification_history", t("Historial de notificaciones")),
        TGSettingRow.Choice("s:history_retention_days", t("Keep histories"),
            ((value("history_retention_days") as? kotlin.Number)?.toInt() ?: 90).toString(),
            listOf(1 to "1 day", 7 to "7 days", 30 to "30 days", 90 to "90 days", 365 to "1 year", 0 to "Unlimited")
                .map { TGSettingOption(it.first.toString(), t(it.second)) }, numeric = true),
        TGSettingRow.Button("a:telegram_notifications", t("Telegram settings (synchronized)")),
        TGSettingRow.Toggle("l:keep_connected", t("Keep connected in the background"), look("keep_connected") == true,
            if (platform == "Android") t("Android keeps TG-ASCII connected with a permanent notification, so new messages arrive with the app closed. Uses more battery.") else ""),
    )

    /** 4.3 (punto 23): with several accounts, each one's own switches under the app-wide ones, so one account can
     *  stay silent, or quieter, while another notifies. The app-wide switches stay the master ones. */
    private fun accountNotifications(): List<TGSettingSection> {
        val list = mutable.value.accountNotify
        if (list.size < 2) return emptyList()
        val names = listOf("notifications" to "Notificaciones", "notify_preview" to "Preview",
            "notify_sound" to "Play a sound", "notify_active" to "Notify for the open chat")
        return list.mapNotNull { item ->
            val key = item.optString("key").takeIf { it.isNotEmpty() } ?: return@mapNotNull null
            TGSettingSection(item.optString("label", key), names.map { (name, label) ->
                TGSettingRow.Toggle("an:$key|$name", t(label), item.optBoolean(name, name != "notify_active"))
            })
        }
    }

    /** Saves one account's own notification setting and shows every account's again. */
    private suspend fun accountNotify(target: String, value: Boolean): Boolean {
        val account = target.substringBeforeLast('|')
        val name = target.substringAfterLast('|')
        if (account == target) return false
        val list = call { api.setAccountNotifications(account = account, name = name, value = value) as? JSONArray }
            ?.getOrNull() ?: return false
        update { it.copy(accountNotify = (0 until list.length()).mapNotNull(list::optJSONObject)) }
        return true
    }

    private fun advanced(): List<TGSettingRow> {
        val enabled = mutable.value.values.optJSONObject("advanced_features") ?: JSONObject()
        val on = { key: String -> if (key in FEATURES_OFF) enabled.opt(key) == true else enabled.opt(key) != false }
        return FEATURES.filter { it.first != "native_liquid_glass" || platform == "iOS" }.map { (key, label, note) ->
            TGSettingRow.Toggle("f:$key", t(label), on(key), t(note))
        } + TGSettingRow.Toggle("l:watch_own", t("Watch with its own connection"), look("watch_own") == true,
            t("The watch connects to Telegram by itself, with its own session approved by this app, and keeps working with the phone off. Off: the watch shows what this app receives."))
    }

    // 5.1: a search leaves out the rows still being asked for (greyed in the tab itself), as before.
    private fun data(searching: Boolean = false): List<TGSettingSection> = (autoSaveSections() + autoDownloadSections() + listOf(
        TGSettingSection("", listOfNotNull(
            // 5.1: «…» until the size is known, so the row has its height from the first frame.
            TGSettingRow.Info("a:cache", t("Caché"), mutable.value.cache.ifEmpty { "…" }),
            TGSettingRow.Button("a:clear_cache", t("Borrar caché")),
            TGSettingRow.Button("a:download_history", t("Historial de descargas")),
            TGSettingRow.Button("a:reconnect", t("Reconnect")),
            TGSettingRow.Button("a:restart", t("Restart the app")),
            if (platform == "Android") TGSettingRow.Button("a:quit", t("Quit Tg-As"), danger = true) else null,
            TGSettingRow.Button("a:reset:all", t("Restablecer todos los ajustes")),
            TGSettingRow.Button("a:delete_all", t("Borrar todos los datos"), danger = true),
        )),
        TGSettingSection(t("Acerca de"), listOf(
            TGSettingRow.Info("a:version", "TeleGraph", store.state.value.version + " · " + platform),
            TGSettingRow.Button("a:privacy", t("Política de privacidad")),
        )),
    )).let { sections ->
        if (!searching) sections
        else sections.map { section -> section.copy(rows = section.rows.filterNot { it.waitingRow }) }.filter { it.rows.isNotEmpty() }
    }

    /** «Buscar en ajustes»: every row of every section with all the words, its section kept around it. */
    fun matches(query: String = mutable.value.query): List<TGSettingMatch> {
        val words = tgSearchWords(query)
        if (words.isEmpty()) return emptyList()
        return TGSettingsTab.entries.flatMap { tab ->
            val tabLabel = t(tab.label)
            sections(tab, searching = true).mapNotNull { section ->
                val rows = section.rows.filter { row ->
                    // The wording used before 4.2 (including «pegatina») still finds the switch.
                    val alias = when (row.key) {
                        "n:keep_picker" -> t("Close picker after choosing an emoji or sticker")
                        "p:translation_scope" -> (row as? TGSettingRow.Choice)?.options.orEmpty().joinToString(" ") { it.label }
                        "p:translation_mode" -> row.let { (it as? TGSettingRow.Choice)?.options.orEmpty() }
                            .joinToString(" ") { it.label } + " " + t("Idioma")
                        "p:chat_swipe_mode" -> "deslizar carpetas acciones chats swipe folders gestures" + " " + t("Switch folders") + " " + t("Chat actions")
                        "p:story_alignment" -> "alineación historias expandidas fila cabecera stories story row " + t("Stories")
                        "p:story_open_profile" -> "historias autor perfil ficha contacto nombre foto avatar stories author contact profile chat " + t("Stories") + " " + t("Contact card")
                        "a:home_icons" -> "icono personalizado foto imagen logo acceso directo inicio widget launcher shortcut photo home icon " + t("Image")
                        else -> ""
                    }
                    val haystack = tgSearchWords(listOf(tabLabel, section.title, row.label, row.note, row.shown, alias).joinToString(" ")).joinToString(" ")
                    words.all { it in haystack }
                }
                if (rows.isEmpty()) null else TGSettingMatch(tab, section.copy(rows = rows))
            }
        }
    }

    // ---- what a row does

    /** A switch: the setting, the appearance, the composition or a complex feature, the other way round. */
    suspend fun flip(row: TGSettingRow.Toggle) = set(row.key, !row.on)

    /** Patch a single override. Null removes it without rewriting other chats or the Telegram theme. */
    internal suspend fun setIncoming(peer: String?, palette: String?, enabled: Boolean?): Boolean {
        val target = peer ?: palette ?: return enabled != null && set("l:adaptive_incoming", enabled)
        if (target.isBlank()) return false
        return set(if (peer != null) "l:adaptive_incoming_chat" else "l:adaptive_incoming_theme",
            JSONObject().put("target", target).put("enabled", enabled ?: JSONObject.NULL))
    }

    internal suspend fun setIncomingSource(peer: String?, palette: String?, source: TGIncomingMode?): Boolean {
        val target = peer ?: palette ?: return source != null && set("l:incoming_source", source.code)
        if (target.isBlank()) return false
        return set(if (peer != null) "l:incoming_source_chat" else "l:incoming_source_theme",
            JSONObject().put("target", target).put("source", source?.code ?: JSONObject.NULL))
    }

    /** One local write after Telegram assigns an ID. The draft's settings never contain these keys. */
    internal suspend fun setIncomingDraft(id: String, draft: TGThemeDraft): Boolean {
        if (id.isBlank() || !current()) return false
        val changes = JSONObject()
        if (draft.incomingChanged) changes.put("adaptive_incoming_theme",
            JSONObject().put("target", id).put("enabled", draft.adaptiveIncoming ?: JSONObject.NULL))
        if (draft.sourceChanged) changes.put("incoming_source_theme",
            JSONObject().put("target", id).put("source", draft.incomingSource?.code ?: JSONObject.NULL))
        return changes.length() == 0 || writes.withLock { current() && saveLook(changes) }
    }

    /** A wallpaper editor may sit over another Settings instance, including an active search. */
    internal fun reflectIncoming(enabled: Boolean, source: TGIncomingMode? = null) {
        if (!current()) return
        val switch = "l:adaptive_incoming" !in pending && (look("adaptive_incoming") == true) != enabled
        val mode = source != null && "l:incoming_source" !in pending &&
            (TGIncomingMode.parse(look("incoming_source")) ?: TGIncomingMode.AUTO) != source
        if (!switch && !mode) return
        mutable.update { state ->
            val copy = JSONObject(state.look.toString())
            if (switch) copy.put("adaptive_incoming", enabled)
            if (mode) copy.put("incoming_source", source?.code)
            state.copy(look = copy)
        }
    }

    // 5.1: a switch did not move until the core answered, three quick «+» counted from the same old value, and two
    // quick «Composición» changes each sent a copy of the whole presentation, so the second undid the first. The
    // settings, look and composition values now change here at once ([pending] keeps them over answers that
    // arrive meanwhile) and the writes go one after another.
    private val writes = kotlinx.coroutines.sync.Mutex()
    private val pending = LinkedHashMap<String, Any>()

    private fun optimistic(key: String, value: Any): Boolean =
        key.substringBefore(':') in setOf("s", "f", "l", "p") && key != "s:language" && (value is Boolean || value is Number || value is String)

    /** [this] (the settings or the look) with the values still on their way to the core. */
    private fun JSONObject.withPending(look: Boolean): JSONObject {
        val mine = pending.filterKeys { key -> key.substringBefore(':') in (if (look) setOf("l", "p") else setOf("s", "f")) }
        if (mine.isEmpty()) return this
        val copy = JSONObject(toString())
        mine.forEach { (key, value) ->
            val name = key.substringAfter(':')
            when (key.substringBefore(':')) {
                "s", "l" -> copy.put(name, value)
                "f" -> copy.put("advanced_features", (copy.optJSONObject("advanced_features") ?: JSONObject()).put(name, value))
                "p" -> copy.put("presentation", (copy.optJSONObject("presentation") ?: JSONObject()).put(name, value))
            }
        }
        return copy
    }

    /** Saves [value] where [key] says. */
    suspend fun set(key: String, value: Any): Boolean {
        if (key.startsWith("split:")) {
            val section = key.substringAfter(':')
            if (!current() || section !in TGSplitSections.optional || value !is Boolean) return false
            // Each tap sees all outstanding edits through the same optimistic presentation key.
            val sections = TGSplitSections(presentation.optString("split_sections"))
            return set("p:split_sections", sections.custom(section, value))
        }
        if (!optimistic(key, value)) return writes.withLock { write(key, value) }
        pending[key] = value
        mutable.update { it.copy(values = it.values.withPending(look = false), look = it.look.withPending(look = true)) }
        val done = try {
            writes.withLock { write(key, value) }
        } finally {
            if (pending[key] === value) pending.remove(key)
        }
        if (!done && current()) {
            // The value the core keeps, again.
            val values = runCatching { api.settings() as? JSONObject }.getOrNull()
            val look = runCatching { api.appearance(account = account) as? JSONObject }.getOrNull()
            if (current()) mutable.update {
                it.copy(values = (values ?: it.values).withPending(look = false), look = (look ?: it.look).withPending(look = true))
            }
        }
        return done
    }

    private suspend fun write(key: String, value: Any): Boolean {
        val name = key.substringAfter(':')
        return when (key.substringBefore(':')) {
            "s" -> save(JSONObject().put(name, value))
            "f" -> save(JSONObject().put("advanced_features", JSONObject().put(name, value)))
            "l" -> saveLook(JSONObject().put(name, value))
            "p" -> {
                val changes = JSONObject().put(name, value)
                if (name == "list_avatar_size") changes.put("avatar_size", 0)
                // Apply only this setting so that a photo slider cannot restore a previous
                // row size (or the other way round) while its neighbour is still saving.
                saveLook(JSONObject().put("presentation_changes", changes))
            }
            "m" -> saveProfile(name, value as? String ?: "")
            "k" -> lockOption(name, value)
            "g" -> privacy(name, value == true)
            "an" -> accountNotify(name, value == true)
            "as", "ax" -> setAutoSave(key.substringBefore(':'), name, value)
            "ad" -> setAutoDownload(name, value)
            "alias" -> alias(name, value as? String ?: "")
            else -> lookSet(key.substringBefore(':'), name, value)
        }
    }

    /** Settings (api_settings); a new language brings its texts. */
    suspend fun save(values: JSONObject): Boolean {
        val before = text("language")
        val result = call { api.settings(values = values) as? JSONObject }?.getOrNull() ?: return false
        mutable.update { it.copy(values = result.withPending(look = false)) }
        if (values.has("language") && result.optString("language") != before) {
            store.relocalize()
            refreshLanguages()
        }
        return true
    }

    /** The appearance (api_appearance); the native look follows it. */
    suspend fun saveLook(values: JSONObject): Boolean {
        val result = call { api.appearance(values = values, account = account) as? JSONObject }?.getOrNull() ?: return false
        if (values.keys().asSequence().any { it.startsWith("adaptive_incoming") || it.startsWith("incoming_source") }) store.wallpapers.update(result)
        adopt(result)
        return true
    }

    /** Phase 3p: the appearance an answer brought (a background, a logo's picture); the native look follows it. */
    internal suspend fun adopt(look: Any?) {
        if (look !is JSONObject) return
        mutable.update { it.copy(look = look.withPending(look = true)) }
        store.windows.adopt(look)
        store.refreshLook()
    }

    /** A row was tapped: its sheet, its form or its action. */
    suspend fun tap(row: TGSettingRow) {
        if (row.waitingRow) return
        when (row) {
            is TGSettingRow.Toggle -> flip(row)
            is TGSettingRow.Choice -> show(TGSettingsSheet.Choose(row))
            is TGSettingRow.Number -> show(TGSettingsSheet.Prompt(row.key, row.label, row.value.toString(), "", 4, numeric = true,
                min = row.min, max = row.max))
            is TGSettingRow.Colour -> show(TGSettingsSheet.Colour(row))
            is TGSettingRow.Field -> show(TGSettingsSheet.Prompt(row.key, row.label, row.value, row.placeholder, row.limit))
            is TGSettingRow.Button, is TGSettingRow.Link, is TGSettingRow.Swatch -> act(row.key)
            is TGSettingRow.Info, is TGSettingRow.Note, is TGSettingRow.Picture -> {}
        }
    }

    /** A list's choice. */
    suspend fun choose(row: TGSettingRow.Choice, option: TGSettingOption) {
        if (row.key.startsWith("gesture:")) {
            if (!current()) return
            val item = TGGestureSetting.entries.firstOrNull { it.key == row.key.substringAfter(':') } ?: return
            when (option.value) {
                "app" -> set("p:" + item.key, 0)
                "system" -> if (item.system) set("p:" + item.key, -1)
                "custom" -> {
                    val saved = presentation.optInt(item.key)
                    show(TGSettingsSheet.Prompt("p:" + item.key, t(item.label) + " (" + item.unit + ")",
                        saved.takeIf { it in item.range }?.toString().orEmpty(), "", 4, numeric = true,
                        min = item.range.first, max = item.range.last))
                }
            }
            return
        }
        if (row.key == "p:translation_mode" && option.value == "fixed") {
            // Cancel leaves the previous pair untouched, including when switching between fixed languages.
            if (current()) show(TGSettingsSheet.Choose(translationChoice(TGTranslationTarget(presentation))))
            return
        }
        if (option.value == row.value) return
        if (row.key == "p:translation_language") {
            val code = TGTranslationTarget.code(option.value) ?: return
            val change = JSONObject().put("translation_mode", "fixed").put("translation_language", code)
            writes.withLock { if (current()) saveLook(JSONObject().put("presentation_changes", change)) }
            return
        }
        // 5.1: «2 GB» and «4 GB» (the sizes of «Guardar en la galería» and «Automatic media download») do not fit an
        // Int: toInt() threw and the whole app closed. Those go as a Long.
        val value: Any = if (row.numeric) option.value.toIntOrNull() ?: option.value.toLongOrNull() ?: return else option.value
        set(row.key, value)
    }

    /**
     * A number typed or slid: zero keeps the usual size where zero is allowed; otherwise it stays within
     * [TGSettingRow.Number]'s bounds (numericSlider and presentation.js number()). False when it is not a number.
     */
    suspend fun number(row: TGSettingRow.Number, value: Int): Boolean {
        val bounded = value.coerceIn(row.min, row.max).let { if (it != 0 && it < row.nonzeroMin) row.nonzeroMin else it }
        return bounded == row.value || set(row.key, bounded)
    }

    /** «−» and «+» of «Clásico»: one more or one less; a size where zero is the usual one goes between zero and its least. */
    suspend fun step(row: TGSettingRow.Number, delta: Int): Boolean {
        val next = when {
            row.min == 0 && delta > 0 && row.value == 0 -> maxOf(row.nonzeroMin, 1)
            row.min == 0 && delta < 0 && row.value <= row.nonzeroMin -> 0
            else -> row.value + delta
        }
        return number(row, next)
    }

    /** A prompt's «Guardar». */
    suspend fun submit(prompt: TGSettingsSheet.Prompt, text: String): Boolean {
        if (prompt.numeric) {
            val value = text.trim().toIntOrNull() ?: run {
                store.showToast(t("Error"))
                store.play(TGHaptic.ERROR)
                return false
            }
            val row = TGSettingRow.Number(prompt.key, prompt.title, prompt.value.toIntOrNull() ?: 0, prompt.min, prompt.max,
                nonzeroMin = if (prompt.key.startsWith("p:") && prompt.min == 0) minimumOf(prompt.key) else prompt.min)
            return number(row, value)
        }
        val value = text.trim().take(prompt.limit)
        return value == prompt.value || set(prompt.key, value)
    }

    /** The least a size of the composition may be once it is not zero. */
    private fun minimumOf(key: String): Int = composition().flatMap { it.rows }.filterIsInstance<TGSettingRow.Number>()
        .firstOrNull { it.key == key }?.nonzeroMin ?: 0

    internal fun colorMotion() = TGColorMotion.read(presentation)

    internal fun colourStops(row: TGSettingRow.Colour): List<String> {
        val key = row.paletteKey
        val stops = state.value.look.optJSONObject("color_stops")?.optJSONArray(key)
        if (stops != null && stops.length() in 2..4) {
            val values = List(stops.length()) { stops.optString(it) }
            if (values.all(TG_COLOR::matches)) return values
        }
        // Old two-colour preferences have no explicit stops.
        if (key in setOf("s:accent_color", "s:bubble_in_color", "s:bubble_out_color")) {
            val name = key.removePrefix("s:")
            val first = text(name)
            val last = text(name.replace("_color", "_end_color"))
            if (TG_COLOR.matches(first)) return if (TG_COLOR.matches(last)) listOf(first, last) else listOf(first)
        }
        return listOfNotNull(row.value.takeIf { !row.end && TG_COLOR.matches(it) })
    }

    /** Save one complete palette. An empty array restores the theme. Do not send separate colour and end writes. */
    suspend fun colours(row: TGSettingRow.Colour, stops: List<String>, animate: Boolean? = null): Boolean {
        if (stops.size > 4 || !stops.all(TG_COLOR::matches)) return false
        val key = row.paletteKey
        val edits = JSONObject().put(key, JSONArray(stops.map { it.lowercase() }))
        return writes.withLock {
            val patch = JSONObject().put("color_stops", edits)
            val motion = colorMotion()
            val active = if (stops.size < 2) motion.global else animate ?: motion.on(key)
            if (motion.on(key) != active) patch.put("presentation_changes", JSONObject()
                .put("color_motion_exceptions", motion.changing(key, active)))
            if (!current() || !saveLook(patch)) return@withLock false
            if (key.startsWith("s:")) {
                val fresh = call { api.settings() as? JSONObject }?.getOrNull() ?: return@withLock false
                mutable.update { it.copy(values = fresh.withPending(look = false)) }
            }
            true
        }
    }

    /** The row's reset action. Restoring a legacy end keeps the explicit start. */
    suspend fun colour(row: TGSettingRow.Colour, value: String): Boolean {
        val chosen = value.trim().lowercase()
        if (chosen.isNotEmpty() && !TG_COLOR.matches(chosen)) return false
        if (row.end) {
            val previous = colourStops(row)
            if (chosen.isNotEmpty() && previous.isEmpty()) return set(row.key, chosen)
            return colours(row, if (chosen.isEmpty()) previous.take(1) else previous.dropLast(1) + chosen)
        }
        return colours(row, listOfNotNull(chosen.ifEmpty { null }))
    }

    /** What a button does. */
    suspend fun act(key: String) {
        if (key.startsWith("a:menu_")) {
            val menu = TGActionMenu.entries.firstOrNull { key == "a:" + it.field } ?: return
            if (current()) show(TGSettingsSheet.Menu(menu.field, presentation.optString(menu.field)))
            return
        }
        when (key) {
            "a:reset_name" -> save(JSONObject().put("app_display_name", ""))
            "a:reset_panels" -> saveLook(JSONObject().put("side_width", 0).put("windows", JSONArray()))
            "a:reset_gestures" -> writes.withLock {
                val patch = JSONObject()
                TGGestureSetting.entries.forEach { patch.put(it.key, 0) }
                if (current()) saveLook(JSONObject().put("presentation_changes", patch))
            }
            "a:reset_presentation" -> saveLook(JSONObject().put("presentation", JSONObject()))
            "a:reset:appearance", "a:reset:customization", "a:reset:all" -> reset(key.substringAfterLast(':'))
            "a:default_reaction" -> reactions()
            "a:chat_folders" -> show(TGSettingsSheet.Folders)
            "a:news" -> show(TGSettingsSheet.News)
            "a:tab_order" -> show(TGSettingsSheet.TabOrder)
            "a:list_header" -> show(TGSettingsSheet.ListHeader)
            "a:check_notifications" -> checkNotifications()
            "a:notification_history" -> history("notifications")
            "a:download_history" -> history("downloads")
            "a:auto_save_clear" -> clearAutoSaveExceptions()
            "a:telegram_notifications" -> store.notifications.telegram()
            "a:clear_cache" -> call { api.clearCache() as? String }?.getOrNull()?.let { freed ->
                store.showToast(t("Liberado: {size}").replace("{size}", freed))
                store.play(TGHaptic.SUCCESS)
                refreshCache()
            }
            "a:reconnect" -> store.chats.reconnect()
            "a:restart" -> if (call { api.restart() } != null) store.synchronize()
            "a:quit" -> call { api.quit() }
            "a:delete_all" -> show(TGSettingsSheet.Confirm(t("¿Borrar todos los datos? Se cerraran todas las sesiones de este dispositivo."),
                danger = true) { call { api.deleteAll() } })
            else -> if (!exceptionAct(key) && !lookAct(key)) accountAct(key)
        }
    }

    /** «Restablecer ajustes de apariencia» or «… todos los ajustes», after its question (app.js reset). */
    private fun reset(scope: String) {
        val question = t(if (scope == "all")
            "Se restablecerán todos los ajustes de esta app en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán."
        else "Se restablecerán los ajustes de esta sección en este dispositivo. Tus cuentas, sesiones, mensajes y bloqueo de seguridad se conservarán. Los ajustes guardados en Telegram no cambiarán.")
        show(TGSettingsSheet.Confirm(question, danger = true) {
            val before = text("language")
            val result = call { api.resetSettings(scope = scope, account = account) as? JSONObject }?.getOrNull() ?: return@Confirm
            mutable.update {
                it.copy(values = result.optJSONObject("settings") ?: it.values, look = result.optJSONObject("appearance") ?: it.look,
                    logoDraft = null)
            }
            store.play(TGHaptic.SUCCESS)
            store.refreshLook()
            if (text("language") != before) {
                store.relocalize()
                refreshLanguages()
            }
        })
    }

    // ---- «Default reaction» (chooseDefaultReaction)

    private suspend fun reactions() {
        val data = call { api.defaultReactionChoices() as? JSONObject }?.getOrNull() ?: return
        fun list(name: String) = data.optJSONArray(name)?.let { items -> (0 until items.length()).map { items.optString(it) } }.orEmpty()
        show(TGSettingsSheet.Reaction(list("standard"), list("custom"), data.optString("current")))
    }

    /** A reaction chosen: saved here and, when Telegram takes it, there too. */
    suspend fun react(value: String) {
        dismiss()
        val result = call { api.setDefaultReaction(value = value, account = account) as? JSONObject }?.getOrNull() ?: return
        mutable.update { it.copy(values = JSONObject(it.values.toString()).put("quick_reaction", result.optString("current"))) }
        store.showToast(if (result.optBoolean("synced")) t("Saved.") else t("Saved.") + " · " + t("This device"))
        store.play(TGHaptic.SUCCESS)
    }

    // ---- «Comprobar notificaciones» (checkNotificationStatus)

    suspend fun checkNotifications() {
        show(TGSettingsSheet.Status(null))
        val status = try {
            if (!current()) return
            api.notificationStatus() as? JSONObject
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            null
        }
        if (!current() || mutable.value.sheet !is TGSettingsSheet.Status) return
        show(TGSettingsSheet.Status(if (status == null) listOf(TGStatusLine(t("No se pudo consultar el estado. Vuelve a intentarlo."), "error"))
            else statusLines(status)))
    }

    /** What the check says (checkNotificationStatus's text, its failure details and the permission). */
    fun statusLines(status: JSONObject): List<TGStatusLine> {
        val lines = mutableListOf<TGStatusLine>()
        val registered = status.optInt("registered_accounts")
        val connected = status.optInt("connected_accounts")
        val state = status.optString("state")
        val disabled = mutable.value.values.optBoolean("notifications", true).not() || state == "disabled"
        val accepted = state == "registered" && registered > 0 && connected > 0 && registered >= connected
        val failed = !disabled && state in setOf("retrying", "unavailable")
        lines += TGStatusLine(when {
            disabled -> t("Las notificaciones están desactivadas en esta app.")
            accepted -> t("Telegram ha aceptado el registro de {count} cuenta(s).").replace("{count}", registered.toString())
            state == "retrying" -> t("La activación de las notificaciones no se ha completado. La app volverá a intentarlo automáticamente.")
            connected == 0 -> t("Conecta una cuenta para comprobar el registro de notificaciones.")
            state == "unavailable" -> t("No se pudo completar la activación de las notificaciones.")
            else -> t("Esperando a que se complete el registro de notificaciones.")
        })
        if (failed) {
            lines += TGStatusLine(t("Cuentas registradas en Telegram: {registered}. Cuentas conectadas: {connected}.")
                .replace("{registered}", registered.toString()).replace("{connected}", connected.toString()), "muted")
            lines += failureDetails(status.optString("phase"), status.optString("error"), status.optString("provider"))
        }
        val warning = if (disabled || status.isNull("privacy_warning")) "" else status.optString("privacy_warning")
        if (warning.isNotEmpty()) {
            lines += TGStatusLine(t("Pendiente de confirmar la privacidad de los avisos. La app volverá a intentarlo; esto no anula los registros que Telegram ya ha aceptado."))
            lines += failureDetails("privacy", warning, "", "muted")
        }
        val error = status.optString("error")
        val permission = status.optString("permission").ifEmpty {
            when (error) { "permission_denied" -> "denied"; "permission_not_requested" -> "not_requested"; else -> "unknown" }
        }
        lines += TGStatusLine(t(when (permission) {
            "denied" -> "Permiso denegado. Activa las notificaciones en Ajustes del sistema."
            "not_requested" -> "Todavía no se ha concedido permiso para las notificaciones."
            "granted" -> "Permiso de notificaciones concedido por el sistema."
            else -> "Permiso del sistema: sin comprobar."
        }), if (permission == "denied") "error" else "muted")
        if (status.optString("provider") == "APNs" && status.optBoolean("token_received")) {
            lines += TGStatusLine(t(if (status.optBoolean("sandbox")) "Entorno de Apple: desarrollo." else "Entorno de Apple: distribución."), "muted")
        }
        if (accepted && !disabled && warning.isEmpty() && permission != "denied" && permission != "not_requested") {
            lines += TGStatusLine(t("Si no aparecen avisos, revisa el permiso de notificaciones y los modos de concentración en Ajustes del sistema."), "muted")
        }
        return lines
    }

    /** The step that failed and why, from fixed codes only (notificationFailureDetails). */
    private fun failureDetails(phase: String, error: String, provider: String, kind: String = "error"): List<TGStatusLine> {
        val connection = "La conexión falló durante la solicitud."
        val app = "La app no pudo preparar o procesar la solicitud."
        val telegram = "Telegram devolvió un error al procesar la solicitud."
        val token = "Telegram rechazó el identificador de notificaciones del dispositivo."
        val missing = "Falta la configuración del proveedor de notificaciones de esta app en Telegram."
        val session = "Telegram no pudo validar la sesión de esta cuenta."
        val flood = "Telegram ha limitado temporalmente estas solicitudes."
        val causes = mapOf(
            "permission_denied" to "El sistema no ha autorizado los avisos.",
            "permission_not_requested" to "Falta solicitar el permiso de notificaciones.",
            "permission_query_failed" to "No se pudo consultar el permiso de notificaciones del sistema.",
            "privacy_registration" to "Telegram no confirmó los ajustes de privacidad de los avisos.",
            "registration_rejected" to "Telegram no confirmó el registro de este dispositivo.",
            "registration_error" to "La activación falló por un error no identificado.",
            "TimeoutError" to "No se recibió a tiempo una respuesta a la solicitud.",
            "ConnectionError" to connection, "ConnectionResetError" to connection, "ConnectionAbortedError" to connection,
            "BrokenPipeError" to connection, "OSError" to connection,
            "TypeError" to app, "ValueError" to app, "RuntimeError" to app,
            "RPCError" to telegram, "BadRequestError" to telegram, "ServerError" to telegram, "RpcCallFailError" to telegram,
            "TokenInvalidError" to token, "TokenEmptyError" to token, "TokenTypeInvalidError" to token, "TokenWasInvalidatedError" to token,
            "TOKEN_EMPTY" to token, "TOKEN_INVALID" to token, "TOKEN_TYPE_INVALID" to token, "TOKEN_WAS_INVALIDATED" to token,
            "AppPushApiKeyMissingError" to missing, "APP_PUSH_APIKEY_MISSING" to missing,
            "AuthKeyUnregisteredError" to session, "AuthKeyInvalidError" to session, "AuthKeyDuplicatedError" to session,
            "SessionRevokedError" to session, "SessionExpiredError" to session,
            "FloodWaitError" to flood, "FloodPremiumWaitError" to flood,
        )
        val apple = Regex("APNs_-?\\d{1,10}").matches(error)
        val code = if (apple || error in causes) error else null
        val phases = mapOf(
            "permission" to "Paso: permiso de notificaciones del sistema.",
            "native" to if (provider == "APNs") "Paso: registro del dispositivo con Apple." else "Paso: registro del dispositivo con el sistema.",
            "privacy" to "Paso: privacidad de los avisos en Telegram.",
            "telegram" to "Paso: registro con Telegram.",
        )
        val fallback = when {
            code?.startsWith("permission_") == true -> "permission"
            code == "privacy_registration" -> "privacy"
            apple -> "native"
            code != null -> "telegram"
            else -> null
        }
        val step = if (phase in phases) phase else fallback
        return listOfNotNull(
            TGStatusLine(t(phases[step] ?: "Paso: activación de las notificaciones.")),
            TGStatusLine(t(when {
                apple -> "Apple no pudo registrar el dispositivo para recibir avisos."
                code != null -> causes.getValue(code)
                else -> "No hay un código de error disponible para esta comprobación."
            }), kind),
            code?.let { TGStatusLine(t("Código: {code}.").replace("{code}", it), "muted") },
        )
    }

    // ---- both histories (historySheet, 3.5.1)

    /** The notification or the download history. */
    suspend fun history(kind: String) {
        // 5.1: a second tap while the first was still asking loaded (and opened) the history twice.
        if (mutable.value.busy) return
        mutable.update { it.copy(busy = true) }
        val shown = try {
            val rows = call { if (kind == "downloads") api.downloadHistory(account = account) else api.notificationHistory(account = account) }
                ?.getOrNull() as? JSONArray
            // 5.1: a 90-day history is thousands of entries, each with its dates formatted: made away from the screen.
            rows?.let { kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) { historyRows(kind, it) } }
        } finally {
            mutable.update { it.copy(busy = false) }
        }
        if (shown == null || !current()) return
        show(TGSettingsSheet.History(kind, shown))
    }

    /** The rows as the sheet shows them: what happened, where from and when; or the file, its state, size and date. */
    fun historyRows(kind: String, rows: JSONArray): List<TGHistoryRow> {
        val language = tgLocale(store.state.value.language)
        val format = java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT, language)
        val date = { stamp: Double -> format.format(java.util.Date((stamp * 1000).toLong())) }
        return (0 until rows.length()).mapNotNull { index ->
            val row = rows.optJSONObject(index) ?: return@mapNotNull null
            val id = if (row.isNull("id") || !row.has("id")) null else row.optLong("id")
            if (kind == "downloads") {
                val state = mapOf("ready" to "Descarga completada", "failed" to "Descarga fallida", "cancelled" to "Descarga cancelada")
                val total = row.optLong("total")
                val name = row.optString("name")
                val peer = row.optLong("peer")
                val messageId = row.optLong("message_id")
                // 4.1: the chat it came from and what the file is.
                val (symbol, visual) = fileKind(name)
                val thumbnail = if (visual && peer != 0L && messageId > 0 && store.state.value.inlineMedia)
                    store.client.resource("/media", mapOf("peer" to peer.toString(), "id" to messageId.toString(), "thumb" to "1"))
                else null
                TGHistoryRow(id, name.ifEmpty { t("File") },
                    listOf(state[row.optString("state")]?.let(t) ?: row.optString("state"), if (total > 0) TGDownload.size(total) else "",
                        date(row.optDouble("stamp"))).filter { it.isNotEmpty() }.joinToString(" · "),
                    peer = peer, messageId = messageId, available = row.optBoolean("available"),
                    located = row.optBoolean("located"), saved = if (row.isNull("saved")) "" else row.optString("saved"),
                    content = store.chats.state.value.chat(peer)?.name ?: "", thumbnail = thumbnail, symbol = symbol)
            } else {
                val phases = mapOf("received" to "Received", "duplicate" to "Duplicate suppressed", "suppressed" to "Not shown",
                    "in_app" to "Shown in app", "submitted" to "Submitted to system", "failed" to "Delivery failed")
                val phase = row.optString("phase")
                val what = (phases[phase]?.let(t) ?: phase) + " · " + row.optString("source")
                // 4.1: a notification shown keeps «chat: message»; the entry leads with who wrote and what.
                val content = if (row.isNull("content")) "" else row.optString("content")
                if (content.isEmpty()) {
                    TGHistoryRow(id, what, date(row.optDouble("stamp")))
                } else {
                    val parts = content.split(":", limit = 2).map { it.trim() }
                    val named = parts.size == 2 && parts[0].isNotEmpty()
                    TGHistoryRow(id, if (named) parts[0] else what, "$what · ${date(row.optDouble("stamp"))}",
                        content = if (named) parts[1] else content, symbol = "bell")
                }
            }
        }
    }

    /** What kind of file a downloaded name is: its symbol, and whether it has a picture to show. */
    private fun fileKind(name: String): Pair<String, Boolean> = when (name.substringAfterLast('.', "").lowercase()) {
        "jpg", "jpeg", "png", "heic", "heif", "webp", "gif", "bmp", "tif", "tiff" -> "photo" to true
        "mp4", "mov", "m4v", "webm", "mkv", "avi", "3gp" -> "video" to true
        "mp3", "m4a", "ogg", "oga", "opus", "wav", "flac", "aac" -> "audio" to false
        "zip", "rar", "7z", "tar", "gz", "xz" -> "archive" to false
        "apk", "ipa" -> "app" to false
        else -> "file" to false
    }

    /** «Select» / «Cancel»: choosing entries to delete together. */
    fun selecting(on: Boolean) = (mutable.value.sheet as? TGSettingsSheet.History)?.let { show(it.copy(selecting = on, chosen = emptySet())) }

    fun choose(id: Long) = (mutable.value.sheet as? TGSettingsSheet.History)?.let {
        show(it.copy(chosen = if (id in it.chosen) it.chosen - id else it.chosen + id))
    }

    /** Deletes [ids] (one entry or the chosen ones) and shows the history again. */
    suspend fun delete(kind: String, ids: Collection<Long>) {
        if (ids.isEmpty()) return
        val list = JSONArray(ids.toList())
        call { if (kind == "downloads") api.downloadHistoryDelete(rows = list, account = account) else api.notificationHistoryDelete(ids = list, account = account) }
            ?: return
        history(kind)
    }

    /**
     * «Delete» of «Delete by period»: first its question. [from] and [to] are days (yyyy-MM-dd) of the device;
     * false when one of them is not a day.
     */
    fun askDeletePeriod(kind: String, period: String, from: String = "", to: String = ""): Boolean {
        val range = if (period == "range") dayRange(from, to) ?: return false else null
        show(TGSettingsSheet.Confirm(t("Delete the entries of this period? Saved files are kept."), danger = true) {
            deletePeriod(kind, period, range)
        })
        return true
    }

    /** Two whole days of the device (both included, either order): from the first's midnight to the instant before
     *  the midnight after the last. Null when one is not a day; an empty one is today. */
    fun dayRange(from: String, to: String): Pair<Double, Double>? {
        val format = java.text.SimpleDateFormat("yyyy-MM-dd", java.util.Locale.ROOT).apply { isLenient = false }
        val today = format.format(java.util.Date())
        val days = listOf(from, to).map { text ->
            runCatching { format.parse(text.trim().ifEmpty { today }) }.getOrNull() ?: return null
        }.sorted()
        val after = java.util.Calendar.getInstance().apply {
            time = days[1]
            add(java.util.Calendar.DAY_OF_MONTH, 1)
        }
        return days[0].time / 1000.0 to after.timeInMillis / 1000.0 - 0.001
    }

    /** «Delete by period»: a preset, or [range] (seconds) for «Between two dates». */
    suspend fun deletePeriod(kind: String, period: String, range: Pair<Double, Double>? = null) {
        val chosen: Any = if (range != null) Unset else period
        val start: Any = range?.first ?: Unset
        val end: Any = range?.second ?: Unset
        call {
            if (kind == "downloads") api.downloadHistoryDeleteRange(account = account, period = chosen, start = start, end = end)
            else api.notificationHistoryDeleteRange(account = account, period = chosen, start = start, end = end)
        } ?: return
        history(kind)
    }

    /** «Clear history», after its question. */
    fun askClear(kind: String) = show(TGSettingsSheet.Confirm(t("Delete the whole history?"), danger = true) {
        call { if (kind == "downloads") api.downloadHistoryClear(account = account) else api.notificationHistoryClear(account = account) }
            ?: return@Confirm
        history(kind)
    })

    fun askPeriod(kind: String) = show(TGSettingsSheet.Period(kind))

    /** «Ir a la descarga» (goToDownload): its choices. */
    fun goToDownload(row: TGHistoryRow) = show(TGSettingsSheet.Download(row))

    /** «Abrir la app Archivos» / «Abrir la copia guardada»: false when the copy is gone. */
    suspend fun locate(row: TGHistoryRow): Boolean {
        val id = row.id ?: return false
        val opened = runCatching { (api.downloadHistoryLocate(row = id, account = account) as? JSONObject)?.optBoolean("opened") }.getOrNull() == true
        if (!opened && current()) store.showToast(t("La copia guardada ya no está disponible."))
        return opened
    }

    /** «Ir a la descarga»'s choices that apply to [row], in goToDownload's order. */
    fun downloadChoices(row: TGHistoryRow): List<Pair<String, String>> = listOfNotNull(
        if (row.located) "locate" to t(when {
            row.saved == "save_gallery" -> if (platform == "iOS") "Abrir Fotos" else "Abrir en la galería"
            else -> if (platform == "iOS") "Abrir la app Archivos" else "Abrir la copia guardada"
        }) else null,
        if (row.available) "manage" to t("Gestionar en Descargas") else null,
        "message" to t("Ir al mensaje"),
        if (!row.available) "again" to t("Descargar de nuevo") else null,
    )

    /**
     * One of [downloadChoices]. «Ir al mensaje» answers the chat to open (the caller opens its screen and
     * [TGConversation.jumpWhenOpen] brings the message into view); the rest happen here.
     */
    suspend fun download(row: TGHistoryRow, choice: String): TGChat? {
        dismiss()
        val peer = row.peer ?: return null
        when (choice) {
            "locate" -> locate(row)
            "manage" -> store.downloads.show()
            "again" -> {
                val id = row.messageId ?: return null
                call {
                    if (row.title.isNotEmpty() && row.title != t("File")) api.downloadStart(peer = peer, id = id, account = account, name = row.title)
                    else api.downloadStart(peer = peer, id = id, account = account)
                } ?: return null
                store.downloads.show()
            }
            "message" -> return store.chats.state.value.chat(peer) ?: TGChat(peer, "…")
        }
        return null
    }
}

/** A ringtone saved in the account (api_ringtones). */
data class TGRingtone(val id: String, val title: String)

/** Telegram's notification settings of a kind of chat or of one chat (notification_settings.read_settings). */
data class TGNotifySettings(
    val showPreviews: Boolean = true,
    val silent: Boolean = false,
    val storiesMuted: Boolean = false,
    val storiesHideSender: Boolean = false,
    /** Seconds since 1970; null when not muted, 2147483647 for ever. */
    val muteUntil: Long? = null,
    val sound: String? = null,
    val storiesSound: String? = null,
) {
    companion object {
        const val FOREVER = 2147483647L

        fun from(value: Any?): TGNotifySettings {
            val item = value as? JSONObject ?: JSONObject()
            fun flag(key: String, fallback: Boolean) = if (item.isNull(key)) fallback else item.optBoolean(key, fallback)
            fun name(key: String) = if (item.isNull(key) || !item.has(key)) null else item.optString(key)
            return TGNotifySettings(flag("show_previews", true), flag("silent", false), flag("stories_muted", false),
                flag("stories_hide_sender", false), if (item.isNull("mute_until") || !item.has("mute_until")) null else item.optLong("mute_until"),
                name("sound"), name("stories_sound"))
        }
    }
}

/** Telegram's reaction notifications (notification_settings.read_reactions). */
data class TGReactionNotify(val messages: String, val stories: String, val pollVotes: String, val showPreviews: Boolean, val sound: String?) {
    companion object {
        fun from(value: Any?): TGReactionNotify {
            val item = value as? JSONObject ?: JSONObject()
            return TGReactionNotify(item.optString("messages", "off"), item.optString("stories", "off"), item.optString("poll_votes", "off"),
                item.optBoolean("show_previews", true), if (item.isNull("sound") || !item.has("sound")) null else item.optString("sound"))
        }
    }
}

/** A chat with its own notification settings: private, groups or channels, and whether it is muted now (4.3, punto 21). */
data class TGNotifyChat(val id: Long, val name: String, val kind: String = "", val muted: Boolean = false)

/** The sheet of Telegram's notification settings. */
sealed class TGNotifySheet {
    /** «Telegram settings (synchronized)»: private chats, groups, channels, exceptions, reactions and reset. */
    data object Menu : TGNotifySheet()
    data object Sounds : TGNotifySheet()

    data class Exceptions(val chats: List<TGNotifyChat>) : TGNotifySheet()

    /** 4.3 (punto 21): «Add exception», a chat to give its own settings. */
    class Pick(val items: List<TGSettingItem>) : TGNotifySheet()

    /** A kind of chat ([target] private, groups or channels) or one chat (its id). */
    data class Form(val title: String, val target: Any, val current: TGNotifySettings, val ringtones: List<TGRingtone>) : TGNotifySheet()

    data class Reactions(val current: TGReactionNotify, val contacts: Boolean, val ringtones: List<TGRingtone>) : TGNotifySheet()

    class Confirm(val text: String, val action: suspend () -> Unit) : TGNotifySheet()
}

/**
 * Telegram's notification settings (app.js telegramNotifications, notificationForm, reactionNotifications and
 * chatNotifications): Settings opens them, and each chat's from its menu and its profile.
 */
class TGNotifications(private val store: TGStore) {
    data class State(val sheet: TGNotifySheet? = null, val account: String? = null)

    private val mutable = MutableStateFlow(State())
    val state: StateFlow<State> = mutable.asStateFlow()
    private val api get() = store.client.api
    private val t: (String) -> String = store::t
    private var busy = false
    private var opening = 0L

    private fun current(account: String?) = store.state.value.let { it.account == account && !it.locked }

    fun dismiss() {
        opening++
        mutable.update { it.copy(sheet = null) }
    }

    private fun show(sheet: TGNotifySheet, account: String?) {
        opening++
        mutable.update { State(sheet, account) }
    }

    /** The account the sheet belongs to went: it goes too. */
    fun follow() {
        if (mutable.value.sheet != null && !current(mutable.value.account)) dismiss()
    }

    private suspend fun <T> call(account: String?, work: suspend () -> T): T? {
        if (!current(account)) return null
        return try {
            work().takeIf { current(account) }
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current(account)) {
                store.showToast((error as? TGClientError.Core)?.message ?: t("Error"))
                store.play(TGHaptic.ERROR)
            }
            null
        }
    }

    private suspend fun ringtones(bound: TGApi): List<TGRingtone> {
        val items = try {
            bound.ringtones() as? JSONArray
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            null
        } ?: return emptyList()
        return (0 until items.length()).mapNotNull { index ->
            items.optJSONObject(index)?.let { TGRingtone(it.optString("id"), it.optString("title")) }
        }
    }

    /** A slow preferences or sounds response cannot reopen a dismissed sheet or replace a newer one. */
    private suspend fun <T : Any> open(fetch: suspend (TGApi) -> T?, withSounds: Boolean = true,
                                       sheet: (T, List<TGRingtone>) -> TGNotifySheet) {
        val shell = store.state.value
        val owner = shell.account ?: return
        val ticket = ++opening
        fun active() = ticket == opening && current(owner) && store.state.value.revision == shell.revision
        val bound = store.client.forAccount(owner).api
        val data = call(owner) { fetch(bound) } ?: return
        if (!active()) return
        val sounds = if (withSounds) ringtones(bound) else emptyList()
        if (active()) show(sheet(data, sounds), owner)
    }

    /** «Telegram settings (synchronized)». */
    fun telegram() = show(TGNotifySheet.Menu, store.state.value.account)

    fun sounds() = show(TGNotifySheet.Sounds, store.state.value.account)

    suspend fun saveSound(owner: String?, peer: Long, message: Long) {
        if (owner == null || busy || !current(owner)) return
        busy = true
        try {
            if (call(owner) { store.client.forAccount(owner).api.toneChange(owner, "save", peer = peer, messageId = message) } == true)
                store.showToast(t("Sound saved."))
        } finally { busy = false }
    }

    /** Private chats, groups or channels. */
    suspend fun kind(target: String, title: String) {
        open({ it.notifyPreferences() as? JSONObject }) { all, sounds ->
            TGNotifySheet.Form(title, target, TGNotifySettings.from(all.opt(target)), sounds)
        }
    }

    /** «Notifications» of one chat (chatNotifications). */
    suspend fun chat(peer: Long, name: String) {
        open({ it.notifyPreferences(peer = peer) }) { settings, sounds ->
            TGNotifySheet.Form(name, peer, TGNotifySettings.from(settings), sounds)
        }
    }

    /** «Exceptions»: the chats with their own settings, «Add exception» and «Delete all exceptions» (4.3, punto 21). */
    suspend fun exceptions() {
        open({ it.notifyExceptions() as? JSONArray }, withSounds = false) { items, _ ->
            TGNotifySheet.Exceptions((0 until items.length()).mapNotNull { index ->
                items.optJSONObject(index)?.let { TGNotifyChat(it.optLong("id"), it.optString("name"), it.optString("kind"), it.optBoolean("muted")) }
            })
        }
    }

    /** «Add exception»: a chat without its own settings yet; its form saves them on Telegram's server. */
    fun addException(taken: List<TGNotifyChat>) {
        val account = store.state.value.account
        val skip = taken.map { it.id }.toSet()
        val chats = store.chats.state.value.chats.filter { it.id !in skip }
        show(TGNotifySheet.Pick(chats.map { chat -> TGSettingItem(chat.name) { chat(chat.id, chat.name) } }), account)
    }

    /** «Remove» of a chat's form: Telegram's defaults for it again. */
    suspend fun removeException(peer: Long) {
        val account = mutable.value.account
        if (call(account) { api.removeNotifyException(peer = peer, account = account ?: JSONObject.NULL) } != null) {
            store.showToast(t("Saved."))
            store.play(TGHaptic.SUCCESS)
        }
    }

    /** «Delete all exceptions», after its question. */
    fun askClearExceptions() {
        val account = mutable.value.account
        show(TGNotifySheet.Confirm(t("Delete all exceptions?")) {
            if (call(account) { api.clearNotifyExceptions(account = account ?: JSONObject.NULL) } != null) {
                store.showToast(t("Saved."))
                store.play(TGHaptic.SUCCESS)
            }
        }, account)
    }

    /** «Reactions» and «Contact joined Telegram». */
    suspend fun reactions() {
        open({ it.notifyReactionsAndContacts() as? JSONObject }) { data, sounds ->
            TGNotifySheet.Reactions(TGReactionNotify.from(data.opt("reactions")), data.optBoolean("contacts_joining"), sounds)
        }
    }

    /** «Reset all notifications», after its question. */
    fun askReset() {
        val account = store.state.value.account
        show(TGNotifySheet.Confirm(t("Reset every notification setting, exceptions included, to Telegram’s defaults?")) {
            if (call(account) { api.notifyReset(account = account) } != null) {
                store.showToast(t("Saved."))
                store.play(TGHaptic.SUCCESS)
            }
        }, account)
    }

    /** The choices of «Mute until»: the current state first, then the durations, «Forever» and «Date». */
    fun muteChoices(current: TGNotifySettings, now: Long = System.currentTimeMillis() / 1000): List<TGSettingOption> {
        val until = current.muteUntil
        val keep = when {
            until != null && until >= TGNotifySettings.FOREVER -> t("Forever")
            until != null && until > now -> java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM, java.text.DateFormat.SHORT,
                tgLocale(store.state.value.language)).format(java.util.Date(until * 1000))
            else -> t("Settings")
        }
        return listOf(TGSettingOption("keep", keep), TGSettingOption("0", t("Activar sonido")), TGSettingOption("3600", t("For 1 hour")),
            TGSettingOption("86400", t("For 1 day")), TGSettingOption("604800", t("For 7 days")),
            TGSettingOption("forever", t("Forever")), TGSettingOption("date", t("Date")))
    }

    /** A sound's choices: as it is now, the default, off and the account's ringtones (notificationSound). */
    fun soundChoices(current: String?, ringtones: List<TGRingtone>): List<TGSettingOption> {
        val named = ringtones.firstOrNull { it.id == current }
        val now = named?.let { "♪ " + it.title } ?: when (current) {
            "none" -> t("Off"); "default" -> t("Default"); "custom" -> t("Custom"); else -> t("Settings")
        }
        return listOfNotNull(
            TGSettingOption("", now),
            if (current != "default") TGSettingOption("default", t("Default")) else null,
            if (current != "none") TGSettingOption("none", t("Off")) else null,
        ) + ringtones.filter { it.id != current }.map { TGSettingOption(it.id, "♪ " + it.title) }
    }

    /**
     * «Guardar» of a form: only what changed; [mute] is a choice of [muteChoices] ([date] for «Date», in seconds).
     * False (the form stays) when the date is not in the future or Telegram refused it.
     */
    suspend fun save(form: TGNotifySheet.Form, flags: Map<String, Boolean>, sound: String, storiesSound: String, mute: String,
                     date: Long? = null, now: Long = System.currentTimeMillis() / 1000): Boolean {
        if (busy || mutable.value.sheet !== form) return false
        val account = mutable.value.account ?: return false
        val before = mapOf("show_previews" to form.current.showPreviews, "silent" to form.current.silent,
            "stories_muted" to form.current.storiesMuted, "stories_hide_sender" to form.current.storiesHideSender)
        val changes = JSONObject()
        flags.forEach { (key, on) -> if (before[key] != null && before[key] != on) changes.put(key, on) }
        if (sound.isNotEmpty()) changes.put("sound", sound)
        if (storiesSound.isNotEmpty()) changes.put("stories_sound", storiesSound)
        when (mute) {
            "keep" -> {}
            "forever" -> changes.put("mute_until", TGNotifySettings.FOREVER)
            "date" -> {
                if (date == null || date <= now || date > TGNotifySettings.FOREVER) {
                    store.showToast(t("Invalid date"))
                    store.play(TGHaptic.ERROR)
                    return false
                }
                changes.put("mute_until", date)
            }
            else -> {
                val seconds = mute.toLongOrNull() ?: 0
                changes.put("mute_until", if (seconds > 0) now + seconds else 0)
            }
        }
        if (changes.length() == 0) return true
        busy = true
        try {
            call(account) { store.client.forAccount(account).api.saveNotifyPreferences(
                target = form.target, changes = changes, account = account) } ?: return false
            if (mutable.value.sheet !== form) return false
            store.play(TGHaptic.SUCCESS)
            if (form.target is Long && changes.has("mute_until")) store.chats.refresh()
            return true
        } finally {
            busy = false
        }
    }

    /** «Guardar» of «Reactions»: the reactions that changed, then «Contact joined Telegram» if it changed. */
    suspend fun saveReactions(form: TGNotifySheet.Reactions, scopes: Map<String, String>, preview: Boolean, sound: String,
                              contacts: Boolean): Boolean {
        if (busy || mutable.value.sheet !== form) return false
        val account = mutable.value.account ?: return false
        val bound = store.client.forAccount(account).api
        val before = mapOf("messages" to form.current.messages, "stories" to form.current.stories, "poll_votes" to form.current.pollVotes)
        val changes = JSONObject()
        scopes.forEach { (key, value) -> if (before[key] != null && before[key] != value) changes.put(key, value) }
        if (preview != form.current.showPreviews) changes.put("show_previews", preview)
        if (sound.isNotEmpty()) changes.put("sound", sound)
        busy = true
        try {
            if (changes.length() > 0 && call(account) { bound.saveNotifyReactions(changes = changes, account = account) } == null) return false
            if (mutable.value.sheet !== form) return false
            if (contacts != form.contacts && call(account) { bound.saveNotifyContacts(enabled = contacts, account = account) } == null) return false
            if (mutable.value.sheet !== form) return false
            store.play(TGHaptic.SUCCESS)
            return true
        } finally {
            busy = false
        }
    }
}
