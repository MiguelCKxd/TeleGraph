// 4.0 phase 3l: chat backgrounds (web/wallpapers.js): what each chat's screen shows behind its messages (its
// own background, the one for «Todos los chats», the interface's picture, or the one Telegram keeps for the
// chat when its backgrounds are followed) and «Fondo del chat» with its editor. As
// native/ios/App/TGWallpapers.swift. Plain Kotlin like TGShare.kt: it runs (and is tested) on a desktop JVM;
// TGWallpaperViews.kt draws it.
package org.tgas.nativeui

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
    data class Wallpaper(val file: String, val motion: Boolean) : TGChatBackdrop() {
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
) {
    companion object {
        fun from(value: Any?): TGWallpaperOptions {
            val item = value as? JSONObject ?: return TGWallpaperOptions()
            val colors = item.optJSONArray("colors")
            fun number(key: String) = if (item.has(key) && !item.isNull(key)) item.optInt(key) else null
            fun flag(key: String) = if (item.has(key) && !item.isNull(key)) item.optBoolean(key) else null
            return TGWallpaperOptions(
                colors = (0 until (colors?.length() ?: 0)).map { colors!!.optString(it) }.filter { TG_COLOR.matches(it) },
                rotation = number("rotation"), intensity = number("intensity"), motion = flag("motion"), blur = flag("blur"))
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
                    dark = item.optBoolean("dark"))
            }
        }
    }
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
) {
    companion object {
        fun from(appearance: JSONObject?): TGWallpaperLook {
            val walls = appearance?.optJSONObject("chat_wallpapers")
            val chats = appearance?.optJSONObject("chats")
            return TGWallpaperLook(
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
    INTERFACE("Use the interface background"), RESTORE("Restore default"),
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
) {
    /** The colours are chosen for a fill, a pattern, and a Telegram background that has them. */
    val editableColors: Boolean get() = source == "fill" || record?.pattern == true || record?.colors?.isNotEmpty() == true
    val pattern: Boolean get() = record?.pattern == true
    /** Blur is for pictures: not for a fill nor a pattern. */
    val blurs: Boolean get() = !(source == "fill" || pattern)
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
        if (pattern) put("intensity", intensity)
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
                motion = options.motion ?: record?.motion ?: false, blur = options.blur ?: record?.blur ?: false)
            return editor.copy(sync = current?.sync?.takeIf { it in editor.syncChoices }.orEmpty())
        }
    }
}

/** The sheets of «Fondo del chat»; at most one shows at a time. */
data class TGWallpaperState(
    val look: TGWallpaperLook = TGWallpaperLook(),
    /** What Telegram has for each chat (null: nothing), for the chats whose backgrounds follow Telegram's. */
    val remote: Map<String, TGWallpaperChoice?> = emptyMap(),
    /** «Fondo del chat» of this chat. */
    val menu: TGChat? = null,
    /** «Fondos de Telegram» for this chat. */
    val gallery: Pair<TGChat, List<TGGalleryWallpaper>>? = null,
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
            val group = children(root).firstOrNull { name(it) == "g" } ?: return null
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
                opacity = group.getAttribute("opacity").toFloatOrNull()?.coerceIn(0f, 1f) ?: 0.5f, shapes = shapes)
        }
    }
}

