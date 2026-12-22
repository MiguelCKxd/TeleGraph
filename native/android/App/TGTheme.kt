// 4.0: TeleGraph's look in Compose: the palette and text style of `native_look` (the same values
// the watches and the iOS interface use), with the ASCII green on black when nothing was chosen.
package org.tgas.nativeui

import androidx.compose.animation.core.FiniteAnimationSpec
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.ui.draw.shadow
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.ui.AbsoluteAlignment
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalViewConfiguration
import androidx.compose.ui.platform.ViewConfiguration
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.CompositingStrategy
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.runtime.setValue
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.animation.core.animateFloatAsState

/** Text sizes of the system's styles (as on iOS), multiplied by the app's text scale. */
enum class TGTextStyle(val size: Float) {
    LARGE_TITLE(34f), TITLE2(22f), TITLE3(20f), HEADLINE(17f), BODY(17f), SUBHEADLINE(15f),
    FOOTNOTE(13f), CAPTION(12f), CAPTION2(11f)
}

/** Physical left/right are independent of script direction. Automatic always inherits
 * the layout used by that screen before an explicit choice was made. */
enum class TGContentAlign(val text: TextAlign, val horizontal: Alignment.Horizontal, val center: Alignment) {
    Auto(TextAlign.Unspecified, Alignment.Start, Alignment.CenterStart),
    Left(TextAlign.Left, AbsoluteAlignment.Left, AbsoluteAlignment.CenterLeft),
    Center(TextAlign.Center, Alignment.CenterHorizontally, Alignment.Center),
    Right(TextAlign.Right, AbsoluteAlignment.Right, AbsoluteAlignment.CenterRight);

    val arrangement = Arrangement.spacedBy(0.dp, horizontal)
    val orCentered: TextAlign get() = if (this == Auto) TextAlign.Center else text

    companion object {
        fun read(code: String, fallback: TGContentAlign = Auto): TGContentAlign = when (code) {
            "left" -> Left
            "center" -> Center
            "right" -> Right
            else -> fallback
        }
    }
}

internal fun Modifier.tgAlignedWidth(alignment: TGContentAlign): Modifier =
    if (alignment == TGContentAlign.Auto) this else fillMaxWidth()

/** «Composición de la interfaz» (presentation.py / web/presentation.js): what the web interface lets
 *  each device change in its bars, lists and controls. Zero sizes and absent colours keep the default. */
