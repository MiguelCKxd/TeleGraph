package org.tgas.nativeui

import android.graphics.Paint
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntRect
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.Popup
import androidx.compose.ui.window.PopupPositionProvider
import androidx.compose.ui.window.PopupProperties
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.math.*

internal val photoBlue = Color(0xff65c4ff)
internal val photoPanel = Color(0xff17191d)
private val swatches = listOf(Color.White, Color(0xff101010), Color(0xffef4545), Color(0xfffd9330),
    Color(0xffffd331), Color(0xff49d768), Color(0xff348cff), Color(0xffb562f6))
private val spectrum = (0..6).map { Color.hsv(it * 60f % 360f, 1f, 1f) }

@Composable
internal fun PhotoButton(label: String, on: Boolean = false, symbol: String? = null, action: () -> Unit) {
    val modern = LocalTGTheme.current.modern
    val clip = RoundedCornerShape(if (modern) 22.dp else 4.dp)
    Box(Modifier.heightIn(min = 42.dp).clip(clip)
        .background(if (on) photoBlue.copy(alpha = .2f) else Color.Transparent)
        .clickable(role = Role.Button, onClick = action).semantics { selected = on; if (symbol != null) contentDescription = label }
        .padding(horizontal = 10.dp), contentAlignment = Alignment.Center) {
        Text(symbol ?: label, fontSize = if (symbol != null) 20.sp else 13.sp,
            color = if (on) photoBlue else Color.White, maxLines = 1, overflow = TextOverflow.Ellipsis,
            fontFamily = if (modern) FontFamily.Default else FontFamily.Monospace)
    }
}

/** Line icons in the primary toolbar leave room for the full labels on small phones. */
@Composable
internal fun PhotoToolButton(label: String, mode: PhotoPanel, action: () -> Unit) {
    val modern = LocalTGTheme.current.modern
    Column(Modifier.clickable(role = Role.Button, onClick = action).padding(horizontal = 9.dp, vertical = 6.dp),
        horizontalAlignment = Alignment.CenterHorizontally) {
        Canvas(Modifier.size(21.dp)) {
            val unit = size.width / 24f
            fun point(x: Int, y: Int) = Offset(x * unit, y * unit)
            fun line(x: Int, y: Int, toX: Int, toY: Int) {
                drawLine(Color.White, point(x, y), point(toX, toY), 1.8f * unit, StrokeCap.Round)
            }
            when (mode) {
                PhotoPanel.CROP -> {
                    line(6, 1, 6, 18)
                    line(6, 18, 23, 18)
                    line(1, 6, 18, 6)
                    line(18, 6, 18, 23)
                }
                PhotoPanel.DRAW -> {
                    line(3, 21, 5, 15)
                    line(3, 21, 9, 19)
                    line(5, 15, 17, 3)
                    line(17, 3, 21, 7)
                    line(21, 7, 9, 19)
                    line(14, 6, 18, 10)
                }
                PhotoPanel.ADJUST -> for ((x, y) in listOf(8 to 5, 16 to 12, 10 to 19)) {
                    line(2, y, x - 3, y)
                    line(x + 3, y, 22, y)
                    drawCircle(Color.White, 2.4f * unit, point(x, y), style = Stroke(1.7f * unit))
                }
                PhotoPanel.SEND -> Unit
            }
        }
        Text(label, color = Color.White, fontSize = 12.sp, maxLines = 1,
            fontFamily = if (modern) FontFamily.Default else FontFamily.Monospace)
    }
}

@Composable
private fun Strip(content: @Composable RowScope.() -> Unit) {
    Row(Modifier.horizontalScroll(rememberScrollState()), verticalAlignment = Alignment.CenterVertically, content = content)
}

@Composable
private fun Track(label: String, current: Float, range: ClosedFloatingPointRange<Float>, display: String, adjust: (Float) -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(label, color = Color.White, fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis,
            modifier = Modifier.widthIn(max = 102.dp))
        Slider(current, adjust, valueRange = range, modifier = Modifier.weight(1f).semantics { contentDescription = label })
        Text(display, fontSize = 12.sp, color = photoBlue, maxLines = 1)
    }
}

