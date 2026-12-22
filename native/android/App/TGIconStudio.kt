package org.tgas.nativeui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlin.math.roundToInt

private fun contrasting(color: Color) = if (color.luminance() > .179f) Color.Black else Color.White

@Composable
internal fun TGIconStudio(activity: TGIconEditorActivity) {
    val t = activity.text
    val scheme = remember {
        val base = if (TGHomeIcons.dark()) darkColorScheme() else lightColorScheme()
        val accent = Color(TGHomeIcons.accent()).copy(alpha = 1f)
        // Keep text on buttons legible even for very pale or near-black custom accents.
        val primary = if ((accent.luminance() + .05f) / (base.surface.luminance() + .05f) in .33f..3f)
            base.primary else accent
        base.copy(primary = primary, onPrimary = contrasting(primary))
    }
    var discard by remember { mutableStateOf(false) }
    val draft = activity.draft
    val back: () -> Unit = {
        if (!activity.busy) when {
            draft == null -> activity.finish()
            draft != activity.original -> discard = true
            else -> activity.closeDraft()
        }
    }
    BackHandler(onBack = back)
    MaterialTheme(colorScheme = scheme) {
        Surface(modifier = Modifier.fillMaxSize()) {
            Column(Modifier.fillMaxSize().safeDrawingPadding().imePadding()) {
                Row(Modifier.fillMaxWidth().padding(end = 12.dp, top = 6.dp, bottom = 6.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    IconButton(onClick = back, enabled = !activity.busy) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = t("Back"))
                    }
                    Text(t(if (draft == null) "Custom app icon" else if (draft.entry.id.isEmpty()) "New icon" else "Edit"),
                        Modifier.weight(1f), style = MaterialTheme.typography.titleLarge, maxLines = 2,
                        overflow = TextOverflow.Ellipsis)
                    if (draft != null) {
                        val entry = draft.entry
                        val canApply = entry.method == "export" ||
                            entry.account.isEmpty() || TGHomeIcons.accounts().any { it.key == entry.account }
                        Button(onClick = activity::applyDraft, enabled = canApply && !activity.busy) {
                            Text(t(if (entry.method == "export") "Export icon" else "Apply"))
                        }
                    }
                }
                if (activity.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
                if (draft == null) {
                    PersonalIcons(activity)
                } else {
                    val controls = remember { movableContentOf<TGIconDraft> { current -> IconControls(activity, current) } }
                    BoxWithConstraints(Modifier.fillMaxSize()) {
                        val fullWidth = maxWidth
                        val fullHeight = maxHeight
                        val sideBySide = fullWidth > 580.dp && fullWidth > fullHeight
                        if (sideBySide) {
                            Row(Modifier.fillMaxSize()) {
                                Box(Modifier.fillMaxHeight().weight(.85f), contentAlignment = Alignment.Center) {
                                    IconCanvas(activity, draft, minOf(fullWidth * .4f, fullHeight - 52.dp, 326.dp).coerceAtLeast(56.dp))
                                }
                                Box(Modifier.weight(1.15f)) { controls(draft) }
                            }
                        } else {
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                if (fullHeight > 240.dp) IconCanvas(activity, draft, minOf(fullWidth * .68f, fullHeight * .29f, 245.dp))
                                controls(draft)
                            }
                        }
                    }
                }
            }
        }
        if (discard) {
            AlertDialog(onDismissRequest = { discard = false }, title = { Text(t("Discard changes?")) },
                confirmButton = { TextButton(onClick = {
                    discard = false
                    activity.closeDraft()
                }) { Text(t("Discard")) } },
                dismissButton = { TextButton(onClick = { discard = false }) { Text(t("Cancel")) } })
        }
    }
}