@Immutable
data class TGPresentation(
    /** brackets «[ Text ]», plain «Text» or icons. */
    val controls: String = "brackets",
    val doubleTapMs: Int = 0,
    val longPressMs: Int = 0,
    val dragDp: Int = 0,
    val swipeScale: Float = 1f,
    val actionMenus: Map<String, String> = emptyMap(),
    val bubbleTails: Boolean = false,
    val motion: TGColorMotion = TGColorMotion(),
    val splitSections: String = "",
    val swapPanels: Boolean = false,
    /** The list's header action: the menu «≡», or «✎» for a new chat beside «⋯». */
    val primaryAction: String = "menu",
    val listTitle: String = "",
    val listTitleMode: String = "app",
    val listStatus: Boolean = true,
    val headerAlignment: String = "left",
    val showOnline: Boolean = true,
    /** «+-- Title --+», «> item» and «## Section»; off, the plain words. */
    val textDecoration: Boolean = true,
    /** dashed, solid or none. */
    val separators: String = "dashed",
    val separatorInset: Int = 0,
    val separatorIntensity: Int = 10,
    val rowHeight: Int = 0,
    val avatarSize: Int = 0,
    val previewLines: Int = 2,
    val listAvatars: Boolean = true,
    val listTimes: Boolean = true,
    val listBadges: Boolean = true,
    /** 5.1.1: «Tamaño de los chats», a percentage (70 to 150) of Telegram's own row: 1 is Telegram's size. */
    val listScale: Float = 1f,
    /** 5.1.1 (2): «Tamaño de las fotos», a percentage (70 to 150) of Telegram's photo at the chosen chat size. */
    val avatarScale: Float = 1f,
    /** 5.1.1 (2): the «Archivados» row over the chat list (hidden from its own menu, as in Telegram). */
    val archiveRow: Boolean = true,
    /** 5.1.1: «Búsqueda clásica en el chat»: the search sheet of 5.1 instead of Telegram's search in the chat itself. */
    val classicChatSearch: Boolean = false,
    val formatPosition: String = "below",
    val formatVisibility: String = "selection",
    val chatTopGradient: Boolean = false,
    val topGradient: Boolean = false,
    val pinnedBackground: Boolean = false,
    val telegramBlur: Boolean = false,
    val peerColors: Boolean = true,
    val newsPeerColors: Boolean = true,
    val tabStyle: String = "current",
    val tabOrder: String = "",
    val chatSwipeMode: String = "actions",
    val storyAlignment: TGContentAlign = TGContentAlign.Center,
    val listNameAlign: TGContentAlign = TGContentAlign.Auto,
    val listPreviewAlign: TGContentAlign = TGContentAlign.Auto,
    val messageAlign: TGContentAlign = TGContentAlign.Auto,
    val composerAlign: TGContentAlign = TGContentAlign.Auto,
    val chatHeaderAlign: TGContentAlign = TGContentAlign.Auto,
    val newsAlign: TGContentAlign = TGContentAlign.Auto,
    val menuAlign: TGContentAlign = TGContentAlign.Auto,
    val sheetAlign: TGContentAlign = TGContentAlign.Auto,
    val headerStories: Boolean = false,
    val storyOpenProfile: Boolean = false,
    val accountMenuStatus: String = "badge",
    val headerLeft: String = "",
    val headerRight: String = "",
    val tabSearch: Boolean = false,
    val tabLabels: Boolean = true,
    val tabColor: Color? = null,
    val tabBadgeColor: Color? = null,
    val tabBadgeTextColor: Color? = null,
    val tabBadgeShape: String = "auto",
    val titleColor: Color? = null,
    val missedCallColor: Color? = null,
    val secondaryColor: Color? = null,
    val panelColor: Color? = null,
    val separatorColor: Color? = null,
    val badgeColor: Color? = null,
    val controlColor: Color? = null,
    val incomingText: Color? = null,
    val outgoingText: Color? = null,
    val incomingMetadata: Color? = null,
    val outgoingMetadata: Color? = null,
    val messageFontSize: Int = 0,
    val headerFontSize: Int = 0,
    val nameFontSize: Int = 0,
    val previewFontSize: Int = 0,
    val metadataFontSize: Int = 0,
    val titleWeight: Int = 700,
    val buttonHeight: Int = 44,
    val dynamicPackOrder: Boolean = false,
    val largeEmoji: Boolean = true,
    val stickerSuggestions: String = "all",
    val suggestAnimatedEmoji: Boolean = true,
) {
    /** The preview lines of a row, chosen in «Líneas de previsualización» whatever the size (two, as in Telegram, by
     *  default): the text grows or shrinks to fit them (TGTheme.listRowTheme). */
    val listPreviewLines: Int get() = previewLines
    internal fun menu(kind: TGActionMenu) = actionMenus[kind.field]?.let(::TGMenuOrder) ?: TGMenuOrder.default

    /** 5.1.1 (2): the message lines a row shows. As in Telegram, the folder tags take the last of the lines under the
     *  name when they are on (two lines: one of message and the tags), but there is always at least one of message. */
    fun listPreviewLines(tags: Boolean): Int = if (tags) maxOf(1, previewLines - 1) else previewLines

    companion object {
        fun from(source: Any?): TGPresentation {
            val base = TGPresentation()
            fun string(key: String, fallback: String) = (lookup(source, key) as? String) ?: fallback
            fun number(key: String, fallback: Int) = (lookup(source, key) as? Number)?.toInt() ?: fallback
            fun flag(key: String, fallback: Boolean) = (lookup(source, key) as? Boolean) ?: fallback
            fun color(key: String) = (lookup(source, key) as? String)?.takeIf {
                it.length == 7 && it.startsWith('#') && it.drop(1).all { digit -> digit.digitToIntOrNull(16) != null }
            }?.let(TGTheme::hex)
            fun gesture(setting: TGGestureSetting) = setting.value(number(setting.key, 0))
            return TGPresentation(
                motion = TGColorMotion(flag("animate_color_stops", false), string("color_motion_exceptions", "")),
                doubleTapMs = gesture(TGGestureSetting.Double), longPressMs = gesture(TGGestureSetting.Hold),
                dragDp = gesture(TGGestureSetting.Drag),
                swipeScale = gesture(TGGestureSetting.Swipe).takeIf { it > 0 }?.div(100f) ?: 1f,
                bubbleTails = flag("bubble_tails", false),
                splitSections = string("split_sections", ""),
                swapPanels = flag("swap_panels", false),
                actionMenus = TGActionMenu.entries.mapNotNull { menu ->
                    string(menu.field, "").takeIf { it.isNotEmpty() }?.let { menu.field to it }
                }.toMap(),
                controls = string("controls", base.controls), primaryAction = string("primary_action", base.primaryAction),
                listTitleMode = string("list_title_mode", if (string("list_title", "").isEmpty()) "app" else "custom"),
                listStatus = flag("list_status", true), headerStories = flag("header_stories", false),
                chatSwipeMode = string("chat_swipe_mode", "actions"),
                storyAlignment = TGContentAlign.read(string("story_alignment", "center"), TGContentAlign.Center),
                listNameAlign = TGContentAlign.read(string("align_list_name", "auto")),
                listPreviewAlign = TGContentAlign.read(string("align_list_preview", "auto")),
                messageAlign = TGContentAlign.read(string("align_message", "auto")),
                composerAlign = TGContentAlign.read(string("align_composer", "auto")),
                chatHeaderAlign = TGContentAlign.read(string("align_chat_header", "auto")),
                newsAlign = TGContentAlign.read(string("align_news", "auto")),
                menuAlign = TGContentAlign.read(string("align_menu", "auto")),
                sheetAlign = TGContentAlign.read(string("align_sheet", "auto")),
                storyOpenProfile = flag("story_open_profile", false),
                accountMenuStatus = string("account_menu_status", "badge"),
                listTitle = string("list_title", ""), headerAlignment = string("header_alignment", base.headerAlignment),
                showOnline = flag("show_online", true), textDecoration = flag("text_decoration", true),
                separators = string("separators", base.separators), separatorInset = number("separator_inset", 0),
                separatorIntensity = number("separator_intensity", 10).coerceIn(0, 100),
                rowHeight = number("row_height", 0), avatarSize = number("avatar_size", 0),
                previewLines = number("preview_lines", 2).coerceIn(1, 4), listAvatars = flag("list_avatars", true),
                listTimes = flag("list_times", true), listBadges = flag("list_badges", true),
                // The five sizes of the first 5.1.1 builds and 5.0.1.1's compact list are read as their percentage.
                listScale = ((lookup(source, "list_size") as? Number)?.toFloat()
                    ?: when (lookup(source, "list_size") as? String) {
                        "smallest" -> 70f; "smaller" -> 85f; "larger" -> 120f; "largest" -> 140f
                        "default" -> 100f; else -> if (flag("compact_list", false)) 85f else 100f
                    }).let { if (it.isNaN()) 100f else it.coerceIn(70f, 150f) } / 100f,
                avatarScale = ((lookup(source, "list_avatar_size") as? Number)?.toFloat() ?: 100f)
                    .let { if (it.isNaN()) 100f else it.coerceIn(70f, 150f) } / 100f,
                archiveRow = flag("archive_row", true),
                classicChatSearch = flag("classic_chat_search", false),
                formatPosition = string("format_position", base.formatPosition),
                formatVisibility = string("format_visibility", base.formatVisibility),
                chatTopGradient = flag("chat_top_gradient", false),
                topGradient = flag("top_gradient", false), pinnedBackground = flag("pinned_background", false),
                telegramBlur = flag("telegram_blur", false), peerColors = flag("peer_colors", true),
                newsPeerColors = flag("news_peer_colors", true),
                tabStyle = string("tab_style", "current"), tabOrder = string("tab_order", ""),
                headerLeft = string("header_left", ""), headerRight = string("header_right", ""),
                tabSearch = flag("tab_search", false), tabLabels = flag("tab_labels", true), tabColor = color("tab_color"),
                tabBadgeColor = color("tab_badge_color"), tabBadgeTextColor = color("tab_badge_text_color"),
                tabBadgeShape = string("tab_badge_shape", "auto")
                    .takeIf { it in setOf("capsule", "rounded", "square", "number") } ?: "auto",
                missedCallColor = color("missed_call_color"),
                titleColor = color("title_color"), secondaryColor = color("secondary_color"), panelColor = color("panel_color"),
                separatorColor = color("separator_color"), badgeColor = color("badge_color"), controlColor = color("control_color"),
                dynamicPackOrder = flag("dynamic_pack_order", false),
                largeEmoji = flag("large_emoji", true),
                stickerSuggestions = string("sticker_suggestions", "all"),
                suggestAnimatedEmoji = flag("suggest_animated_emoji", true),
                incomingText = color("incoming_text_color"), outgoingText = color("outgoing_text_color"),
                incomingMetadata = color("incoming_metadata_color"), outgoingMetadata = color("outgoing_metadata_color"),
                messageFontSize = number("message_font_size", 0),
                headerFontSize = number("header_font_size", 0), nameFontSize = number("name_font_size", 0),
                previewFontSize = number("preview_font_size", 0), metadataFontSize = number("metadata_font_size", 0),
                titleWeight = number("title_weight", 700), buttonHeight = number("button_height", 44).coerceAtLeast(44),
            )
        }
    }
}

