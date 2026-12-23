package org.tgas.nativeui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.text.font.FontWeight
import kotlinx.coroutines.delay
import android.util.LruCache
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.setValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.blur
import androidx.compose.ui.layout.layout
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.DpSize
import androidx.compose.ui.unit.dp

/** At most 48 previews and 24 MiB of decoded ARGB pixels, even for large thumbnails. */
private const val MEDIA_CACHE_BYTES = 24 * 1024 * 1024
internal val mediaCache = object : LruCache<String, ImageBitmap>(MEDIA_CACHE_BYTES) {
    override fun sizeOf(key: String, value: ImageBitmap): Int =
        maxOf(MEDIA_CACHE_BYTES / 48, value.width * value.height * 4)
}

/** 5.1: the sharp copies of the photos drawn large, apart so they do not push the small previews out. */
private const val SHARP_CACHE_BYTES = 40 * 1024 * 1024
internal val sharpCache = object : LruCache<String, ImageBitmap>(SHARP_CACHE_BYTES) {
    override fun sizeOf(key: String, value: ImageBitmap): Int = value.width * value.height * 4
}

/** «0:07», «12:40» or «1:02:03». */
internal fun mediaClock(seconds: Int): String {
    val value = seconds.coerceAtLeast(0)
    return if (value >= 3600) "%d:%02d:%02d".format(value / 3600, value / 60 % 60, value % 60)
    else "%d:%02d".format(value / 60, value % 60)
}

/** A message's photo, video or sticker preview (/media?thumb=1), as the web's mediaNode(): it takes
 *  its final size before it arrives (the core sends the proportions, clamped to 1:4…4:1, app.css
 *  `img.sized`), a video shows «▶» over it, and a picture that cannot load says «[name]».
 *  With «Show media in the chat» or «Photo previews» off it is the web's placeholder, «▣ Foto». */