@Composable
private fun PersonalIcons(activity: TGIconEditorActivity) {
    val t = activity.text
    val accounts = TGHomeIcons.accounts()
    var removing by remember { mutableStateOf<TGHomeIcons.Entry?>(null) }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        item { ImageSources(activity) }
        item { Help(t("The app icon in the app drawer stays the same.")) }
        if (activity.items.isNotEmpty()) item { Heading(t("Only on this device")) }
        items(activity.items, key = { it.id }) { entry ->
            val image by produceState<androidx.compose.ui.graphics.ImageBitmap?>(null, entry) {
                value = withContext(Dispatchers.IO) {
                    // The list keeps a thumbnail, never the editable source image.
                    runCatching { TGHomeIcons.load(activity, entry.id)?.let { image ->
                        android.graphics.Bitmap.createScaledBitmap(image, 144, 144, true).asImageBitmap()
                    } }.getOrNull()
                }
            }
            Surface(shape = RoundedCornerShape(20.dp), color = MaterialTheme.colorScheme.surfaceContainer) {
                Row(Modifier.fillMaxWidth().padding(6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Row(Modifier.weight(1f).clickable(role = Role.Button, onClickLabel = t("Edit")) { activity.edit(entry) }
                        .padding(8.dp), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        val thumb = image
                        if (thumb != null) Image(thumb, null, Modifier.size(56.dp))
                        else Box(Modifier.size(56.dp).background(MaterialTheme.colorScheme.surfaceVariant, CircleShape))
                        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text(entry.name.ifBlank { t("Custom app icon") }, maxLines = 2, overflow = TextOverflow.Ellipsis,
                                style = MaterialTheme.typography.titleMedium)
                            val account = accounts.find { it.key == entry.account }?.name
                                ?: t(if (entry.account.isBlank()) "Last used account" else "Choose an account")
                            Help(if (entry.method == "export") "PNG" else account)
                        }
                        Icon(Icons.Default.Edit, contentDescription = t("Edit"), tint = MaterialTheme.colorScheme.primary)
                    }
                    IconButton(onClick = { removing = entry }, enabled = !activity.busy) {
                        Icon(Icons.Default.Delete, contentDescription = t("Remove"), tint = MaterialTheme.colorScheme.error)
                    }
                }
            }
        }
    }
    removing?.let { item ->
        AlertDialog(onDismissRequest = { removing = null }, title = { Text(t("Delete icon?")) },
            text = { Text(t("Remove the shortcut or widget from your home screen too.")) },
            confirmButton = { TextButton(onClick = {
                removing = null
                activity.remove(item)
            }) { Text(t("Remove")) } },
            dismissButton = { TextButton(onClick = { removing = null }) { Text(t("Cancel")) } })
    }
}

@Composable
private fun ImageSources(activity: TGIconEditorActivity) {
    Section(activity.text("Choose a photo")) {
        listOf("Gallery" to "Camera", "Files" to "Clipboard").forEach { (first, second) ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                for (option in listOf(first, second)) {
                    FilledTonalButton(onClick = { activity.pick(option) }, modifier = Modifier.weight(1f),
                        enabled = !activity.busy, contentPadding = PaddingValues(horizontal = 8.dp, vertical = 10.dp)) {
                        Text(activity.text(option))
                    }
                }
            }
        }
    }
}

