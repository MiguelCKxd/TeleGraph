// 4.0 phase 3l: chat backgrounds (web/wallpapers.js): what each chat's screen shows behind its messages (its
// own background, the one for «Todos los chats», the interface's picture, or the one Telegram keeps for the
// chat when its backgrounds are followed) and «Fondo del chat» with its editor. As
// native/ios/App/TGWallpapers.swift. Plain Kotlin like TGShare.kt: it runs (and is tested) on a desktop JVM;
// TGWallpaperViews.kt draws it.
package org.tgas.nativeui

import kotlin.math.abs
import kotlin.math.roundToInt
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import org.json.JSONArray
import org.json.JSONObject

/** «Todos los chats» of Personalization › Backgrounds (phase 3p): no chat has id 0. */
fun tgAllChats(name: String) = TGChat(id = 0, name = name, kind = "all")
val TGChat.isAll: Boolean get() = id == 0L && kind == "all"
/** What apply_chat_wallpaper calls it: its id, or «all». */
val TGChat.target: String get() = if (isAll) "all" else id.toString()

/** What a chat's screen shows behind its messages (wallpapers.js resolveChatBackdrop). */
sealed class TGChatBackdrop {
    /** The interface's picture of Personalization (or nothing, when there is none): TGBackdrop. */
    object Interface : TGChatBackdrop()

    /** An older choice of this chat: one of the interface's pictures (/background), veiled as it is. */
    data class Picture(val name: String) : TGChatBackdrop()

    /** A chat background (/chat-wallpaper): a picture, or Telegram's drawing of a pattern ([vector], an SVG).
     *  [motion] lets it move a little with the phone. */
    data class Wallpaper(val file: String, val motion: Boolean, val colors: List<String> = emptyList()) : TGChatBackdrop() {
        val vector: Boolean get() = file.endsWith(".svg")
    }
}

/** What the editor sets (wallpapers.js options()): the colours and their angle, the pattern's intensity,
 *  motion and blur. */
data class TGWallpaperOptions(
    val colors: List<String> = emptyList(),
    val rotation: Int? = null,
    val intensity: Int? = null,
    val motion: Boolean? = null,
    val blur: Boolean? = null,
    val dimming: Int? = null,
    val patternColors: List<String> = emptyList(),
) {
    companion object {
        fun from(value: Any?): TGWallpaperOptions {
            val item = value as? JSONObject ?: return TGWallpaperOptions()
            val colors = item.optJSONArray("colors")
            val ink = item.optJSONArray("pattern_colors")
            fun number(key: String) = if (item.has(key) && !item.isNull(key)) item.optInt(key) else null
            fun flag(key: String) = if (item.has(key) && !item.isNull(key)) item.optBoolean(key) else null
            return TGWallpaperOptions(
                colors = (0 until (colors?.length() ?: 0)).map { colors!!.optString(it) }.filter { TG_COLOR.matches(it) },
                rotation = number("rotation"), intensity = number("intensity"), motion = flag("motion"), blur = flag("blur"),
                dimming = number("dimming")?.coerceIn(0, 100),
                patternColors = (0 until minOf(4, ink?.length() ?: 0)).map { ink!!.optString(it) }.filter(TG_COLOR::matches))
        }
    }
}

/** One chat's background as the account keeps it (wallpapers.py: records[target]). */
data class TGWallpaperChoice(
    val file: String? = null,
    val motion: Boolean = false,
    /** «Aplicar a»: "" this device, «devices» the account's devices, «both» also the other person. */
    val sync: String = "",
    /** image, fill or gallery; null for an interface choice. */
    val source: String? = null,
    val options: TGWallpaperOptions = TGWallpaperOptions(),
    val catalogId: String? = null,
    /** «Usar el fondo de la interfaz». */
    val usesInterface: Boolean = false,
) {
    companion object {
        fun from(value: Any?): TGWallpaperChoice? {
            val item = value as? JSONObject ?: return null
            fun text(key: String) = if (item.isNull(key)) null else item.optString(key).ifEmpty { null }
            return TGWallpaperChoice(file = text("file")?.takeIf { TG_WALLPAPER_FILE.matches(it) }, motion = item.optBoolean("motion"),
                sync = text("sync").orEmpty(), source = text("source"), options = TGWallpaperOptions.from(item.opt("options")),
                catalogId = text("catalog_id"), usesInterface = item.optBoolean("interface"))
        }
    }
}

/** A «Fondos de Telegram» entry (wallpaper_gallery). */
data class TGGalleryWallpaper(
    val id: String,
    val name: String,
    val colors: List<String> = emptyList(),
    /** A picture or a pattern; a plain fill has none. */
    val hasFile: Boolean = false,
    val pattern: Boolean = false,
    val motion: Boolean = false,
    val blur: Boolean = false,
    val intensity: Int? = null,
    val rotation: Int? = null,
    /** 4.1: made for dark mode (Telegram's own dark ones and those of its themes' night versions). */
    val dark: Boolean = false,
    val dimming: Int? = null,
) {
    companion object {
        fun list(value: Any?): List<TGGalleryWallpaper> {
            val items = value as? JSONArray ?: return emptyList()
            return (0 until items.length()).mapNotNull { index ->
                val item = items.optJSONObject(index) ?: return@mapNotNull null
                val colors = item.optJSONArray("colors")
                fun number(key: String) = if (item.has(key) && !item.isNull(key)) item.optInt(key) else null
                TGGalleryWallpaper(id = item.optString("id").ifEmpty { return@mapNotNull null },
                    name = item.optString("name").ifEmpty { item.optString("id") },
                    colors = (0 until (colors?.length() ?: 0)).map { colors!!.optString(it) }.filter { TG_COLOR.matches(it) },
                    hasFile = item.optBoolean("has_file"), pattern = item.optBoolean("pattern"), motion = item.optBoolean("motion"),
                    blur = item.optBoolean("blur"), intensity = number("intensity"), rotation = number("rotation"),
                    dark = item.optBoolean("dark"), dimming = number("dimming")?.coerceIn(0, 100))
            }
        }
    }
}

/** Telegram themes have separate day and night palettes. The account can even use a different theme for each. */
data class TGChatPalette(
    val id: String, val accent: String?, val outbox: String?, val incoming: String?, val outgoing: List<String>,
    val colors: List<String>, val file: String?, val motion: Boolean,
    val animated: Boolean, val pattern: String, val intensity: Int, val rotation: Int,
    val name: String, val creator: Boolean, val link: String,
    val photo: String = "", val blur: Boolean = false,
    val incomingColors: List<String> = emptyList(), val accentColors: List<String> = emptyList(),
    val incomingTelegram: String = "#1d1d1d", val incomingTinted: Boolean = false,
    val incomingCustom: Boolean = incomingColors.isNotEmpty() || incoming?.lowercase()?.let { it != "#182533" && it != "#25354a" } == true,
) {
    companion object {
        fun from(item: JSONObject?, theme: String): TGChatPalette? {
            item ?: return null
            val id = (item.opt("id") as? String)?.ifBlank { null } ?: theme.ifBlank { return null }
            fun color(key: String) = item.optString(key).takeIf(TG_COLOR::matches)
            fun colors(key: String): List<String> {
                val list = item.optJSONArray(key) ?: return emptyList()
                return (0 until minOf(list.length(), 4)).map { list.optString(it) }.filter(TG_COLOR::matches)
            }
            return TGChatPalette(id, color("accent"), color("outbox"), color("incoming"), colors("outgoing"),
                colors("colors"), item.optString("file").takeIf(TG_WALLPAPER_FILE::matches), item.optBoolean("motion"),
                item.optBoolean("animated"), (item.opt("pattern") as? String).orEmpty(),
                item.optInt("intensity", 50).coerceIn(-100, 100), item.optInt("rotation").mod(360),
                (item.opt("name") as? String).orEmpty(), item.optBoolean("creator"), item.themeLink(),
                (item.opt("photo") as? String).orEmpty(), item.optBoolean("blur"),
                colors("incoming_colors"), colors("accent_colors"), color("incoming_telegram") ?: "#1d1d1d",
                item.opt("incoming_tinted") == true).let { palette ->
                    val custom = item.opt("incoming_custom") as? Boolean
                    if (custom == null) palette else palette.copy(incomingCustom = custom)
                }
        }
    }
}

