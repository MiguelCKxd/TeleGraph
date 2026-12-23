// 4.0 phase 3l: each chat's background behind its messages (wallpapers.js paintChatWallpaper), «Fondo del
// chat» with its editor (openWallpaperMenu, editWallpaper) and a message's words while its chat is translated
// automatically (app.js messageText: «Traducción · Mostrar original»), in «Clásico» and «Moderno».
// TGWallpapers.kt and TGConversation.kt do the work.
package org.tgas.nativeui

import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Brush
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import android.content.Context
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.State
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.graphics.TileMode
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.dp
import androidx.core.graphics.PathParser
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.findViewTreeLifecycleOwner
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

// ---- a message's words while the chat is translated

/** What the open chat's translation shows (only what a message needs: the rows change only when it does). */
internal data class TGTranslationLook(
    val translate: String? = null,
    val translated: Map<Long, TGTranslation> = emptyMap(),
    val originals: Set<Long> = emptySet(),
)

internal val LocalTGTranslation = compositionLocalOf { TGTranslationLook() }

/** The open chat's translation for the messages under it. */
@Composable
internal fun TGTranslationProvider(store: TGStore, content: @Composable () -> Unit) {
    val conversation by store.conversation.state.collectAsState()
    val look = remember(conversation.translate, conversation.translated, conversation.originals) {
        TGTranslationLook(conversation.translate, conversation.translated, conversation.originals)
    }
    CompositionLocalProvider(LocalTGTranslation provides look, content = content)
}

/**
 * What [message] says, with its formatting: translated when its chat is (app.js messageText), then a line that
 * turns it back to its own words («Traducción · Mostrar original») and again («Traducción»).
 */
@Composable
internal fun TGMessageBody(store: TGStore, message: TGMessage, style: TextStyle, linkColor: Color?, quiet: Color,
                           quoteStyle: TGPeerStyle) {
    val theme = LocalTGTheme.current
    val look = LocalTGTranslation.current
    val translation = if (look.translate == null || message.service) null
        else look.translated[message.id]?.takeIf { it.text.isNotBlank() }
    if (translation == null) {
        TGRichText(theme, message.body, message.formats, style, linkColor = linkColor, store = store, emoji = message.emoji, quoteStyle = quoteStyle, sourceMessage = message)
        return
    }
    val original = message.id in look.originals
    Column(horizontalAlignment = theme.presentation.messageAlign.horizontal) {
        if (original) TGRichText(theme, message.body, message.formats, style, linkColor = linkColor, store = store, emoji = message.emoji, quoteStyle = quoteStyle, sourceMessage = message)
        else TGRichText(theme, translation.text, translation.formats, style, linkColor = linkColor, store = store, quoteStyle = quoteStyle)
        Text(if (original) store.t("Translation") else store.t("Translation") + " · " + store.t("Show original"),
            style = theme.small(0.78f, quiet),
            modifier = Modifier.padding(top = 2.dp).clickable(role = Role.Button) { store.conversation.toggleOriginal(message.id) })
    }
}

// ---- the background behind a chat's messages

/** Accents are also used for links and ticks, provided they stand out over the bubble. */
private fun TGTheme.withPalette(palette: TGChatPalette, height: Float): TGTheme {
    fun local(colors: List<String>): TGTheme.LocalGradient? {
        if (colors.isEmpty()) return null
        val stops = colors.map(TGTheme::hex)
        return TGTheme.LocalGradient(stops.first(), stops.last(), TGTheme.gradientInk(stops), stops)
    }
    val incomingLayer = incomingPaint ?: local(palette.incomingColors)
    val controls = accentPaint ?: local(palette.accentColors)
    val accent = controls?.start ?: palette.accent?.let(TGTheme::hex)
    val incoming = incomingLayer?.start ?: palette.incoming?.let(TGTheme::hex) ?: bubbleIn
    val outgoing = palette.outgoing.map(TGTheme::hex)
    val ink = outgoing.takeIf { it.isNotEmpty() }?.let(TGTheme::gradientInk)
    val animated = palette.animated && !reduceMotion && outgoing.size > 1
    val outbox = palette.outbox?.let(TGTheme::hex) ?: accent
    return copy(strong = accent ?: strong, accentPaint = controls, incomingPaint = incomingLayer,
        presentation = if (accent != null) presentation.copy(controlColor = accent) else presentation,
        bubbleIn = incomingPaint?.start ?: incoming, bubbleOut = outgoingPaint?.start ?: outgoing.firstOrNull() ?: bubbleOut,
        chatColors = TGTheme.ChatColors(
            accent = incomingLayer?.ink?.takeIf { bubbles } ?: if (bubbles && incoming != null && accent != null && !accent.readableOver(incoming))
                TGTheme.gradientInk(listOf(incoming)) else accent,
            outbox = outgoingPaint?.ink?.takeIf { bubbles } ?: outbox?.takeIf { !bubbles || outgoing.all { fill -> it.readableOver(fill) } } ?: ink,
            gradient = when {
                animated -> Brush.verticalGradient(outgoing, endY = height, tileMode = TileMode.Mirror)
                outgoing.size > 1 -> Brush.verticalGradient(outgoing)
                else -> null
            }, animated = animated, outgoingInk = ink))
}

/** Resolve the paint only for this view. Switching source must not touch the user's stored colours. */
internal fun TGTheme.chatPalette(palette: TGChatPalette?, mode: TGIncomingMode?, height: Float): TGTheme {
    val result = if (palette == null) this else withPalette(palette, height)
    if (mode == null || mode == TGIncomingMode.TELEGRAPH) return result
    val manual = incomingPaint != null || bubbleIn != null || palette?.incomingCustom == true
    if (!mode.official(manual)) {
        // A theme's default must not hide a solid colour manually chosen in Appearance.
        if (palette?.incomingCustom != true && bubbleIn != null && incomingPaint == null) {
            // The late palette's accent was checked against its own fill. Check the actual manual fill.
            val ink = result.strong.takeIf { it.readableOver(bubbleIn) } ?: TGTheme.gradientInk(listOf(bubbleIn))
            return result.copy(bubbleIn = bubbleIn, incomingPaint = null, chatColors = result.chatColors?.copy(accent = ink))
        }
        return result
    }
    val official = palette?.incomingTelegram?.let(TGTheme::hex) ?: Color(0xff1d1d1d)
    val accent = palette?.accent?.let(TGTheme::hex) ?: result.strong
    val ink = accent.takeIf { it.readableOver(official) } ?: TGTheme.gradientInk(listOf(official))
    return result.copy(bubbleIn = official, incomingPaint = null, chatColors = result.chatColors?.copy(accent = ink))
}