@Composable
fun TGMediaPreview(
    store: TGStore,
    peer: Long,
    message: TGMessage,
    side: Dp,
    fill: Color,
    ink: Color,
    modifier: Modifier = Modifier,
    shape: Shape = RectangleShape,
    border: Color? = null,
    modern: Boolean = false,
    /** 4.3: a picture of an album fills this size, cropped, instead of keeping its own shape. */
    tile: DpSize? = null,
    /** Main chat image, excluding the two-point inset. Reply thumbnails and album tiles keep their own layout. */
    photoHeight: Dp? = null,
    fit: Boolean = false,
) {
    val theme = LocalTGTheme.current
    val context = LocalContext.current
    remember(context) { TGMediaMemory.watch(context) }
    val sticker = message.kind == "sticker"
    val video = message.kind == "video" || message.kind == "round"
    val gif = message.kind == "gif"
    val shell = LocalTGMediaShell.current ?: return
    // 5.1: a GIF is not a «Foto».
    val label = if (sticker) "Stickers" else if (gif) "GIF" else message.mediaLabel
    if (!shell.inlineMedia && !sticker && label != null) {
        val words = (if (label == "Vídeo" || label == "GIF") "▶ " else "▣ ") + store.t(label)
        if (tile != null) Box(modifier.size(tile).background(fill), contentAlignment = Alignment.Center) {
            Text(words, style = theme.small(0.85f, ink))
        } else Text(words, style = theme.small(0.85f, ink), modifier = modifier)
        return
    }
    // An edit can replace the photo. Keep its old image only within the same message and account.
    val query = remember(peer, message.id, message.editedAt) {
        mapOf("peer" to peer.toString(), "id" to message.id.toString()) +
            (message.editedAt?.let { mapOf("v" to it.toString()) } ?: emptyMap())
    }
    val client = remember(store.client, shell.resourceKey, shell.account) {
        shell.account?.let(store.client::forAccount) ?: store.client
    }
    val url = remember(client, query) { client.resource("/media", query + mapOf("thumb" to "1")) }
    var shown by remember(shell.account, peer, message.id) { mutableStateOf(url to mediaCache.get(url)) }
    // 5.1: the animated frame is read only while drawing (Modifier.tgStickerFrame); read here, the whole message was
    // composed again 24 times a second.
    val frameState = if (sticker && message.stickerId != null) {
        val source = remember(client, message.stickerId) { client.resource("/sticker", mapOf("id" to message.stickerId)) }
        stickerFrame(store, source, 192)
    } else null
    val moving = frameState != null && rememberHasFrame(frameState)
    val picture = shown.second
    // 5.1: a picture that did not come is asked for again by a tap, and when the connection comes back.
    var attempt by remember(url) { mutableStateOf(0) }
    var failed by remember(url) { mutableStateOf(false) }
    LaunchedEffect(shell.online) { if (shell.online && failed) { failed = false; attempt++ } }
    // 5.1: decoded at the size it is drawn (at most 1280 px), not up to 2048 px: a few previews of photos sent as
    // files filled the 24 MiB cache and every picture scrolled past had to be downloaded and decoded again.
    val decodeSide = tgPreviewSide(tile?.let { maxOf(it.width, it.height) } ?: side)
    if (picture == null || shown.first != url) LaunchedEffect(url, attempt) {
        val cached = mediaCache.get(url)
        val fetched = cached ?: fetchImage(url, decodeSide, fit = true)?.also { mediaCache.keep(url, it) }
        if (fetched != null) shown = url to fetched else if (picture == null) failed = true
    }
    val ratio = if (message.width > 0 && message.height > 0)
        (message.width.toFloat() / message.height).coerceIn(0.25f, 4f) else if (sticker) 1f else 4f / 3f
    // 5.1: a photo drawn larger than its 320-pixel preview gets its display copy (1280 pixels or more), decoded at the
    // size it is drawn and faded in over the preview: photos in the chat were blurry.
    val drawn = with(LocalDensity.current) { (tile?.let { maxOf(it.width, it.height) } ?: side).roundToPx() }
    val sharpUrl = remember(client, query, drawn) {
        if ((message.kind == "photo" || message.kind == "image") && drawn > 420) client.resource("/media", query + mapOf("thumb" to "0", "quality" to "display")) else null
    }
    var sharp by remember(sharpUrl) { mutableStateOf(sharpUrl?.let { sharpCache.get(it) }) }
    if (sharpUrl != null && sharp == null && picture != null) LaunchedEffect(sharpUrl) {
        delay(150) // After the previews: a chat opens with every picture as soon as it can.
        val pixels = drawn.coerceAtMost(2048)
        sharp = sharpCache.get(sharpUrl) ?: fetchImage(sharpUrl, pixels, fit = true)?.also { sharpCache.keep(sharpUrl, it) }
    }
    val sharpAlpha by animateFloatAsState(if (sharp != null) 1f else 0f, tween(if (theme.reduceMotion) 0 else 200), label = "sharp")
    if (failed && !sticker && picture == null) {
        // 5.1: «[name]» with a retry arrow, in the picture's own box (it was a bare line of text that changed the size).
        val words = "[" + (message.filename ?: message.kind.orEmpty()) + "]"
        val retry = store.t("Retry")
        Box(
            (if (tile != null) modifier.size(tile) else modifier.mediaBox(side, ratio, photoHeight))
                .background(fill, if (sticker) RectangleShape else shape)
                .clickable(onClickLabel = retry, role = androidx.compose.ui.semantics.Role.Button) { failed = false; attempt++ }
                .semantics { contentDescription = retry },
            contentAlignment = Alignment.Center,
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text("↻", style = theme.small(1.4f, ink))
                Text(words, style = theme.small(0.85f, ink), maxLines = 2)
            }
        }
        return
    }
    val frame = if (sticker) RectangleShape else shape
    // A video's length or «GIF» in the corner, as Telegram.
    val badge = when {
        tile == null && side < 100.dp -> null
        gif -> "GIF"
        video && (message.duration ?: 0) > 0 -> mediaClock(message.duration ?: 0)
        else -> null
    }
    Box(
        (if (tile != null) modifier.size(tile) else modifier.mediaBox(side, ratio, photoHeight))
            .then(if (frame == RectangleShape) Modifier else Modifier.clip(frame))
            .then(if (sticker || picture != null || moving) Modifier else Modifier.background(fill))
            .then(if (border != null && !sticker) Modifier.border(1.dp, border, frame) else Modifier)
            .semantics { contentDescription = store.t(label ?: "Foto") + (badge?.takeIf { video }?.let { ", $it" } ?: "") },
        contentAlignment = Alignment.Center,
    ) {
        if (frameState != null && (moving || picture != null)) {
            Box(Modifier.matchParentSize().tgStickerFrame(frameState, picture))
        } else if (picture != null) {
            if (fit) {
                val backdrop = if (android.os.Build.VERSION.SDK_INT >= 31) Modifier.blur(20.dp) else Modifier.alpha(.25f)
                Image(picture, null, contentScale = ContentScale.Crop, modifier = Modifier.matchParentSize().then(backdrop))
            }
            val scale = if (sticker || fit) ContentScale.Fit else ContentScale.Crop
            Image(picture, null, contentScale = scale, modifier = Modifier.matchParentSize())
            sharp?.let { Image(it, null, contentScale = scale, modifier = Modifier.matchParentSize().alpha(sharpAlpha)) }
        } else if (sticker && failed) {
            Text(store.t("Media unavailable."), style = theme.small(0.85f, ink))
        } else if (!sticker) {
            // 5.1: a spinner while it comes, instead of an empty box.
            CircularProgressIndicator(Modifier.size(22.dp), color = ink.copy(alpha = 0.7f), strokeWidth = 2.dp)
        }
        if (video || (gif && badge == null)) {
            if (modern) {
                Canvas(Modifier.size(48.dp).background(Color.Black.copy(alpha = 0.45f), CircleShape)) {
                    val w = size.width
                    drawPath(Path().apply {
                        moveTo(w * 0.40f, w * 0.30f); lineTo(w * 0.72f, w * 0.5f); lineTo(w * 0.40f, w * 0.70f); close()
                    }, Color.White)
                }
            } else {
                Text("▶", color = Color.White, fontSize = theme.ems(2f))
            }
        }
        if (badge != null) {
            Text(badge, color = Color.White, maxLines = 1,
                style = if (modern) MaterialTheme.typography.labelSmall else theme.small(0.72f, Color.White).copy(fontWeight = FontWeight.Bold),
                modifier = Modifier.align(Alignment.TopStart).padding(6.dp)
                    .background(Color.Black.copy(alpha = 0.5f), if (modern) RoundedCornerShape(50) else RectangleShape)
                    .padding(horizontal = 6.dp, vertical = 2.dp)
                    .clearAndSetSemantics {})
        }
    }
}

