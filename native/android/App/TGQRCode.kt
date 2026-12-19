// 4.2 point 10: Telegram's QR code screen, as native/ios/App/TGQRCode.swift: a person's code (their contact card)
// or your own (Settings › Account), the white card with the code, the paper plane in its middle and the
// @username under it, «X» and «Scan QR code» above, «Share» («Copy link» / «Share…») and «Save» below. Your own
// code also has Telegram's looks: a colour, an emoji repeated over it, or one of your collectible gifts. The core's
// QrCards (qr_card.py) gives the code and keeps the look per account.
package org.tgas.nativeui

import android.graphics.Bitmap
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Shader
import android.graphics.Typeface
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.itemsIndexed
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Face
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.asAndroidBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.UUID

/** The QR code screen asked for: a person's (peer) or this account's (null). */
data class TGQRRequest(val peer: Long?, val id: String = UUID.randomUUID().toString())

/** One emoji of the pattern: its text and, for a custom one, its document id. */
data class TGQRMark(val emoji: String, val id: String? = null) {
    val key: String get() = id ?: emoji
}

/** The look of your own code, as the core keeps it: a colour, several emoji over a colour, or several gifts. */
data class TGQRStyle(val kind: String, val color: Int = 0, val emojis: List<TGQRMark> = emptyList(),
                     val gifts: List<JSONObject> = emptyList()) {
    val json: JSONObject get() = JSONObject().put("kind", kind).apply {
        when (kind) {
            "color" -> put("color", color)
            "emoji" -> put("emojis", JSONArray(emojis.map { JSONObject().put("emoji", it.emoji).put("emoji_id", it.id ?: JSONObject.NULL) }))
                .put("color", color)
            else -> put("gifts", JSONArray(gifts))
        }
    }

    /** What is repeated over the background, in turn: the emoji, or each gift's emoji. */
    val marks: List<TGQRMark> get() = when (kind) {
        "emoji" -> emojis
        "gift" -> gifts.mapNotNull { gift ->
            listOf("background_emoji_id", "emoji").firstNotNullOfOrNull { key ->
                gift.optString(key).takeIf { it.isNotEmpty() && !gift.isNull(key) }
            }?.let { TGQRMark("🎁", it) }
        }
        else -> emptyList()
    }

    companion object {
        /** As many emoji or gifts as the core keeps (qr_card.MAX_PATTERN). */
        const val MOST = 6

        fun from(value: Any?): TGQRStyle? {
            val item = value as? JSONObject ?: return null
            val kind = item.optString("kind").takeIf { it in setOf("color", "emoji", "gift") } ?: return null
            val emojis = item.optJSONArray("emojis") ?: JSONArray()
            val gifts = item.optJSONArray("gifts") ?: JSONArray()
            return TGQRStyle(kind, item.optInt("color"),
                (0 until emojis.length()).mapNotNull { index ->
                    emojis.optJSONObject(index)?.let { mark ->
                        mark.optString("emoji").takeIf(String::isNotEmpty)
                            ?.let { TGQRMark(it, mark.optString("emoji_id").takeIf { id -> id.isNotEmpty() && !mark.isNull("emoji_id") }) }
                    }
                },
                (0 until gifts.length()).mapNotNull { gifts.optJSONObject(it) })
        }
    }
}

private val QR_DEFAULT = listOf(Color(0xFF3A3A3C), Color(0xFF1C1C1E))

private fun tgQRColour(value: String): Color? = runCatching { Color(android.graphics.Color.parseColor(value)) }.getOrNull()

/** 5.1: a gradient needs two colours; a pair the core sent with one (or one unreadable) crashed the screen and the
 *  saved picture. One colour is used twice; none falls back to [fallback]. */
private fun List<Color>.gradientOr(fallback: List<Color>): List<Color> = when (size) {
    0 -> fallback
    1 -> listOf(this[0], this[0])
    else -> this
}