@Composable
internal fun TGChatThemeProvider(store: TGStore, peer: Long, content: @Composable () -> Unit) {
    val base = LocalTGTheme.current
    val wallpapers by store.wallpapers.state.collectAsState()
    val palette = wallpapers.look.palette(peer, base.dark)
    val height = with(LocalDensity.current) { LocalConfiguration.current.screenHeightDp.dp.toPx().coerceAtLeast(1f) }
    val owner by store.rememberShell { if (it.locked) null else it.account }
    val options = wallpapers.look.incoming
    val adapt = owner != null && base.bubbles && options.requested(peer.toString(), palette?.id)
    val mode = if (adapt && base.dark) options.sourceFor(peer.toString(), palette?.id) else null
    val theme = remember(base, palette, height, mode) { base.chatPalette(palette, mode, height) }
    val layer = if (adapt && theme.dark)
        remember(owner, peer, theme.background) { TGIncomingLayer(theme.background) } else null
    // Keep the content at the same slot while the theme loads, so the list and the draft are never recreated.
    CompositionLocalProvider(LocalTGTheme.chat(theme), LocalTGIncoming provides layer,
        LocalTGOpaqueIncoming provides (adapt && !theme.dark), content = content)
}

@Composable
internal fun Modifier.tgChatBubble(theme: TGTheme, outgoing: Boolean, color: Color): Modifier {
    if (theme.bubbles && color != Color.Transparent) {
        if (!outgoing) LocalTGIncoming.current?.let { return tgIncomingBubble(it, theme.adaptiveFill, theme.incomingPaint?.brush) }
        theme.bubblePaint(outgoing)?.let { return tgBrush(it.brush) }
        if (!outgoing && LocalTGOpaqueIncoming.current) return background(color.copy(alpha = 1f))
    }
    val paint = theme.chatColors
    val gradient = paint?.gradient
    if (!outgoing || !theme.bubbles || gradient == null) return if (color == Color.Transparent) this else background(color)
    if (!paint.animated) return background(gradient)
    // Sample one screen-height gradient as each outgoing bubble scrolls through it. The position is read
    // only in the drawing pass, never during composition. There is no timer and no scroll interceptor.
    var top by remember { mutableFloatStateOf(0f) }
    return onGloballyPositioned { top = it.positionInRoot().y }.drawBehind {
        val offset = top
        translate(top = -offset) { drawRect(gradient, topLeft = Offset(0f, offset), size = size) }
    }
}

internal fun Modifier.tgPalette(colors: List<String>, fallback: Color, alpha: Float = 1f): Modifier = when (colors.size) {
    0 -> background(fallback.copy(alpha = fallback.alpha * alpha))
    1 -> background(TGTheme.hex(colors.first()).copy(alpha = alpha))
    else -> background(Brush.linearGradient(colors.map(TGTheme::hex)), alpha = alpha)
}

/** The picture of a chat tool in «Moderno». */
internal fun TGChatTool.icon(): ImageVector = when (symbol) {
    "window" -> TGModernIcons.Chat
    "lock" -> Icons.Filled.Lock
    "background" -> TGModernIcons.Photos
    "translate" -> TGModernIcons.Translate
    "bell" -> Icons.Filled.Notifications
    "phone" -> TGModernIcons.Call
    "video" -> TGModernIcons.Videocam
    "conference" -> TGModernIcons.Group
    "group_call" -> TGModernIcons.Waveform
    else -> Icons.Filled.Share
}

internal fun TGStore.wallpaperUrl(file: String, preview: Boolean = false): String =
    client.resource("/chat-wallpaper", mapOf("account" to (state.value.account ?: ""), "name" to file, "preview" to if (preview) "1" else "0"))

/**
 * What [peer]'s screen shows behind its messages (wallpapers.js paintChatWallpaper): its background, or the
 * interface's picture. Telegram can also supply a new shared theme.
 */
@Composable
internal fun TGChatBackdropView(store: TGStore, peer: Long, preview: Boolean = false) {
    val wallpapers by store.wallpapers.state.collectAsState()
    val shell by store.state.collectAsState()
    val theme = LocalTGTheme.current
    val look = wallpapers.look
    val followed = if (store.wallpapers.follows(look, peer.toString())) look.themes[peer.toString()] else null
    val layer = LocalTGIncoming.current
    if (!preview) LaunchedEffect(peer, followed, look.choices, look.follow, look.legacy, shell.connection, shell.account) {
        store.wallpapers.refresh(peer)
    }
    when (val backdrop = remember(look, wallpapers.remote, peer, shell.connection, shell.account, theme.dark) {
        store.wallpapers.backdrop(peer, wallpapers, theme.dark)
    }) {
        TGChatBackdrop.Interface, is TGChatBackdrop.Picture -> {
            val name = (backdrop as? TGChatBackdrop.Picture)?.name ?: theme.picture
            if (layer == null) TGBackdrop(store, name)
            else {
                val url = name.takeIf { it.isNotEmpty() }?.let { store.client.resource("/background", mapOf("name" to it)) }
                Box(Modifier.fillMaxSize().tgIncomingBackdrop(layer, url, veil = theme.dim.coerceIn(0, 100) / 100f)) {
                    TGBackdrop(store, name)
                }
            }
        }
        // 5.1: keyed by the file too, a new background threw away the state that keeps the old picture until the
        // new one is ready, so the chat flashed to a flat colour on a theme switch or «Apply».
        is TGChatBackdrop.Wallpaper -> key(shell.account, peer) {
            TGWallpaperPicture(store.wallpaperUrl(backdrop.file), backdrop.vector, backdrop.motion && !preview,
                Modifier.fillMaxSize().tgPalette(backdrop.colors, theme.background), layer)
        }
    }
}

/** A chat background: a picture filling the place, or Telegram's drawing of a pattern (the SVG the core makes
 *  of it, drawn here: TGPattern). [motion] moves it a little as the phone tilts (wallpapers.js: 115 %). */
