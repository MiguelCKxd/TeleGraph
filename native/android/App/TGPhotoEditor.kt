package org.tgas.nativeui

import android.graphics.Bitmap
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import java.io.File
import java.net.URI
import kotlin.math.*
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.conflate

internal enum class PhotoPanel(val label: String) { SEND("Preview and edit"), CROP("Crop"), DRAW("Draw"), ADJUST("Adjust") }

/** History snapshots refer to strokes and stamps, never to copies of the image. A continuous
 * slider drag or a typed word makes one change. The back button can discard a whole section. */
internal class PhotoStudio {
    var edits by mutableStateOf(PhotoEdits())
        private set
    var panel by mutableStateOf(PhotoPanel.SEND)
        private set
    private var before = edits
    private var historyBefore = emptyList<PhotoEdits>()
    private val undo = mutableStateListOf<PhotoEdits>()
    private var editing: Any? = null
    val canUndo get() = undo.isNotEmpty()
    var ink by mutableStateOf(PhotoInk())
    var selected by mutableIntStateOf(-1)
    var lettering by mutableStateOf(PhotoLettering())
    var textOpen by mutableStateOf(false)
    var cropAspect by mutableStateOf<Float?>(null)
    var movingBlur by mutableStateOf(false)
    val layer get() = edits.layers.getOrNull(selected)

    fun change(next: PhotoEdits, group: Any? = null) {
        if (next == edits) return
        if (group == null || editing != group) {
            if (undo.size == 50) undo.removeAt(0)
            undo.add(edits)
        }
        editing = group
        edits = next
    }

    fun open(value: PhotoPanel) {
        before = edits
        historyBefore = if (value == PhotoPanel.SEND) emptyList() else undo.toList()
        panel = value
        editing = null
        cropAspect = null
        movingBlur = false
        select(-1)
    }

    fun back() {
        undo.clear()
        undo.addAll(historyBefore)
        edits = before
        open(PhotoPanel.SEND)
    }

    fun undo() {
        if (!canUndo) return
        edits = undo.removeAt(undo.lastIndex)
        editing = null
        cropAspect = null
        select(-1)
    }

    fun select(index: Int) {
        selected = index
        textOpen = layer?.let { it.sticker == null && !it.emoji } == true
        lettering = if (textOpen) requireNotNull(layer).text else PhotoLettering(color = ink.color)
    }

    fun add(layer: PhotoLayer) {
        change(edits.copy(layers = edits.layers + layer))
        select(edits.layers.lastIndex)
    }

    fun replace(layer: PhotoLayer, group: Any? = null) {
        if (selected !in edits.layers.indices) return
        change(edits.copy(layers = edits.layers.toMutableList().apply { set(selected, layer) }), group)
    }

    fun remove() {
        if (selected in edits.layers.indices) change(edits.copy(layers = edits.layers.filterIndexed { i, _ -> i != selected }))
        select(-1)
    }

    fun write(text: PhotoLettering) {
        lettering = text
        when {
            layer != null -> replace(requireNotNull(layer).copy(text = text), "text-$selected")
            text.content.isNotBlank() -> add(PhotoLayer(edits.frame, text = text))
        }
    }

    fun tune(tuning: PhotoTuning, group: Any? = null) = change(edits.copy(tuning = tuning), group)
    fun crop(frame: PhotoFrame, group: Any? = null) = change(edits.copy(frame = frame), group)
}

/** A staged photo can be saved back into its exact slot. The send action identifies an
 * album by its file count and checks the same attachments are still there before submitting. */
@Composable
internal fun TGPhotoEditor(store: TGStore, photo: TGAttachment, close: () -> Unit) {
    val chat = store.conversation
    val input = remember(photo.key) { chat.photoInput() }
    val start = remember(photo.key) { chat.state.value }
    val source = remember(photo.key) { store.client.resource("/staged", mapOf("key" to photo.key)) }
    PhotoEditor(store, source, close, input?.text, start.photoQuality, start.attachments.size) {
            file, caption, quality, send ->
        if (input == null || chat.photoInput() != input || photo !in start.attachments ||
            chat.state.value.attachments != start.attachments) false
        else if (file != null && !chat.replacePhoto(photo, file)) false
        else {
            val current = chat.state.value.attachments
            val unchanged = current.size == start.attachments.size &&
                start.attachments.indices.all { start.attachments[it] == photo || start.attachments[it] == current[it] }
            if (!unchanged || !chat.photoCaption(input, caption, quality, send)) false
            else {
                // submit restores the draft on error. Keep it even if replacing the photo removed its old UI.
                if (send) chat.submit()
                true
            }
        }
    }
}