@Composable
private fun Modifier.touchPoints(change: (Offset, IntSize, Boolean) -> Unit): Modifier {
    val current by rememberUpdatedState(change)
    return pointerInput(Unit) {
        awaitEachGesture {
            val down = awaitFirstDown()
            down.consume()
            current(down.position, size, true)
            do {
                val point = awaitPointerEvent().changes.firstOrNull { it.id == down.id } ?: break
                point.consume()
                current(point.position, size, false)
            } while (point.pressed)
        }
    }
}

@Composable
internal fun PhotoThickness(store: TGStore, studio: PhotoStudio) {
    val min = .003f
    val max = .08f
    val ink = studio.ink
    val label = store.t("Thickness")
    val adjust = { value: Float -> studio.ink = ink.copy(width = value.coerceIn(min, max)) }
    Canvas(Modifier.width(38.dp).fillMaxHeight(.66f).heightIn(max = 280.dp)
        .touchPoints { p, size, _ -> adjust(max - p.y / size.height * (max - min)) }
        .semantics {
            contentDescription = label
            progressBarRangeInfo = ProgressBarRangeInfo(ink.width, min..max)
            setProgress { adjust(it); true }
        }) {
        val x = center.x
        val y = size.height * (max - ink.width) / (max - min)
        drawPath(Path().apply {
            moveTo(x, size.height)
            lineTo(x - 6.dp.toPx(), 0f)
            lineTo(x + 6.dp.toPx(), 0f)
            close()
        }, Color.White.copy(alpha = .5f))
        drawCircle(Color(ink.color), 10.dp.toPx(), Offset(x, y))
        drawCircle(photoBlue, 10.dp.toPx(), Offset(x, y), style = Stroke(2.dp.toPx()))
    }
}

@Composable
private fun PhotoColors(store: TGStore, color: Int, opacity: Boolean = false, choose: (Int) -> Unit) {
    var wheel by remember { mutableStateOf(false) }
    val label = store.t("Color")
    Row(Modifier.fillMaxWidth().height(42.dp), verticalAlignment = Alignment.CenterVertically) {
        for (c in swatches + Color.Unspecified) {
            val custom = c == Color.Unspecified
            val chosen = if (custom) swatches.none { it.toArgb() == color } else c.toArgb() == color
            Box(Modifier.weight(1f).fillMaxHeight().clickable(role = Role.RadioButton) {
                if (custom) wheel = true else choose(c.toArgb())
            }.semantics {
                selected = chosen
                contentDescription = if (custom) label else "$label #%06X".format(c.toArgb() and 0xffffff)
            }, contentAlignment = Alignment.Center) {
                Box(Modifier.size(31.dp).border(if (chosen) 2.dp else 0.dp, if (chosen) photoBlue else Color.Transparent,
                    CircleShape).padding(4.dp).clip(CircleShape)
                    .then(if (custom) Modifier.background(Brush.sweepGradient(spectrum)) else Modifier.background(c))
                    .border(1.dp, Color.White.copy(alpha = .28f), CircleShape))
            }
        }
    }
    if (wheel) {
        val initial = remember { FloatArray(3).also { android.graphics.Color.colorToHSV(color, it) } }
        var hue by remember { mutableFloatStateOf(initial[0]) }
        var saturation by remember { mutableFloatStateOf(initial[1]) }
        var light by remember { mutableFloatStateOf(if (initial[2] == 0f) 1f else initial[2]) }
        var alpha by remember { mutableFloatStateOf(if (opacity) Color(color).alpha else 1f) }
        val pick = Color.hsv(hue % 360f, saturation, light, alpha = alpha)
        AlertDialog(onDismissRequest = { wheel = false }, title = {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(28.dp).background(pick, CircleShape))
                Spacer(Modifier.width(10.dp))
                Text("$label #%06X".format(pick.toArgb() and 0xffffff))
            }
        }, text = {
            Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.verticalScroll(rememberScrollState())) {
                Canvas(Modifier.size(220.dp).touchPoints { offset, size, _ ->
                    val p = offset - Offset(size.width / 2f, size.height / 2f)
                    hue = (atan2(p.y, p.x) * (180 / PI).toFloat() + 360f) % 360f
                    saturation = (p.getDistance() / (min(size.width, size.height) / 2f)).coerceIn(0f, 1f)
                }) {
                    val radius = size.minDimension / 2f
                    drawCircle(Brush.sweepGradient(spectrum))
                    drawCircle(Brush.radialGradient(listOf(Color.White, Color.Transparent), radius = radius))
                    drawCircle(Color.Black.copy(alpha = 1 - light))
                    val a = hue * (PI / 180).toFloat()
                    val at = center + Offset(cos(a), sin(a)) * (radius * saturation)
                    drawCircle(Color.Black, 10.dp.toPx(), at, style = Stroke(4.dp.toPx()))
                    drawCircle(Color.White, 10.dp.toPx(), at, style = Stroke(2.dp.toPx()))
                }
                Track(store.t("Brightness"), light, 0f..1f, (light * 100).roundToInt().toString()) { light = it }
                if (opacity) Track(store.t("Opacity"), alpha, 0f..1f, "${(alpha * 100).roundToInt()}%") { alpha = it }
            }
        }, confirmButton = { TextButton({ choose(pick.toArgb()); wheel = false }) { Text(store.t("Done")) } },
            dismissButton = { TextButton({ wheel = false }) { Text(store.t("Cancelar")) } })
    }
}