/** One code and what its screen does. */
class TGQRModel(val store: TGStore, val peer: Long?) {
    private val owner = store.state.value.account
    internal val client = owner?.let(store.client::forAccount) ?: store.client
    val loaded = mutableStateOf(false)
    val link = mutableStateOf("")
    val label = mutableStateOf("")
    val matrix = mutableStateOf<List<List<Boolean>>>(emptyList())
    val mine = mutableStateOf(false)
    val colors = mutableStateOf<List<List<Color>>>(emptyList())
    val style = mutableStateOf<TGQRStyle?>(null)
    /** The custom emoji of the pattern by id, drawn as pictures so the saved image has them too. */
    val patterns = mutableStateOf<Map<String, ImageBitmap>>(emptyMap())
    val gifts = mutableStateOf<List<JSONObject>?>(null)
    val busy = mutableStateOf(false)
    /** 5.1: the code could not be read; the screen offers «Reintentar» instead of a spinner for ever. */
    val failed = mutableStateOf(false)
    private val current get() = store.state.value.account == owner

    /** The two colours of the background, from the top. */
    val gradient: List<Color> get() {
        val chosen = style.value
        when (chosen?.kind) {
            "color", "emoji" -> colors.value.getOrNull(chosen.color)?.takeIf { it.isNotEmpty() }?.let { return it.gradientOr(QR_DEFAULT) }
            "gift" -> {
                // The first gift gives the colours.
                val values = chosen.gifts.firstOrNull()?.optJSONArray("colors").strings().mapNotNull(::tgQRColour)
                if (values.size >= 2) return values.take(2)
                values.firstOrNull()?.let { return listOf(it, it.copy(alpha = 0.6f)) }
            }
        }
        return QR_DEFAULT
    }

    suspend fun load() {
        failed.value = false
        try {
            val value = store.client.api.qrCode(peer = peer ?: JSONObject.NULL) as? JSONObject
            if (!current) return
            if (value == null) { failed.value = true; return }
            link.value = value.optString("link")
            label.value = value.optString("label")
            val rows = value.optJSONArray("matrix") ?: JSONArray()
            matrix.value = (0 until rows.length()).map { row ->
                val cells = rows.optJSONArray(row) ?: JSONArray()
                (0 until cells.length()).map { cells.optBoolean(it) }
            }
            mine.value = value.optBoolean("mine")
            val pairs = value.optJSONArray("colors") ?: JSONArray()
            colors.value = (0 until pairs.length()).map { index -> pairs.optJSONArray(index).strings().mapNotNull(::tgQRColour) }
            style.value = TGQRStyle.from(value.opt("style"))
            loaded.value = true
            loadPattern()
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            if (!current) return
            failed.value = true
            store.showToast(tgFailure(store, error))
            store.play(TGHaptic.ERROR)
        }
    }

    suspend fun choose(next: TGQRStyle?) {
        style.value = next
        loadPattern()
        try { store.client.api.setQrStyle(style = next?.json ?: JSONObject.NULL) }
        catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            if (current) store.showToast(tgFailure(store, error))
        }
    }

    /** An emoji added to the pattern, or taken out when it is there (the oldest goes past the most). */
    suspend fun toggle(emoji: TGQRMark) {
        val now = style.value
        val colour = if (now?.kind == "gift") 0 else now?.color ?: 0
        val list = (if (now?.kind == "emoji") now.emojis else emptyList()).toMutableList()
        val index = list.indexOfFirst { it.key == emoji.key }
        if (index >= 0) list.removeAt(index) else { list += emoji; if (list.size > TGQRStyle.MOST) list.removeAt(0) }
        choose(if (list.isEmpty()) (if (colour == 0) null else TGQRStyle("color", colour)) else TGQRStyle("emoji", colour, list))
    }

    /** A gift added to the pattern, or taken out when it is there. */
    suspend fun toggle(gift: JSONObject) {
        val now = style.value
        val list = (if (now?.kind == "gift") now.gifts else emptyList()).toMutableList()
        val index = list.indexOfFirst { it.optString("id") == gift.optString("id") }
        if (index >= 0) list.removeAt(index) else { list += gift; if (list.size > TGQRStyle.MOST) list.removeAt(0) }
        choose(if (list.isEmpty()) null else TGQRStyle("gift", gifts = list))
    }

    suspend fun loadGifts() {
        if (gifts.value != null) return
        val list = runCatching { store.client.api.qrGifts() as? JSONArray }.getOrNull() ?: JSONArray()
        gifts.value = (0 until list.length()).mapNotNull { list.optJSONObject(it) }
    }

    private suspend fun loadPattern() {
        for (id in style.value?.marks.orEmpty().mapNotNull { it.id }) {
            if (id in patterns.value) continue
            val picture = fetchImage(client.resource("/sticker", mapOf("id" to id))) ?: continue
            if (!current) return
            patterns.value = patterns.value + (id to picture)
        }
    }

    /** The picture of the code, saved to the gallery ("save_gallery") or handed to the share sheet. */
    suspend fun export(action: String, folder: File) {
        if (busy.value || !loaded.value) return
        busy.value = true
        val file = File(folder, "qr-${UUID.randomUUID()}.jpg")
        try {
            // 5.1: drawing the 1080 × 1920 picture took the main thread (a frozen frame on each «Save» or «Share…»).
            kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {
                val poster = tgQRPoster(this@TGQRModel)
                try {
                    file.outputStream().use { poster.compress(Bitmap.CompressFormat.JPEG, 92, it) }
                } finally {
                    poster.recycle()
                }
            }
            val answer = store.client.upload(file, "qr-code.jpg") as? JSONObject
            val key = answer?.optJSONObject("result")?.optString("key")?.takeIf { it.isNotEmpty() } ?: throw IllegalStateException()
            val result = store.client.api.qrExport(key = key, action = action) as? JSONObject
            if (action == "save_gallery" && result?.optBoolean("opened") == true) {
                store.showToast(store.t("Image saved to Photos."))
                store.play(TGHaptic.SUCCESS)
            }
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            store.showToast(tgFailure(store, error))
            store.play(TGHaptic.ERROR)
        } finally {
            file.delete()
            busy.value = false
        }
    }
}