@Composable
internal fun TGWallpaperPicture(url: String, vector: Boolean, motion: Boolean, modifier: Modifier,
                                incoming: TGIncomingLayer? = null) {
    val theme = LocalTGTheme.current
    val tilt = if (motion && !theme.reduceMotion) rememberTilt() else null
    val moving = if (tilt == null) Modifier else Modifier.graphicsLayer {
        scaleX = 1.15f
        scaleY = 1.15f
        val position = tilt.value
        translationX = position.x * size.width * 0.07f
        translationY = position.y * size.height * 0.07f
    }
    Box(modifier.clipToBounds().tgIncomingBackdrop(incoming, url, stretch = vector, tilt = tilt)) {
        if (vector) {
            // The state outlives a change of [url]: the last drawing stays until the new one is ready.
            val drawing by produceState(patternCache.get(url), url) {
                value = patternCache.get(url) ?: fetchPattern(url)?.also { patternCache.put(url, it) } ?: value
            }
            drawing?.let { TGPatternCanvas(it, Modifier.fillMaxSize().then(moving)) }
        } else {
            val image by produceState(wallpaperCache.get(url), url) {
                value = wallpaperCache.get(url) ?: fetchImage(url)?.also { wallpaperCache.put(url, it) } ?: value
            }
            image?.let { Image(it, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize().then(moving)) }
        }
    }
}

private val wallpaperCache = android.util.LruCache<String, androidx.compose.ui.graphics.ImageBitmap>(3)
private val patternCache = android.util.LruCache<String, TGPatternDrawing>(3)

/** A neutral mask supplied once by the core. Live changes to colour and intensity need no new download. */
@Composable
internal fun TGThemePattern(store: TGStore, pattern: String, intensity: Int, colors: List<Color>, rotation: Int) {
    val file by produceState<String?>(null, pattern) { value = store.wallpapers.themeMask(pattern) }
    val name = file ?: return
    val url = store.wallpaperUrl(name, preview = true)
    val opacity = kotlin.math.abs(intensity) / 100f
    if (name.endsWith(".svg")) {
        val drawing by produceState(patternCache.get(url), url) {
            value = patternCache.get(url) ?: fetchPattern(url)?.also { patternCache.put(url, it) }
        }
        drawing?.let { TGPatternCanvas(it, Modifier.fillMaxSize(), intensity, colors, rotation) }
    } else {
        val image by produceState(wallpaperCache.get(url), url) {
            value = wallpaperCache.get(url) ?: fetchImage(url)?.also { wallpaperCache.put(url, it) }
        }
        val brightness = remember(colors) { tgBrightness(colors) }
        val filter = remember(intensity, brightness) {
            val c = if (intensity >= 0 && brightness <= 0.3f) 255f else 0f
            // A neutral preview mask is black on white. Inverted silhouettes uncover the live gradient below.
            val k = if (intensity < 0) opacity else -opacity
            val offset = if (intensity < 0) 1f - opacity else opacity
            ColorFilter.colorMatrix(ColorMatrix(floatArrayOf(0f, 0f, 0f, 0f, c, 0f, 0f, 0f, 0f, c,
                0f, 0f, 0f, 0f, c, k, 0f, 0f, 0f, offset * 255f)))
        }
        val soft = intensity >= 0 && brightness > .01f
        val field = rememberPatternField(colors, soft && android.os.Build.VERSION.SDK_INT < 29, brightness <= .3f)
        val paint = remember(colors, field, rotation, soft) { patternPaint(colors, field?.base) }
        val legacy = remember(colors, field, rotation, soft) {
            if (soft && android.os.Build.VERSION.SDK_INT < 29) legacyPaint(colors, field?.soft, brightness <= .3f)
            else null
        }
        val blend = remember(soft) {
            if (soft && android.os.Build.VERSION.SDK_INT >= 29) android.graphics.Paint().apply {
                blendMode = android.graphics.BlendMode.SOFT_LIGHT
            } else null
        }
        val mask = Modifier.drawWithContent {
            val canvas = drawContext.canvas.nativeCanvas
            val bitmap = image ?: return@drawWithContent
            val scale = maxOf(size.width / bitmap.width, size.height / bitmap.height)
            val width = bitmap.width * scale
            val height = bitmap.height * scale
            val x = (size.width - width) / 2f
            val y = (size.height - height) / 2f
            paint.alignGradient(x, y, width, height, rotation.toFloat())
            canvas.drawRect(0f, 0f, size.width, size.height, paint)
            if (legacy == null && blend == null) {
                drawContent()
            } else {
                val layer = canvas.saveLayer(0f, 0f, size.width, size.height, blend)
                drawContent()
                legacy?.let {
                    it.alignGradient(x, y, width, height, rotation.toFloat())
                    canvas.drawRect(0f, 0f, size.width, size.height, it)
                }
                canvas.restoreToCount(layer)
            }
        }
        image?.let { Image(it, null, Modifier.fillMaxSize().then(mask), contentScale = ContentScale.Crop, colorFilter = filter) }
    }
}

/** Prepare SVG geometry once on the decoder dispatcher, including every path's transform. */
private class TGPatternDrawing(val pattern: TGPattern, val paths: List<TGPatternPath>)
private class TGPatternPath(val path: android.graphics.Path, val shape: TGPatternShape) {
    val transform = android.graphics.Matrix().apply {
        val m = shape.matrix
        setValues(floatArrayOf(m[0], m[2], m[4], m[1], m[3], m[5], 0f, 0f, 1f))
    }
}

/** The pattern's SVG from the core, read and made into paths away from the screen (null: it could not be). */
private suspend fun fetchPattern(url: String): TGPatternDrawing? = withContext(Dispatchers.IO) {
    runCatching {
        val data = (java.net.URI(url).toURL().openConnection() as java.net.HttpURLConnection).run {
            connectTimeout = 5_000
            readTimeout = 15_000
            try {
                // At most the limit and one byte more (which TGPattern then refuses); readNBytes needs Android 13.
                if (responseCode == 200) inputStream.use { stream ->
                    val out = java.io.ByteArrayOutputStream()
                    val buffer = ByteArray(64 * 1024)
                    while (out.size() <= TG_PATTERN_LIMIT) {
                        val read = stream.read(buffer, 0, minOf(buffer.size, TG_PATTERN_LIMIT + 1 - out.size()))
                        if (read < 0) break
                        out.write(buffer, 0, read)
                    }
                    out.toByteArray()
                } else null
            } finally {
                disconnect()
            }
        } ?: return@runCatching null
        val pattern = TGPattern.parse(data) ?: return@runCatching null
        TGPatternDrawing(pattern, pattern.shapes.mapNotNull { shape ->
            runCatching { PathParser.createPathFromPathData(shape.path) }.getOrNull()?.let { path ->
                if (shape.evenOdd) path.fillType = android.graphics.Path.FillType.EVEN_ODD
                TGPatternPath(path, shape)
            }
        })
    }.getOrNull()
}

