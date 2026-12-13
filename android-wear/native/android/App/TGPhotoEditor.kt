package org.tgas.nativeui

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.media.ExifInterface
import android.os.Build
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import java.io.File
import java.net.URL
import java.nio.ByteBuffer
import kotlin.math.*
import kotlinx.coroutines.*

private val inks = listOf(Color(0xffef4444), Color(0xff288aff), Color(0xff23c761), Color.White, Color.Black)
private enum class PhotoTool(val label: String) {
    CROP("Free crop"), ROTATE("Rotate"), PEN("Pencil"), TEXT("Text")
}

/** Points are fractions of the picture at that step, independent of preview/export resolution. */
private data class Edit(val tool: PhotoTool, val points: List<Offset> = emptyList(), val ink: Int = 0, val text: String = "")

private fun decodePhoto(bytes: ByteArray, limit: Int): Bitmap {
    if (Build.VERSION.SDK_INT >= 28) {
        return ImageDecoder.decodeBitmap(ImageDecoder.createSource(ByteBuffer.wrap(bytes))) { decoder, info, _ ->
            decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            val scale = limit.toFloat() / max(info.size.width, info.size.height)
            if (scale < 1) decoder.setTargetSize(max(1, (info.size.width * scale).roundToInt()), max(1, (info.size.height * scale).roundToInt()))
        }
    }
    val options = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
    options.inJustDecodeBounds = false
    while (max(options.outWidth, options.outHeight) / options.inSampleSize > limit) options.inSampleSize *= 2
    val original = requireNotNull(BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options))
    val orientation = bytes.inputStream().use { ExifInterface(it).getAttributeInt(ExifInterface.TAG_ORIENTATION, 1) }
    val matrix = Matrix()
    when (orientation) {
        3, 4 -> matrix.setRotate(180f)
        5, 6 -> matrix.setRotate(90f)
        7, 8 -> matrix.setRotate(-90f)
    }
    if (orientation in listOf(2, 4, 5, 7)) matrix.postScale(-1f, 1f)
    return Bitmap.createBitmap(original, 0, 0, original.width, original.height, matrix, true)
}

/** Compose the geometry first. One output bitmap suffices regardless of the undo history. */
private fun renderPhoto(source: Bitmap, edits: List<Edit>): Bitmap {
    if (edits.isEmpty()) return source
    var w = source.width
    var h = source.height
    val transform = Matrix()
    for (edit in edits) {
        val width = w
        val height = h
        when (edit.tool) {
            PhotoTool.ROTATE -> {
                transform.postRotate(90f)
                transform.postTranslate(height.toFloat(), 0f)
                w = height
                h = width
            }
            PhotoTool.CROP -> {
                val points = edit.points.map { Offset(it.x * width, it.y * height) }
                val x = min(points.first().x, points.last().x)
                val y = min(points.first().y, points.last().y)
                w = max(1, abs(points.first().x - points.last().x).roundToInt())
                h = max(1, abs(points.first().y - points.last().y).roundToInt())
                transform.postTranslate(-x, -y)
            }
            else -> Unit
        }
    }
    val target = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
    val canvas = android.graphics.Canvas(target)
    canvas.concat(transform)
    canvas.drawBitmap(source, 0f, 0f, null)
    w = source.width
    h = source.height
    for (edit in edits) {
        val points = edit.points.map { Offset(it.x * w, it.y * h) }
        val unit = min(w, h)
        val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = inks[edit.ink].toArgb() }
        when (edit.tool) {
            PhotoTool.ROTATE -> {
                canvas.rotate(-90f)
                canvas.translate(-h.toFloat(), 0f)
                val swap = w
                w = h
                h = swap
            }
            PhotoTool.CROP -> {
                val first = points.first()
                val last = points.last()
                canvas.translate(min(first.x, last.x), min(first.y, last.y))
                w = max(1, abs(first.x - last.x).roundToInt())
                h = max(1, abs(first.y - last.y).roundToInt())
            }
            PhotoTool.PEN -> {
                paint.strokeWidth = max(1f, unit / 85f)
                paint.strokeCap = Paint.Cap.ROUND
                paint.strokeJoin = Paint.Join.ROUND
                paint.style = Paint.Style.STROKE
                val path = Path()
                path.moveTo(points.first().x, points.first().y)
                points.forEach { path.lineTo(it.x, it.y) }
                canvas.drawPath(path, paint)
                canvas.drawPoint(points.first().x, points.first().y, paint)
            }
            PhotoTool.TEXT -> {
                paint.textSize = unit * 0.09f
                paint.isFakeBoldText = true
                paint.textSize *= min(1f, w * 0.96f / max(1f, paint.measureText(edit.text)))
                val width = paint.measureText(edit.text)
                val x = (points.last().x - width / 2).coerceIn(0f, max(0f, w - width))
                val y = (points.last().y - (paint.ascent() + paint.descent()) / 2).coerceIn(-paint.ascent(), max(-paint.ascent(), h - paint.descent()))
                paint.setShadowLayer(paint.textSize / 20, 0f, 0f, if (edit.ink == 4) Color.White.toArgb() else Color.Black.toArgb())
                canvas.drawText(edit.text, x, y, paint)
            }
        }
    }
    return target
}