/** 5.1: the preview's box: its own proportions, `side` at most on its longest side, never wider than the bubble
 *  offers and never taller than 60% of the screen (a tall photo was taller than a small phone in landscape). */
@Composable
private fun Modifier.mediaBox(side: Dp, ratio: Float, photoHeight: Dp?): Modifier {
    if (photoHeight != null) return layout { child, constraints ->
        val width = minOf(side.roundToPx(), constraints.maxWidth).coerceAtLeast(constraints.minWidth)
        val height = ((photoHeight * (width / side.toPx())).roundToPx()).coerceIn(constraints.minHeight, constraints.maxHeight)
        val photo = child.measure(Constraints.fixed(width, height))
        layout(width, height) { photo.place(0, 0) }
    }
    val tallest = LocalConfiguration.current.screenHeightDp.dp * 0.6f
    val widest = minOf(side * minOf(1f, ratio), maxOf(tallest, 160.dp) * ratio)
    return widthIn(max = widest).fillMaxWidth().aspectRatio(ratio)
}

/** 5.0.1: the fields of the store a media preview depends on. */
// Project once per window. Dynamic locals invalidate only their readers when the projected value
// changes, with no collection coroutine per thumbnail, chat avatar or visible message.
internal val LocalTGMediaShell = androidx.compose.runtime.compositionLocalOf<TGMediaShell?> { null }
internal val LocalTGAvatarOwner = androidx.compose.runtime.compositionLocalOf<String?> { null }
internal val LocalTGPreviewOwner = androidx.compose.runtime.compositionLocalOf<String?> { null }
internal fun TGState.mediaShell() = takeUnless { it.locked }?.let {
    TGMediaShell(it.inlineMedia, it.resourceKey, it.account, it.connection == "online")
}
internal data class TGMediaShell(val inlineMedia: Boolean, val resourceKey: Any?, val account: String?, val online: Boolean)