@Composable
internal fun PhotoCropControls(store: TGStore, studio: PhotoStudio, width: Int, height: Int) {
    var value by remember { mutableIntStateOf(0) }
    val frame = studio.edits.frame
    val ratio = if (frame.swapped) height.toFloat() / width else width.toFloat() / height
    val names = listOf("Straighten", "Horizontal perspective", "Vertical perspective")
    val angle = when (value) { 0 -> frame.straighten; 1 -> frame.horizontal * 45f; else -> frame.vertical * 45f }
    fun setAngle(new: Float) {
        val a = new.coerceIn(-45f, 45f)
        studio.crop(when (value) {
            0 -> frame.copy(straighten = a)
            1 -> frame.copy(horizontal = a / 45)
            else -> frame.copy(vertical = a / 45)
        }, value)
    }
    Strip {
        PhotoButton(store.t("Rotate")) {
            val b = frame.box
            studio.cropAspect = studio.cropAspect?.let { 1f / it }
            studio.crop(frame.copy(turns = (frame.turns + if (frame.mirror) 3 else 1) % 4,
                box = PhotoBox(1 - b.bottom, b.left, 1 - b.top, b.right),
                horizontal = -frame.vertical, vertical = frame.horizontal))
        }
        PhotoButton(store.t("Mirror"), frame.mirror) {
            val b = frame.box
            studio.crop(frame.copy(mirror = !frame.mirror, straighten = -frame.straighten,
                horizontal = -frame.horizontal, box = PhotoBox(1 - b.right, b.top, 1 - b.left, b.bottom)))
        }
        PhotoButton(store.t("Reset")) { studio.cropAspect = null; studio.crop(PhotoFrame()) }
    }
    Strip {
        val options = listOf(store.t("Free crop") to null, store.t("Original") to ratio, store.t("Square") to 1f,
            "3:2" to 1.5f, "4:3" to 4f / 3, "16:9" to 16f / 9, "2:3" to 2f / 3, "3:4" to .75f, "9:16" to 9f / 16)
        for ((key, target) in options) {
            val relative = target?.div(ratio)
            PhotoButton(key, relative == studio.cropAspect) {
                studio.cropAspect = relative
                studio.crop(frame.copy(box = PhotoBox.fit(relative)))
            }
        }
    }
    Strip {
        names.forEachIndexed { index, name ->
            PhotoButton(store.t(name), value == index) { value = index }
        }
    }
    val title = store.t(names[value])
    Text("%.1f°".format(angle), color = photoBlue, fontSize = 14.sp)
    var first by remember { mutableFloatStateOf(0f) }
    Canvas(Modifier.fillMaxWidth().height(46.dp).touchPoints { p, size, start ->
        if (start) first = angle + p.x / size.width * 50
        else setAngle(first - p.x / size.width * 50)
    }.semantics {
        contentDescription = title
        progressBarRangeInfo = ProgressBarRangeInfo(angle, -45f..45f)
        setProgress { setAngle(it); true }
    }) {
        for (i in -45..45) {
            val x = center.x + (i - angle) / 50 * size.width
            if (x in 0f..size.width) {
                val large = i % 5 == 0
                drawLine(if (large) Color.White else Color.Gray, Offset(x, center.y - 5.dp.toPx()),
                    Offset(x, center.y + (if (large) 12.dp.toPx() else 4.dp.toPx())), 1.dp.toPx())
            }
        }
        drawLine(photoBlue, Offset(center.x, 0f), Offset(center.x, size.height), 3.dp.toPx())
    }
}