/** A photo staged over the composer: the edit replaces it in its place. */
@Composable
internal fun TGPhotoEditor(store: TGStore, photo: TGAttachment, close: () -> Unit) =
    TGPhotoEditor(store, store.client.resource("/staged", mapOf("key" to photo.key)), close) {
        store.conversation.replacePhoto(photo, it)
    }

/** 4.0.2: any picture at [source] (a photo already sent, opened in the viewer); [apply] decides where the edit goes. */
@Composable
internal fun TGPhotoEditor(store: TGStore, source: String, close: () -> Unit, apply: suspend (File) -> Boolean) {
    val theme = LocalTGTheme.current
    val cache = LocalContext.current.cacheDir
    val scope = rememberCoroutineScope()
    var bytes by remember { mutableStateOf<ByteArray?>(null) }
    var base by remember { mutableStateOf<Bitmap?>(null) }
    var preview by remember { mutableStateOf<Bitmap?>(null) }
    var edits by remember { mutableStateOf(emptyList<Edit>()) }
    var tool by remember { mutableStateOf(PhotoTool.PEN) }
    var ink by remember { mutableIntStateOf(0) }
    var text by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    LaunchedEffect(source) {
        try {
            val data = withContext(Dispatchers.IO) { URL(source).openStream().use { it.readBytes() } }
            bytes = data
            base = withContext(Dispatchers.Default) { decodePhoto(data, 1280) }
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            failed = true
        }
    }
    LaunchedEffect(base, edits) {
        val source = base ?: return@LaunchedEffect
        val steps = edits
        preview = withContext(Dispatchers.Default) { renderPhoto(source, steps) }
    }
    fun save() {
        val data = bytes ?: return
        val steps = edits
        busy = true
        scope.launch {
            try {
                val file = File.createTempFile("photo", ".png", cache)
                try {
                    withContext(Dispatchers.IO) {
                        val image = renderPhoto(decodePhoto(data, 4096), steps)
                        file.outputStream().use { check(image.compress(Bitmap.CompressFormat.PNG, 100, it)) }
                    }
                    if (apply(file)) close() else failed = true
                } finally { file.delete() }
            } catch (e: Exception) {
                if (e is CancellationException) throw e
                failed = true
            } finally { busy = false }
        }
    }
    Dialog({ if (!busy) close() }, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        val focus = LocalFocusManager.current
        Column(Modifier.fillMaxSize().background(theme.background).safeDrawingPadding().imePadding().padding(horizontal = 10.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                TextButton(close, enabled = !busy) { Text(store.t("Cancelar"), color = theme.controlStrong) }
                TextButton({ edits = edits.dropLast(1) }, enabled = edits.isNotEmpty() && !busy) {
                    Text(store.t("Undo"), color = if (edits.isEmpty()) theme.muted else theme.controlStrong)
                }
                TextButton(::save, enabled = edits.isNotEmpty() && !busy) {
                    Text(store.t("Save"), color = if (edits.isEmpty()) theme.muted else theme.controlStrong)
                }
            }
            if (failed) Text(store.t("Error"), color = theme.danger)
            Box(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                preview?.let { image ->
                    if (!busy) PhotoCanvas(image, tool, ink, text) { edit ->
                        focus.clearFocus()
                        edits = edits + edit
                        if (edit.tool == PhotoTool.TEXT) text = ""
                    }
                }
                if (busy || (preview == null && !failed)) TGSpinner(theme.strong)
            }
            if (tool == PhotoTool.TEXT) {
                OutlinedTextField(text, { text = it }, singleLine = true, label = { Text(store.t("Text")) },
                    textStyle = theme.style(TGTextStyle.BODY), modifier = Modifier.fillMaxWidth())
                Text(store.t("Choose Text, then click the image to place it. Undo removes the last edit."),
                    style = theme.style(TGTextStyle.CAPTION2, color = theme.secondary))
            }
            if (tool != PhotoTool.CROP) Row {
                inks.forEachIndexed { index, color ->
                    val label = if (index < 3) store.t(listOf("Red", "Blue", "Green")[index]) else if (index == 3) "⚪" else "⚫"
                    Box(Modifier.size(44.dp).clickable(role = Role.RadioButton) { ink = index }
                        .semantics { contentDescription = label; selected = ink == index }.padding(5.dp)
                        .border(2.dp, if (ink == index) theme.strong else Color.Transparent, CircleShape)
                        .padding(4.dp).border(1.dp, theme.muted, CircleShape).background(color, CircleShape))
                }
            }
            Row(Modifier.fillMaxWidth()) {
                PhotoTool.entries.forEach { mode ->
                    Box(Modifier.weight(1f).heightIn(min = 52.dp)
                        .background(if (tool == mode) theme.selected else Color.Transparent, theme.buttonShape)
                        .clickable(enabled = !busy, role = Role.Button) {
                            focus.clearFocus()
                            if (mode == PhotoTool.ROTATE) edits = edits + Edit(mode) else tool = mode
                        }.semantics { selected = tool == mode }, contentAlignment = Alignment.Center) {
                        Text(store.t(mode.label), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.controlStrong))
                    }
                }
            }
        }
    }
}