/** Keep the platform object when possible, and delegate all untouched (including future) settings to it. */
@Composable
internal fun TGPresentation.gestureConfiguration(): ViewConfiguration {
    val system = LocalViewConfiguration.current
    val density = LocalDensity.current
    if (doubleTapMs <= 0 && longPressMs <= 0 && dragDp <= 0) return system
    return remember(system, density, doubleTapMs, longPressMs, dragDp) {
        object : ViewConfiguration by system {
            override val doubleTapTimeoutMillis = if (doubleTapMs > 0) doubleTapMs.toLong() else system.doubleTapTimeoutMillis
            override val longPressTimeoutMillis = if (longPressMs > 0) longPressMs.toLong() else system.longPressTimeoutMillis
            override val touchSlop = if (dragDp > 0) with(density) { dragDp.dp.toPx() } else system.touchSlop
        }
    }
}

/** A value of the look, whether it arrived as a map or still as a JSON object. */
internal fun lookup(source: Any?, key: String): Any? = when (source) {
    is Map<*, *> -> source[key]
    is org.json.JSONObject -> source.opt(key).takeUnless { it == org.json.JSONObject.NULL }
    else -> null
}

internal fun Modifier.tgAccentFill(theme: TGTheme, fallback: Color = theme.strong): Modifier =
    theme.accentPaint?.let { tgBrush(it.brush) } ?: background(fallback)

/** Never match gradients by comparing colours: several unrelated settings may start with the same HEX. */
internal fun Modifier.tgFill(color: Color, brush: Brush?, alpha: Float = color.alpha): Modifier =
    brush?.let { tgBrush(it, alpha = alpha) } ?: background(color)

/** Only monochrome glyphs use an alpha mask. Photos, system controls and multicolour emoji stay untouched. */
internal fun Modifier.tgGlyph(brush: Brush?): Modifier = if (brush == null) this else
    graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }.drawWithContent {
        drawContent()
        drawRect(brush.tgFrame(), blendMode = BlendMode.SrcIn)
    }