private fun JSONArray?.strings(): List<String> = (0 until (this?.length() ?: 0)).mapNotNull { this!!.optString(it).takeIf(String::isNotEmpty) }

/** A camera read (Settings' «Scan QR code», the QR screen's, «Add with QR code»): a Telegram login code signs that
 * device in after a question; a person's code opens their card; another link opens outside. */
internal suspend fun tgScanQR(store: TGStore, ask: (String, suspend () -> Unit) -> Unit, link: (String) -> Unit,
                              open: (TGChat) -> Unit) {
    val result = try { store.client.api.scanQr() as? JSONObject } catch (error: Exception) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        store.showToast(tgFailure(store, error))
        null
    } ?: return
    val text = if (result.isNull("text")) "" else result.optString("text")
    if (text.isEmpty()) return
    if (result.optBoolean("login")) { tgApproveScanned(store, result, ask); return }
    try {
        val found = store.client.api.qrPerson(text = text) as? JSONObject
        val chat = TGChat.from(found?.opt("chat"))
        when {
            chat != null -> { store.play(TGHaptic.SUCCESS); open(chat) }
            found?.optString("link").orEmpty().contains("://") -> { store.expectExternal(); link(found!!.optString("link")) }
            else -> store.showToast(store.t("This QR code does not belong to a Telegram account."))
        }
    } catch (error: Exception) {
        if (error is kotlinx.coroutines.CancellationException) throw error
        store.showToast(tgFailure(store, error))
        store.play(TGHaptic.ERROR)
    }
}

private fun finder(row: Int, column: Int, count: Int) =
    (row < 7 && column < 7) || (row < 7 && column >= count - 7) || (row >= count - 7 && column < 7)

/** Telegram's code: rounded modules, round finder patterns, the middle left for the paper plane. */
private fun DrawScope.drawQR(matrix: List<List<Boolean>>) {
    val count = matrix.size
    if (count == 0) return
    val cell = size.width / count
    val center = count / 2f
    val clear = count * 0.13f
    val black = Color.Black
    matrix.forEachIndexed { row, cells ->
        cells.forEachIndexed { column, dark ->
            if (!dark || finder(row, column, count)) return@forEachIndexed
            if (kotlin.math.hypot(row + 0.5f - center, column + 0.5f - center) < clear) return@forEachIndexed
            val inset = cell * 0.06f
            drawRoundRect(black, Offset(column * cell + inset, row * cell + inset), Size(cell - 2 * inset, cell - 2 * inset),
                CornerRadius(cell * 0.3f))
        }
    }
    for ((row, column) in listOf(0 to 0, 0 to count - 7, count - 7 to 0)) {
        val origin = Offset(column * cell, row * cell)
        drawRoundRect(black, origin + Offset(cell / 2, cell / 2), Size(cell * 6, cell * 6), CornerRadius(cell * 2), style = Stroke(cell))
        drawRoundRect(black, origin + Offset(cell * 2, cell * 2), Size(cell * 3, cell * 3), CornerRadius(cell))
    }
    val plane = size.width * 0.2f
    drawCircle(black, plane / 2, Offset(size.width / 2, size.height / 2))
    val path = Path().apply {
        val c = Offset(size.width / 2, size.height / 2)
        val r = plane * 0.24f
        moveTo(c.x + r, c.y - r)
        lineTo(c.x - r * 1.05f, c.y - r * 0.05f)
        lineTo(c.x - r * 0.1f, c.y + r * 0.1f)
        lineTo(c.x + r * 0.05f, c.y + r * 1.05f)
        close()
    }
    drawPath(path, Color.White)
}