private val TG_THEME_LINK = Regex("https://t\\.me/addtheme/[a-zA-Z0-9_-]+")
private fun JSONObject.themeLink() = optString("link").takeIf(TG_THEME_LINK::matches).orEmpty()

data class TGChatTheme(
    val id: String, val name: String, val emoticon: String, val light: TGChatPalette?, val dark: TGChatPalette?,
    val creator: Boolean, val link: String, val saved: Boolean, val document: Boolean,
) {
    fun palette(night: Boolean) = if (night) dark else light

    companion object {
        fun from(item: JSONObject?): TGChatTheme? {
            item ?: return null
            val id = (item.opt("id") as? String).orEmpty()
            val light = TGChatPalette.from(item.optJSONObject("light"), id)
            val dark = TGChatPalette.from(item.optJSONObject("dark"), id)
            val saved = item.optBoolean("saved", item.optBoolean("creator"))
            val document = item.optBoolean("document")
            if (light == null && dark == null && !(saved && document && id.isNotBlank())) return null
            return TGChatTheme(id, (item.opt("name") as? String).orEmpty(), (item.opt("emoticon") as? String).orEmpty(),
                light, dark, item.optBoolean("creator"), item.themeLink(), saved, document)
        }

        fun list(value: Any?): List<TGChatTheme> {
            val items = value as? JSONArray ?: return emptyList()
            return (0 until items.length()).mapNotNull { from(items.optJSONObject(it)) }
                .filter { it.id.isNotBlank() }.distinctBy { it.id }
        }
    }
}

/** Choice of incoming fill is independent from whether adaptation is enabled. */
enum class TGIncomingMode(val code: String, val label: String) {
    TELEGRAPH("telegraph", "TeleGraph"), AUTO("auto", "Automatic"), TELEGRAM("telegram", "Original Telegram");

    fun official(custom: Boolean) = this == TELEGRAM || this == AUTO && !custom
    fun title(t: (String) -> String) = if (this == TELEGRAPH) label else t(label)

    companion object {
        fun parse(value: Any?) = entries.firstOrNull { it.code == value }
    }
}

/** Local, account-specific overrides. False is an explicit choice, JSON null means inherit. */
data class TGIncomingOptions(
    val enabled: Boolean = false,
    val chats: Map<String, Boolean> = emptyMap(),
    val themes: Map<String, Boolean> = emptyMap(),
    val source: TGIncomingMode = TGIncomingMode.AUTO,
    val chatSources: Map<String, TGIncomingMode> = emptyMap(),
    val themeSources: Map<String, TGIncomingMode> = emptyMap(),
) {
    fun sourceFor(chat: String?, palette: String?) = chatSources[chat] ?: themeSources[palette] ?: source
    fun requested(chat: String?, palette: String?): Boolean = chats[chat] ?: themes[palette] ?: enabled
    fun active(dark: Boolean, chat: String?, palette: String?): Boolean = dark && requested(chat, palette)

    companion object {
        fun from(look: JSONObject?): TGIncomingOptions {
            fun overrides(key: String): Map<String, Boolean> {
                val items = look?.optJSONObject(key) ?: return emptyMap()
                return items.keys().asSequence().filter { it.isNotBlank() }.mapNotNull { target ->
                    (items.opt(target) as? Boolean)?.let { target to it }
                }.toMap()
            }
            fun sources(key: String): Map<String, TGIncomingMode> {
                val items = look?.optJSONObject(key) ?: return emptyMap()
                return items.keys().asSequence().filter { it.isNotBlank() }.mapNotNull { target ->
                    TGIncomingMode.parse(items.opt(target))?.let { target to it }
                }.toMap()
            }
            return TGIncomingOptions(look?.opt("adaptive_incoming") == true,
                overrides("adaptive_incoming_chats"), overrides("adaptive_incoming_themes"),
                TGIncomingMode.parse(look?.opt("incoming_source")) ?: TGIncomingMode.AUTO,
                sources("incoming_source_chats"), sources("incoming_source_themes"))
        }
    }
}

/** Source rect in the bubble's coordinates. The wallpaper and its clean field share one tilt sensor. */
internal data class TGIncomingRect(val left: Float, val top: Float, val width: Float, val height: Float)

internal fun tgIncomingRect(left: Float, top: Float, width: Float, height: Float, imageWidth: Int,
                           imageHeight: Int, stretch: Boolean, moving: Boolean, x: Float, y: Float): TGIncomingRect {
    val crop = maxOf(width / imageWidth, height / imageHeight)
    val zoom = if (moving) 1.15f else 1f
    val w = (if (stretch) width else imageWidth * crop) * zoom
    val h = (if (stretch) height else imageHeight * crop) * zoom
    return TGIncomingRect(left + (width - w) / 2f + x * width * .07f, top + (height - h) / 2f + y * height * .07f, w, h)
}

/** What the account's appearance says of chat backgrounds (Core.appearance). */
data class TGWallpaperLook(
    /** By chat id, and «all» for every chat. */
    val choices: Map<String, TGWallpaperChoice> = emptyMap(),
    /** «Usar los fondos de chat de Telegram cuando estén disponibles». */
    val follow: Boolean = false,
    /** Older choices of one chat: one of the interface's pictures, or «interface». */
    val legacy: Map<String, String> = emptyMap(),
    /** The interface's picture of Personalization. */
    val background: String = "",
    val themes: Map<String, TGChatTheme> = emptyMap(),
    val incoming: TGIncomingOptions = TGIncomingOptions(),
) {
    fun palette(peer: Long, dark: Boolean) = themes[peer.toString()]?.palette(dark) ?: themes["all"]?.palette(dark)

    companion object {
        fun from(appearance: JSONObject?): TGWallpaperLook {
            val walls = appearance?.optJSONObject("chat_wallpapers")
            val chats = appearance?.optJSONObject("chats")
            val themes = appearance?.optJSONObject("chat_themes")
            return TGWallpaperLook(
                incoming = TGIncomingOptions.from(appearance),
                themes = themes?.keys()?.asSequence()?.mapNotNull { key ->
                    TGChatTheme.from(themes.optJSONObject(key))?.let { key to it }
                }?.toMap().orEmpty(),
                choices = walls?.keys()?.asSequence()?.filter { !it.startsWith("_") }
                    ?.mapNotNull { key -> TGWallpaperChoice.from(walls.opt(key))?.let { key to it } }?.toMap().orEmpty(),
                follow = walls?.optBoolean("_follow") == true,
                legacy = chats?.keys()?.asSequence()?.mapNotNull { key -> chats.optString(key).ifEmpty { null }?.let { key to it } }
                    ?.toMap().orEmpty(),
                background = appearance?.optString("background").orEmpty())
        }
    }
}