internal fun tgPatternSign(intensity: Int, colored: Boolean): Int =
    if (colored) -kotlin.math.abs(intensity).let { if (it == 0) 50 else it } else kotlin.math.abs(intensity)

private fun tgBrightness(colors: List<Color>): Float {
    if (colors.isEmpty()) return 0f
    return maxOf(colors.sumOf { it.red.toDouble() }, colors.sumOf { it.green.toDouble() },
        colors.sumOf { it.blue.toDouble() }).toFloat() / colors.size
}

// Before API 29 the same source-in mask is applied to a gradient with the soft-light curve baked in.
private fun tgSoftLight(color: Color, white: Boolean): Color {
    fun channel(c: Float) = if (!white) c * c else if (c <= .25f) ((16 * c - 12) * c + 4) * c else kotlin.math.sqrt(c)
    return Color(channel(color.red), channel(color.green), channel(color.blue))
}

private class TGPatternField(val base: android.graphics.Bitmap, val soft: android.graphics.Bitmap?)

@Composable
private fun rememberPatternField(colors: List<Color>, legacy: Boolean, white: Boolean): TGPatternField? {
    if (colors.size !in 3..4) return null
    val field by produceState<TGPatternField?>(null, colors, legacy, white) {
        value = withContext(Dispatchers.Default) {
            val pixels = tgPatternField(colors.map(Color::toArgb).toIntArray())
            fun bitmap() = android.graphics.Bitmap.createBitmap(pixels, 64, 64, android.graphics.Bitmap.Config.ARGB_8888)
            val base = bitmap()
            val soft = if (legacy) {
                for (i in pixels.indices) pixels[i] = tgSoftLight(Color(pixels[i]), white).toArgb()
                bitmap()
            } else null
            TGPatternField(base, soft)
        }
    }
    return field
}

private fun patternPaint(colors: List<Color>, field: android.graphics.Bitmap?) =
    android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG).apply {
        val clamp = android.graphics.Shader.TileMode.CLAMP
        if (field != null) shader = android.graphics.BitmapShader(field, clamp, clamp)
        else if (colors.size < 2) color = colors.firstOrNull()?.toArgb() ?: android.graphics.Color.BLACK
        else shader = android.graphics.LinearGradient(0f, 0f, 0f, 1f, colors.map(Color::toArgb).toIntArray(), null, clamp)
    }

private fun android.graphics.Paint.alignGradient(x: Float, y: Float, width: Float, height: Float, angle: Float) {
    val fill = shader ?: return
    fill.setLocalMatrix(android.graphics.Matrix().apply {
        if (fill is android.graphics.BitmapShader) setScale(1f / 64f, 1f / 64f)
        else setRotate(angle, 0.5f, 0.5f)
        postScale(width, height)
        postTranslate(x, y)
    })
}

private fun legacyPaint(colors: List<Color>, field: android.graphics.Bitmap?, white: Boolean): android.graphics.Paint {
    val palette = if (field != null || colors.size < 2) colors.map { tgSoftLight(it, white) }
    else (0..colors.lastIndex * 32).map { i ->
        val a = colors[i / 32]
        val b = colors[minOf(i / 32 + 1, colors.lastIndex)]
        val t = (i % 32) / 32f
        tgSoftLight(Color(a.red + (b.red - a.red) * t, a.green + (b.green - a.green) * t, a.blue + (b.blue - a.blue) * t), white)
    }
    return patternPaint(palette, field).apply {
        xfermode = android.graphics.PorterDuffXfermode(android.graphics.PorterDuff.Mode.SRC_IN)
    }
}

@Composable
private fun TGPatternCanvas(drawing: TGPatternDrawing, modifier: Modifier, maskIntensity: Int? = null,
                            preview: List<Color>? = null, rotation: Int? = null) {
    val pattern = drawing.pattern
    val (left, top, width, height) = pattern.viewBox
    val palette = remember(pattern, preview) {
        preview?.takeIf { it.isNotEmpty() } ?: pattern.colors.map { Color((0xFF000000 or it).toInt()) }
    }
    val custom = remember(pattern, maskIntensity) {
        if (maskIntensity == null) pattern.patternColors.map { Color((0xFF000000 or it).toInt()) } else emptyList()
    }
    val inverted = custom.isEmpty() && (maskIntensity?.let { it < 0 } ?: pattern.white)
    val opacity = maskIntensity?.let { kotlin.math.abs(it) / 100f } ?: pattern.opacity
    val brightness = remember(palette) { tgBrightness(palette) }
    val white = brightness <= 0.3f
    val soft = custom.isEmpty() && !inverted && brightness > .01f
    val angle = rotation?.toFloat() ?: pattern.rotation
    val fallback = soft && android.os.Build.VERSION.SDK_INT < 29
    val field = rememberPatternField(palette, fallback, white)
    // Tint the union of paths once, in canvas coordinates, even if individual paths use transforms.
    val customField = rememberPatternField(custom, false, false)
    val colorMask = remember(pattern, custom, customField, angle) {
        if (custom.isEmpty()) null else patternPaint(custom, customField?.base).apply {
            alignGradient(left, top, width, height, angle)
            xfermode = android.graphics.PorterDuffXfermode(android.graphics.PorterDuff.Mode.SRC_IN)
        }
    }
    val back = remember(pattern, palette, angle, field) {
        patternPaint(palette, field?.base).apply { alignGradient(left, top, width, height, angle) }
    }
    val legacy = remember(pattern, palette, angle, field, fallback) {
        if (fallback) legacyPaint(palette, field?.soft, white).apply {
            alignGradient(left, top, width, height, angle)
        } else null
    }
    val layer = remember(opacity, inverted, soft) {
        android.graphics.Paint().apply {
            alpha = (opacity * 255).toInt().coerceIn(0, 255)
            if (inverted) xfermode = android.graphics.PorterDuffXfermode(android.graphics.PorterDuff.Mode.DST_OUT)
            else if (soft && android.os.Build.VERSION.SDK_INT >= 29) blendMode = android.graphics.BlendMode.SOFT_LIGHT
        }
    }
    val ink = if (white) android.graphics.Color.WHITE else android.graphics.Color.BLACK
    val fill = remember(ink) { android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply { color = ink } }
    val strokes = remember(pattern, ink) { HashMap<TGPatternShape, android.graphics.Paint>() }
    Canvas(modifier) {
        val scale = maxOf(size.width / width, size.height / height)
        drawIntoCanvas { canvas ->
            val native = canvas.nativeCanvas
            native.save()
            native.translate((size.width - width * scale) / 2f, (size.height - height * scale) / 2f)
            native.scale(scale, scale)
            native.translate(-left, -top)
            native.drawRect(left, top, left + width, top + height, back)
            // Work on the whole silhouette at once. Crossings must not get a second dose of ink.
            if (layer.alpha == 0) {
                native.restore()
                return@drawIntoCanvas
            }
            if (inverted) {
                native.saveLayer(left, top, left + width, top + height, null)
                native.drawColor(android.graphics.Color.BLACK)
            }
            native.saveLayer(left, top, left + width, top + height, layer)
            drawing.paths.forEach { part ->
                val path = part.path
                val shape = part.shape
                native.save()
                native.concat(part.transform)
                if (shape.fill) native.drawPath(path, fill)
                if (shape.stroke) native.drawPath(path, strokes.getOrPut(shape) {
                    android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
                        color = ink
                        style = android.graphics.Paint.Style.STROKE
                        strokeWidth = shape.strokeWidth
                        strokeMiter = shape.miter
                        strokeCap = when (shape.cap) {
                            "round" -> android.graphics.Paint.Cap.ROUND
                            "square" -> android.graphics.Paint.Cap.SQUARE
                            else -> android.graphics.Paint.Cap.BUTT
                        }
                        strokeJoin = when (shape.join) {
                            "round" -> android.graphics.Paint.Join.ROUND
                            "bevel" -> android.graphics.Paint.Join.BEVEL
                            else -> android.graphics.Paint.Join.MITER
                        }
                    }
                })
                native.restore()
            }
            if (colorMask != null) native.drawRect(left, top, left + width, top + height, colorMask)
            if (legacy != null) native.drawRect(left, top, left + width, top + height, legacy)
            native.restore()
            if (inverted) native.restore()
            native.restore()
        }
    }
}