@Composable
private fun TGQRCard(model: TGQRModel, modifier: Modifier = Modifier) {
    Column(modifier.background(Color.White, RoundedCornerShape(36.dp)).padding(start = 26.dp, end = 26.dp, top = 26.dp, bottom = 18.dp)
        .semantics { contentDescription = model.label.value },
        horizontalAlignment = Alignment.CenterHorizontally) {
        Canvas(Modifier.fillMaxWidth().aspectRatio(1f)) { drawQR(model.matrix.value) }
        Spacer(Modifier.height(14.dp))
        Text(model.label.value, color = Color.Black, fontSize = 22.sp, fontWeight = FontWeight.Black, maxLines = 1,
            overflow = TextOverflow.Ellipsis)
    }
}

/** The gradient, a light in the middle and Telegram's scattered pattern of the emoji. */
@Composable
private fun TGQRBackdrop(model: TGQRModel) {
    val gradient = model.gradient
    val style = model.style.value
    val marks = style?.marks.orEmpty()
    Box(Modifier.fillMaxSize().background(Brush.verticalGradient(gradient))) {
        Box(Modifier.fillMaxSize().background(Brush.radialGradient(listOf(Color.White.copy(alpha = 0.12f), Color.Transparent))))
        if (marks.isNotEmpty()) {
            val store = model.store
            val client = model.client
            // Share one frame clock for all occurrences of the same symbol. Read the
            // changing bitmap only when drawing, without rebuilding the entire grid.
            val frames = marks.distinctBy { it.key }.associate { mark ->
                mark.key to androidx.compose.runtime.key(mark.key) {
                    if (mark.id == null) standardFrame(store, mark.emoji, client = client)
                    else stickerFrame(store, client.resource("/sticker", mapOf("id" to mark.id)))
                }
            }
            BoxWithConstraints(Modifier.fillMaxSize()) {
                val step = 78.dp
                val rows = (maxHeight / step).toInt() + 2
                val columns = (maxWidth / step).toInt() + 2
                val sizes = listOf(40, 18, 28, 12, 34, 16)
                for (row in 0 until rows) for (column in 0 until columns) {
                    val side = sizes[(row * 2 + column * 3) % sizes.size].dp
                    val x = step * column + (if (row % 2 == 0) 0.dp else step / 2) - side / 2
                    val y = step * row + ((column * 17) % 23).dp - side / 2
                    // The emoji or gifts in turn.
                    val mark = marks[(row + column) % marks.size]
                    val frame = frames.getValue(mark.key)
                    val picture = mark.id?.let { model.patterns.value[it] }
                    Box(Modifier.offset(x, y).size(side).drawWithContent {
                        val image = frame.value
                        if (image == null) drawContent()
                        else drawImage(image, dstSize = IntSize(size.width.toInt(), size.height.toInt()))
                    }, contentAlignment = Alignment.Center) {
                        if (picture != null) androidx.compose.foundation.Image(picture, null, Modifier.fillMaxSize())
                        else if (style?.kind == "emoji") Text(mark.emoji, fontSize = (side.value * 0.75f).sp)
                    }
                }
            }
        }
    }
}