/** Selection, IME composition and custom spans belong to this layer, never to the chat draft. */
@Composable
private fun PhotoWordsField(store: TGStore, studio: PhotoStudio, format: PhotoLettering) {
    var value by remember(studio.textFocus) { mutableStateOf(TextFieldValue(format.content, TextRange(format.content.length))) }
    val field = if (value.text == format.content) value else TextFieldValue(format.content, TextRange(format.content.length))
    val request = remember { FocusRequester() }
    val focus = LocalFocusManager.current
    var picker by remember { mutableStateOf(false) }
    val state = remember(format.words.spans) { TGConversationState(composerEmoji = format.words.spans) }
    val art = tgComposerArt(store, state, field)
    val prompt = store.t("Text")
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        BasicTextField(field, { next ->
            if (next.text.length <= 2048) {
                value = next
                if (field.text != next.text) studio.write(format.updated(
                    format.words.edit(next.text, field.selection.min, field.selection.max, next.selection.end)))
            }
        }, Modifier.weight(1f).focusRequester(request).semantics { contentDescription = prompt }
            .border(1.dp, photoBlue, RoundedCornerShape(10.dp)).padding(12.dp),
            textStyle = MaterialTheme.typography.bodyLarge.copy(color = Color.White),
            cursorBrush = SolidColor(photoBlue), maxLines = if (format.words.spans.isEmpty()) 2 else art.lines,
            visualTransformation = art.transformation, onTextLayout = art.layout,
            decorationBox = { inner ->
                Box {
                    if (field.text.isEmpty()) Text(prompt, color = Color.LightGray)
                    art.content(inner)
                }
            })
        PhotoButton(store.t("Custom emoji"), symbol = "☺") { focus.clearFocus(); picker = true }
    }
    LaunchedEffect(studio.textFocus) { if (studio.textFocus > 0) request.requestFocus() }
    if (picker) PhotoStickers(store, { picker = false }, inline = true) { image, doc ->
        val alt = doc.emoji.ifEmpty { "★" }
        val selection = field.selection
        val words = format.words.insert(selection.min, selection.max, alt, doc.docId)
        if (words.content.length <= 2048) {
            studio.write(format.updated(words, doc, image))
            value = TextFieldValue(words.content, TextRange(selection.min + alt.length))
        }
        picker = false
        request.requestFocus()
    }
}

/** Anchor the commands to the transformed box, not to the full photograph.
 * The popup consumes an outside tap without leaving a stray brush stroke. */
@Composable
internal fun PhotoObjectMenu(store: TGStore, studio: PhotoStudio, selection: PhotoSelection) {
    if (LocalTGTheme.current.systemMenus) {
        val bounds = selection.screen
        val dimensions = LocalDensity.current
        TGSystemPopup(true, { studio.objectMenu = false }, listOf(
            TGSystemItem(store.t("Delete"), danger = true) { studio.remove() },
            TGSystemItem(store.t("Editar")) { studio.editText(studio.selected) },
            TGSystemItem(store.t("Duplicate")) { studio.duplicate() },
        ), Modifier.absoluteOffset { IntOffset(bounds.centerX().roundToInt(), bounds.top.roundToInt()) }
            .height(with(dimensions) { bounds.height().coerceAtLeast(1f).toDp() }))
        return
    }
    val gap = with(LocalDensity.current) { 8.dp.roundToPx() }
    val provider = remember(selection, gap) {
        object : PopupPositionProvider {
            override fun calculatePosition(anchorBounds: IntRect, windowSize: IntSize, layoutDirection: LayoutDirection,
                                           popupContentSize: IntSize): IntOffset {
                val box = selection.screen
                val left = anchorBounds.left + box.centerX().roundToInt() - popupContentSize.width / 2
                val above = anchorBounds.top + box.top.roundToInt() - gap - popupContentSize.height
                val below = anchorBounds.top + box.bottom.roundToInt() + gap
                val top = if (above >= gap) above else below
                return IntOffset(left.coerceIn(gap, max(gap, windowSize.width - popupContentSize.width - gap)),
                    top.coerceIn(gap, max(gap, windowSize.height - popupContentSize.height - gap)))
            }
        }
    }
    Popup(popupPositionProvider = provider, onDismissRequest = { studio.objectMenu = false },
        properties = PopupProperties(focusable = true)) {
        Surface(color = photoPanel, shape = RoundedCornerShape(if (LocalTGTheme.current.modern) 13.dp else 4.dp),
            shadowElevation = 5.dp) {
            Row(Modifier.horizontalScroll(rememberScrollState()), verticalAlignment = Alignment.CenterVertically) {
                PhotoButton(store.t("Delete")) { studio.remove() }
                VerticalDivider(Modifier.height(24.dp))
                PhotoButton(store.t("Editar")) { studio.editText(studio.selected) }
                VerticalDivider(Modifier.height(24.dp))
                PhotoButton(store.t("Duplicate")) { studio.duplicate() }
            }
        }
    }
}