/** The most of a pattern's SVG read (as wallpapers.py: 4 MiB). */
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
        asked.clear()
        mutable.update { it.copy(look = look, remote = emptyMap()) }
    }

    /** Follows the shell: another account, the lock or signing out closes the sheets. */
    fun follow() {
        if (account == null || current(account)) return
        val editor = mutable.value.editor
        account = null
        previewing?.cancel()
        mutable.update { TGWallpaperState(look = it.look) }
        editor?.key?.let { key -> store.launch { runCatching { api.discardFiles(keys = JSONArray().put(key)) } } }
    }

    /** Whether [peer] follows Telegram's backgrounds: its own background is also there, or (with none of its
     *  own) all of them follow (wallpapers.js). */
    private fun follows(look: TGWallpaperLook, peer: String): Boolean {
        val local = look.choices[peer]
        return if (local != null) local.sync.isNotEmpty() else look.legacy[peer] == null && look.follow
    }

    /** What [peer]'s screen shows behind its messages (wallpapers.js resolveChatBackdrop). */
    fun backdrop(peer: Long, state: TGWallpaperState = mutable.value): TGChatBackdrop {
        val look = state.look
        val key = peer.toString()
        val local = look.choices[key]
        val legacy = look.legacy[key]
        var chosen = local ?: look.choices["all"]
        if (follows(look, key) && store.state.value.connection == "online" && state.remote.containsKey(key))
            chosen = state.remote[key] ?: look.choices["all"]
        if (local == null && legacy != null) return if (legacy == "interface") TGChatBackdrop.Interface else TGChatBackdrop.Picture(legacy)
        if (chosen?.usesInterface == true) return TGChatBackdrop.Interface
        val file = chosen?.file ?: return TGChatBackdrop.Interface
        return TGChatBackdrop.Wallpaper(file, chosen.motion)
    }

    /** Asks for the background Telegram keeps for [peer] when it follows Telegram's (remote_chat_wallpaper):
     *  once a minute at most. */
    suspend fun refresh(peer: Long) {
        val shell = store.state.value
        val owner = shell.account ?: return
        val look = mutable.value.look
        val key = peer.toString()
        if (!follows(look, key) || shell.connection != "online" || !current(owner)) return
        val slot = "$owner/$key"
        if ((asked[slot] ?: 0) > now()) return
        asked[slot] = now() + 60_000
        try {
            val answer = api.remoteChatWallpaper(account = owner, peer = peer)
            if (!current(owner) || mutable.value.look != look) return
            mutable.update { it.copy(remote = it.remote + (key to TGWallpaperChoice.from(answer))) }
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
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
            TGWallpaperAction.INTERFACE.takeIf { mutable.value.look.background.isNotEmpty() && !chat.isAll },
            TGWallpaperAction.RESTORE.takeIf { has })
    }

    /** «Fondo del chat»: its sheet. */
    fun open(chat: TGChat) {
        val owner = store.state.value.account ?: return
        if (!current(owner)) return
        account = owner
        mutable.update { it.copy(menu = chat, gallery = null, editor = null, restoring = null) }
    }

    /** One of the sheets went away. */
    fun dismissMenu() = mutable.update { it.copy(menu = null) }
    fun dismissGallery() = mutable.update { it.copy(gallery = null) }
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
            TGWallpaperAction.INTERFACE -> apply(chat, "interface", "")
            TGWallpaperAction.RESTORE ->
                if (choice?.sync?.isNotEmpty() == true) mutable.update { it.copy(restoring = chat) } else apply(chat, "reset", "")
        }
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
        val name = try {
            api.wallpaperPreview(account = owner, id = record.id) as? String
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            null
        }
        return if (current(owner)) name else null
    }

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
            val file = answer?.optString("file")?.takeIf { TG_WALLPAPER_FILE.matches(it) } ?: return
            if (!current(owner)) return
            mutable.update { state ->
                // Only for the editor that asked (another may have opened, or a later change asked again);
                // choosing where to apply it meanwhile does not change the picture.
                if (state.editor?.settings == editor.settings) state.copy(editor = state.editor.copy(preview = file)) else state
            }
        } catch (error: Exception) {
            failed(error, owner, inEditor = true)
        }
    }

    /** «Aplicar»: the background for the chat, where «Aplicar a» says. True when it went (the sheet goes). */
    suspend fun applyEditor(): Boolean {
        val owner = account ?: return false
        val editor = mutable.value.editor ?: return false
        if (editor.busy || !current(owner)) return false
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