/** What is saved or shared: the background, the pattern and the card, drawn on a bitmap of 1080 × 1920. */
private fun tgQRPoster(model: TGQRModel): Bitmap {
    val width = 1080
    val height = 1920
    val bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
    val canvas = android.graphics.Canvas(bitmap)
    val colours = model.gradient
    canvas.drawRect(0f, 0f, width.toFloat(), height.toFloat(), Paint().apply {
        shader = LinearGradient(0f, 0f, 0f, height.toFloat(), colours[0].toArgb(), colours[1].toArgb(), Shader.TileMode.CLAMP)
    })
    val style = model.style.value
    val scale = width / 390f
    val marks = style?.marks.orEmpty()
    if (marks.isNotEmpty()) {
        val text = Paint(Paint.ANTI_ALIAS_FLAG).apply { textAlign = Paint.Align.CENTER }
        val step = 78 * scale
        val sizes = listOf(40, 18, 28, 12, 34, 16)
        for (row in 0 until (height / step).toInt() + 2) for (column in 0 until (width / step).toInt() + 2) {
            val side = sizes[(row * 2 + column * 3) % sizes.size] * scale
            val x = column * step + (if (row % 2 == 0) 0f else step / 2)
            val y = row * step + ((column * 17) % 23) * scale
            val mark = marks[(row + column) % marks.size]
            val pattern = mark.id?.let { model.patterns.value[it] }?.asAndroidBitmap()
            if (pattern != null) canvas.drawBitmap(pattern, null, RectF(x - side / 2, y - side / 2, x + side / 2, y + side / 2), null)
            else if (style?.kind == "emoji") { text.textSize = side * 0.8f; canvas.drawText(mark.emoji, x, y + side * 0.3f, text) }
        }
    }
    // The card: 300 points wide in a phone of 390, as the screen.
    val cardWidth = 300 * scale
    val padding = 26 * scale
    val codeSide = cardWidth - 2 * padding
    val cardHeight = padding + codeSide + 14 * scale + 30 * scale + 18 * scale
    val left = (width - cardWidth) / 2
    val top = (height - cardHeight) / 2
    canvas.drawRoundRect(RectF(left, top, left + cardWidth, top + cardHeight), 36 * scale, 36 * scale,
        Paint(Paint.ANTI_ALIAS_FLAG).apply { color = android.graphics.Color.WHITE })
    val matrix = model.matrix.value
    val count = matrix.size
    if (count > 0) {
        val cell = codeSide / count
        val ox = left + padding
        val oy = top + padding
        val black = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = android.graphics.Color.BLACK }
        val center = count / 2f
        matrix.forEachIndexed { row, cells ->
            cells.forEachIndexed { column, dark ->
                if (!dark || finder(row, column, count) || kotlin.math.hypot(row + 0.5f - center, column + 0.5f - center) < count * 0.13f) return@forEachIndexed
                val inset = cell * 0.06f
                canvas.drawRoundRect(RectF(ox + column * cell + inset, oy + row * cell + inset, ox + (column + 1) * cell - inset,
                    oy + (row + 1) * cell - inset), cell * 0.3f, cell * 0.3f, black)
            }
        }
        val ring = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = android.graphics.Color.BLACK; this.style = Paint.Style.STROKE; strokeWidth = cell }
        for ((row, column) in listOf(0 to 0, 0 to count - 7, count - 7 to 0)) {
            val x = ox + column * cell
            val y = oy + row * cell
            canvas.drawRoundRect(RectF(x + cell / 2, y + cell / 2, x + cell * 6.5f, y + cell * 6.5f), cell * 2, cell * 2, ring)
            canvas.drawRoundRect(RectF(x + cell * 2, y + cell * 2, x + cell * 5, y + cell * 5), cell, cell, black)
        }
        val cx = ox + codeSide / 2
        val cy = oy + codeSide / 2
        val plane = codeSide * 0.2f
        canvas.drawCircle(cx, cy, plane / 2, black)
        val r = plane * 0.24f
        canvas.drawPath(android.graphics.Path().apply {
            moveTo(cx + r, cy - r); lineTo(cx - r * 1.05f, cy - r * 0.05f); lineTo(cx - r * 0.1f, cy + r * 0.1f)
            lineTo(cx + r * 0.05f, cy + r * 1.05f); close()
        }, Paint(Paint.ANTI_ALIAS_FLAG).apply { color = android.graphics.Color.WHITE })
    }
    canvas.drawText(model.label.value, width / 2f, top + padding + codeSide + 14 * scale + 24 * scale,
        Paint(Paint.ANTI_ALIAS_FLAG).apply {
            color = android.graphics.Color.BLACK; textSize = 22 * scale; textAlign = Paint.Align.CENTER
            typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
        })
    return bitmap
}