@Composable
internal fun PhotoDrawingControls(store: TGStore, studio: PhotoStudio) {
    val focus = LocalFocusManager.current
    val layer = studio.layer
    val format = studio.lettering
    Strip {
        if (layer?.isText == true && !studio.textOpen) {
            PhotoButton(store.t("Editar")) { studio.editText(studio.selected) }
            PhotoButton(store.t("Duplicate")) { studio.duplicate() }
        }
        PhotoButton(store.t("Draw"), !studio.textOpen && layer == null) { focus.clearFocus(); studio.select(-1) }
        PhotoButton(store.t("Stickers")) { focus.clearFocus(); studio.picking = true }
        PhotoButton(store.t("Text"), studio.textOpen) { studio.editText(-1) }
        PhotoButton(store.t("Clear all")) {
            focus.clearFocus()
            studio.select(-1)
            studio.change(studio.edits.copy(strokes = emptyList(), layers = emptyList()))
        }
    }
    if (studio.textOpen) {
        PhotoWordsField(store, studio, format)
        Strip {
            listOf("Normal", "Outline", "Background").forEachIndexed { index, label ->
                PhotoButton(store.t(label), format.style == index) { studio.write(format.copy(style = index)) }
            }
            val alignment = listOf(Paint.Align.LEFT, Paint.Align.CENTER, Paint.Align.RIGHT)
            val index = alignment.indexOf(format.align)
            PhotoButton(store.t("Alignment"), symbol = listOf("⇤", "↔", "⇥")[index]) {
                studio.write(format.copy(align = alignment[(index + 1) % alignment.size]))
            }
            val fonts = listOf("sans-serif", "serif", "monospace", "cursive", "casual", "sans-serif-condensed",
                "sans-serif-thin", "sans-serif-black")
            Box {
                var menu by remember { mutableStateOf(false) }
                PhotoButton(store.t("Font"), symbol = "Aa") { menu = true }
                val labels = listOf("Roboto", "Noto Serif", "Roboto Mono", "Cursive", "Casual", "Roboto Condensed",
                    "Roboto Thin", "Roboto Black")
                if (LocalTGTheme.current.systemMenus) {
                    TGSystemPopup(menu, { menu = false }, fonts.mapIndexed { index, key ->
                        TGSystemItem(labels[index], checked = format.font == key, fontFamily = key) {
                            studio.write(format.copy(font = key))
                        }
                    }, Modifier.matchParentSize())
                } else DropdownMenu(menu, { menu = false }) {
                    fonts.forEachIndexed { index, key ->
                        val family = FontFamily(android.graphics.Typeface.create(key, android.graphics.Typeface.BOLD))
                        val name = labels[index]
                        DropdownMenuItem({ Text(name, fontFamily = family) },
                            { studio.write(format.copy(font = key)); menu = false })
                    }
                }
            }
        }
    }
    if (studio.textOpen || layer == null) {
        PhotoColors(store, if (studio.textOpen) format.color else studio.ink.color, opacity = studio.textOpen) {
            studio.ink = studio.ink.copy(color = it)
            if (studio.textOpen) studio.write(format.copy(color = it))
        }
    }
    if (!studio.textOpen && layer == null) {
        Strip {
            PhotoBrush.entries.forEach { brush ->
                PhotoButton(store.t(brush.label), studio.ink.brush == brush) { studio.ink = studio.ink.copy(brush = brush) }
            }
        }
    } else if (layer != null) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) {
                Track(store.t("Size"), layer.scale, .18f..4f, (layer.scale * 100).roundToInt().toString() + "%") {
                    studio.replace(layer.copy(scale = it), "size")
                }
            }
            PhotoButton(store.t("Delete"), symbol = "×") { studio.remove() }
        }
        Track(store.t("Rotation"), layer.rotation, -360f..360f, layer.rotation.roundToInt().toString() + "°") {
            studio.replace(layer.copy(rotation = it), "angle")
        }
    }
    if (studio.picking) PhotoStickers(store, { studio.picking = false }) { image, doc ->
        studio.add(PhotoLayer(studio.edits.frame, sticker = image, text = PhotoLettering(words = PhotoWords(doc.emoji)), emoji = true))
        studio.picking = false
    }
}