/** «Fondo del chat»'s choices (wallpapers.js openWallpaperMenu), in order. */
enum class TGWallpaperAction(val key: String) {
    EDIT("Preview and edit"), IMAGE("Image"), FILL("Color / gradient"), GALLERY("Telegram backgrounds"),
    THEMES("Telegram chat themes"), INTERFACE("Use the interface background"), RESTORE("Restore default"),
}

/**
 * «Vista previa y edición» (wallpapers.js editWallpaper): where the background comes from and what is set on
 * it, the preview the core drew of it, and «Aplicar a».
 */
data class TGWallpaperEditor(
    val chat: TGChat,
    /** image, fill or gallery. */
    val source: String,
    /** The picture chosen for «Imagen», staged in the core (null: the one it already has). */
    val key: String? = null,
    val record: TGGalleryWallpaper? = null,
    val colors: List<String> = listOf(TG_DEFAULT_WALLPAPER),
    /** 0 to 315, in steps of 45. */
    val rotation: Int = 0,
    /** -100 to 100: how much the pattern shows (white under 0). */
    val intensity: Int = 50,
    val motion: Boolean = false,
    val blur: Boolean = false,
    val sync: String = "",
    /** The preview's file (/chat-wallpaper with preview), once the core drew it. */
    val preview: String? = null,
    val busy: Boolean = false,
    /** What failed, said inside the sheet (a notice would sit under it). */
    val problem: String? = null,
    /** 5.1: the last preview could not be drawn. The sheet showed a spinner for ever; now it offers to try again. */
    val previewFailed: Boolean = false,
    val dimming: Int? = null,
    val patternColors: List<String> = emptyList(),
) {
    /** The colours are chosen for a fill, a pattern, and a Telegram background that has them. */
    val editableColors: Boolean get() = source == "fill" || record?.pattern == true || record?.colors?.isNotEmpty() == true
    val pattern: Boolean get() = record?.pattern == true
    /** Blur is for pictures: not for a fill nor a pattern. */
    val blurs: Boolean get() = source == "image" || record?.let { it.hasFile && !it.pattern } == true
    /** Phase 3p: what «Restablecer» gives back: the Telegram background's colours, or the app's green. */
    val ownColors: List<String> get() = record?.colors.orEmpty().take(4).ifEmpty { listOf(TG_DEFAULT_WALLPAPER) }
    val ownColorsShown: Boolean get() = colors.map { it.lowercase() } == ownColors.map { it.lowercase() }

    /** «Aplicar a»: this device; the account's devices (not for a secret chat nor Saved Messages); and in a
     *  private chat, also the other person (Telegram Premium). For every chat (phase 3p), Telegram's own
     *  backgrounds keep a picture or a Telegram background with its file, not a fill. */
    val syncChoices: List<String>
        get() = if (chat.isAll) listOfNotNull("", "devices".takeIf { !(source == "fill" || (source == "gallery" && record?.hasFile != true)) })
        else listOfNotNull("", "devices".takeIf { chat.kind != "secret" && !chat.isSelf },
            "both".takeIf { chat.kind == "user" && !chat.isSelf })

    /** What the preview is drawn from: the editor apart from «Aplicar a», what the core drew and what is going on. */
    val settings: TGWallpaperEditor get() = copy(sync = "", preview = null, busy = false, problem = null)

    /** What the core gets as `options`. */
    fun options(): JSONObject = JSONObject().apply {
        put("motion", motion)
        put("blur", blur)
        if (editableColors) {
            put("colors", JSONArray(colors))
            put("rotation", rotation)
        }
        if (pattern) {
            put("intensity", intensity)
            if (patternColors.isNotEmpty()) put("pattern_colors", JSONArray(patternColors.take(4)))
        }
        if (blurs && dimming != null) put("dimming", dimming.coerceIn(0, 100))
    }

    companion object {
        /** A new editor from [record] (a Telegram background) and what the chat has now ([current]). */
        fun start(chat: TGChat, source: String, key: String? = null, record: TGGalleryWallpaper? = null,
                  current: TGWallpaperChoice? = null): TGWallpaperEditor {
            val options = current?.options ?: TGWallpaperOptions()
            val colors = options.colors.ifEmpty { record?.colors.orEmpty() }.take(4).ifEmpty { listOf(TG_DEFAULT_WALLPAPER) }
            val editor = TGWallpaperEditor(chat = chat, source = source, key = key, record = record, colors = colors,
                rotation = ((options.rotation ?: record?.rotation ?: 0) / 45 * 45).mod(360),
                intensity = (options.intensity ?: record?.intensity ?: 50).coerceIn(-100, 100),
                motion = options.motion ?: record?.motion ?: false, blur = options.blur ?: record?.blur ?: false,
                patternColors = options.patternColors.takeIf { record?.pattern == true }.orEmpty(),
                dimming = options.dimming ?: record?.dimming ?: if (record?.hasFile == true && !record.pattern)
                    record.intensity?.coerceIn(0, 100) else null)
            return editor.copy(sync = current?.sync?.takeIf { it in editor.syncChoices }.orEmpty())
        }
    }
}

/** Recreate Telegram's tinted night base only for unsaved edits to the accent. */
internal fun tgTintedIncoming(accent: String): String {
    if (!TG_COLOR.matches(accent)) return "#1d1d1d"
    val rgb = if (accent.equals("#0088ff", true)) 0x2ea6ff else accent.drop(1).toInt(16)
    val r = (rgb shr 16) / 255.0
    val g = ((rgb shr 8) and 255) / 255.0
    val b = (rgb and 255) / 255.0
    val value = maxOf(r, g, b)
    val delta = value - minOf(r, g, b)
    val sector = when {
        delta == 0.0 -> 0.0
        value == r -> ((g - b) / delta).mod(6.0)
        value == g -> (b - r) / delta + 2.0
        else -> (r - g) / delta + 4.0
    }
    val h = minOf(6.0, sector * 1.024)
    val s = if (value == 0.0) 0.0 else delta / value * .585
    val brightness = maxOf(.18, value) * .25
    val c = brightness * s
    val x = c * (1.0 - abs(h % 2.0 - 1.0))
    val components = when (h.toInt()) {
        0, 6 -> listOf(c, x, 0.0)
        1 -> listOf(x, c, 0.0)
        2 -> listOf(0.0, c, x)
        3 -> listOf(0.0, x, c)
        4 -> listOf(x, 0.0, c)
        else -> listOf(c, 0.0, x)
    }
    return components.joinToString("", prefix = "#") {
        ((brightness - (c - it)) * 255).roundToInt().toString(16).padStart(2, '0')
    }
}