/** A photo opened in the viewer can replace the original message or go to a new draft.
 * The existing callback owns this choice, including the original caption on replacement. */
@Composable
internal fun TGPhotoEditor(store: TGStore, source: String, close: () -> Unit, apply: suspend (File) -> Boolean) {
    PhotoEditor(store, source, close, null, "original", 0) { file, _, _, _ -> file != null && apply(file) }
}

private suspend fun exportPhoto(original: File, output: File, edits: PhotoEdits) = withContext(Dispatchers.Default) {
    // Limit simultaneous decoded source, destination and a possible eraser layer on small heaps.
    val budget = sqrt(Runtime.getRuntime().maxMemory() / 24.0).toInt().coerceIn(1536, 4096)
    val base = decodePhoto(original, budget)
    try {
        val projection = PhotoProjection(base, edits.frame)
        val result = projection.filtered(edits.tuning)
        try {
            ensureActive()
            projection.decorate(android.graphics.Canvas(result), edits)
            output.outputStream().use { check(result.compress(Bitmap.CompressFormat.PNG, 100, it)) }
        } finally { result.recycle() }
    } finally { base.recycle() }
}

@Composable
private fun PhotoEditor(
    store: TGStore, source: String, close: () -> Unit, initialCaption: String?, initialQuality: String, files: Int,
    apply: suspend (File?, String, String, Boolean) -> Boolean
) {
    val cache = LocalContext.current.cacheDir
    val studio = remember(source) { PhotoStudio() }
    val shell by store.state.collectAsState()
    val revision = remember { shell.revision }
    val scope = rememberCoroutineScope()
    var original by remember(source) { mutableStateOf<File?>(null) }
    var base by remember(source) { mutableStateOf<Bitmap?>(null) }
    var caption by remember(source) { mutableStateOf(initialCaption.orEmpty()) }
    var quality by remember(source) { mutableStateOf(initialQuality) }
    var busy by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    val theme = LocalTGTheme.current
    LaunchedEffect(shell.revision) { if (shell.revision != revision) close() }
    LaunchedEffect(source) {
        var file: File? = null
        try {
            val decoded = withContext(Dispatchers.IO) {
                val local = File.createTempFile("photo-source-", ".img", cache)
                file = local
                val connection = URI(source).toURL().openConnection()
                connection.connectTimeout = 8_000
                connection.readTimeout = 30_000
                connection.getInputStream().use { input -> local.outputStream().use { output -> input.copyTo(output) } }
                decodePhoto(local, 1120)
            }
            base = decoded
            original = file
            awaitCancellation()
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            failed = true
        } finally { file?.delete() }
    }

    fun save(send: Boolean) {
        val local = original ?: return
        if (busy) return
        val edits = studio.edits
        busy = true
        failed = false
        scope.launch {
            var file: File? = null
            try {
                if (edits != PhotoEdits() || initialCaption == null) {
                    val output = File.createTempFile("photo-", ".png", cache)
                    file = output
                    exportPhoto(local, output, edits)
                }
                ensureActive()
                if (store.state.value.revision != revision) return@launch
                // The selected thumbnail disappears as soon as its replacement is staged. Finish
                // the requested caption/send in the same session, even on recomposition.
                val success = withContext(NonCancellable) { apply(file, caption, quality, send) }
                if (success) close() else failed = true
            } catch (e: Exception) {
                if (e is CancellationException) throw e
                failed = true
            } finally {
                file?.delete()
                busy = false
            }
        }
    }

    fun back() {
        if (busy) return
        if (studio.panel == PhotoPanel.SEND) close() else studio.back()
    }

    Dialog(::back, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        val focus = LocalFocusManager.current
        MaterialTheme(colorScheme = darkColorScheme(primary = photoBlue, surface = photoPanel)) {
            Box(Modifier.fillMaxSize().background(Color.Black).safeDrawingPadding().imePadding()) {
                Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
                    Row(Modifier.fillMaxWidth().background(photoPanel).padding(horizontal = 4.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        if (studio.panel == PhotoPanel.SEND) {
                            IconButton(::back) {
                                Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Cancelar"), tint = Color.White)
                            }
                        } else TextButton(::back) { Text(store.t("Cancelar"), maxLines = 1) }
                        Spacer(Modifier.weight(1f))
                        TextButton(studio::undo, enabled = studio.canUndo && !busy) { Text(store.t("Undo"), maxLines = 1) }
                        Spacer(Modifier.weight(1f))
                        TextButton({
                            focus.clearFocus()
                            if (studio.panel == PhotoPanel.SEND) save(false) else {
                                if (studio.textOpen && studio.lettering.content.isBlank()) studio.remove()
                                studio.open(PhotoPanel.SEND)
                            }
                        }, enabled = base != null && !busy) {
                            Text(store.t(if (studio.panel == PhotoPanel.SEND) "Save" else "Done"), maxLines = 1)
                        }
                    }
                    if (failed) Text(store.t("Error"), color = Color(0xffff746d))
                    Box(Modifier.fillMaxWidth().weight(1f), contentAlignment = Alignment.Center) {
                        base?.let { bitmap ->
                            Row(Modifier.fillMaxSize(), verticalAlignment = Alignment.CenterVertically) {
                                if (studio.panel == PhotoPanel.DRAW && studio.layer == null && !studio.textOpen) {
                                    PhotoThickness(store, studio)
                                }
                                Box(Modifier.weight(1f).fillMaxHeight(), contentAlignment = Alignment.Center) {
                                    PhotoCanvas(bitmap, studio)
                                }
                            }
                        }
                        if (base == null && !failed) CircularProgressIndicator()
                    }
                    BoxWithConstraints(Modifier.fillMaxWidth().background(photoPanel)) {
                        val maxPanel = maxHeight * .46f
                        Column(Modifier.fillMaxWidth().heightIn(max = maxPanel).verticalScroll(rememberScrollState())
                            .padding(horizontal = 8.dp, vertical = 4.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                            when (studio.panel) {
                                PhotoPanel.SEND -> {
                                    if (initialCaption != null) {
                                        OutlinedTextField(caption, { caption = it }, Modifier.fillMaxWidth(), maxLines = 3,
                                            shape = RoundedCornerShape(if (theme.modern) 22.dp else 4.dp),
                                            placeholder = { Text(store.t("Add a caption")) })
                                    }
                                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                        Row(Modifier.weight(1f).horizontalScroll(rememberScrollState()),
                                            verticalAlignment = Alignment.CenterVertically) {
                                            PhotoPanel.entries.drop(1).forEach { mode ->
                                                PhotoToolButton(store.t(mode.label), mode) { focus.clearFocus(); studio.open(mode) }
                                            }
                                            if (initialCaption != null) QualityMenu(store, quality) { quality = it }
                                        }
                                        if (files > 0 && initialCaption != null) {
                                            Box {
                                                IconButton({ save(true) }, enabled = !busy && base != null,
                                                    modifier = Modifier.size(44.dp).clip(CircleShape).background(photoBlue)) {
                                                    Icon(Icons.AutoMirrored.Filled.Send,
                                                        store.t("Enviar") + if (files > 1) " · $files" else "", tint = Color.Black)
                                                }
                                                if (files > 1) Text(files.toString(), color = Color.Black,
                                                    modifier = Modifier.align(Alignment.TopEnd).background(Color.White, CircleShape)
                                                        .padding(horizontal = 4.dp))
                                            }
                                        }
                                    }
                                }
                                PhotoPanel.CROP -> base?.let { PhotoCropControls(store, studio, it.width, it.height) }
                                PhotoPanel.DRAW -> PhotoDrawingControls(store, studio)
                                PhotoPanel.ADJUST -> PhotoAdjustmentControls(store, studio)
                            }
                        }
                    }
                }
                if (busy) Box(Modifier.matchParentSize().background(Color.Black.copy(.7f))
                    .pointerInput(Unit) { awaitPointerEventScope { while (true) awaitPointerEvent().changes.forEach { it.consume() } } },
                    contentAlignment = Alignment.Center) { CircularProgressIndicator() }
            }
        }
    }
}