/** Browse the account's existing sticker picker without sending to the chat or inserting
 * into its draft. Resolve a document to its actual picture before it becomes an undoable layer. */
@Composable
private fun PhotoStickers(store: TGStore, close: () -> Unit, inline: Boolean = false,
                          selected: (android.graphics.Bitmap?, TGStickerDoc) -> Unit) {
    val scope = rememberCoroutineScope()
    val picker = remember { TGStickerPicker(store, inline, scope) }
    val context = LocalContext.current
    val state by picker.state.collectAsState()
    var loading by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { picker.start() }
    DisposableEffect(Unit) { onDispose { picker.stop() } }
    Dialog(close, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.fillMaxSize().background(photoPanel).safeDrawingPadding().imePadding().padding(12.dp)) {
            Row(Modifier.fillMaxWidth()) {
                PhotoButton(store.t("Cancelar")) { close() }
                Spacer(Modifier.weight(1f))
                if (!inline) PhotoButton(store.t("Stickers"), !state.custom) { scope.launch { picker.show(false) } }
                PhotoButton(store.t("Emoji"), state.custom) { scope.launch { picker.show(true) } }
            }
            OutlinedTextField(state.query, picker::search, Modifier.fillMaxWidth(), singleLine = true,
                placeholder = { Text(store.t("Search packs, keywords or an emoji"), maxLines = 1) })
            LazyRow {
                itemsIndexed(state.choices) { index, choice ->
                    PhotoButton(choice.label(store), state.chosen == index) { scope.launch { picker.choose(index) } }
                }
            }
            Text(if (failed) store.t("Error") else state.status, color = Color.LightGray, fontSize = 12.sp)
            if (loading) LinearProgressIndicator(Modifier.fillMaxWidth())
            val side = if (state.custom) 46.dp else 74.dp
            LazyVerticalGrid(GridCells.Adaptive(side + 6.dp), Modifier.fillMaxWidth().weight(1f)) {
                items(state.documents) { doc ->
                    val id = doc.docId
                    Box(Modifier.size(side + 6.dp).clickable(enabled = !loading, role = Role.Button) {
                        if (id == null) selected(null, doc)
                        else scope.launch {
                            loading = true
                            val client = store.state.value.account?.let(store.client::forAccount) ?: store.client
                            val url = client.resource("/sticker", mapOf("id" to id))
                            // A moving document may only have a monochrome outline as its preview.
                            // Freeze an actual frame for the flat export whenever the decoder is ready.
                            val bitmap = withTimeoutOrNull(1_500) { stickerFirstFrame(context, url) }
                                ?: stickerCache.get(url) ?: fetchImage(url)
                            if (bitmap == null) failed = true else {
                                val picture = bitmap.asAndroidBitmap()
                                val size = max(picture.width, picture.height)
                                // Inline artwork is retained by undo entries too. Store only the resolution we need.
                                val stamp = if (!inline || size <= 192) picture else withContext(Dispatchers.Default) {
                                    android.graphics.Bitmap.createScaledBitmap(picture, max(1, picture.width * 192 / size),
                                        max(1, picture.height * 192 / size), true)
                                }
                                selected(stamp, doc)
                            }
                            loading = false
                        }
                    }, contentAlignment = Alignment.Center) {
                        if (id != null) TGStickerImage(store, id, doc.emoji, side)
                        else TGReactionEmoji(store, doc.emoji, MaterialTheme.typography.bodyLarge.copy(fontSize = 30.sp), side)
                    }
                }
            }
            if (state.more) PhotoButton(store.t("More")) { scope.launch { picker.runSearch(page = true) } }
        }
    }
}