/** Read tilt in the wallpaper layer, never recompose its subtree from sensor events.
 * Pause the sensor when another chat covers this one or the activity goes into the background. */
@Composable
private fun rememberTilt(): State<Offset>? {
    val context = LocalContext.current
    val owner = LocalView.current.findViewTreeLifecycleOwner() ?: return null
    if (!LocalTGChatActive.current) return null
    val sensors = remember(context) { context.getSystemService(Context.SENSOR_SERVICE) as? SensorManager } ?: return null
    val gravity = remember(sensors) {
        sensors.getDefaultSensor(Sensor.TYPE_GRAVITY) ?: sensors.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)
    } ?: return null
    val tilt = remember { mutableStateOf(Offset.Zero) }
    DisposableEffect(owner, gravity) {
        var base = Offset.Unspecified
        val listener = object : SensorEventListener {
            override fun onSensorChanged(event: SensorEvent) {
                val now = Offset(event.values[0], event.values[1])
                if (base == Offset.Unspecified) base = now
                val old = tilt.value
                val x = ((base.x - now.x) / 4f).coerceIn(-1f, 1f)
                val y = ((now.y - base.y) / 4f).coerceIn(-1f, 1f)
                val delta = Offset(x - old.x, y - old.y) * 0.15f
                // Ignore subpixel sensor noise while the phone is resting.
                if (delta.getDistanceSquared() > 0.000001f) tilt.value = old + delta
            }
            override fun onAccuracyChanged(sensor: Sensor?, accuracy: Int) {}
        }
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_RESUME -> {
                    base = Offset.Unspecified
                    sensors.registerListener(listener, gravity, SensorManager.SENSOR_DELAY_UI)
                }
                Lifecycle.Event.ON_PAUSE -> sensors.unregisterListener(listener)
                else -> Unit
            }
        }
        owner.lifecycle.addObserver(observer)
        onDispose {
            owner.lifecycle.removeObserver(observer)
            sensors.unregisterListener(listener)
        }
    }
    return tilt
}

// ---- «Fondo del chat»

/** «Aplicar a»'s words for one choice. */
private fun TGStore.syncLabel(choice: String, chat: TGChat): String = when (choice) {
    "devices" -> if (chat.isAll) t("Save to my Telegram backgrounds") else t("On all my devices (Telegram)")
    "both" -> t("Also for {name}").replace("{name}", chat.name) + " · Telegram Premium"
    else -> t("Only on this device")
}