/** Only account themes can be edited. A new one starts from the preview without reusing another author's ID. */
data class TGThemeDraft(
    val id: String, val name: String, val dark: Boolean, val colors: List<String>, val rotation: Int,
    val pattern: String, val intensity: Int, val accent: String, val outbox: String,
    val incoming: String, val outgoing: List<String>, val animated: Boolean, val sourceId: String,
    val photo: String = "", val motion: Boolean = false, val blur: Boolean = false,
    val incomingColors: List<String> = emptyList(), val accentColors: List<String> = emptyList(),
    // Not part of settings(): a new theme has no local key until Telegram assigns its ID.
    val incomingChanged: Boolean = false, val adaptiveIncoming: Boolean? = null,
    val sourceChanged: Boolean = false, val incomingSource: TGIncomingMode? = null,
    val incomingTelegram: String = "#1d1d1d", val customIncomingBase: Boolean = false,
    val tintedBaseAccent: String? = null,
) {
    fun officialIncoming(): String {
        val current = accentColors.firstOrNull() ?: accent
        return if (tintedBaseAccent != null && !current.equals(tintedBaseAccent, true)) tgTintedIncoming(current)
            else incomingTelegram
    }

    fun settings() = JSONObject().put("colors", JSONArray(colors)).put("rotation", rotation)
        .put("pattern", if (photo.isEmpty()) pattern else "").put("photo", photo)
        .put("motion", motion && (pattern.isNotEmpty() || photo.isNotEmpty())).put("blur", photo.isNotEmpty() && blur)
        .put("intensity", intensity.coerceIn(if (photo.isEmpty()) -100 else 0, 100))
        .put("accent", accentColors.firstOrNull() ?: accent).put("outbox", outbox)
        .put("incoming_colors", JSONArray(incomingColors)).put("accent_colors", JSONArray(accentColors))
        .put("outgoing", JSONArray(outgoing)).put("animated", animated && outgoing.size > 1).put("source_id", sourceId)

    fun keepsBackground(source: TGChatTheme?): Boolean {
        if (source?.palette(dark) == null) return false
        val original = start(source, dark, edit = true)
        return colors == original.colors && rotation == original.rotation &&
            pattern == original.pattern && photo == original.photo && intensity == original.intensity &&
            motion == original.motion && blur == original.blur
    }

    /** The gallery may use a "-dN" suffix to disambiguate night versions of the same wallpaper. */
    fun matchingPattern(patterns: List<TGGalleryWallpaper>): TGGalleryWallpaper? {
        val selected = photo.ifBlank { pattern }
        if (selected.isEmpty()) return null
        val matching = patterns.filter { it.pattern == photo.isEmpty() && (it.pattern || it.hasFile) }
        return matching.firstOrNull { it.id == selected }
            ?: matching.firstOrNull { it.dark == dark && it.id.substringBefore("-d") == selected }
            ?: matching.firstOrNull { it.id.substringBefore("-d") == selected }
    }

    companion object {
        fun start(source: TGChatTheme?, dark: Boolean, edit: Boolean): TGThemeDraft {
            val own = source?.takeIf { edit && it.creator }
            // A one-sided theme is still editable from either tab. Keep the existing author's ID and title
            // when adding the other variant, with the correct incoming bubble for the new base theme.
            val palette = source?.palette(dark) ?: source?.palette(!dark)
            val accent = palette?.accent ?: if (dark) "#64b5ef" else "#168acd"
            return TGThemeDraft(own?.id.orEmpty(), source?.name.orEmpty(), dark,
                palette?.colors.orEmpty().ifEmpty { if (dark) listOf("#122338", "#193348") else listOf("#d6e2d1", "#9cc3a0") },
                palette?.rotation ?: 0, palette?.pattern.orEmpty(), palette?.intensity ?: 50, accent, palette?.outbox ?: accent,
                source?.palette(dark)?.incoming ?: if (dark) "#182533" else "#ffffff",
                palette?.outgoing.orEmpty().ifEmpty { listOf(if (dark) "#2b5278" else "#effdde") },
                palette?.animated == true, if (own == null) source?.id.orEmpty() else "",
                palette?.photo.orEmpty(), palette?.motion == true, palette?.blur == true,
                palette?.incomingColors.orEmpty(), palette?.accentColors.orEmpty(),
                incomingTelegram = source?.palette(dark)?.incomingTelegram ?: "#1d1d1d",
                customIncomingBase = palette?.incomingCustom == true && palette.incomingColors.isEmpty(),
                tintedBaseAccent = accent.takeIf { source?.palette(dark)?.incomingTinted == true })
        }
    }
}

data class TGThemePicker(val chat: TGChat, val records: List<TGChatTheme>? = null, val saving: Boolean = false,
                         val error: String? = null)

/** The sheets of «Fondo del chat»; at most one shows at a time. */
data class TGWallpaperState(
    val look: TGWallpaperLook = TGWallpaperLook(),
    /** What Telegram has for each chat (null: nothing), for the chats whose backgrounds follow Telegram's. */
    val remote: Map<String, TGWallpaperChoice?> = emptyMap(),
    /** «Fondo del chat» of this chat. */
    val menu: TGChat? = null,
    /** «Fondos de Telegram» for this chat. */
    val gallery: Pair<TGChat, List<TGGalleryWallpaper>>? = null,
    val picker: TGThemePicker? = null,
    val editor: TGWallpaperEditor? = null,
    /** «Restaurar predeterminado» of a background that is also in Telegram: where. */
    val restoring: TGChat? = null,
    val busy: Boolean = false,
)

/** One drawing of a pattern: its path data (SVG's `d`), where it goes, and how it is painted. */
data class TGPatternShape(
    val path: String,
    /** a b c d e f, as SVG's matrix(): x' = a·x + c·y + e, y' = b·x + d·y + f. */
    val matrix: List<Float>,
    val fill: Boolean,
    val stroke: Boolean,
    val strokeWidth: Float = 1f,
    val cap: String = "butt",
    val join: String = "miter",
    val miter: Float = 4f,
    val evenOdd: Boolean = false,
)

/**
 * A Telegram pattern as the core draws it for the web (wallpapers.py web_pattern): an SVG of the colours'
 * gradient (top to bottom, turned [rotation] degrees) and, over it at [opacity], paths in black or white. Read
 * here so the phone draws it itself (a web view would be another browser on the screen).
 */