@Composable
internal fun PhotoAdjustmentControls(store: TGStore, studio: PhotoStudio) {
    var tab by remember { mutableIntStateOf(0) }
    var selected by remember { mutableStateOf(PhotoAdjustment.ENHANCE) }
    val tune = studio.edits.tuning
    val options = listOf("Adjust", "Tint", "Blur", "Curves")
    Strip {
        options.forEachIndexed { index, label ->
            PhotoButton(store.t(label), index == tab) {
                tab = index
                studio.movingBlur = index == 2
            }
        }
        PhotoButton(store.t("Reset")) { studio.tune(PhotoTuning()) }
    }
    when (tab) {
        0 -> {
            Strip {
                PhotoAdjustment.entries.forEach { option ->
                    PhotoButton(store.t(option.label) + if (tune[option] != 0f) " •" else "", selected == option) {
                        selected = option
                    }
                }
            }
            val range = if (selected.signed) -1f..1f else 0f..1f
            Track(store.t(selected.label), tune[selected], range, (tune[selected] * 100).roundToInt().toString()) {
                studio.tune(tune.copy(values = tune.values + (selected to it)), selected)
            }
        }
        1 -> {
            var lights by remember { mutableStateOf(false) }
            val tint = if (lights) tune.lights else tune.shadows
            fun set(next: PhotoTint) {
                studio.tune(if (lights) tune.copy(lights = next) else tune.copy(shadows = next), "tint-$lights")
            }
            Strip {
                PhotoButton(store.t("Shadows"), !lights) { lights = false }
                PhotoButton(store.t("Highlights"), lights) { lights = true }
            }
            PhotoColors(store, tint.color) { set(tint.copy(color = it, amount = tint.amount.takeIf { it > 0 } ?: .4f)) }
            Track(store.t("Intensity"), tint.amount, 0f..1f, (tint.amount * 100).roundToInt().toString()) { set(tint.copy(amount = it)) }
        }
        2 -> {
            Strip {
                PhotoBlur.entries.forEach { kind ->
                    PhotoButton(store.t(kind.label), kind == tune.blur) { studio.tune(tune.copy(blur = kind)) }
                }
            }
            if (tune.blur != PhotoBlur.OFF) {
                Track(store.t("Intensity"), tune.intensity, 0f..1f, (tune.intensity * 100).roundToInt().toString()) {
                    studio.tune(tune.copy(intensity = it), "blur")
                }
                Track(store.t("Size"), tune.radius, .02f..0.8f, (tune.radius * 100).roundToInt().toString()) {
                    studio.tune(tune.copy(radius = it), "radius")
                }
                if (tune.blur == PhotoBlur.LINEAR) {
                    Track(store.t("Rotation"), tune.angle, -90f..90f, tune.angle.roundToInt().toString() + "°") {
                        studio.tune(tune.copy(angle = it), "angle")
                    }
                }
            }
        }
        3 -> {
            var channel by remember { mutableIntStateOf(0) }
            val channels = listOf("All", "Red", "Green", "Blue")
            Strip {
                channels.forEachIndexed { index, key ->
                    PhotoButton(store.t(key), channel == index) { channel = index }
                }
            }
            val knots = tune.channels[channel]
            val color = listOf(Color.White, swatches[2], swatches[5], swatches[6])[channel]
            var knot by remember { mutableIntStateOf(0) }
            Canvas(Modifier.fillMaxWidth().padding(10.dp).height(123.dp)
                .touchPoints { p, size, start ->
                    if (start) knot = (p.x * 4 / size.width).roundToInt().coerceIn(0, 4)
                    val values = knots.toMutableList()
                    values[knot] = (1 - p.y / size.height).coerceIn(0f, 1f)
                    studio.tune(tune.copy(channels = tune.channels.toMutableList().apply { set(channel, values) }), channel to knot)
                }) {
                for (n in 0..4) {
                    val x = n * size.width / 4
                    val y = n * size.height / 4
                    drawLine(Color.Gray, Offset(0f, y), Offset(size.width, y))
                    drawLine(Color.Gray, Offset(x, 0f), Offset(x, size.height))
                }
                val path = Path()
                for (n in 0..128) {
                    val x = n / 128f
                    val y = (1 - PhotoTuning.curve(knots, x)) * size.height
                    if (n == 0) path.moveTo(0f, y) else path.lineTo(x * size.width, y)
                }
                drawPath(path, color, style = Stroke(2.dp.toPx()))
                knots.forEachIndexed { i, value ->
                    drawCircle(color, 6.dp.toPx(), Offset(size.width * i / 4f, size.height * (1 - value)))
                }
            }
        }
    }
}