@Composable
private fun PhotoCanvas(image: Bitmap, tool: PhotoTool, ink: Int, text: String, commit: (Edit) -> Unit) {
    val points = remember(image, tool) { mutableStateListOf<Offset>() }
    Box(Modifier.aspectRatio(image.width.toFloat() / image.height)
        .pointerInput(image, tool, ink, text) {
            awaitEachGesture {
                val down = awaitFirstDown()
                points.clear()
                points.add(down.position)
                do {
                    val change = awaitPointerEvent().changes.firstOrNull { it.id == down.id } ?: break
                    points.add(Offset(change.position.x.coerceIn(0f, size.width.toFloat()), change.position.y.coerceIn(0f, size.height.toFloat())))
                    change.consume()
                } while (change.pressed)
                val path = points.map { Offset(it.x / size.width, it.y / size.height) }
                val delta = path.last() - path.first()
                when (tool) {
                    PhotoTool.CROP -> if (abs(delta.x) * image.width >= 8 && abs(delta.y) * image.height >= 8)
                        commit(Edit(tool, listOf(path.first(), path.last())))
                    PhotoTool.TEXT -> if (text.isNotBlank()) commit(Edit(tool, listOf(path.last()), ink, text))
                    PhotoTool.PEN -> commit(Edit(tool, path, ink))
                    else -> Unit
                }
                points.clear()
            }
        }) {
        Image(image.asImageBitmap(), null, modifier = Modifier.matchParentSize())
        Canvas(Modifier.matchParentSize()) {
            if (points.isEmpty()) return@Canvas
            if (tool == PhotoTool.CROP) {
                val a = points.first()
                val b = points.last()
                val origin = Offset(min(a.x, b.x), min(a.y, b.y))
                val box = androidx.compose.ui.geometry.Size(abs(a.x - b.x), abs(a.y - b.y))
                drawRect(Color.White.copy(alpha = 0.25f), origin, box)
                drawRect(Color.White, origin, box, style = Stroke(2.dp.toPx()))
            } else if (tool == PhotoTool.PEN) {
                for (i in 1 until points.size) drawLine(inks[ink], points[i - 1], points[i], size.minDimension / 85)
            }
        }
    }
}