data class TGPattern(
    /** x, y, width and height. */
    val viewBox: List<Float>,
    /** 0xRRGGBB, top to bottom. */
    val colors: List<Long>,
    val rotation: Float,
    val white: Boolean,
    val opacity: Float,
    val shapes: List<TGPatternShape>,
    val patternColors: List<Long> = emptyList(),
) {
    companion object {
        private val NUMBER = Regex("[-+]?(?:\\d+\\.?\\d*|\\.\\d+)(?:[eE][-+]?\\d+)?")
        private val TRANSFORM = Regex("(matrix|translate|scale|rotate|skewX|skewY)\\(([^)]*)\\)")
        private val IDENTITY = listOf(1f, 0f, 0f, 1f, 0f, 0f)

        /** The numbers of an SVG list («1,2 3», «-.5-.5»); null when something else is in it. */
        private fun numbers(text: String): List<Float>? {
            if (NUMBER.replace(text, " ").any { !it.isWhitespace() && it != ',' }) return null
            val values = NUMBER.findAll(text).map { it.value.toFloatOrNull() }.toList()
            return values.filterNotNull().filter(Float::isFinite).takeIf { it.size == values.size }
        }

        /** [first] then [second] (SVG: the outer transform times the inner one). */
        internal fun times(first: List<Float>, second: List<Float>): List<Float> {
            val (a1, b1, c1, d1, e1) = first
            val f1 = first[5]
            val (a2, b2, c2, d2, e2) = second
            val f2 = second[5]
            return listOf(a1 * a2 + c1 * b2, b1 * a2 + d1 * b2, a1 * c2 + c1 * d2, b1 * c2 + d1 * d2,
                a1 * e2 + c1 * f2 + e1, b1 * e2 + d1 * f2 + f1)
        }

        /** An SVG `transform` as one matrix (null: one it does not know). */
        internal fun transform(text: String?): List<Float>? {
            if (text.isNullOrBlank()) return IDENTITY
            var result = IDENTITY
            var rest: String = text
            for (match in TRANSFORM.findAll(text)) {
                rest = rest.replaceFirst(match.value, "")
                val values = numbers(match.groupValues[2]) ?: return null
                fun at(index: Int, default: Float? = null) = values.getOrNull(index) ?: default
                val step = when (match.groupValues[1]) {
                    "matrix" -> values.takeIf { it.size == 6 } ?: return null
                    "translate" -> listOf(1f, 0f, 0f, 1f, at(0) ?: return null, at(1, 0f)!!)
                    "scale" -> (at(0) ?: return null).let { x -> listOf(x, 0f, 0f, at(1, x)!!, 0f, 0f) }
                    "rotate" -> {
                        val angle = Math.toRadians((at(0) ?: return null).toDouble())
                        val cos = kotlin.math.cos(angle).toFloat()
                        val sin = kotlin.math.sin(angle).toFloat()
                        val turn = listOf(cos, sin, -sin, cos, 0f, 0f)
                        val x = at(1, 0f)!!
                        val y = at(2, 0f)!!
                        times(times(listOf(1f, 0f, 0f, 1f, x, y), turn), listOf(1f, 0f, 0f, 1f, -x, -y))
                    }
                    "skewX" -> listOf(1f, 0f, kotlin.math.tan(Math.toRadians((at(0) ?: return null).toDouble())).toFloat(), 1f, 0f, 0f)
                    else -> listOf(1f, kotlin.math.tan(Math.toRadians((at(0) ?: return null).toDouble())).toFloat(), 0f, 1f, 0f, 0f)
                }
                result = times(result, step)
            }
            return result.takeIf { rest.isBlank() }
        }

        /** The core's SVG of a pattern; null when it is not one. */
        fun parse(data: ByteArray): TGPattern? {
            if (data.size > TG_PATTERN_LIMIT) return null
            val text = data.toString(Charsets.UTF_8)
            if (Regex("<!\\s*(DOCTYPE|ENTITY)", RegexOption.IGNORE_CASE).containsMatchIn(text)) return null
            val document = runCatching {
                val factory = javax.xml.parsers.DocumentBuilderFactory.newInstance()
                runCatching { factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true) }
                factory.isExpandEntityReferences = false
                factory.newDocumentBuilder().parse(java.io.ByteArrayInputStream(data))
            }.getOrNull() ?: return null
            val root = document.documentElement?.takeIf { it.tagName.substringAfter(':') == "svg" } ?: return null
            val box = numbers(root.getAttribute("viewBox"))?.takeIf { it.size == 4 && it[2] > 0 && it[3] > 0 } ?: return null
            fun children(node: org.w3c.dom.Node) = (0 until node.childNodes.length).map { node.childNodes.item(it) }
                .filterIsInstance<org.w3c.dom.Element>()
            fun name(element: org.w3c.dom.Element) = element.tagName.substringAfter(':')
            val gradient = children(root).filter { name(it) == "defs" }.flatMap(::children).firstOrNull { name(it) == "linearGradient" }
            val colors = gradient?.let(::children)?.filter { name(it) == "stop" }
                ?.mapNotNull { stop -> stop.getAttribute("stop-color").takeIf { TG_COLOR.matches(it) }?.drop(1)?.toLong(16) }
                .orEmpty().ifEmpty { listOf(0xd6e2d1L) }
            val rotation = Regex("rotate\\(\\s*([-+0-9.eE]+)").find(gradient?.getAttribute("gradientTransform").orEmpty())
                ?.groupValues?.get(1)?.toFloatOrNull() ?: 0f
            val mask = children(root).filter { name(it) == "defs" }.flatMap(::children)
                .firstOrNull { name(it) == "mask" && it.getAttribute("id") == "silhouette" }
            val group = children(mask ?: root).firstOrNull { name(it) == "g" } ?: return null
            val shapes = ArrayList<TGPatternShape>()
            fun walk(element: org.w3c.dom.Element, outer: List<Float>) {
                if (shapes.size >= 20_000) return
                val matrix = times(outer, transform(element.getAttribute("transform")) ?: return)
                when (name(element)) {
                    "g" -> children(element).forEach { walk(it, matrix) }
                    "path" -> {
                        val d = element.getAttribute("d").takeIf { it.isNotBlank() } ?: return
                        fun number(key: String, default: Float) = element.getAttribute(key).toFloatOrNull()?.takeIf { it.isFinite() && it >= 0 } ?: default
                        shapes += TGPatternShape(d, matrix, fill = element.getAttribute("fill") != "none",
                            stroke = element.getAttribute("stroke").let { it.isNotEmpty() && it != "none" },
                            strokeWidth = number("stroke-width", 1f), cap = element.getAttribute("stroke-linecap").ifEmpty { "butt" },
                            join = element.getAttribute("stroke-linejoin").ifEmpty { "miter" }, miter = number("stroke-miterlimit", 4f),
                            evenOdd = element.getAttribute("fill-rule") == "evenodd")
                    }
                }
            }
            walk(group, IDENTITY)
            if (shapes.isEmpty()) return null
            return TGPattern(box, colors, rotation, white = group.getAttribute("fill") == "white",
                opacity = group.getAttribute("opacity").toFloatOrNull()?.takeIf { it.isFinite() }?.coerceIn(0f, 1f) ?: 0.5f,
                shapes = shapes, patternColors = root.getAttribute("data-pattern-colors").take(32).split(',')
                    .filter(TG_COLOR::matches).take(4).map { it.drop(1).toLong(16) })
        }
    }
}

/** The most of a pattern's SVG read (as wallpapers.py: 4 MiB). */
/** Static phase of Telegram's freeform gradient. Keep the weights off the UI thread and share them
 * between palette edits. The SVG stays a source of geometry and colors, never external resources. */
private val tgFieldWeights by lazy {
    val ax = doubleArrayOf(.80, .35, .20, .65)
    val ay = doubleArrayOf(.90, .75, .10, .25)
    val weights = DoubleArray(64 * 64 * 4)
    for (pixel in 0 until 64 * 64) {
        val x = pixel % 64 / 64.0 - .5
        val y = pixel / 64 / 64.0 - .5
        val angle = .784 * (x * x + y * y)
        val u = (.5 + x * kotlin.math.cos(angle) - y * kotlin.math.sin(angle)).coerceIn(0.0, 1.0)
        val v = (.5 + x * kotlin.math.sin(angle) + y * kotlin.math.cos(angle)).coerceIn(0.0, 1.0)
        for (index in ax.indices) {
            val d = maxOf(0.0, .92 - kotlin.math.hypot(u - ax[index], v - ay[index]))
            weights[pixel * 4 + index] = d * d * d
        }
    }
    weights
}