/** «Add with QR code» (Contacts): the camera reads a code and the person's card opens; a login code asks first. */
@Composable
internal fun rememberScanPerson(store: TGStore): () -> Unit {
    val scope = rememberCoroutineScope()
    val links = androidx.compose.ui.platform.LocalUriHandler.current
    var question by remember { mutableStateOf<Pair<String, suspend () -> Unit>?>(null) }
    question?.let { (text, action) ->
        androidx.compose.material3.AlertDialog({ question = null },
            text = { Text(text) },
            confirmButton = { TextButton({ question = null; scope.launch { action() } }) { Text(store.t("Confirm")) } },
            dismissButton = { TextButton({ question = null }) { Text(store.t("Cancelar")) } })
    }
    return {
        scope.launch {
            tgScanQR(store, { text, action -> question = text to action }, { url -> runCatching { links.openUri(url) } }) { chat ->
                store.contacts.openProfile(chat)
            }
        }
    }
}

/** A round button of the screen. */
@Composable
private fun QRRound(description: String, side: Int = 50, click: () -> Unit, content: @Composable () -> Unit) {
    // 5.1: announced as buttons by TalkBack (the round controls had no role).
    Box(Modifier.size(side.dp).clip(CircleShape).background(Color.White.copy(alpha = 0.18f)).clickable(role = Role.Button, onClick = click)
        .semantics { contentDescription = description }, contentAlignment = Alignment.Center) { content() }
}