internal fun Modifier.tgBackground(theme: TGTheme) = tgFill(theme.background, theme.brush("s:background_color"))
internal fun Modifier.tgPanel(theme: TGTheme, color: Color = theme.bar) = tgFill(color, theme.brush("p:panel_color"))
internal fun Modifier.tgBadge(theme: TGTheme, color: Color, active: Boolean = true) =
    tgFill(color, if (active) theme.brush("p:badge_color") else null)

internal fun Color.readableOver(fill: Color): Boolean {
    val a = luminance() + 0.05f
    val b = fill.luminance() + 0.05f
    return maxOf(a, b) / minOf(a, b) >= 3f
}

@Immutable
data class TGTheme(
    val background: Color = hex("#08100c"),
    val panel: Color = hex("#0e1b13"),
    val text: Color = hex("#8cf5a6"),
    val muted: Color = hex("#80a98c"),
    val strong: Color = hex("#bdffcd"),
    val dark: Boolean = true,
    val name: String = "TeleGraph",
    val scale: Float = 1f,
    /** 5.1.1: how much a chat list row's text was grown or shrunk to fit its lines (listRowTheme); the photo and the
     *  room around it do not follow it. */
    val listText: Float = 1f,
    val bold: Boolean = false,
    val italic: Boolean = false,
    val font: String = "",
    val reduceMotion: Boolean = false,
    // The rest of the web interface's look (native_ui.interface_look).
    val line: Color = hex("#294d34"),
    val selected: Color = hex("#1d3928"),
    val danger: Color = hex("#ff8f8f"),
    /** «Button corners» and «Menu corners» in px; zero keeps TeleGraph's square corners. */
    val buttonRadius: Int = 0,
    val menuRadius: Int = 0,
    val bubbleRadius: Int = 0,
    /** The background picture chosen on this device (/background) and how much the palette veils it. */
    val picture: String = "",
    val dim: Int = 55,
    /** What swiping a chat right and left does (none, menu, read, archive, pin, mute, profile, folders). */
    val swipeRight: String = "read",
    val swipeLeft: String = "menu",
    /** «Typing and online in the chat list» (advanced features). */
    val listActivity: Boolean = true,
    /** /logo's parameters (variant, colour, theme) for the app's logo. */
    val brandLogo: Map<String, String> = emptyMap(),
    val presentation: TGPresentation = TGPresentation(),
    /** The chosen design («Diseños», designs.py): "classic" (TeleGraph's terminal look) or "modern". */
    val design: String = "classic",
    /** Personalization › Effects (core.effects_json): message text, buttons, panels. */
    val effects: TGEffects = TGEffects(),
    /** «Burbujas»: messages in bubbles (with «Bubble corners»), or the web's plain lines. */
    val bubbles: Boolean = false,
    /** «Color de burbujas recibidas / enviadas», or null for the design's own. */
    val bubbleIn: Color? = null,
    val bubbleOut: Color? = null,
    val accentPaint: LocalGradient? = null,
    val incomingPaint: LocalGradient? = null,
    val outgoingPaint: LocalGradient? = null,
    private val paints: Map<String, LocalGradient> = emptyMap(),
    val gradientClock: TGGradientClock = TGGradientClock(),
    // The native designs' own options (native_ui.NATIVE_OPTIONS).
    val translucent: Boolean = false,
    val closePicker: Boolean = true,
    /** 4.0.1: the folders under each chat, the bottom tabs and Modern's transparent bars. */
    val folderTags: Boolean = false,
    val tabBar: Boolean = true,
    val transparent: Boolean = false,
    val haptics: Boolean = true,
    /** normal, fast or gentle. */
    val motion: String = "normal",
    val floatingButton: Boolean = true,
    /** Set only inside a single conversation, never on a list or another open chat. */
    val chatColors: ChatColors? = null,
) {
    @Immutable
    data class ChatColors(val accent: Color?, val outbox: Color?, val gradient: Brush?, val animated: Boolean,
                          val outgoingInk: Color?)

    val modern: Boolean get() = design == "modern"

    /** 5.1.1 (2): how much a row's text grows or shrinks so the name, the message lines and the folder tags (when
     *  they are on) fit the row of «Tamaño de los chats»: 1 at 100 % with Telegram's two lines under the name. Between
     *  0.5 and 1.6, so it stays legible and never huge; past them the row grows instead of anything spilling out of it. */
    val listTextFactor: Float get() {
        val needed = 1.15f + presentation.listPreviewLines(folderTags) + (if (folderTags) 0.9f else 0f)
        return (presentation.listScale * 3.15f / needed).coerceIn(0.5f, 1.6f)
    }

    /** 5.1.1: the theme of a chat list row: its text scaled by [listTextFactor]. */
    val listRowTheme: TGTheme get() = if (listText != 1f) this else listTextFactor.let { copy(scale = scale * it, listText = it) }
    /** 4.0.2: Moderno with «Transparente» and «Translúcido»: the chat's top is a pill and circles of glass. */
    val glassChat: Boolean get() = modern && transparent && translucent
    // The presentation colours over the palette, as presentation.css does.
    val title: Color get() = presentation.titleColor ?: strong
    val missedCall: Color get() = presentation.missedCallColor ?: danger
    val secondary: Color get() = presentation.secondaryColor ?: muted
    val bar: Color get() = presentation.panelColor ?: panel
    val separator: Color get() = line
    val chatSeparatorColor: Color get() = presentation.separatorColor ?: if (dark) Color.White else Color.Black
    val badge: Color get() = presentation.badgeColor ?: text
    val control: Color get() = presentation.controlColor ?: text
    val controlStrong: Color get() = presentation.controlColor ?: strong
    val accentInk: Color get() = accentPaint?.ink ?: background

    /** Store the brush with the theme. Scrolling and recomposition do not allocate stops. */
    data class LocalGradient(val start: Color, val end: Color, val ink: Color, val stops: List<Color> = listOf(start, end),
                             val clock: TGGradientClock? = null) {
        val brush = tgGradient(if (stops.size >= 2) stops else listOf(start, end), clock)
    }

    fun brush(key: String) = paints[key]?.brush
    internal fun stops(key: String) = paints[key]?.stops.orEmpty()
    val titleBrush get() = brush("p:title_color") ?: if (presentation.titleColor == null) accentPaint?.brush else null
    val textBrush get() = brush("s:text_color")
    val controlBrush get() = brush("p:control_color")
    val controlStrongBrush get() = controlBrush ?: if (presentation.controlColor == null) accentPaint?.brush else null
    val secondaryBrush get() = brush("p:secondary_color")
    fun messageBrush(out: Boolean): Brush? = brush(if (out) "p:outgoing_text_color" else "p:incoming_text_color")
        ?: if (bubbleInk(out) == null) textBrush else null
    fun metadataBrush(out: Boolean) = brush(if (out) "p:outgoing_metadata_color" else "p:incoming_metadata_color")

    fun bubblePaint(out: Boolean): LocalGradient? = if (out) outgoingPaint else incomingPaint
    val decorated: Boolean get() = presentation.textDecoration

    /** One «em» of the interface's text (the web's --size), for sizes the web gives in em. */
    val em: Float get() = TGTextStyle.BODY.size * scale

    /** Symbols and two-line titles share the bar with other controls. */
    val barEm: Float get() = TGTextStyle.BODY.size * scale.coerceAtMost(1.2f)

    /** Zero inherits the body. An explicit message size still follows system text scaling. */
    fun messageBody(color: Color, out: Boolean) = style(TGTextStyle.BODY, color = color, brush = messageBrush(out))
        .copy(fontSize = sized(presentation.messageFontSize, ems(1f)), textAlign = presentation.messageAlign.text)

    /** The app's typeface at one of the text sizes; the system's font scale still applies (sp). */
    fun style(style: TGTextStyle, bold: Boolean = false, color: Color? = null,
              brush: Brush? = if (color == null) textBrush else null): TextStyle {
        // «Message text» effects (bold, italic…) touch only messages, as in the web: see messageStyle.
        val strongWeight = bold
        var family: FontFamily = FontFamily.Monospace
        var weight = if (strongWeight) FontWeight.Bold else FontWeight.Normal
        when (font) {
            "sans", "system", "sf", "sf_compact", "humanist", "smallcaps", "rounded", "sf_rounded", "casual" ->
                family = FontFamily.SansSerif
            "serif", "classic", "book", "new_york", "noto_serif" -> family = FontFamily.Serif
            "handwriting" -> family = FontFamily.Cursive
            "light" -> { family = FontFamily.SansSerif; weight = if (strongWeight) FontWeight.SemiBold else FontWeight.Light }
            "medium" -> { family = FontFamily.SansSerif; weight = if (strongWeight) FontWeight.Black else FontWeight.Medium }
            else -> Unit  // "", courier, mono, typewriter: the ASCII look
        }
        val result = TextStyle(
            color = color ?: text, fontFamily = family, fontWeight = weight,
            fontStyle = if (font == "handwriting") FontStyle.Italic else FontStyle.Normal,
            fontSize = (style.size * scale).sp,
        )
        return if (brush == null) result else result.copy(brush = brush, alpha = 1f)
    }

    /** Springs for movement at the chosen speed, or none when «Disable all animations» is on. */
    fun <T> spring(): FiniteAnimationSpec<T> = when {
        reduceMotion -> snap()
        // 4.0.2: fully damped, so nothing that opens, moves or closes overshoots and bounces back.
        motion == "fast" -> spring(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessMedium)
        motion == "gentle" -> spring(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessLow)
        else -> spring(dampingRatio = Spring.DampingRatioNoBouncy, stiffness = Spring.StiffnessMediumLow)
    }

    /** Composition overrides are independent of one another and of bubble visibility.
     * Resetting an override restores the palette's contrast decision, including per-chat themes. */
    fun messageInk(out: Boolean): Color? = if (out) presentation.outgoingText else presentation.incomingText
    fun metadataInk(out: Boolean): Color? = if (out) presentation.outgoingMetadata else presentation.incomingMetadata

    fun bubbleInk(out: Boolean, onBubble: Boolean = bubbles): Color? {
        messageInk(out)?.let { return it }
        if (!onBubble) return null
        bubblePaint(out)?.let { return it.ink }
        if (out) chatColors?.outgoingInk?.let { return it }
        return (if (out) bubbleOut else bubbleIn)?.let { if (it.luminance() > 0.179f) Color.Black else Color.White }
    }

    /** Bars, menus and sheets: the palette's colour, or a see-through one with «Translúcido». */
    fun fill(color: Color): Color = if (translucent) color.copy(alpha = 0.8f) else color

    companion object {
        /** Choose the ink with the best worst-case contrast across every stop in a Telegram gradient. */
        internal fun gradientInk(colors: List<Color>): Color {
            var minimum = 1f
            var maximum = 0f
            for (color in colors) {
                val value = color.luminance()
                minimum = minOf(minimum, value)
                maximum = maxOf(maximum, value)
            }
            return if ((minimum + 0.05f) / 0.05f >= 1.05f / (maximum + 0.05f)) Color.Black else Color.White
        }

        fun from(look: Map<String, Any?>): TGTheme {
            val base = TGTheme()
            fun parse(value: Any?): Color? = (value as? String)?.takeIf(TG_COLOR::matches)?.let(::hex)
            fun colors(value: Any?): List<Color>? {
                val count = when (value) {
                    is org.json.JSONArray -> value.length()
                    is List<*> -> value.size
                    else -> return null
                }
                if (count !in 2..4) return null
                return List(count) { i ->
                    parse(if (value is org.json.JSONArray) value.opt(i) else (value as List<*>)[i]) ?: return null
                }
            }
            val presentation = TGPresentation.from(look["presentation"])
            val clock = TGGradientClock()
            fun animated(role: String) = clock.takeIf { presentation.motion.on(role) }
            val ramps = look["color_stops"]
            val keys = when (ramps) {
                is org.json.JSONObject -> ramps.keys().asSequence().toList()
                is Map<*, *> -> ramps.keys.filterIsInstance<String>()
                else -> emptyList()
            }
            val paints = buildMap {
                for (key in keys) {
                    val values = colors(lookup(ramps, key)) ?: continue
                    put(key, LocalGradient(values.first(), values.last(), gradientInk(values), values, animated(key)))
                }
            }
            fun paint(role: String): LocalGradient? {
                val full = paints["s:${role}_color"]
                val item = lookup(look["gradients"], role) ?: return full
                val start = parse(lookup(item, "start")) ?: return full
                val end = parse(lookup(item, "end")) ?: return full
                val stops = (colors(lookup(item, "colors")) ?: full?.stops)
                    ?.takeIf { it.first() == start && it.last() == end } ?: listOf(start, end)
                return LocalGradient(start, end, parse(lookup(item, "ink")) ?: gradientInk(stops), stops, animated("s:${role}_color"))
            }
            val incoming = paint("bubble_in")
            val outgoing = paint("bubble_out")
            fun color(key: String, fallback: Color) = (look[key] as? String)?.let(::hex) ?: fallback
            return TGTheme(
                background = color("bg", base.background),
                panel = color("panel", base.panel),
                text = color("text", base.text),
                muted = color("muted", base.muted),
                strong = color("strong", base.strong),
                dark = (look["bg"] as? String)?.let { luminance(it) < 0.5 } ?: true,
                name = look["name"] as? String ?: base.name,
                scale = (look["scale"] as? Number)?.toFloat() ?: 1f,
                bold = look["bold"] as? Boolean ?: false,
                italic = look["italic"] as? Boolean ?: false,
                font = look["font"] as? String ?: "",
                reduceMotion = look["reduce_animations"] as? Boolean ?: false,
                line = color("line", base.line),
                selected = color("selected", base.selected),
                danger = color("danger", base.danger),
                buttonRadius = (look["button_radius"] as? Number)?.toInt() ?: 0,
                menuRadius = (look["menu_radius"] as? Number)?.toInt() ?: 0,
                bubbleRadius = (look["bubble_radius"] as? Number)?.toInt() ?: 0,
                picture = look["background"] as? String ?: "",
                dim = (look["dim"] as? Number)?.toInt() ?: 55,
                swipeRight = look["swipe_right"] as? String ?: "read",
                swipeLeft = look["swipe_left"] as? String ?: "menu",
                listActivity = look["list_activity"] as? Boolean ?: true,
                brandLogo = listOf("variant", "color", "theme").mapNotNull { key ->
                    (lookup(look["brand_logo"], key) as? String)?.let { key to it }
                }.toMap(),
                presentation = presentation, gradientClock = clock,
                design = look["design"] as? String ?: "classic",
                effects = TGEffects.from(look["effects"]),
                bubbles = look["bubbles"] as? Boolean ?: false,
                paints = paints, accentPaint = paint("accent"), incomingPaint = incoming, outgoingPaint = outgoing,
                bubbleIn = incoming?.start ?: (look["bubble_in"] as? String)?.takeIf { it.length == 7 }?.let(::hex),
                bubbleOut = outgoing?.start ?: (look["bubble_out"] as? String)?.takeIf { it.length == 7 }?.let(::hex),
                translucent = lookup(look["native"], "material") == "translucent",
                closePicker = lookup(look["native"], "close_picker") as? Boolean ?: true,
                folderTags = lookup(look["native"], "folder_tags") as? Boolean ?: false,
                tabBar = lookup(look["native"], "tab_bar") as? Boolean ?: true,
                transparent = lookup(look["native"], "transparent") as? Boolean ?: false,
                haptics = lookup(look["native"], "haptics") as? Boolean ?: true,
                motion = lookup(look["native"], "motion") as? String ?: "normal",
                floatingButton = lookup(look["native"], "floating_button") as? Boolean ?: true,
            )
        }

        fun hex(value: String): Color {
            val number = value.trimStart('#').toLongOrNull(16) ?: 0
            return Color(red = ((number shr 16) and 0xFF).toInt(), green = ((number shr 8) and 0xFF).toInt(),
                blue = (number and 0xFF).toInt())
        }

        fun luminance(value: String): Double {
            val number = value.trimStart('#').toLongOrNull(16) ?: 0
            return (0.2126 * ((number shr 16) and 0xFF) + 0.7152 * ((number shr 8) and 0xFF) + 0.0722 * (number and 0xFF)) / 255
        }
    }
}