internal fun tgPatternField(colors: IntArray): IntArray {
    require(colors.size in 3..4)
    val weights = tgFieldWeights
    return IntArray(64 * 64) { pixel ->
        var total = 0.0
        var r = 0.0
        var g = 0.0
        var b = 0.0
        for (index in colors.indices) {
            val weight = weights[pixel * 4 + index]
            r += (colors[index] shr 16 and 255) * weight
            g += (colors[index] shr 8 and 255) * weight
            b += (colors[index] and 255) * weight
            total += weight
        }
        total = maxOf(.00001, total)
        0xff000000.toInt() or (Math.round(r / total).toInt() shl 16) or
            (Math.round(g / total).toInt() shl 8) or Math.round(b / total).toInt()
    }
}

const val TG_PATTERN_LIMIT = 4 * 1024 * 1024

/** Black and white of «#rrggbb». */
internal val TG_COLOR = Regex("#[0-9a-fA-F]{6}")
private val TG_WALLPAPER_FILE = Regex("[a-f0-9]{32}\\.(jpg|svg)")
/** The colour a new fill starts with (wallpapers.js). */
const val TG_DEFAULT_WALLPAPER = "#d6e2d1"

class TGWallpapers(private val store: TGStore) {
    private val mutable = MutableStateFlow(TGWallpaperState())
    val state: StateFlow<TGWallpaperState> = mutable.asStateFlow()
    private val api get() = store.client.api
    /** The account the sheets are about. */
    private var account: String? = null
    private var lookOwner: String? = null
    /** When each chat's Telegram background may be asked for again (wallpapers.js: a minute, ten seconds after
     *  a failure), by account and chat. */
    private val asked = HashMap<String, Long>()
    private var previewing: Job? = null
    /** The clock (a test sets its own). */
    internal var now: () -> Long = { System.currentTimeMillis() }

    private fun current(owner: String?): Boolean = store.state.value.let { it.account == owner && owner != null && !it.locked && it.stage == TGStage.READY }