/** Shows `store.qrCode` over everything, full screen. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TGQRScreen(store: TGStore, request: TGQRRequest, modern: Boolean, close: () -> Unit) {
    val model = remember(request.id) { TGQRModel(store, request.peer) }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val clipboard = LocalClipboardManager.current
    val links = androidx.compose.ui.platform.LocalUriHandler.current
    val openLink: (String) -> Unit = { url -> runCatching { links.openUri(url) } }
    var panel by remember { mutableStateOf<String?>(null) }
    var sharing by remember { mutableStateOf(false) }
    var choosingEmoji by remember { mutableStateOf(false) }
    var question by remember { mutableStateOf<Pair<String, suspend () -> Unit>?>(null) }
    val t = store::t
    LaunchedEffect(request.id) { model.load() }
    Dialog(close, DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        Box(Modifier.fillMaxSize()) {
            TGQRBackdrop(model)
            Column(Modifier.fillMaxSize().systemBarsPadding().padding(horizontal = 16.dp)) {
                Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    QRRound(t("Close"), 44, close) { Icon(Icons.Filled.Close, null, tint = Color.White) }
                    Spacer(Modifier.weight(1f))
                    Box(Modifier.height(44.dp).clip(CircleShape).background(Color.White.copy(alpha = 0.18f)).clickable(role = Role.Button) {
                        scope.launch {
                            tgScanQR(store, { text, action -> question = text to action }, openLink) { chat ->
                                close()
                                store.contacts.openProfile(chat)
                            }
                        }
                    }.padding(horizontal = 16.dp), contentAlignment = Alignment.Center) {
                        Text(t("Scan QR code"), color = Color.White, fontSize = 16.sp)
                    }
                }
                Spacer(Modifier.weight(1f))
                if (model.loaded.value) {
                    TGQRCard(model, Modifier.align(Alignment.CenterHorizontally).width(if (panel == null) 300.dp else 220.dp))
                } else if (model.failed.value) {
                    TextButton({ scope.launch { model.load() } }, Modifier.align(Alignment.CenterHorizontally)) {
                        Text(t("Reintentar"), color = Color.White, fontSize = 17.sp)
                    }
                } else CircularProgressIndicator(Modifier.align(Alignment.CenterHorizontally), color = Color.White)
                Spacer(Modifier.weight(1f))
                panel?.let { QRPanel(store, model, it, openLink, { next -> scope.launch { model.choose(next) } }) { gift -> scope.launch { model.toggle(gift) } } }
                if (panel == null && model.style.value?.kind == "emoji") {
                    Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                        QRChosenEmoji(store, model, { mark -> scope.launch { model.toggle(mark) } }) { choosingEmoji = true }
                    }
                }
                Row(Modifier.fillMaxWidth().padding(bottom = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box {
                        QRRound(t("Share"), click = { sharing = true }) { Icon(Icons.Filled.Share, null, tint = Color.White) }
                        TGPlainDropdown(sharing, { sharing = false }) {
                            item(t("Copy link")) {
                                clipboard.setText(AnnotatedString(model.link.value))
                                store.showToast(t("Link copied."))
                            }
                            item(t("Share…")) { scope.launch { model.export("share", context.cacheDir) } }
                        }
                    }
                    Spacer(Modifier.weight(1f))
                    if (model.mine.value) {
                        Row(Modifier.height(50.dp).clip(CircleShape).background(Color.White.copy(alpha = 0.18f)).padding(horizontal = 6.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            QRLook(t("Colors"), TGModernIcons.Palette, panel == "colors") { panel = if (panel == "colors") null else "colors" }
                            QRLook(t("Emoji"), Icons.Filled.Face, model.style.value?.kind == "emoji") { panel = null; choosingEmoji = true }
                            QRLook(t("Gifts"), Icons.Filled.Favorite, panel == "gifts") {
                                panel = if (panel == "gifts") null else "gifts"
                                scope.launch { model.loadGifts() }
                            }
                            // Back to the colour alone: the emoji's colour stays; a gift goes back to Telegram's default.
                            val kind = model.style.value?.kind
                            if (kind == "emoji" || kind == "gift") {
                                QRLook(if (kind == "emoji") t("Remove emoji") else t("Remove gift"), Icons.Filled.Close, false) {
                                    val now = model.style.value
                                    val plain = if (now?.kind == "emoji" && now.color != 0) TGQRStyle("color", now.color) else null
                                    scope.launch { model.choose(plain) }
                                }
                            }
                        }
                        Spacer(Modifier.weight(1f))
                    }
                    QRRound(t("Save"), click = { scope.launch { model.export("save_gallery", context.cacheDir) } }) {
                        Icon(Icons.Filled.KeyboardArrowDown, null, tint = Color.White, modifier = Modifier.size(30.dp))
                    }
                }
            }
            // The app's notices would stay under this full screen.
            val state by store.state.collectAsState()
            if (modern) TGModernToast(store, state.toast, Modifier.align(Alignment.TopCenter))
            else TGToast(store, state.toast, Modifier.align(Alignment.BottomCenter))
        }
        if (choosingEmoji) {
            val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = !modern)
            val then: (() -> Unit) -> Unit = { after -> scope.launch { sheet.hide() }.invokeOnCompletion { choosingEmoji = false; after() } }
            TGStickerSheet(store, sheet, modern, TGMessageTool.Stickers(custom = true), then, { work -> store.launch(work) },
                { choosingEmoji = false }, pickTitle = t("Emoji"), pickEmoji = { id, alt ->
                    scope.launch { model.toggle(TGQRMark(alt, id.ifEmpty { null })) }
                })
        }
        question?.let { (text, action) ->
            androidx.compose.material3.AlertDialog({ question = null },
                text = { Text(text) },
                confirmButton = { TextButton({ question = null; scope.launch { action() } }) { Text(t("Confirm")) } },
                dismissButton = { TextButton({ question = null }) { Text(t("Cancelar")) } })
        }
    }
}

/** The emoji of the pattern: a touch takes one out; «+» adds another (up to TGQRStyle.MOST). */
@Composable
private fun QRChosenEmoji(store: TGStore, model: TGQRModel, remove: (TGQRMark) -> Unit, add: () -> Unit) {
    Row(Modifier.padding(bottom = 10.dp).height(50.dp).clip(CircleShape).background(Color.White.copy(alpha = 0.18f))
        .padding(horizontal = 10.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        val emojis = model.style.value?.emojis.orEmpty()
        emojis.forEach { mark ->
            Box(Modifier.size(38.dp).clickable(role = Role.Button) { remove(mark) }.semantics { contentDescription = store.t("Remove emoji") + " " + mark.emoji },
                contentAlignment = Alignment.Center) {
                if (mark.id != null) TGStickerImage(store, mark.id, mark.emoji, 26.dp, client = model.client)
                else TGReactionEmoji(store, mark.emoji, androidx.compose.ui.text.TextStyle(fontSize = 22.sp), 26.dp, model.client)
                Icon(Icons.Filled.Close, null, tint = Color.White, modifier = Modifier.align(Alignment.TopEnd).size(13.dp)
                    .clip(CircleShape).background(Color.Black.copy(alpha = 0.55f)))
            }
        }
        if (emojis.size < TGQRStyle.MOST) {
            Box(Modifier.size(38.dp).clickable(role = Role.Button, onClick = add).semantics { contentDescription = store.t("Add emoji") },
                contentAlignment = Alignment.Center) { Icon(Icons.Filled.Add, null, tint = Color.White) }
        }
    }
}

@Composable
private fun QRLook(description: String, icon: androidx.compose.ui.graphics.vector.ImageVector, on: Boolean, click: () -> Unit) {
    Box(Modifier.size(46.dp, 42.dp).clip(CircleShape).background(if (on) Color.White.copy(alpha = 0.2f) else Color.Transparent)
        .clickable(role = Role.Button, onClick = click).semantics { contentDescription = description }, contentAlignment = Alignment.Center) {
        Icon(icon, null, tint = Color.White)
    }
}

/** Telegram's «Colors» grid, or «Gifts» (or «No gifts yet»). */
@Composable
private fun QRPanel(store: TGStore, model: TGQRModel, panel: String, openLink: (String) -> Unit, choose: (TGQRStyle?) -> Unit,
                    toggleGift: (JSONObject) -> Unit) {
    val t = store::t
    Column(Modifier.fillMaxWidth().padding(bottom = 10.dp).clip(RoundedCornerShape(26.dp)).background(Color.Black.copy(alpha = 0.35f))
        .padding(14.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(10.dp)) {
        if (panel == "colors") {
            Text(t("Colors").uppercase(), color = Color.White.copy(alpha = 0.6f), fontSize = 13.sp)
            LazyVerticalGrid(GridCells.Fixed(6), Modifier.heightIn(max = 230.dp), horizontalArrangement = Arrangement.spacedBy(10.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)) {
                itemsIndexed(model.colors.value) { index, pair ->
                    val now = model.style.value
                    val chosen = now?.kind != "gift" && (now?.color ?: 0) == index
                    Box(Modifier.aspectRatio(1f).then(if (chosen) Modifier.border(2.5.dp, Color.White, CircleShape).padding(4.dp) else Modifier)
                        .clip(CircleShape).background(Brush.verticalGradient(pair.gradientOr(QR_DEFAULT)))
                        .clickable(role = Role.Button) {
                            // Under the emoji when there are some; Telegram's default for the first colour alone.
                            choose(if (now?.kind == "emoji") now.copy(color = index) else if (index == 0) null else TGQRStyle("color", index))
                        }
                        .semantics { contentDescription = t("Color") + " ${index + 1}" })
                }
            }
        } else {
            val gifts = model.gifts.value
            when {
                gifts == null -> CircularProgressIndicator(color = Color.White)
                gifts.isEmpty() -> {
                    Icon(Icons.Filled.Favorite, null, tint = Color.White.copy(alpha = 0.8f), modifier = Modifier.size(44.dp))
                    Text(t("No gifts yet"), color = Color.White, fontWeight = FontWeight.Bold)
                    Text(t("Use any collectible gift you own to design your QR code."), color = Color.White.copy(alpha = 0.65f), fontSize = 13.sp)
                    TextButton({ store.expectExternal(); openLink("https://fragment.com/gifts") }) { Text(t("Explore gifts")) }
                }
                else -> LazyRow(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    items(gifts) { gift ->
                        val colours = gift.optJSONArray("colors").strings().mapNotNull(::tgQRColour)
                        val chosen = model.style.value?.kind == "gift" && model.style.value?.gifts.orEmpty().any { it.optString("id") == gift.optString("id") }
                        Box(Modifier.size(86.dp, 96.dp).clip(RoundedCornerShape(16.dp))
                            .background(Brush.verticalGradient(colours.gradientOr(listOf(Color.Gray, Color.Black))))
                            .then(if (chosen) Modifier.border(2.5.dp, Color.White, RoundedCornerShape(16.dp)) else Modifier)
                            .clickable(role = Role.Button) { toggleGift(gift) }
                            .semantics { contentDescription = gift.optString("title") }, contentAlignment = Alignment.Center) {
                            gift.optString("emoji").takeIf { it.isNotEmpty() && !gift.isNull("emoji") }?.let {
                                TGStickerImage(store, it, "🎁", 56.dp, client = model.client)
                            }
                        }
                    }
                }
            }
        }
    }
}