/**
 * Personalization › Effects, as web/app.js applySettings turns them into CSS: sizes in px (zero is
 * off) and colours (null follows the theme: the background for text, the line for controls).
 */
@Immutable
data class TGEffects(
    val bold: Boolean = false, val italic: Boolean = false, val strike: Boolean = false, val uppercase: Boolean = false,
    val underline: Float = 0f, val textShadow: Float = 0f, val textBorder: Float = 0f,
    val buttonBorder: Float = 0f, val buttonShadow: Float = 0f, val menuBorder: Float = 0f, val menuShadow: Float = 0f,
    val underlineColor: Color? = null, val textShadowColor: Color? = null, val textBorderColor: Color? = null,
    val buttonBorderColor: Color? = null, val buttonShadowColor: Color? = null,
    val menuBorderColor: Color? = null, val menuShadowColor: Color? = null,
) {
    companion object {
        fun from(source: Any?): TGEffects {
            fun size(key: String) = (lookup(source, key) as? Number)?.toFloat() ?: 0f
            fun flag(key: String) = lookup(source, key) as? Boolean ?: false
            fun color(key: String) = (lookup(source, key + "_color") as? String)?.takeIf { it.length == 7 }?.let(TGTheme::hex)
            return TGEffects(
                bold = flag("text_bold"), italic = flag("text_italic"), strike = flag("text_strike"), uppercase = flag("text_uppercase"),
                underline = size("text_underline"), textShadow = size("text_shadow"), textBorder = size("text_border"),
                buttonBorder = size("button_border"), buttonShadow = size("button_shadow"),
                menuBorder = size("menu_border"), menuShadow = size("menu_shadow"),
                underlineColor = color("text_underline"), textShadowColor = color("text_shadow"), textBorderColor = color("text_border"),
                buttonBorderColor = color("button_border"), buttonShadowColor = color("button_shadow"),
                menuBorderColor = color("menu_border"), menuShadowColor = color("menu_shadow"),
            )
        }
    }
}

