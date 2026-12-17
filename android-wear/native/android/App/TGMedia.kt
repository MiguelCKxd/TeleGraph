package org.tgas.nativeui

import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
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
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.setValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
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
) {
    val theme = LocalTGTheme.current
    val sticker = message.kind == "sticker"
    val video = message.kind == "video" || message.kind == "round"
    // 5.0.1: only what the preview uses; the whole state redrew every visible picture on any toast or setting.
    val shell by remember(store) {
        store.state.map { TGMediaShell(it.inlineMedia, it.resourceKey, it.account) }.distinctUntilChanged()
    }.collectAsState(TGMediaShell(store.state.value.inlineMedia, store.state.value.resourceKey, store.state.value.account))
    val label = if (sticker) "Stickers" else message.mediaLabel
    if (!shell.inlineMedia && !sticker && label != null) {
        val words = (if (label == "Vídeo") "▶ " else "▣ ") + store.t(label)
        if (tile != null) Box(modifier.size(tile).background(fill), contentAlignment = Alignment.Center) {
            Text(words, style = theme.small(0.85f, ink))
        } else Text(words, style = theme.small(0.85f, ink), modifier = modifier)
        return
    }
    // An edit can replace the photo. Keep its old image only within the same message and account.
    val url = remember(store.client, shell.resourceKey, shell.account, peer, message.id, message.editedAt) {
        val client = shell.account?.let(store.client::forAccount) ?: store.client
        client.resource("/media", mapOf("peer" to peer.toString(), "id" to message.id.toString(), "thumb" to "1") +
            (message.editedAt?.let { mapOf("v" to it.toString()) } ?: emptyMap()))
    }
    var shown by remember(shell.account, peer, message.id) { mutableStateOf(url to mediaCache.get(url)) }
    val frameImage = if (sticker && message.stickerId != null) {
        val source = remember(store.client, shell.resourceKey, shell.account, message.stickerId) {
            val client = shell.account?.let(store.client::forAccount) ?: store.client
            client.resource("/sticker", mapOf("id" to message.stickerId))
        }
        stickerFrame(store, source, 192).value
    } else null
    val picture = frameImage ?: shown.second
    var failed by remember(url) { mutableStateOf(false) }
    if (picture == null || shown.first != url) LaunchedEffect(url) {
        val cached = mediaCache.get(url)
        val fetched = cached ?: fetchImage(url)?.also { mediaCache.put(url, it) }
        if (fetched != null) shown = url to fetched else if (picture == null) failed = true
    }
    if (failed && !sticker) {
        val words = "[" + (message.filename ?: message.kind.orEmpty()) + "]"
        if (tile != null) Box(modifier.size(tile).background(fill), contentAlignment = Alignment.Center) {
            Text(words, style = theme.small(0.85f, ink))
        } else Text(words, style = theme.small(0.85f, ink), modifier = modifier)
        return
    }
    val ratio = if (message.width > 0 && message.height > 0)
        (message.width.toFloat() / message.height).coerceIn(0.25f, 4f) else if (sticker) 1f else 4f / 3f
    val frame = if (sticker) RectangleShape else shape
    Box(
        (if (tile != null) modifier.size(tile) else modifier.widthIn(max = side * minOf(1f, ratio)).fillMaxWidth().aspectRatio(ratio))
            .then(if (frame == RectangleShape) Modifier else Modifier.clip(frame))
            .then(if (sticker || picture != null) Modifier else Modifier.background(fill))
            .then(if (border != null && !sticker) Modifier.border(1.dp, border, frame) else Modifier)
            .semantics { contentDescription = store.t(label ?: "Foto") },
        contentAlignment = Alignment.Center,
    ) {
        if (picture != null) {
            Image(picture, null, contentScale = if (sticker) ContentScale.Fit else ContentScale.Crop, modifier = Modifier.matchParentSize())
        } else if (sticker && failed) {
            Text(store.t("Media unavailable."), style = theme.small(0.85f, ink))
        }
        if (video) {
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
    }
}

/** 5.0.1: the three fields of the store a media preview depends on. */
private data class TGMediaShell(val inlineMedia: Boolean, val resourceKey: Any?, val account: String?)