@Composable
private fun QualityMenu(store: TGStore, quality: String, set: (String) -> Unit) {
    var menu by remember { mutableStateOf(false) }
    Box {
        PhotoButton(if (quality == "original") store.t("Original") else "HD", quality != "sd") { menu = true }
        DropdownMenu(menu, { menu = false }) {
            TGAttachment.QUALITIES.forEach { (key, name) ->
                DropdownMenuItem({ Text(store.t(name), color = if (key == quality) photoBlue else Color.White) },
                    { menu = false; set(key) })
            }
        }
    }
}

private fun Offset.fraction(w: Int, h: Int) = Offset((x / w).coerceIn(0f, 1f), (y / h).coerceIn(0f, 1f))

@Composable
private fun PhotoCanvas(photo: Bitmap, studio: PhotoStudio) {
    val crop = studio.panel == PhotoPanel.CROP
    val edits = studio.edits
    val frame = if (crop) edits.frame.copy(box = PhotoBox()) else edits.frame
    val projection = remember(photo, frame) { PhotoProjection(photo, frame) }
    val focus = LocalFocusManager.current
    val original = remember(photo) { photo.asImageBitmap() }
    var preview by remember(photo) { mutableStateOf(original) }
    var cropPreview by remember { mutableStateOf<PhotoBox?>(null) }
    var active by remember { mutableStateOf<PhotoStroke?>(null) }
    // Let one render finish while keeping only the latest request. Restarting a job
    // for every pointer event used to starve the preview on slower devices.
    val request by rememberUpdatedState(projection to edits.tuning)
    LaunchedEffect(photo) {
        snapshotFlow { request }.conflate().collect { (view, tuning) ->
            preview = if (view.frame == PhotoFrame() && !tuning.hasColourEdits && !tuning.blurs) original
                else withContext(Dispatchers.Default) { view.filtered(tuning).asImageBitmap() }
        }
    }
    val gesture = Modifier.pointerInput(projection, studio.panel) {
        awaitEachGesture {
            val down = awaitFirstDown()
            val image = studio.edits
            val start = down.position.fraction(size.width, size.height)
            val index = if (studio.panel == PhotoPanel.DRAW) image.layers.indexOfLast { projection.contains(it, start) } else -1
            val moving = index >= 0
            val drawing = studio.panel == PhotoPanel.DRAW && !moving && !studio.textOpen && studio.layer == null
            val blur = studio.movingBlur && image.tuning.blur != PhotoBlur.OFF
            val box = image.frame.box
            val dx = 24.dp.toPx() / size.width
            val dy = 24.dp.toPx() / size.height
            val nearLeft = abs(start.x - box.left) < dx
            val nearTop = abs(start.y - box.top) < dy
            val corner = (nearLeft || abs(start.x - box.right) < dx) && (nearTop || abs(start.y - box.bottom) < dy)
            val pan = box != PhotoBox() && !corner && start.x in box.left..box.right && start.y in box.top..box.bottom
            val origin = if (corner) Offset(if (nearLeft) box.right else box.left, if (nearTop) box.bottom else box.top) else start
            // SnapshotStateList.toList shares immutable storage with the pending stroke.
            val points = mutableStateListOf(start)
            val group = Any()
            if (moving) {
                if (studio.selected != index) studio.select(index)
            } else if (studio.panel == PhotoPanel.DRAW && !drawing) {
                focus.clearFocus()
                studio.select(-1)
            }
            if (blur) studio.tune(image.tuning.copy(centerX = start.x, centerY = start.y), group)
            try {
                do {
                    val event = awaitPointerEvent()
                    val first = event.changes.first()
                    val at = first.position.fraction(size.width, size.height)
                    when {
                        crop -> {
                            val rect = if (pan) box.move(at.x - start.x, at.y - start.y)
                            else PhotoBox.drag(origin.x, origin.y, at.x, at.y, studio.cropAspect)
                            if (rect.width >= .04f && rect.height >= .04f) cropPreview = rect
                        }
                        moving -> {
                            val layer = studio.layer ?: break
                            val delta = event.calculatePan()
                            val p = event.calculateCentroid(useCurrent = false)
                            if (p != Offset.Unspecified) {
                                val change = projection.toLayer(layer, (p + delta).fraction(size.width, size.height)) -
                                    projection.toLayer(layer, p.fraction(size.width, size.height))
                                val pos = layer.at + change
                                studio.replace(layer.copy(at = Offset(pos.x.coerceIn(0f, 1f), pos.y.coerceIn(0f, 1f)),
                                    scale = (layer.scale * event.calculateZoom()).coerceIn(.18f, 4f),
                                    rotation = (layer.rotation + event.calculateRotation()) % 360f), group)
                            }
                        }
                        drawing && at != points.last() -> {
                            points.add(at)
                            active = PhotoStroke(image.frame, studio.ink, points.toList())
                        }
                        blur -> studio.tune(image.tuning.copy(centerX = at.x, centerY = at.y), group)
                    }
                    event.changes.forEach { it.consume() }
                } while (event.changes.any { it.pressed })
                if (drawing) studio.change(image.copy(strokes = image.strokes + PhotoStroke(image.frame, studio.ink, points.toList())))
                cropPreview?.let { studio.crop(image.frame.copy(box = it)) }
            } finally {
                active = null
                cropPreview = null
            }
        }
    }
    Canvas(Modifier.aspectRatio(projection.width.toFloat() / projection.height).clipToBounds().then(gesture)) {
        drawImage(preview, dstSize = androidx.compose.ui.unit.IntSize(size.width.roundToInt(), size.height.roundToInt()))
        val canvas = drawContext.canvas.nativeCanvas
        canvas.save()
        canvas.clipRect(0f, 0f, size.width, size.height)
        canvas.scale(size.width / projection.width, size.height / projection.height)
        projection.decorate(canvas, edits, studio.selected, active)
        canvas.restore()
        if (studio.movingBlur && edits.tuning.blur != PhotoBlur.OFF) {
            val tuning = edits.tuning
            val center = Offset(size.width * tuning.centerX, size.height * tuning.centerY)
            val a = tuning.angle * (PI / 180).toFloat()
            val along = Offset(cos(a), sin(a)) * size.maxDimension * 2f
            val guide = Color.White.copy(alpha = .8f)
            drawCircle(guide, 4.dp.toPx(), center)
            for (r in listOf(tuning.radius, tuning.radius + .16f)) {
                val radius = size.minDimension * r
                if (tuning.blur == PhotoBlur.RADIAL) {
                    drawCircle(guide, radius, center, style = Stroke(1.dp.toPx()))
                } else for (sign in listOf(-1f, 1f)) {
                    val origin = center + Offset(-sin(a), cos(a)) * (radius * sign)
                    drawLine(guide, origin - along, origin + along, 1.dp.toPx())
                }
            }
        }
        if (crop) {
            val b = cropPreview ?: edits.frame.box
            val left = b.left * size.width
            val top = b.top * size.height
            val width = b.width * size.width
            val height = b.height * size.height
            val shade = Color.Black.copy(alpha = .58f)
            drawRect(shade, size = Size(size.width, top))
            drawRect(shade, Offset(0f, top + height), Size(size.width, size.height - top - height))
            drawRect(shade, Offset(0f, top), Size(left, height))
            drawRect(shade, Offset(left + width, top), Size(size.width - left - width, height))
            drawRect(Color.White, Offset(left, top), Size(width, height), style = Stroke(1.dp.toPx()))
            for (i in 1..2) {
                val x = left + i * width / 3
                val y = top + i * height / 3
                drawLine(Color.White.copy(alpha = .6f), Offset(x, top), Offset(x, top + height))
                drawLine(Color.White.copy(alpha = .6f), Offset(left, y), Offset(left + width, y))
            }
            for (x in listOf(left, left + width)) for (y in listOf(top, top + height)) {
                val a = min(18.dp.toPx(), width / 3)
                val b = min(18.dp.toPx(), height / 3)
                drawLine(Color.White, Offset(x, y), Offset(x + if (x == left) a else -a, y), 5.dp.toPx())
                drawLine(Color.White, Offset(x, y), Offset(x, y + if (y == top) b else -b), 5.dp.toPx())
            }
        }
    }
}