/** «Fondo del chat»'s sheets over any screen: its choices, «Fondos de Telegram», where to restore and the editor. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGWallpaperHost(store: TGStore, modern: Boolean) {
    val wallpapers by store.wallpapers.state.collectAsState()
    wallpapers.menu?.let { chat ->
        key("menu", chat.id) {
            TGWallpaperChoices(store, modern, chat.name, store.wallpapers.actions(chat).map { action ->
                store.t(action.key) to suspend { store.wallpapers.choose(chat, action) }
            }, chat) { store.wallpapers.dismissMenu() }
        }
    }
    wallpapers.gallery?.let { (chat, records) ->
        key("gallery", chat.id) {
            TGWallpaperGallery(store, modern, records, { record -> store.wallpapers.pick(chat, record) }) {
                store.wallpapers.dismissGallery()
            }
        }
    }
    wallpapers.picker?.let { picker ->
        key("themes", picker.chat.target) { TGChatThemeSheet(store, modern, picker, wallpapers.look.themes[picker.chat.target]) }
    }
    wallpapers.restoring?.let { chat ->
        key("restore", chat.id) {
            // 5.1: «Todos los chats» keeps its background under "all", not under its id 0: «Also in Telegram»
            // restored it only on this device.
            val sync = store.wallpapers.state.value.look.choices[chat.target]?.sync.orEmpty()
            TGWallpaperChoices(store, modern, store.t("Restore default"), listOf(
                store.t("Only on this device") to suspend { store.wallpapers.apply(chat, "reset", "") },
                store.t("Also in Telegram") to suspend { store.wallpapers.apply(chat, "reset", sync) },
            )) { store.wallpapers.dismissRestore() }
        }
    }
    // 5.1: «Apply» emptied the editor before its sheet slid down, so the sheet vanished in one frame. The last one is
    // kept on screen while it hides.
    var hiding by remember { mutableStateOf<TGWallpaperEditor?>(null) }
    (wallpapers.editor ?: hiding)?.let { editor ->
        key("editor", editor.chat.id, editor.source, editor.key, editor.record?.id) {
            TGWallpaperEditorSheet(store, editor, modern) { hiding = it }
        }
    }
}

/** 4.1: «Fondos de Telegram» as Telegram shows them: a grid of small pictures, the light ones and the dark ones. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGWallpaperGallery(store: TGStore, modern: Boolean, records: List<TGGalleryWallpaper>,
                               pick: (TGGalleryWallpaper) -> Unit, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val variants = remember(records) { records.map { it.dark }.toSet() }
    var dark by remember { mutableStateOf(if (theme.dark in variants) theme.dark else !theme.dark) }
    var kind by remember { mutableStateOf(0) }
    val shown = remember(records, dark, kind) {
        records.filter { it.dark == dark && when (kind) {
            1 -> it.pattern
            2 -> !it.pattern && it.hasFile
            3 -> !it.pattern && !it.hasFile
            else -> true
        } }
    }
    val close: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    val choose: (TGGalleryWallpaper) -> Unit = { record -> scope.launch { sheet.hide() }.invokeOnCompletion { pick(record) } }
    val title = store.t("Telegram backgrounds")
    val content: @Composable ColumnScope.() -> Unit = {
        if (variants.size > 1) {
            val sections = listOf(false to "Light", true to "Dark")
            SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 6.dp)) {
                sections.forEachIndexed { index, (value, label) ->
                    SegmentedButton(dark == value, { dark = value; kind = 0 }, SegmentedButtonDefaults.itemShape(index, sections.size),
                        colors = SegmentedButtonDefaults.colors(activeContainerColor = theme.strong.copy(alpha = 0.18f),
                            activeContentColor = theme.strong, inactiveContainerColor = Color.Transparent,
                            inactiveContentColor = theme.text, activeBorderColor = theme.line, inactiveBorderColor = theme.line)) {
                        Text(store.t(label), style = theme.style(TGTextStyle.SUBHEADLINE), maxLines = 1)
                    }
                }
            }
        }
        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("All", "Pattern", "Image", "Color / gradient").forEachIndexed { at, label ->
                if (at == 0 || records.any { it.dark == dark && (if (it.pattern) 1 else if (it.hasFile) 2 else 3) == at }) {
                    TGButton(store.t(label), { kind = at }, primary = kind == at)
                }
            }
        }
        LazyVerticalGrid(GridCells.Fixed(3), Modifier.fillMaxWidth().tgSheetCap(0.7f),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 8.dp, bottom = 24.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(shown, key = { it.id }) { record ->
                Column {
                    TGGalleryTile(store, record, modern) { choose(record) }
                    if (record.name != record.id) Text(record.name, style = theme.small(0.82f, theme.secondary, brush = theme.secondaryBrush),
                        maxLines = 1, overflow = androidx.compose.ui.text.style.TextOverflow.Ellipsis)
                }
            }
        }
    }
    if (modern) TGToolModernSheet(sheet, title, store.t("Cancelar"), close, onGone, content = content)
    else TGSheet(close, sheet, title) {
        content()
        TGButton(store.t("Cancelar"), close)
    }
}

/** One background of the gallery: its colours at once, then the picture the core drew of it. */
@Composable
internal fun TGGalleryTile(store: TGStore, record: TGGalleryWallpaper, modern: Boolean, choose: () -> Unit) {
    val theme = LocalTGTheme.current
    val shape = RoundedCornerShape(if (modern) 10.dp else 2.dp)
    val picture by produceState(store.wallpapers.drawnPreview(record)?.let { mediaCache.get(store.wallpaperUrl(it, preview = true)) }, record.id) {
        if (value != null) return@produceState
        val file = store.wallpapers.preview(record) ?: return@produceState
        val url = store.wallpaperUrl(file, preview = true)
        value = mediaCache.get(url) ?: fetchImage(url)?.also { mediaCache.put(url, it) }
    }
    val colors = record.colors.mapNotNull { runCatching { Color(android.graphics.Color.parseColor(it)) }.getOrNull() }
    val fill = when {
        colors.size > 1 -> Modifier.background(Brush.linearGradient(colors))
        colors.size == 1 -> Modifier.background(colors[0])
        else -> Modifier.background(theme.panel)
    }
    Box(Modifier.fillMaxWidth().aspectRatio(9f / 16f).clip(shape).then(fill).border(1.dp, theme.text.copy(alpha = 0.12f), shape)
        .clickable(role = Role.Button, onClickLabel = record.name) { choose() }
        .semantics { contentDescription = record.name }) {
        picture?.let { Image(it, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize()) }
    }
}