    private fun failed(error: Exception, owner: String?, inEditor: Boolean = false) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        if (!current(owner)) return
        val message = (error as? TGClientError.Core)?.message ?: store.t("Error")
        store.play(TGHaptic.ERROR)
        if (inEditor && mutable.value.editor != null) mutable.update { it.copy(editor = it.editor?.copy(problem = message, busy = false), busy = false) }
        else {
            mutable.update { it.copy(busy = false) }
            store.showToast(message)
        }
    }

    /** The account's appearance (the `state` snapshot and the `appearance` event): what each chat shows. */
    fun update(appearance: Any?) {
        val look = TGWallpaperLook.from(appearance as? JSONObject)
        val owner = store.state.value.account
        val old = mutable.value.look
        // A refresh can itself emit an appearance event. Only invalidate peers whose saved theme changed.
        val reset = lookOwner != owner || old.follow != look.follow || old.choices != look.choices || old.legacy != look.legacy
        val changed: Set<String> = if (reset || old.themes == look.themes) emptySet() else
            (old.themes.keys + look.themes.keys).filterTo(mutableSetOf()) { it != "all" && old.themes[it] != look.themes[it] }
        lookOwner = owner
        if (reset) asked.clear() else changed.forEach { asked.remove("$owner/$it") }
        mutable.update { it.copy(look = look, remote = when {
            reset -> emptyMap()
            changed.isNotEmpty() -> it.remote - changed
            else -> it.remote
        }) }
    }

    /** Follows the shell: another account, the lock or signing out closes the sheets. */
    fun follow() {
        if (lookOwner != store.state.value.account) update(null)
        if (account == null || current(account)) return
        val editor = mutable.value.editor
        account = null
        previewing?.cancel()
        mutable.update { TGWallpaperState(look = it.look) }
        editor?.key?.let { key -> store.launch { runCatching { api.discardFiles(keys = JSONArray().put(key)) } } }
    }

    /** Whether [peer] follows Telegram's backgrounds: its own background is also there, or (with none of its
     *  own) all of them follow (wallpapers.js). */
    internal fun follows(look: TGWallpaperLook, peer: String): Boolean {
        val local = look.choices[peer]
        return if (local != null) local.sync.isNotEmpty() else look.legacy[peer] == null && look.follow
    }

    /** A chat's explicit wallpaper, then its theme, then the global wallpaper and the account's theme.
     *  Bubble and accent colours are independent of any wallpaper override (TGWallpaperLook.palette). */
    fun backdrop(peer: Long, state: TGWallpaperState = mutable.value, dark: Boolean = false): TGChatBackdrop {
        val look = state.look
        val key = peer.toString()
        val local = look.choices[key]
        val legacy = look.legacy[key]
        if (local == null && legacy != null) return if (legacy == "interface") TGChatBackdrop.Interface else TGChatBackdrop.Picture(legacy)
        val chosen = if (follows(look, key) && store.state.value.connection == "online" && state.remote.containsKey(key))
            state.remote[key] else local
        fun TGWallpaperChoice.backdrop(): TGChatBackdrop? = if (usesInterface) TGChatBackdrop.Interface
            else file?.let { TGChatBackdrop.Wallpaper(it, motion) }
        fun theme(target: String) = look.themes[target]?.palette(dark)?.let { palette ->
            palette.file?.let { TGChatBackdrop.Wallpaper(it, palette.motion, palette.colors) }
        }
        val fallback = if (look.palette(peer, dark) == null) look.choices["fallback"] else null
        return chosen?.backdrop() ?: theme(key) ?: look.choices["all"]?.backdrop() ?: theme("all")
            ?: fallback?.backdrop() ?: TGChatBackdrop.Interface
    }

    /** Refresh the shared theme even with a local wallpaper. Only adopt the returned wallpaper when following it. */
    suspend fun refresh(peer: Long) {
        val shell = store.state.value
        val owner = shell.account ?: return
        val look = mutable.value.look
        val key = peer.toString()
        if (shell.connection != "online" || !current(owner)) return
        val slot = "$owner/$key"
        if ((asked[slot] ?: 0) > now()) return
        asked[slot] = now() + 60_000
        try {
            val answer = api.remoteChatWallpaper(account = owner, peer = peer, themes = true)
            val latest = mutable.value.look
            if (!current(owner) || !follows(latest, key) || latest.choices[key] != look.choices[key]
                || latest.themes[key] != look.themes[key]) return
            mutable.update { it.copy(remote = it.remote + (key to TGWallpaperChoice.from(answer))) }
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) {
                asked.remove(slot)
                throw error
            }
            asked[slot] = now() + 10_000
        }
    }

    /** What the chat has now: its own choice, or an older one (a picture's name). */
    private fun chosen(chat: TGChat): Pair<TGWallpaperChoice?, String?> {
        val look = mutable.value.look
        val key = chat.target
        return look.choices[key] to look.legacy[key]
    }

    /** «Fondo del chat»'s choices for [chat] (wallpapers.js openWallpaperMenu); every chat's has no «interface». */
    fun actions(chat: TGChat): List<TGWallpaperAction> {
        val (choice, legacy) = chosen(chat)
        val has = choice != null || legacy != null
        return listOfNotNull(TGWallpaperAction.EDIT.takeIf { choice?.source != null }, TGWallpaperAction.IMAGE,
            TGWallpaperAction.FILL, TGWallpaperAction.GALLERY,
            TGWallpaperAction.THEMES.takeIf { chat.isAll || chat.kind != "secret" && !chat.isSelf },
            TGWallpaperAction.INTERFACE.takeIf { mutable.value.look.background.isNotEmpty() && !chat.isAll },
            TGWallpaperAction.RESTORE.takeIf { has })
    }

    /** «Fondo del chat»: its sheet. */
    fun open(chat: TGChat) {
        val owner = store.state.value.account ?: return
        if (!current(owner)) return
        account = owner
        mutable.update { it.copy(menu = chat, gallery = null, picker = null, editor = null, restoring = null) }
    }

    /** Direct entry from Personalization › Backgrounds. */
    suspend fun openThemes(chat: TGChat) {
        val owner = store.state.value.account ?: return
        if (!current(owner)) return
        account = owner
        choose(chat, TGWallpaperAction.THEMES)
    }

    /** One of the sheets went away. */
    fun dismissMenu() = mutable.update { it.copy(menu = null) }
    fun dismissGallery() = mutable.update { it.copy(gallery = null) }
    fun dismissThemes() = mutable.update { it.copy(picker = null) }
    fun dismissRestore() = mutable.update { it.copy(restoring = null) }

    /** A choice of «Fondo del chat» (the picker of «Imagen» is the screen's: [picked] then goes on). */
    suspend fun choose(chat: TGChat, action: TGWallpaperAction) {
        val owner = account ?: return
        if (!current(owner)) return
        mutable.update { it.copy(menu = null) }
        val (choice, _) = chosen(chat)
        when (action) {
            TGWallpaperAction.EDIT -> {
                val current = choice ?: return
                val source = current.source ?: return
                val record = if (source == "gallery") {
                    gallery(owner)?.firstOrNull { it.id == current.catalogId }
                        ?: return run { if (current(owner)) store.showToast(store.t("No backgrounds available")) }
                } else null
                edit(TGWallpaperEditor.start(chat, source, record = record, current = current))
            }
            TGWallpaperAction.IMAGE -> pickImage(chat)
            TGWallpaperAction.FILL -> edit(TGWallpaperEditor.start(chat, "fill"))
            TGWallpaperAction.GALLERY -> {
                val records = gallery(owner) ?: return
                if (records.isEmpty()) store.showToast(store.t("No backgrounds available"))
                else mutable.update { it.copy(gallery = chat to records) }
            }
            TGWallpaperAction.THEMES -> {
                val request = TGThemePicker(chat)
                mutable.update { it.copy(picker = request) }
                try {
                    val records = TGChatTheme.list(api.chatThemes(account = owner, target = chat.target))
                    if (current(owner) && mutable.value.picker === request) mutable.update { it.copy(picker = request.copy(records = records)) }
                } catch (error: Exception) {
                    themeFailed(error, owner, request)
                }
            }
            TGWallpaperAction.INTERFACE -> apply(chat, "interface", "")
            TGWallpaperAction.RESTORE ->
                if (choice?.sync?.isNotEmpty() == true) mutable.update { it.copy(restoring = chat) } else apply(chat, "reset", "")
        }
    }

    suspend fun loadThemeDocument(themeId: String): TGChatTheme? {
        val owner = account ?: return null
        val picker = mutable.value.picker ?: return null
        val records = picker.records ?: return null
        if (!current(owner) || !picker.chat.isAll || picker.saving || records.none { it.id == themeId && it.document }) return null
        val request = picker.copy(saving = true, error = null)
        mutable.update { it.copy(picker = request) }
        try {
            val result = api.chatThemes(account = owner, target = picker.chat.target, themeId = themeId)
            if (!current(owner) || mutable.value.picker !== request) return null
            val resolved = TGChatTheme.list(result).first { it.id == themeId && !it.document }
            val updated = records.map { if (it.id == themeId) resolved else it }
            mutable.update { it.copy(picker = request.copy(records = updated, saving = false)) }
            return resolved
        } catch (error: Exception) {
            themeFailed(error, owner, request)
            return null
        }
    }

    /** A shared chat theme changes both variants. A global theme changes only the previewed variant. */
    suspend fun applyTheme(themeId: String, dark: Boolean) {
        val picker = mutable.value.picker ?: return
        if (themeId.isNotEmpty() && picker.records?.any { it.id == themeId && it.palette(dark) != null } != true) return
        submitTheme(picker) { owner ->
            api.applyChatTheme(account = owner, target = picker.chat.target, themeId = themeId, dark = dark)
        }
    }

    suspend fun saveTheme(draft: TGThemeDraft) {
        val picker = mutable.value.picker ?: return
        val owner = account ?: return
        if (!picker.chat.isAll || draft.name.isBlank()) return
        if (draft.id.isNotEmpty() && picker.records?.any { it.id == draft.id && it.creator } != true) return
        val source = picker.records?.firstOrNull { it.id == draft.id.ifEmpty { draft.sourceId } }
        val saved = submitTheme(picker) { target ->
            api.saveChatTheme(account = target, themeId = draft.id, name = draft.name.trim(), dark = draft.dark,
                settings = draft.settings().put("keep_background", draft.keepsBackground(source)))
        } ?: return
        // The upload is final. A local settings error must never cause a duplicate theme on retry.
        if ((draft.incomingChanged || draft.sourceChanged) && current(owner)) {
            val id = saved.themes["all"]?.palette(draft.dark)?.id ?: return
            store.tabModel("settings") { TGSettings(store) }.setIncomingDraft(id, draft)
        }
    }

    private suspend fun submitTheme(picker: TGThemePicker, send: suspend (String) -> Any?): TGWallpaperLook? {
        val owner = account ?: return null
        if (!current(owner) || picker.saving || picker.records == null) return null
        val request = picker.copy(saving = true, error = null)
        mutable.update { it.copy(picker = request) }
        try {
            val look = send(owner)
            if (!current(owner)) return null
            update(look)
            if (mutable.value.picker === request) dismissThemes()
            store.play(TGHaptic.SUCCESS)
            return mutable.value.look
        } catch (error: Exception) {
            themeFailed(error, owner, request)
            return null
        }
    }

    suspend fun themeBackgrounds(): List<TGGalleryWallpaper> {
        val owner = account ?: return emptyList()
        if (!current(owner)) return emptyList()
        return gallery(owner).orEmpty().filter { it.pattern || it.hasFile }
    }

    /** Preview uses the same Telegram photo, blur and dimming renderer as the applied theme. */
    suspend fun themePhoto(id: String, dimming: Int, blur: Boolean): String? {
        val owner = account ?: return null
        if (!current(owner) || id.isBlank()) return null
        return try {
            val settings = JSONObject().put("dimming", dimming.coerceIn(0, 100)).put("blur", blur)
            val result = api.applyChatWallpaper(account = owner, target = "all", source = "gallery", catalogId = id,
                options = settings, preview = true) as? JSONObject
            result?.optString("file")?.takeIf { current(owner) && TG_WALLPAPER_FILE.matches(it) }
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            null
        }
    }

    /** One black-on-white mask per selected pattern. All subsequent tint, opacity and angle changes are local. */
    suspend fun themeMask(pattern: String): String? {
        val owner = account ?: return null
        if (!current(owner) || pattern.isBlank()) return null
        return try {
            val settings = JSONObject().put("colors", JSONArray().put("#ffffff")).put("intensity", 100)
            val result = api.applyChatWallpaper(account = owner, target = "all", source = "gallery", catalogId = pattern,
                options = settings, preview = true) as? JSONObject
            result?.optString("file")?.takeIf { current(owner) && TG_WALLPAPER_FILE.matches(it) }
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            null
        }
    }

    private fun themeFailed(error: Exception, owner: String, request: TGThemePicker) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        if (!current(owner) || mutable.value.picker !== request) return
        val message = (error as? TGClientError.Core)?.message ?: store.t("Error")
        mutable.update { it.copy(picker = request.copy(saving = false, error = message)) }
        store.play(TGHaptic.ERROR)
    }

    /** «Fondos de Telegram» (wallpaper_gallery); null when it failed (said). */
    private suspend fun gallery(owner: String): List<TGGalleryWallpaper>? = try {
        val records = TGGalleryWallpaper.list(api.wallpaperGallery(account = owner))
        if (current(owner)) records else null
    } catch (error: Exception) {
        failed(error, owner)
        null
    }

    /** 4.1: the file of a «Fondos de Telegram» entry's small picture, drawn by the core once; null when it has none. */
    suspend fun preview(record: TGGalleryWallpaper): String? {
        val owner = account ?: return null
        if (!current(owner)) return null
        drawn["$owner|${record.id}"]?.let { return it }
        val name = try {
            api.wallpaperPreview(account = owner, id = record.id) as? String
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            null
        }
        if (!current(owner)) return null
        name?.let { drawn["$owner|${record.id}"] = it }
        return name
    }

    /** 5.1: a tile asked the core again each time it scrolled back into view; the files it already drew, by
     *  account and entry, so a tile that comes back shows its picture at once. */
    private val drawn = HashMap<String, String>()

    /** The file [preview] already has for [record], without asking the core. */
    fun drawnPreview(record: TGGalleryWallpaper): String? = account?.let { drawn["$it|${record.id}"] }

    /** A Telegram background chosen from «Fondos de Telegram»: its editor. */
    fun pick(chat: TGChat, record: TGGalleryWallpaper) {
        mutable.update { it.copy(gallery = null) }
        edit(TGWallpaperEditor.start(chat, "gallery", record = record))
    }

    /** «Imagen»: one picture from the system's picker (the core raises it: `pick_files`), then its editor. */
    private suspend fun pickImage(chat: TGChat) {
        val owner = account ?: return
        val chosen = try {
            TGAttachment.list(api.pickFiles(kind = "gallery")).map { it.key }
        } catch (error: Exception) {
            failed(error, owner)
            return
        }
        val key = chosen.firstOrNull()
        val extra = if (current(owner)) chosen.drop(1) else chosen
        if (extra.isNotEmpty()) runCatching { api.discardFiles(keys = JSONArray(extra)) }
        if (key == null || !current(owner)) return
        picked(chat, key)
    }

    /** A picture staged in the core under [key] (iOS's picker uploads it itself): its editor. */
    fun picked(chat: TGChat, key: String) = edit(TGWallpaperEditor.start(chat, "image", key = key))

    private fun edit(editor: TGWallpaperEditor) {
        mutable.update { it.copy(editor = editor, gallery = null, menu = null) }
        previewSoon(0)
    }

    /** A change in the editor; its preview is drawn again a moment later. */
    fun change(change: (TGWallpaperEditor) -> TGWallpaperEditor) {
        val old = mutable.value.editor ?: return
        val new = change(old).copy(problem = null)
        if (new == old) return
        mutable.update { it.copy(editor = new) }
        // «Aplicar a» does not change the picture.
        if (new.settings != old.settings) previewSoon(400)
    }

    private fun previewSoon(wait: Long) {
        previewing?.cancel()
        if (mutable.value.editor?.previewFailed == true) mutable.update { it.copy(editor = it.editor?.copy(previewFailed = false)) }
        previewing = store.launchJob {
            if (wait > 0) delay(wait)
            preview()
        }
    }

    /** The core draws the background as the editor has it (apply_chat_wallpaper with `preview`). */
    suspend fun preview() {
        val owner = account ?: return
        val editor = mutable.value.editor ?: return
        try {
            val answer = api.applyChatWallpaper(account = owner, target = editor.chat.target, source = editor.source,
                options = editor.options(), key = editor.key ?: Unset, catalogId = editor.record?.id ?: Unset, preview = true) as? JSONObject
            if (!current(owner)) return
            val file = answer?.optString("file")?.takeIf { TG_WALLPAPER_FILE.matches(it) }
            if (file == null) {
                mutable.update { state -> if (state.editor?.settings == editor.settings) state.copy(editor = state.editor.copy(previewFailed = true)) else state }
                return
            }
            mutable.update { state ->
                // Only for the editor that asked (another may have opened, or a later change asked again);
                // choosing where to apply it meanwhile does not change the picture.
                if (state.editor?.settings == editor.settings) state.copy(editor = state.editor.copy(preview = file)) else state
            }
        } catch (error: Exception) {
            failed(error, owner, inEditor = true)
            if (current(owner)) mutable.update { state ->
                if (state.editor?.settings == editor.settings) state.copy(editor = state.editor.copy(previewFailed = true)) else state
            }
        }
    }

    /** «Reintentar» under a preview that could not be drawn. */
    fun retryPreview() = previewSoon(0)

    /** «Aplicar»: the background for the chat, where «Aplicar a» says. True when it went (the sheet goes). */
    suspend fun applyEditor(): Boolean {
        val owner = account ?: return false
        val editor = mutable.value.editor ?: return false
        if (editor.busy || editor.sync !in editor.syncChoices || !current(owner)) return false
        previewing?.cancel()
        mutable.update { it.copy(editor = editor.copy(busy = true, problem = null)) }
        return try {
            val look = api.applyChatWallpaper(account = owner, target = editor.chat.target, source = editor.source,
                options = editor.options(), sync = editor.sync, key = editor.key ?: Unset, catalogId = editor.record?.id ?: Unset)
            if (!current(owner)) return false
            update(look)
            // The picture now belongs to the background: it is not thrown away with the sheet.
            mutable.update { it.copy(editor = null) }
            store.play(TGHaptic.SUCCESS)
            true
        } catch (error: Exception) {
            failed(error, owner, inEditor = true)
            false
        }
    }

    /** The editor went without «Aplicar»: a picture chosen for it is thrown away (wallpapers.js onDismiss). */
    fun closeEditor() {
        val editor = mutable.value.editor ?: return
        previewing?.cancel()
        mutable.update { it.copy(editor = null) }
        if (!editor.busy) editor.key?.let { key -> store.launch { runCatching { api.discardFiles(keys = JSONArray().put(key)) } } }
    }

    /** «Restaurar predeterminado» ([sync]: "" only here, or where the background also is), and «Usar el fondo
     *  de la interfaz» ([source] «interface»). */
    suspend fun apply(chat: TGChat, source: String, sync: String) {
        val owner = account ?: return
        if (!current(owner)) return
        mutable.update { it.copy(restoring = null, busy = true) }
        try {
            val look = api.applyChatWallpaper(account = owner, target = chat.target, source = source, sync = sync)
            if (!current(owner)) return
            mutable.update { it.copy(busy = false) }
            update(look)
        } catch (error: Exception) {
            failed(error, owner)
        }
    }
}
