package org.tgas.nativeui

import android.graphics.Bitmap
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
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
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.IntSize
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
    var objectMenu by mutableStateOf(false)
    var picking by mutableStateOf(false)
    var textFocus by mutableIntStateOf(0)
        private set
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
        picking = false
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
        objectMenu = false
        selected = index
        textOpen = false
        lettering = layer?.takeIf { it.isText }?.text ?: PhotoLettering(color = ink.color)
    }

    fun editText(index: Int) {
        if (panel != PhotoPanel.DRAW) open(PhotoPanel.DRAW)
        select(index)
        textOpen = true
        textFocus++
        editing = null
    }

    fun add(layer: PhotoLayer) {
        change(edits.copy(layers = edits.layers + layer))
        select(edits.layers.lastIndex)
    }

    fun duplicate() {
        val original = layer ?: return
        add(original.duplicate())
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
            text.content.isNotBlank() -> {
                add(PhotoLayer(edits.frame, text = text))
                textOpen = true
            }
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
    val source = remember(photo.key, LocalTGResourceKey.current) { store.client.resource("/staged", mapOf("key" to photo.key)) }
    // 4.3: a photo of several but the first has a text of its own (seen in the viewer); the first's is the composer's.
    val own = remember(photo.key) { start.ownsCaption(photo.key) }
    PhotoEditor(store, source, close, if (own) start.photoCaptions[photo.key].orEmpty() else input?.text,
        start.photoQuality, start.attachments.size) { file, caption, quality, send ->
        if (input == null || chat.photoInput() != input || photo !in start.attachments ||
            chat.state.value.attachments != start.attachments) false
        else if (file != null && !chat.replacePhoto(photo, file)) false
        else {
            val current = chat.state.value.attachments
            val unchanged = current.size == start.attachments.size &&
                start.attachments.indices.all { start.attachments[it] == photo || start.attachments[it] == current[it] }
            val slot = start.attachments.indexOf(photo).takeIf { it >= 0 }?.let { current.getOrNull(it) }
            val written = if (!unchanged) false else if (own && slot != null) {
                chat.setOwnCaption(slot.key, caption)
                chat.setPhotoQuality(quality)
                true
            } else chat.photoCaption(input, caption, quality, send)
            if (!written) false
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
internal fun PhotoEditor(
    store: TGStore, source: String, close: () -> Unit, initialCaption: String?, initialQuality: String, files: Int,
    sticker: StickerStudio? = null, apply: (suspend (File?, String, String, Boolean) -> Boolean)? = null
) {
    val cache = LocalContext.current.cacheDir
    val resolver = LocalContext.current.contentResolver
    // All editor sources are local. Only the server address and token change on resume.
    // Retry an unfinished download, but keep the decoded file, edits and caption for this photo.
    val asset = remember(source) {
        val uri = URI(source)
        uri.rawPath to uri.rawQuery?.split('&')?.filterNot { it.startsWith("t=") }
    }
    var loaded by remember(asset) { mutableStateOf<String?>(null) }
    val studio = remember(asset) { PhotoStudio() }
    val shell by store.state.collectAsState()
    val revision = remember { shell.revision }
    val scope = rememberCoroutineScope()
    var original by remember(asset) { mutableStateOf<File?>(null) }
    var base by remember(asset) { mutableStateOf<Bitmap?>(null) }
    var caption by remember(asset) { mutableStateOf(initialCaption.orEmpty()) }
    var quality by remember(asset) { mutableStateOf(initialQuality) }
    var busy by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    // 5.1: a photo that did not arrive can be asked for again instead of leaving only «Error».
    var attempt by remember(asset) { mutableStateOf(0) }
    val theme = LocalTGTheme.current
    LaunchedEffect(shell.revision) { if (shell.revision != revision) close() }
    LaunchedEffect(loaded ?: source, attempt) {
        failed = false
        var file: File? = null
        try {
            val decoded = withContext(Dispatchers.IO) {
                val local = File.createTempFile("photo-source-", ".img", cache)
                file = local
                val stream = if (sticker != null && source.startsWith("content://")) {
                    // Android grants access to this one image through the system picker.
                    requireNotNull(resolver.openInputStream(android.net.Uri.parse(source)))
                } else {
                    val connection = URI(source).toURL().openConnection()
                    connection.connectTimeout = 8_000
                    connection.readTimeout = 30_000
                    connection.getInputStream()
                }
                stream.use { input -> local.outputStream().use { output -> input.copyTo(output) } }
                decodePhoto(local, if (sticker == null) 1120 else 1024)
            }
            base = decoded
            original = file
            loaded = source
            awaitCancellation()
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            failed = true
        } catch (e: OutOfMemoryError) {
            failed = true
        } finally { file?.delete() }
    }

    fun prepareSticker(cut: Boolean) {
        val session = sticker ?: return
        val photo = base ?: return
        if (busy) return
        busy = true
        failed = false
        scope.launch {
            try {
                if (cut) session.cut(photo, studio)
                else session.ready = makeSticker(photo, session.cutout, studio.edits)
            } catch (e: Exception) {
                if (e is CancellationException) throw e
                failed = true
            } catch (e: OutOfMemoryError) {
                // 5.1: a bitmap too big for the heap says «Error» instead of closing the app.
                failed = true
            } finally { busy = false }
        }
    }

    fun save(send: Boolean) {
        if (sticker != null) return prepareSticker(cut = false)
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
                val success = withContext(NonCancellable) { requireNotNull(apply)(file, caption, quality, send) }
                if (success) close() else failed = true
            } catch (e: Exception) {
                if (e is CancellationException) throw e
                failed = true
            } catch (e: OutOfMemoryError) {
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
            sticker?.ready?.let { image -> StickerActions(store, sticker, image, close) }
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
                            Text(store.t(when {
                                studio.panel != PhotoPanel.SEND -> "Done"
                                sticker != null -> "Next"
                                else -> "Save"
                            }), maxLines = 1)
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
                                    PhotoCanvas(store, bitmap, studio, sticker)
                                }
                            }
                        }
                        if (base == null && !failed) CircularProgressIndicator()
                        if (base == null && failed) TextButton({ attempt++ }) { Text(store.t("Reintentar")) }
                    }
                    BoxWithConstraints(Modifier.fillMaxWidth().background(photoPanel)) {
                        val maxPanel = maxHeight * .46f
                        Column(Modifier.fillMaxWidth().heightIn(max = maxPanel).verticalScroll(rememberScrollState())
                            .padding(horizontal = 8.dp, vertical = 4.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                            when (studio.panel) {
                                PhotoPanel.SEND -> if (sticker != null) {
                                    StickerControls(store, sticker, studio) { prepareSticker(cut = true) }
                                } else {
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
                DropdownMenuItem({ Text(store.t(name)) }, { menu = false; set(key) },
                    trailingIcon = if (key == quality) ({ Icon(Icons.Filled.Check, null, tint = photoBlue) }) else null)
            }
        }
    }
}

private fun Offset.fraction(w: Int, h: Int) = Offset((x / w).coerceIn(0f, 1f), (y / h).coerceIn(0f, 1f))

@Composable
private fun PhotoCanvas(store: TGStore, photo: Bitmap, studio: PhotoStudio, sticker: StickerStudio?) {
    val crop = studio.panel == PhotoPanel.CROP
    val edits = studio.edits
    val frame = if (crop) edits.frame.copy(box = PhotoBox()) else edits.frame
    // Markup and hit-testing stay in the same square as the exported sticker, independently of the photo's pose.
    val paper = remember(photo, sticker) {
        if (sticker == null) photo else Bitmap.createBitmap(STICKER_SIDE, STICKER_SIDE, Bitmap.Config.ARGB_8888)
    }
    val projection = remember(paper, frame) { PhotoProjection(paper, frame) }
    val density = LocalDensity.current.density
    var display by remember { mutableStateOf(IntSize.Zero) }
    val selection = remember(projection, studio.layer, display, density) {
        if (display.width > 0 && display.height > 0) studio.layer?.let { projection.selection(it, display, density) }
        else null
    }
    val visibleBox by rememberUpdatedState(selection)
    var centeredX by remember { mutableStateOf(false) }
    var centeredY by remember { mutableStateOf(false) }
    val haptic = LocalHapticFeedback.current
    val focus = LocalFocusManager.current
    val original = remember(photo) { photo.asImageBitmap() }
    var preview by remember(photo) { mutableStateOf(original) }
    var cropPreview by remember { mutableStateOf<PhotoBox?>(null) }
    var active by remember { mutableStateOf<PhotoStroke?>(null) }
    // Let one render finish while keeping only the latest request. Restarting a job
    // for every pointer event used to starve the preview on slower devices.
    var subject by remember(photo) { mutableStateOf<StickerSubject?>(null) }
    var cursor by remember { mutableStateOf<Offset?>(null) }
    val request by rememberUpdatedState(Triple(projection, edits.tuning, edits.mask))
    LaunchedEffect(photo) {
        snapshotFlow { request }.conflate().collect { (view, tuning, mask) ->
            // 5.1: a render that fails (memory, a bitmap the system refuses) keeps the last preview; thrown here it
            // ended the whole app.
            try {
                if (sticker != null) subject = withContext(Dispatchers.Default) {
                    stickerSubject(photo, sticker.cutout, mask, tuning)
                }
                else preview = if (view.frame == PhotoFrame() && !tuning.hasColourEdits && !tuning.blurs) original
                    else withContext(Dispatchers.Default) { view.filtered(tuning).asImageBitmap() }
            } catch (e: Exception) {
                if (e is CancellationException) throw e
            } catch (e: OutOfMemoryError) {
                Unit
            }
        }
    }
    val gesture = Modifier.pointerInput(projection, studio.panel, sticker?.mode) {
        awaitEachGesture {
            val down = awaitFirstDown()
            val image = studio.edits
            val start = down.position.fraction(size.width, size.height)
            val arranging = sticker != null && studio.panel == PhotoPanel.SEND
            val brushing = arranging && sticker?.mode != StickerMode.MOVE
            val handle = studio.panel == PhotoPanel.DRAW && visibleBox?.onHandle(down.position) == true
            val hit = if (handle) studio.selected
            else if (!brushing && (studio.panel == PhotoPanel.DRAW || studio.panel == PhotoPanel.SEND))
                image.layers.indexOfLast { projection.contains(it, start) } else -1
            val index = if (studio.panel == PhotoPanel.DRAW) hit else -1
            val moving = index >= 0
            val originalLayer = image.layers.getOrNull(hit)
            val textHit = !handle && originalLayer?.isText == true
            val selectedBefore = studio.selected == hit
            var freePosition = originalLayer?.at ?: Offset.Zero
            var canHold = textHit
            var remaining = viewConfiguration.longPressTimeoutMillis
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
                if (!selectedBefore) {
                    focus.clearFocus()
                    studio.select(index)
                }
            } else if (studio.panel == PhotoPanel.DRAW && !drawing) {
                focus.clearFocus()
                studio.select(-1)
            }
            if (blur) studio.tune(image.tuning.copy(centerX = start.x, centerY = start.y), group)
            val brushPoints = if (brushing) mutableStateListOf<StickerPoint>() else null
            fun maskAt(point: Offset) {
                val path = brushPoints ?: return
                val session = sticker ?: return
                val p = image.pose.source(StickerPoint(point.x / size.width, point.y / size.height))
                if (p == path.lastOrNull()) return
                path.add(p)
                cursor = point
                val stroke = StickerBrush(session.mode == StickerMode.RESTORE, session.brush / image.pose.scale, path.toList())
                studio.change(image.copy(mask = image.mask.copy(strokes = image.mask.strokes + stroke)), group)
            }
            if (brushing) maskAt(down.position)
            try {
                do {
                    val event = if (canHold) withTimeoutOrNull(remaining) { awaitPointerEvent() } else awaitPointerEvent()
                    if (event == null) {
                        haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                        studio.editText(hit)
                        return@awaitEachGesture
                    }
                    val first = event.changes.first()
                    if (canHold) {
                        val tap = event.changes.size == 1 && !first.isConsumed &&
                            (first.position - down.position).getDistance() <= viewConfiguration.touchSlop
                        if (tap && !first.pressed) {
                            first.consume()
                            focus.clearFocus()
                            if (studio.panel == PhotoPanel.SEND) studio.open(PhotoPanel.DRAW)
                            studio.select(hit)
                            studio.objectMenu = selectedBefore
                            return@awaitEachGesture
                        }
                        canHold = first.pressed && tap
                        if (canHold) {
                            remaining = viewConfiguration.longPressTimeoutMillis - (first.uptimeMillis - down.uptimeMillis)
                            continue
                        }
                    }
                    val at = first.position.fraction(size.width, size.height)
                    when {
                        handle && originalLayer != null -> {
                            // Keep dragging outside the photo when a handle crosses its edge.
                            val end = Offset(first.position.x / size.width, first.position.y / size.height)
                            studio.replace(originalLayer.turned(projection.vector(originalLayer, start),
                                projection.vector(originalLayer, end)), group)
                        }
                        brushing -> maskAt(first.position)
                        arranging -> {
                            val p = event.calculateCentroid(useCurrent = false)
                            if (p != Offset.Unspecified) {
                                val pan = event.calculatePan()
                                val pose = studio.edits.pose.move(StickerPoint(p.x / size.width, p.y / size.height),
                                    pan.x / size.width, pan.y / size.height, event.calculateZoom(), event.calculateRotation())
                                studio.change(studio.edits.copy(pose = pose), group)
                            }
                        }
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
                                // Accumulate unsnapped deltas so a slow drag can leave a centre guide.
                                val pos = freePosition + change
                                freePosition = Offset(pos.x.coerceIn(0f, 1f), pos.y.coerceIn(0f, 1f))
                                centeredX = layer.frame == frame && abs(pos.x - .5f) * size.width < 4.dp.toPx()
                                centeredY = layer.frame == frame && abs(pos.y - .5f) * size.height < 4.dp.toPx()
                                studio.replace(layer.copy(at = Offset(if (centeredX) .5f else freePosition.x,
                                    if (centeredY) .5f else freePosition.y),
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
                centeredX = false
                centeredY = false
                active = null
                cursor = null
                cropPreview = null
            }
        }
    }
    val shape = if (sticker == null) Modifier.clipToBounds() else Modifier.clip(RoundedCornerShape(22.dp))
    Box(Modifier.aspectRatio(projection.width.toFloat() / projection.height).onSizeChanged { display = it }) {
    Canvas(Modifier.matchParentSize().then(shape).then(gesture)) {
        if (sticker == null) {
            drawImage(preview, dstSize = androidx.compose.ui.unit.IntSize(size.width.roundToInt(), size.height.roundToInt()))
        } else {
            drawRect(Color(0xff34373e))
            val cell = size.width / 24f
            for (row in 0 until 24) for (column in row % 2 until 24 step 2) {
                drawRect(Color(0xff484b53), Offset(column * cell, row * cell), Size(cell, cell))
            }
        }
        val canvas = drawContext.canvas.nativeCanvas
        canvas.save()
        canvas.clipRect(0f, 0f, size.width, size.height)
        canvas.scale(size.width / projection.width, size.height / projection.height)
        subject?.draw(canvas, edits.pose)
        projection.decorate(canvas, edits, active)
        canvas.restore()
        if (centeredX) drawLine(photoBlue, Offset(center.x, 0f), Offset(center.x, size.height), 1.dp.toPx())
        if (centeredY) drawLine(photoBlue, Offset(0f, center.y), Offset(size.width, center.y), 1.dp.toPx())
        selection?.draw(canvas)
        cursor?.let { at ->
            val radius = (sticker?.brush ?: 0f) * size.width / 2f
            drawCircle(Color.Black, radius, at, style = Stroke(3.dp.toPx()))
            drawCircle(Color.White, radius, at, style = Stroke(1.5.dp.toPx()))
        }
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
    if (studio.objectMenu && selection != null) PhotoObjectMenu(store, studio, selection)
    }
}