/** A list of choices in a sheet; a choice closes it, then starts its work. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGWallpaperChoices(store: TGStore, modern: Boolean, title: String, items: List<Pair<String, suspend () -> Unit>>,
                               chat: TGChat? = null, onGone: () -> Unit) {
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = !modern)
    // 5.1: one choice, even with a second tap while the sheet went down (the picker or a restore ran twice).
    var chosen by remember { mutableStateOf(false) }
    val then: (suspend () -> Unit) -> Unit = { work ->
        if (!chosen) {
            chosen = true
            scope.launch { sheet.hide() }.invokeOnCompletion {
                onGone()
                store.launch(work)
            }
        }
    }
    TGToolChoices(store, sheet, modern, title, items.map { (text, work) -> text to { then(work) } }, onGone,
        close = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } },
        footer = { if (chat != null) TGIncomingControl(store, modern, chat, enabled = !chosen) })
}

/**
 * «Vista previa y edición» (wallpapers.js editWallpaper): the preview the core draws, the colours and their
 * angle, the pattern's intensity, motion, blur and «Aplicar a»; «Aplicar» sets it. The preview is drawn again
 * a moment after each change.
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun TGWallpaperEditorSheet(store: TGStore, editor: TGWallpaperEditor, modern: Boolean, hiding: (TGWallpaperEditor?) -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // The colour being changed (its index), whose choices show under the colours.
    var changing by remember { mutableStateOf<Int?>(null) }
    val close: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { store.wallpapers.closeEditor() } }
    // 5.1: a second tap on «Apply» before it showed as busy cleared the copy kept for the sheet's way down (the
    // sheet vanished in one frame again) and asked a second time.
    var applying by remember { mutableStateOf(false) }
    val apply: () -> Unit = {
        if (!applying && !editor.busy) {
            applying = true
            scope.launch {
                hiding(editor.copy(busy = true))
                try {
                    if (store.wallpapers.applyEditor()) sheet.hide()
                } finally {
                    hiding(null)
                    applying = false
                }
            }
        }
    }
    val title = store.t("Preview and edit")
    val wallpapers by store.wallpapers.state.collectAsState()
    val palette = wallpapers.look.palette(editor.chat.id, theme.dark)
    val options = wallpapers.look.incoming
    val mode = if (theme.bubbles && options.active(theme.dark, editor.chat.target, palette?.id))
        options.sourceFor(editor.chat.target, palette?.id) else null
    val sample = remember(theme, palette, mode) { theme.chatPalette(palette, mode, 1f) }
    val layer = if (mode != null)
        remember(editor.chat.target, theme.background) { TGIncomingLayer(theme.background) } else null
    val content: @Composable () -> Unit = {
        Column(verticalArrangement = Arrangement.spacedBy(if (modern) 14.dp else theme.emDp(0.6f))) {
            val bubble = sample.chatShape(false, modern, regularRadius = if (modern) 14 else sample.bubbleRadius)
            // The preview, as tall as a quarter of the screen (wallpapers.js .wallpaper-preview).
            Box(Modifier.fillMaxWidth().height(200.dp), contentAlignment = Alignment.Center) {
                Box(Modifier.aspectRatio(0.75f).clip(RoundedCornerShape(if (modern) 12.dp else theme.buttonRadius.dp))
                    .border(1.dp, theme.line, RoundedCornerShape(if (modern) 12.dp else theme.buttonRadius.dp))
                    .semantics { contentDescription = store.t("Preview") }, contentAlignment = Alignment.Center) {
                    val file = editor.preview
                    if (file != null) {
                        TGWallpaperPicture(store.wallpaperUrl(file, preview = true), file.endsWith(".svg"), motion = editor.motion,
                            Modifier.fillMaxSize(), layer)
                        if (layer != null) Text(store.t("Mensaje"),
                            style = sample.small(0.9f, sample.bubbleInk(false) ?: sample.text),
                            modifier = Modifier.align(Alignment.BottomStart).padding(8.dp)
                                .clip(bubble)
                                .tgIncomingBubble(layer, sample.adaptiveFill, sample.incomingPaint?.brush).tgTailInset(bubble)
                                .padding(horizontal = 10.dp, vertical = 6.dp))
                    }
                    else if (editor.previewFailed) {
                        if (modern) TextButton({ store.wallpapers.retryPreview() }) {
                            Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                        } else TGButton(store.t("Reintentar"), { store.wallpapers.retryPreview() })
                    }
                    else if (modern) CircularProgressIndicator(color = theme.strong, strokeWidth = 2.dp, modifier = Modifier.size(22.dp))
                    else TGSpinner(theme.strong)
                }
            }
            TGIncomingControl(store, modern, editor.chat, enabled = !editor.busy && !applying)
            if (editor.editableColors) {
                Text(store.t("Color"), style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.85f, theme.muted))
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
                    editor.colors.forEachIndexed { index, value ->
                        TGColorSwatch(value, chosen = changing == index, label = store.t("Color") + " ${index + 1}") {
                            changing = if (changing == index) null else index
                        }
                    }
                    if (editor.colors.size < 4) TGButton("+", {
                        store.wallpapers.change { it.copy(colors = it.colors + "#79a9ba") }
                        changing = editor.colors.size
                    }, label = store.t("Color") + " +")
                    if (editor.colors.size > 1) TGButton("−", {
                        store.wallpapers.change { it.copy(colors = it.colors.dropLast(1)) }
                        changing = null
                    }, label = store.t("Color") + " −")
                }
                // The colour being changed: any of the spectrum (TGColourPicker.kt).
                changing?.takeIf { it < editor.colors.size }?.let { index ->
                    key(index) {
                        TGColourSpectrum(editor.colors[index], Color.Gray, modern, store.t("Color") + " ${index + 1}") { value ->
                            store.wallpapers.change { it.copy(colors = it.colors.toMutableList().also { list -> if (index < list.size) list[index] = value }) }
                        }
                    }
                }
                // «Restablecer»: the background's own colours again (Telegram's, or the app's green).
                if (!editor.ownColorsShown) TGButton(store.t("Restablecer"), {
                    store.wallpapers.change { it.copy(colors = it.ownColors) }
                })
                // 5.1: rounded, not cut: the slider's stops are not exact (134.99998), so 135° could come out as 90°
                // and -30 as -20.
                TGWallpaperSlider(store.t("Rotation"), "${editor.rotation}°", editor.rotation.toFloat(), 0f..315f, steps = 6, modern) { value ->
                    store.wallpapers.change { it.copy(rotation = kotlin.math.round(value / 45f).toInt().coerceIn(0, 7) * 45) }
                }
            }
            if (editor.pattern) {
                TGComposeToggle(store.t("Colored silhouettes"), editor.intensity < 0, { on ->
                    store.wallpapers.change { it.copy(intensity = tgPatternSign(it.intensity, on)) }
                }, modern)
                TGWallpaperSlider(store.t("Intensity"), "${editor.intensity}%", editor.intensity.toFloat(), -100f..100f, steps = 0, modern) { value ->
                    store.wallpapers.change { it.copy(intensity = kotlin.math.round(value).toInt().coerceIn(-100, 100)) }
                }
                TGLocalPalette(store, modern, "Pattern colors", editor.patternColors,
                    listOf(if (tgBrightness(editor.colors.map(TGTheme::hex)) > .65f) "#152f48" else "#ffffff")) { colors ->
                    store.wallpapers.change { it.copy(patternColors = colors) }
                }
            }
            TGComposeToggle(store.t("Motion"), editor.motion, { on -> store.wallpapers.change { it.copy(motion = on) } }, modern)
            if (editor.blurs) {
                TGComposeToggle(store.t("Blur"), editor.blur, { on -> store.wallpapers.change { it.copy(blur = on) } }, modern)
                val dim = editor.dimming ?: 0
                TGWallpaperSlider(store.t("Dimming"), "$dim%", dim.toFloat(), 0f..100f, steps = 0, modern) { value ->
                    store.wallpapers.change { it.copy(dimming = kotlin.math.round(value).toInt().coerceIn(0, 100)) }
                }
            }
            Text(store.t("Apply to"), style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.85f, theme.muted))
            if (modern) {
                Column(Modifier.clip(RoundedCornerShape(12.dp)).background(theme.text.copy(alpha = 0.06f))) {
                    editor.syncChoices.forEach { choice ->
                        Row(Modifier.fillMaxWidth().clickable(role = Role.RadioButton) { store.wallpapers.change { it.copy(sync = choice) } }
                            .semantics { selected = editor.sync == choice }.padding(horizontal = 14.dp, vertical = 12.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(store.syncLabel(choice, editor.chat), style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                            if (editor.sync == choice) Text("✓", style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush))
                        }
                    }
                }
            } else {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                    editor.syncChoices.forEach { choice ->
                        TGButton(store.syncLabel(choice, editor.chat), { store.wallpapers.change { it.copy(sync = choice) } },
                            primary = editor.sync == choice)
                    }
                }
            }
            editor.problem?.let { Text(it, style = theme.small(0.9f, theme.danger)) }
        }
    }
    if (!modern) {
        TGSheet(close, sheet, title) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.75f).verticalScroll(rememberScrollState())
                .padding(horizontal = theme.emDp(0.4f)).padding(bottom = theme.emDp(0.4f))) { content() }
            Row(Modifier.fillMaxWidth().padding(top = theme.emDp(0.4f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f), Alignment.CenterHorizontally),
                verticalAlignment = Alignment.CenterVertically) {
                if (editor.busy) TGSpinner(theme.strong)
                TGButton(store.t("Apply"), apply, primary = true, enabled = !editor.busy)
                TGButton(store.t("Cancelar"), close, enabled = !editor.busy)
            }
        }
    } else {
        TGToolModernSheet(sheet, title, store.t("Cancelar"), close, { store.wallpapers.closeEditor() }, trailing = {
            if (editor.busy) CircularProgressIndicator(color = theme.strong, strokeWidth = 2.dp, modifier = Modifier.padding(horizontal = 20.dp).size(20.dp))
            else TextButton(apply) {
                Text(store.t("Apply"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush), maxLines = 1)
            }
        }) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.8f).verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp).padding(top = 6.dp, bottom = 24.dp)) { content() }
        }
    }
}

/** One colour: a round swatch; the one being changed is ringed. */
@Composable
internal fun TGColorSwatch(value: String, chosen: Boolean, label: String, onClick: () -> Unit) {
    val theme = LocalTGTheme.current
    val color = runCatching { Color(android.graphics.Color.parseColor(value)) }.getOrDefault(Color.Gray)
    Box(Modifier.size(38.dp).clip(CircleShape).background(color)
        .border(if (chosen) 3.dp else 1.dp, if (chosen) theme.strong else theme.line, CircleShape)
        .clickable(role = Role.Button, onClickLabel = label, onClick = onClick)
        .semantics { contentDescription = label; selected = chosen })
}