@Composable
private fun IconCanvas(activity: TGIconEditorActivity, draft: TGIconDraft, side: androidx.compose.ui.unit.Dp) {
    val t = activity.text
    val label = t("Preview")
    val photo = draft.photo
    val entry = draft.entry
    val count = TGHomeIcons.accounts().firstOrNull {
        if (entry.account.isEmpty()) it.active else entry.account == it.key
    }?.unread ?: 0
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Box(Modifier.padding(6.dp)) {
            Canvas(Modifier.size(side).semantics { contentDescription = label }
                .pointerInput(photo) {
                    detectTransformGestures { center, pan, scale, _ ->
                        val current = activity.draft ?: return@detectTransformGestures
                        if (activity.busy || current.photo !== photo || size.width == 0) return@detectTransformGestures
                        val s = size.width.toFloat()
                        activity.draft = current.copy(art = current.art.move(photo, center.x / s - .5f, center.y / s - .5f,
                            pan.x / s, pan.y / s, scale))
                    }
                }) {
                // A checkerboard reveals transparency, including transparent pixels inside the photo.
                val step = size.width / 16
                drawRect(Color(0xffdddfe3))
                for (j in 0..15) for (i in j % 2..15 step 2)
                    drawRect(Color(0xffb7bbc1), Offset(step * i, step * j), Size(step, step))
                drawIntoCanvas { draft.art.draw(it.nativeCanvas, photo, size.width.roundToInt()) }
            }
            if (entry.badge && entry.method != "export" && count > 0) {
                val badge = Color(entry.badgeColor)
                Text(if (count > 99) "99+" else count.toString(),
                    Modifier.align(Alignment.TopEnd).background(badge, CircleShape).padding(horizontal = 9.dp, vertical = 4.dp),
                    color = contrasting(badge), style = MaterialTheme.typography.labelLarge)
            }
        }
        if (entry.name.isNotBlank() && entry.method != "export") {
            Text(entry.name, Modifier.padding(horizontal = 12.dp), style = MaterialTheme.typography.labelLarge,
                maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
private fun Heading(label: String) {
    Text(label, style = MaterialTheme.typography.titleMedium)
}

@Composable
private fun Help(label: String) {
    Text(label, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

@Composable
private fun Section(label: String, content: @Composable ColumnScope.() -> Unit) {
    Surface(Modifier.fillMaxWidth(), shape = RoundedCornerShape(20.dp), color = MaterialTheme.colorScheme.surfaceContainer) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Heading(label)
            content()
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Choices(t: TGIconStrings, selected: String, vararg choices: Pair<String, String>, pick: (String) -> Unit) {
    FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        choices.forEach { (value, label) ->
            FilterChip(selected = selected == value, onClick = { pick(value) }, label = { Text(t(label)) })
        }
    }
}

@Composable
private fun Measure(label: String, value: Float, range: ClosedFloatingPointRange<Float>, suffix: String = "%",
                    change: (Float) -> Unit) {
    val shown = if (suffix == "%") (value * 100).roundToInt() else value.roundToInt()
    Text("$label · $shown$suffix", style = MaterialTheme.typography.bodyMedium)
    Slider(value, onValueChange = change, valueRange = range, modifier = Modifier.semantics { contentDescription = label })
}

@Composable
private fun Toggle(label: String, on: Boolean, change: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(on, role = Role.Switch, onValueChange = change),
        verticalAlignment = Alignment.CenterVertically) {
        Text(label, Modifier.weight(1f))
        Switch(checked = on, onCheckedChange = null)
    }
}

private fun hex(value: Int) = "%06X".format(java.util.Locale.ROOT, value and 0xffffff)

@Composable
private fun Ink(label: String, color: Int, change: (Int) -> Unit) {
    var value by remember { mutableStateOf(hex(color)) }
    LaunchedEffect(color) { if (value.toIntOrNull(16) != (color and 0xffffff)) value = hex(color) }
    OutlinedTextField(value = value, onValueChange = { raw ->
        val next = raw.trim().removePrefix("#")
        if (next.length <= 6 && next.all { it in "0123456789abcdefABCDEF" }) {
            value = next
            if (next.length == 6) change(next.toInt(16) or -0x1000000)
        }
    }, label = { Text(label) }, prefix = { Text("#") }, isError = value.length != 6, singleLine = true,
        leadingIcon = { Box(Modifier.size(24.dp).background(Color(color), CircleShape)) },
        modifier = Modifier.fillMaxWidth())
    Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())) {
        for (c in intArrayOf(0x17171a, 0xffffff, 0xef4459, 0xff932d, 0xfad337, 0x31c76d, 0x3385fa, 0x9f40f7, 0xf652a0)) {
            val ink = c or -0x1000000
            Box(Modifier.size(48.dp).clickable(role = Role.Button) {
                value = hex(ink)
                change(ink)
            }.semantics { contentDescription = "$label #${hex(ink)}" }.padding(7.dp)
                .background(Color(ink), CircleShape).border(1.dp, Color.Gray.copy(alpha = .4f), CircleShape),
                contentAlignment = Alignment.Center) {
                if (color == ink) Icon(Icons.Default.Check, null, tint = contrasting(Color(ink)))
            }
        }
    }
}

@Composable
private fun IconControls(activity: TGIconEditorActivity, draft: TGIconDraft) {
    val t = activity.text
    val art = draft.art
    val photo = draft.photo
    val item = draft.entry
    val accounts = TGHomeIcons.accounts()
    val shortcuts by produceState<Boolean?>(null, activity.resumeCount) {
        value = withContext(Dispatchers.IO) { TGHomeIcons.available(activity, "shortcut") }
    }
    val autoShortcut by produceState<Boolean?>(null, item.id, activity.resumeCount) {
        value = withContext(Dispatchers.IO) {
            TGHomeIcons.usesShortcut(activity, item.copy(method = "auto", badge = false, name = "TeleGraph"))
        }
    }
    val widgets by produceState<Boolean?>(null, activity.resumeCount) {
        value = withContext(Dispatchers.IO) { TGHomeIcons.available(activity, "widget") }
    }
    fun update(next: TGIconArt) {
        if (!activity.busy) activity.draft = draft.copy(art = next)
    }
    fun entry(next: TGHomeIcons.Entry) {
        if (!activity.busy) activity.draft = draft.copy(entry = next)
    }
    var name by remember(item.id) { mutableStateOf(item.name.ifBlank { "TeleGraph" }) }
    var showName by remember(item.id) { mutableStateOf(item.name.isNotEmpty()) }
    var position by remember { mutableStateOf(false) }
    val method = when {
        item.method != "auto" -> item.method
        item.badge || item.name.isBlank() || autoShortcut == false -> "widget"
        else -> "shortcut"
    }
    val unavailable = (method == "shortcut" && shortcuts == false) || (method == "widget" && widgets == false)
    Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(14.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Section(t("Crop")) {
            Help(t("Drag to move. Pinch to zoom."))
            Measure(t("Zoom"), art.zoom, TGIconArt.MIN_ZOOM..TGIconArt.MAX_ZOOM) {
                update(art.move(photo, 0f, 0f, 0f, 0f, it / art.zoom))
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilledTonalButton(onClick = { update(art.rotate()) }, modifier = Modifier.weight(1f)) {
                    Text(t("Rotate") + " 90°")
                }
                OutlinedButton(onClick = { position = !position }, modifier = Modifier.weight(1f)) { Text(t("Position")) }
            }
            if (position) {
                val x = art.range(photo, true)
                val y = art.range(photo, false)
                Measure(t("Horizontal"), art.x, -x..x) { update(art.copy(x = it)) }
                Measure(t("Vertical"), art.y, -y..y) { update(art.copy(y = it)) }
            }
        }
        Section(t("Shape")) {
            Choices(t, art.shape, "auto" to "Automatic", "circle" to "Circle", "square" to "Square", "round" to "Rounded") {
                update(art.copy(shape = it))
            }
            if (art.shape == "round") Measure(t("Corners"), art.radius, 0f..0.5f) { update(art.copy(radius = it)) }
        }
        Section(t("Background")) {
            Choices(t, art.fill, "transparent" to "Transparent", "color" to "Color", "gradient" to "Gradient") {
                update(art.copy(fill = it))
            }
            if (art.fill != "transparent") {
                Ink(t("Color") + " 1", art.first) { update(art.copy(first = it)) }
                if (art.fill == "gradient") {
                    Ink(t("Color") + " 2", art.second) { update(art.copy(second = it)) }
                    Measure(t("Angle"), art.angle, 0f..360f, "°") { update(art.copy(angle = it)) }
                }
            }
        }
        Section(t("Home screen")) {
            Choices(t, item.method, "auto" to "Automatic", "shortcut" to "Shortcut", "widget" to "Widget",
                "export" to "Export for other launchers") {
                if (it == "shortcut") {
                    showName = true
                    name = name.ifBlank { "TeleGraph" }
                    entry(item.copy(method = it, name = name, badge = false))
                } else entry(item.copy(method = it))
            }
            if (item.method == "auto" && shortcuts != null && widgets != null && !unavailable)
                Text(t(if (method == "shortcut") "Shortcut" else "Widget"), style = MaterialTheme.typography.labelLarge)
            if (unavailable) {
                Help(t("Unavailable on this device."))
                if (method == "widget") Help(t("Add a TeleGraph widget to your home screen, then apply this icon again."))
            }
            if (method == "shortcut") Help(t("Your launcher may add a badge or change the icon shape."))
            if (item.method != "export") {
                Help(t("Use a widget to hide the name or show an unread counter."))
                if (item.method != "shortcut") {
                    Toggle(t("Show name"), showName) {
                        showName = it
                        if (it && name.isBlank()) name = "TeleGraph"
                        entry(item.copy(name = if (it) name else ""))
                    }
                }
                if (showName) {
                    OutlinedTextField(value = name, onValueChange = {
                        if (it.length <= 120 && !activity.busy) {
                            name = it
                            entry(item.copy(name = it.ifBlank { "TeleGraph" }))
                        }
                    }, label = { Text(t("Name")) }, placeholder = { Text("TeleGraph") },
                        singleLine = true, modifier = Modifier.fillMaxWidth())
                }
                if (item.method != "shortcut") {
                    Toggle(t("Unread messages"), item.badge) { entry(item.copy(badge = it)) }
                    if (item.badge) Ink(t("Counter color"), item.badgeColor) { entry(item.copy(badgeColor = it)) }
                }
            }
            if (item.method == "export" || unavailable) Help(t("Export the PNG and choose it in your launcher’s icon settings."))
        }
        if (item.method != "export") {
            Section(t("Account to open")) {
                if (item.account.isNotEmpty() && accounts.none { it.key == item.account }) Help(t("Choose an account"))
                for ((key, label) in listOf("" to t("Last used account")) + accounts.map { it.key to it.name }) {
                    val chosen = item.account == key
                    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).selectable(chosen, role = Role.RadioButton) {
                        entry(item.copy(account = key))
                    }, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        RadioButton(selected = chosen, onClick = null)
                        Text(label)
                    }
                }
            }
        }
        ImageSources(activity)
        if (item.method != "export") {
            OutlinedButton(onClick = { activity.pick("Export icon") }, enabled = !activity.busy,
                modifier = Modifier.fillMaxWidth()) { Text(t("Export icon") + " · PNG") }
        }
        TextButton(onClick = {
            name = "TeleGraph"
            showName = true
            activity.draft = TGIconDraft(item.copy(name = name, method = "auto", account = "", badge = false,
                badgeColor = TGHomeIcons.Entry().badgeColor), photo, TGIconArt())
        }, enabled = !activity.busy, modifier = Modifier.fillMaxWidth()) { Text(t("Reset")) }
    }
}