/**
 * «Message text» effects over a message's style: bold, italic, strikethrough, shadow and outline.
 * The underline, with its thickness and colour, is drawn by [TGMessageText].
 */
fun TGTheme.messageStyle(base: TextStyle): TextStyle {
    val decorations = listOfNotNull(
        androidx.compose.ui.text.style.TextDecoration.LineThrough.takeIf { effects.strike },
    )
    val shadow = when {
        effects.textShadow > 0 -> androidx.compose.ui.graphics.Shadow(effects.textShadowColor ?: background,
            androidx.compose.ui.geometry.Offset(1f, 1f), effects.textShadow)
        effects.textBorder > 0 -> androidx.compose.ui.graphics.Shadow(effects.textBorderColor ?: background,
            androidx.compose.ui.geometry.Offset.Zero, effects.textBorder)
        else -> null
    }
    return base.copy(
        fontWeight = if (effects.bold) FontWeight.Bold else base.fontWeight,
        fontStyle = if (effects.italic) FontStyle.Italic else base.fontStyle,
        textDecoration = if (decorations.isEmpty()) base.textDecoration
            else androidx.compose.ui.text.style.TextDecoration.combine(decorations),
        shadow = shadow ?: base.shadow,
    )
}

/** A message's words in capitals with the «Capitals» effect. */
fun TGTheme.messageText(text: String): String = if (effects.uppercase) text.uppercase() else text

