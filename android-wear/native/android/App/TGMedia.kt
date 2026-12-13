package org.tgas.nativeui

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
import androidx.compose.runtime.produceState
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
import androidx.compose.ui.unit.dp

/** Previews already shown, so messages that scroll back in do not ask the core again. */
internal val mediaCache = LruCache<String, ImageBitmap>(48)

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
) {
    val theme = LocalTGTheme.current
    val sticker = message.kind == "sticker"
    val video = message.kind == "video" || message.kind == "round"
    val inline = store.state.collectAsState().value.inlineMedia
    val label = message.mediaLabel
    if (!inline && !sticker && label != null) {
        Text((if (label == "Vídeo") "▶ " else "▣ ") + store.t(label), style = theme.small(0.85f, ink), modifier = modifier)
        return
    }
    // 4.0.2: an edited message may carry another photo (replaced in place): its address changes with the edit.
    val url = store.client.resource("/media", mapOf("peer" to peer.toString(), "id" to message.id.toString(), "thumb" to "1") +
        (message.editedAt?.let { mapOf("v" to it.toString()) } ?: emptyMap()))
    val failed = remember(url) { mutableStateOf(false) }
    // A new address (the photo replaced) fetches its picture; the old one stays on screen until it comes.
    val picture by produceState(mediaCache.get(url), url) {
        val cached = mediaCache.get(url)
        if (cached != null) {
            value = cached
            return@produceState
        }
        val fetched = fetchImage(url)?.also { mediaCache.put(url, it) }
        if (fetched != null) value = fetched else if (value == null) failed.value = true
    }
    if (failed.value) {
        Text("[" + (message.filename ?: message.kind.orEmpty()) + "]", style = theme.small(0.85f, ink), modifier = modifier)
        return
    }
    val ratio = if (message.width > 0 && message.height > 0)
        (message.width.toFloat() / message.height).coerceIn(0.25f, 4f) else if (sticker) 1f else 4f / 3f
    val frame = if (sticker) RectangleShape else shape
    Box(
        modifier.widthIn(max = side * minOf(1f, ratio)).fillMaxWidth().aspectRatio(ratio).clip(frame)
            .then(if (sticker || picture != null) Modifier else Modifier.background(fill))
            .then(if (border != null && !sticker) Modifier.border(1.dp, border, frame) else Modifier)
            .semantics { contentDescription = store.t(label ?: "Foto") },
        contentAlignment = Alignment.Center,
    ) {
        picture?.let { Image(it, null, contentScale = ContentScale.Crop, modifier = Modifier.matchParentSize()) }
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