/** «Giro» and «Intensidad»: a slider in «Moderno»; in «Clásico», buttons a step down and up. */
@Composable
internal fun TGWallpaperSlider(label: String, shown: String, value: Float, range: ClosedFloatingPointRange<Float>, steps: Int, modern: Boolean,
                              onChange: (Float) -> Unit) {
    val theme = LocalTGTheme.current
    val step = (range.endInclusive - range.start) / (steps + 1)
    if (modern) {
        Column {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                Text(shown, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
            }
            Slider(value, onChange, valueRange = range, steps = steps,
                colors = SliderDefaults.colors(thumbColor = theme.controlStrong, activeTrackColor = theme.controlStrong,
                    inactiveTrackColor = theme.secondary.copy(alpha = 0.3f)),
                modifier = Modifier.semantics { contentDescription = label })
        }
    } else {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
            Text(label, style = theme.small(0.9f, theme.text, brush = theme.textBrush), modifier = Modifier.weight(1f))
            TGButton("−", { onChange((value - step).coerceIn(range)) }, enabled = value > range.start, label = "$label −")
            Text(shown, style = theme.small(0.9f, theme.strong))
            TGButton("+", { onChange((value + step).coerceIn(range)) }, enabled = value < range.endInclusive, label = "$label +")
        }
    }
}

/** Palette additions that Telegram cannot encode. The account's compatible settings still sync. */
@Composable
internal fun TGLocalPalette(store: TGStore, modern: Boolean, label: String, colors: List<String>, initial: List<String>,
                            update: (List<String>) -> Unit) {
    val theme = LocalTGTheme.current
    var index by remember(label) { mutableStateOf<Int?>(null) }
    TGComposeToggle(store.t(label), colors.isNotEmpty(), { on ->
        index = if (on) 0 else null
        update(if (on) initial.take(4).ifEmpty { listOf("#ffffff") } else emptyList())
    }, modern)
    Text(store.t("Only on this device"), style = theme.small(0.85f, theme.secondary, brush = theme.secondaryBrush))
    if (colors.isEmpty()) return
    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically) {
        colors.forEachIndexed { at, color ->
            TGColorSwatch(color, index == at, store.t(label) + " ${at + 1}") { index = if (index == at) null else at }
        }
        if (colors.size < 4) TGSymbolButton("+", store.t("Add"), {
            val hsv = FloatArray(3)
            android.graphics.Color.colorToHSV(android.graphics.Color.parseColor(colors.last()), hsv)
            update(colors + tgHsvHex((hsv[0] + 45f) % 360f, maxOf(0.25f, hsv[1]), maxOf(0.4f, hsv[2])))
            index = colors.size
        })
        if (colors.size > 1) TGSymbolButton("×", store.t("Remove"), {
            val drop = index ?: colors.lastIndex
            update(colors.filterIndexed { at, _ -> at != drop })
            index = maxOf(0, drop - 1)
        })
    }
    index?.takeIf { it in colors.indices }?.let { at ->
        key(label, at, colors.size) {
            TGColourSpectrum(colors[at], Color.Gray, modern, store.t(label) + " ${at + 1}",
                brightnessLabel = store.t("Brightness"), clearLabel = store.t("Delete")) { value ->
                update(colors.toMutableList().also { it[at] = value })
            }
        }
    }
}