/**
 * A message's text with every «Message text» effect. The «Underline» is drawn under each line as the
 * web's text-decoration does: `effects.underline` px thick (dp here), in its colour or the text's.
 */
@Composable
fun TGMessageText(theme: TGTheme, text: String, style: TextStyle, modifier: Modifier = Modifier) =
    TGEffectText(theme, androidx.compose.ui.text.AnnotatedString(theme.messageText(text)), style, modifier)

/** Phase 3i: [text] (with its formatting, already in capitals when the effect asks) with the other «Message
 *  text» effects; at most [maxLines] lines (a collapsed quote). */
@Composable
fun TGEffectText(theme: TGTheme, text: androidx.compose.ui.text.AnnotatedString, style: TextStyle, modifier: Modifier = Modifier,
                 maxLines: Int = Int.MAX_VALUE,
                 inlineContent: Map<String, androidx.compose.foundation.text.InlineTextContent> = emptyMap()) {
    val styled = theme.messageStyle(style)
    val thickness = theme.effects.underline
    val overflow = if (maxLines == Int.MAX_VALUE) androidx.compose.ui.text.style.TextOverflow.Clip
        else androidx.compose.ui.text.style.TextOverflow.Ellipsis
    if (thickness <= 0) {
        androidx.compose.material3.Text(text, style = styled, modifier = modifier, maxLines = maxLines, inlineContent = inlineContent, overflow = overflow)
        return
    }
    val colour = theme.effects.underlineColor ?: styled.color.takeIf { it != Color.Unspecified } ?: theme.text
    var layout by androidx.compose.runtime.remember { androidx.compose.runtime.mutableStateOf<androidx.compose.ui.text.TextLayoutResult?>(null) }
    androidx.compose.material3.Text(text, style = styled, onTextLayout = { layout = it }, maxLines = maxLines, inlineContent = inlineContent, overflow = overflow,
        modifier = modifier.drawBehind {
            val result = layout ?: return@drawBehind
            val stroke = thickness.dp.toPx()
            for (line in 0 until result.lineCount) {
                val left = result.getLineLeft(line)
                val right = result.getLineRight(line)
                if (right <= left) continue
                val y = result.getLineBaseline(line) + 1.dp.toPx() + stroke / 2
                val from = androidx.compose.ui.geometry.Offset(left, y)
                val to = androidx.compose.ui.geometry.Offset(right, y)
                val brush = theme.brush("e:text_underline_color")
                if (brush != null) drawLine(brush.tgFrame(), from, to, strokeWidth = stroke)
                else drawLine(colour, from, to, strokeWidth = stroke)
            }
        })
}

/** Buttons' «Border» and «Shadow» effects around `shape`. */
fun Modifier.tgButtonEffects(theme: TGTheme, shape: androidx.compose.ui.graphics.Shape): Modifier {
    val effects = theme.effects
    var result = this
    if (effects.buttonShadow > 0) {
        val color = effects.buttonShadowColor ?: theme.line
        result = result.shadow((effects.buttonShadow / 2).dp, shape, clip = false, ambientColor = color, spotColor = color)
    }
    if (effects.buttonBorder > 0) {
        val stroke = theme.brush("e:button_border_color") ?: androidx.compose.ui.graphics.SolidColor(effects.buttonBorderColor ?: theme.line)
        result = result.tgBorder(effects.buttonBorder.dp, stroke, shape)
    }
    return result
}

/** Panels' («Panels and controls») «Border» and «Shadow» effects around `shape`: sheets, menus, fields. */
fun Modifier.tgPanelEffects(theme: TGTheme, shape: androidx.compose.ui.graphics.Shape): Modifier {
    val effects = theme.effects
    var result = this
    if (effects.menuShadow > 0) {
        val color = effects.menuShadowColor ?: theme.line
        result = result.shadow((effects.menuShadow / 2).dp, shape, clip = false, ambientColor = color, spotColor = color)
    }
    if (effects.menuBorder > 0) {
        val stroke = theme.brush("e:menu_border_color") ?: androidx.compose.ui.graphics.SolidColor(effects.menuBorderColor ?: theme.line)
        result = result.tgBorder(effects.menuBorder.dp, stroke, shape)
    }
    return result
}

internal fun Modifier.tgHeading(): Modifier = semantics { heading() }

/** Allow labels to wrap fully with large system fonts, keeping the compact layout at normal sizes. */
@Composable
internal fun tgReadableLines(normal: Int = 1): Int =
    if (androidx.compose.ui.platform.LocalDensity.current.fontScale >= 1.3f) Int.MAX_VALUE else normal

private val providedTheme = staticCompositionLocalOf { TGTheme() }

/** Compose clocks scale springs automatically. Also stop manual animation loops at system scale zero. */
object LocalTGTheme {
    val current: TGTheme @Composable get() = providedTheme.current

    /** A nested conversation inherits the root's live animation setting and its existing observer. */
    internal fun chat(theme: TGTheme) = providedTheme provides theme

    @Composable
    infix fun provides(theme: TGTheme): androidx.compose.runtime.ProvidedValue<TGTheme> {
        val resolver = androidx.compose.ui.platform.LocalContext.current.contentResolver
        val scale = android.provider.Settings.Global.ANIMATOR_DURATION_SCALE
        fun disabled() = android.provider.Settings.Global.getFloat(resolver, scale, 1f) == 0f
        val reduced = androidx.compose.runtime.remember(resolver) { androidx.compose.runtime.mutableStateOf(disabled()) }
        androidx.compose.runtime.DisposableEffect(resolver) {
            val observer = object : android.database.ContentObserver(android.os.Handler(android.os.Looper.getMainLooper())) {
                override fun onChange(selfChange: Boolean) { reduced.value = disabled() }
            }
            resolver.registerContentObserver(android.provider.Settings.Global.getUriFor(scale), false, observer)
            reduced.value = disabled()
            onDispose { resolver.unregisterContentObserver(observer) }
        }
        theme.gradientClock.Bind(theme.reduceMotion || reduced.value)
        return providedTheme provides if (reduced.value) theme.copy(reduceMotion = true) else theme
    }
}

internal fun TGTheme.peer(value: TGPeerStyle): TGPeerStyle = if (presentation.peerColors) value else TGPeerStyle()
