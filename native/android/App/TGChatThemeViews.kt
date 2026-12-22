// Shared Telegram chat themes and the account's day/night editor. Drafts stay here until explicitly saved.
package org.tgas.nativeui

import android.content.Intent
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Paint
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import kotlin.math.cos
import kotlin.math.sin

/** The same sheet previews either variant. A private choice affects the selected mode only. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGChatThemeSheet(store: TGStore, modern: Boolean, picker: TGThemePicker, installed: TGChatTheme?) {
    val theme = LocalTGTheme.current
    val general = picker.chat.isAll
    var dark by remember { mutableStateOf(theme.dark) }
    val installedId = if (general) installed?.palette(dark)?.id.orEmpty() else installed?.id.orEmpty()
    var choice by remember(picker.chat.target, installed?.id, installed?.light?.id, installed?.dark?.id) {
        mutableStateOf(installedId)
    }
    val records = picker.records
    val current = records?.firstOrNull { it.id == choice }
    var editing by remember { mutableStateOf<TGThemeDraft?>(null) }
    var valid by remember { mutableStateOf(true) }
    val draft = editing
    val patterns by produceState<List<TGGalleryWallpaper>?>(null, draft != null) {
        value = if (draft != null) store.wallpapers.themeBackgrounds() else null
    }
    val pattern = remember(patterns, draft?.pattern, draft?.photo, draft?.dark) { draft?.matchingPattern(patterns.orEmpty()) }
    val saving by rememberUpdatedState(picker.saving)
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true, confirmValueChange = {
        it != androidx.compose.material3.SheetValue.Hidden || !saving
    })
    val scope = rememberCoroutineScope()
    val close: () -> Unit = {
        if (!picker.saving) {
            if (draft != null) { editing = null; valid = true }
            else scope.launch { sheet.hide() }.invokeOnCompletion { store.wallpapers.dismissThemes() }
        }
    }
    val enabled = !picker.saving && records != null && when {
        draft != null -> valid && draft.name.isNotBlank() &&
            (draft.pattern.isBlank() && draft.photo.isBlank() || pattern != null || draft.keepsBackground(current))
        choice.isEmpty() -> installedId.isNotEmpty()
        else -> current?.palette(dark) != null
    }
    val apply: () -> Unit = {
        if (enabled) store.launch {
            if (draft == null) store.wallpapers.applyTheme(choice, dark)
            else store.wallpapers.saveTheme(when {
                pattern == null || draft.keepsBackground(current) -> draft
                pattern.pattern -> draft.copy(pattern = pattern.id)
                else -> draft.copy(photo = pattern.id)
            })
        }
    }
    val title = store.t(when {
        draft == null -> "Telegram chat themes"
        draft.sourceId.isNotEmpty() -> "Edit a copy"
        draft.id.isEmpty() -> "New theme"
        else -> "Edit theme"
    })
    val action = store.t(if (draft == null) "Apply" else "Save to Telegram")
    val cancel = store.t("Cancelar")
    fun select(record: TGChatTheme?) {
        if (record != null && record.palette(dark) == null) dark = !dark
        choice = record?.id.orEmpty()
    }
    val content: @Composable ColumnScope.() -> Unit = {
        picker.error?.let { Text(it, style = theme.small(0.9f, theme.danger), modifier = Modifier.padding(12.dp)) }
        if (draft != null) {
            val paletteId = draft.id.takeIf { it.isNotBlank() }?.let { current?.palette(draft.dark)?.id ?: it }
            TGThemeEditor(store, modern, draft, paletteId, patterns, pattern, { valid = it }) { if (!picker.saving) editing = it }
        } else if (records != null) {
            TGThemeCatalogue(store, modern, picker.chat, records, current, choice, dark, !picker.saving,
                changeMode = { night ->
                    dark = night
                    if (general && !(current?.creator == true && current.palette(night) == null)) {
                        choice = installed?.palette(night)?.id.orEmpty()
                    } else if (!general && current?.palette(night) == null) choice = installedId
                },
                select = { item ->
                    if (item?.document == true) {
                        store.launch { store.wallpapers.loadThemeDocument(item.id)?.let { select(it) } }
                    } else select(item)
                },
                edit = { editing = TGThemeDraft.start(it, dark, edit = true) })
        } else if (picker.error == null) {
            Box(Modifier.fillMaxWidth().height(160.dp), contentAlignment = Alignment.Center) { TGSpinner(theme.strong) }
        }
    }
    if (modern) TGToolModernSheet(sheet, title, cancel, close, store.wallpapers::dismissThemes, trailing = {
        if (picker.saving) TGSpinner(theme.strong) else TextButton(apply, enabled = enabled) {
            Text(action, modifier = Modifier.widthIn(max = 144.dp),
                style = theme.style(TGTextStyle.BODY, bold = true, color = if (enabled) theme.controlStrong else theme.muted))
        }
    }, content = content)
    else TGSheet(store.wallpapers::dismissThemes, sheet, title) {
        content()
        Row(Modifier.fillMaxWidth().padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
            verticalAlignment = Alignment.CenterVertically) {
            if (picker.saving) TGSpinner(theme.strong)
            TGButton(cancel, close, enabled = !picker.saving)
            TGButton(action, apply, primary = true, enabled = enabled)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ThemeTabs(store: TGStore, titles: List<String>, index: Int, enabled: Boolean, change: (Int) -> Unit) {
    val theme = LocalTGTheme.current
    SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
        titles.forEachIndexed { at, key ->
            SegmentedButton(index == at, { change(at) }, SegmentedButtonDefaults.itemShape(at, titles.size), enabled = enabled,
                colors = SegmentedButtonDefaults.colors(activeContainerColor = theme.strong.copy(alpha = 0.18f),
                    activeContentColor = theme.strong, inactiveContainerColor = Color.Transparent,
                    inactiveContentColor = theme.text, activeBorderColor = theme.line, inactiveBorderColor = theme.line)) {
                Text(store.t(key), style = theme.style(TGTextStyle.SUBHEADLINE), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
    }
}

@Composable
private fun ThemeButton(store: TGStore, modern: Boolean, key: String, enabled: Boolean = true, action: () -> Unit) {
    val theme = LocalTGTheme.current
    val label = store.t(key)
    if (modern) TextButton(action, enabled = enabled) {
        Text(label, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true, color = if (enabled) theme.controlStrong else theme.muted))
    } else TGButton(label, action, enabled = enabled)
}

@Composable
private fun ColumnScope.TGThemeCatalogue(
    store: TGStore, modern: Boolean, chat: TGChat, records: List<TGChatTheme>, current: TGChatTheme?,
    choice: String, dark: Boolean, enabled: Boolean, changeMode: (Boolean) -> Unit,
    select: (TGChatTheme?) -> Unit, edit: (TGChatTheme?) -> Unit,
) {
    val theme = LocalTGTheme.current
    val context = LocalContext.current
    val general = chat.isAll
    val wallpapers by store.wallpapers.state.collectAsState()
    val saved = remember(records, general) { records.filter { general && it.saved } }
    val shared = remember(records, general, dark) { records.filter { (!general || !it.saved) && it.palette(dark) != null } }
    val options = wallpapers.look.incoming
    val peer = chat.target.takeUnless { general }
    fun modeFor(id: String?) = if (options.active(dark, peer, id)) options.sourceFor(peer, id) else null
    val tile: @Composable (TGChatTheme) -> Unit = { record ->
        val label = listOf(record.emoticon, record.name).filter(String::isNotBlank).distinct().joinToString(" ")
        ThemeTile(label.ifBlank { record.id }, record.palette(dark) ?: record.palette(!dark), modern, dark,
            choice == record.id, enabled, record.document,
            mode = modeFor(record.palette(dark)?.id ?: record.id)) { select(record) }
    }
    Column(Modifier.weight(1f, fill = false).fillMaxWidth().padding(horizontal = 12.dp)) {
        ThemeTabs(store, listOf("Light", "Dark"), if (dark) 1 else 0, enabled) { changeMode(it == 1) }
        if (general && current != null) Text(current.name, style = theme.small(0.95f, theme.text, bold = true, brush = theme.textBrush),
            maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 6.dp))
        if (!general) Text(store.t("Visible to everyone in this chat."), style = theme.small(0.9f, theme.secondary, brush = theme.secondaryBrush),
            modifier = Modifier.padding(vertical = 8.dp))
        if (general || !current?.link.isNullOrEmpty()) {
            Row(Modifier.horizontalScroll(rememberScrollState()).padding(vertical = 4.dp),
                horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                if (general) {
                    ThemeButton(store, modern, "New theme", enabled) { edit(null) }
                    if (current != null && !current.document) {
                        ThemeButton(store, modern, if (current.creator) "Edit theme" else "Edit a copy", enabled) { edit(current) }
                    }
                }
                val link = current?.link.orEmpty()
                if (link.isNotEmpty()) ThemeButton(store, modern, "Share", enabled) {
                    val send = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, link)
                    runCatching { context.startActivity(Intent.createChooser(send, store.t("Share"))) }
                        .onFailure { store.showToast(store.t("Error")) }
                }
            }
        }
        LazyVerticalGrid(GridCells.Adaptive(97.dp), Modifier.fillMaxWidth().tgSheetCap(0.58f),
            contentPadding = PaddingValues(top = 6.dp, bottom = 16.dp), horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)) {
            item(span = { GridItemSpan(maxLineSpan) }) {
                TGIncomingControl(store, modern, chat, palette = current?.palette(dark)?.id ?: current?.id,
                    dark = dark, enabled = enabled)
            }
            if (saved.isNotEmpty()) {
                item(span = { GridItemSpan(maxLineSpan) }) {
                    Text(store.t("My themes"), style = theme.small(0.95f, theme.text, bold = true, brush = theme.textBrush))
                }
                items(saved, key = { it.id }) { tile(it) }
                item(span = { GridItemSpan(maxLineSpan) }) {
                    Text(store.t("Telegram chat themes"), style = theme.small(0.95f, theme.text, bold = true, brush = theme.textBrush))
                }
            }
            item(key = "") { ThemeTile(store.t("Default"), null, modern, dark, choice.isEmpty(), enabled,
                mode = modeFor(null)) { select(null) } }
            items(shared, key = { it.id }) { tile(it) }
        }
    }
}

/** Miniatures are entirely local. Opening the catalogue should never trigger a download for each theme. */
@Composable
private fun ThemeTile(title: String, palette: TGChatPalette?, modern: Boolean, dark: Boolean, chosen: Boolean,
                      enabled: Boolean, document: Boolean = false, mode: TGIncomingMode?, action: () -> Unit) {
    val theme = LocalTGTheme.current
    val adapted = remember(theme, palette, mode) { mode?.let { theme.chatPalette(palette, it, 1f) } }
    val shape = RoundedCornerShape(if (modern) 14.dp else theme.buttonRadius.dp)
    val bubble = RoundedCornerShape(if (modern) 8.dp else theme.bubbleRadius.dp)
    val accent = palette?.accent?.let(TGTheme::hex) ?: theme.strong
    Column(Modifier.fillMaxWidth().clip(shape).clickable(enabled = enabled, role = Role.RadioButton, onClick = action)
        .semantics { selected = chosen }, horizontalAlignment = Alignment.CenterHorizontally) {
        Column(Modifier.fillMaxWidth().height(90.dp).clip(shape)
            .then(if (palette != null && palette.pattern.isEmpty() && palette.colors.size >= 3) {
                val corners = remember(palette.colors) { palette.colors.map(TGTheme::hex) }
                Modifier.drawBehind { drawThemeCorners(corners, 0f) }
            } else Modifier.tgPalette(palette?.colors.orEmpty(), if (dark) Color(0xff142637) else Color(0xffd5e7db)))
            .border(if (chosen) 3.dp else 1.dp, if (chosen) theme.controlStrong else theme.line, shape).padding(10.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp, Alignment.CenterVertically)) {
            if (document) {
                Text("↓", style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.text, brush = theme.textBrush),
                    modifier = Modifier.align(Alignment.CenterHorizontally))
            } else {
                Box(Modifier.fillMaxWidth(0.68f).height(22.dp).clip(bubble)
                    .then(when {
                        adapted == null -> Modifier.tgPalette(palette?.incomingColors.orEmpty(),
                            palette?.incoming?.let(TGTheme::hex) ?: if (dark) Color(0xff182533) else Color.White)
                        adapted.incomingPaint != null -> Modifier.tgBrush(adapted.incomingPaint.brush, alpha = .9f)
                        else -> Modifier.background(adapted.adaptiveFill.copy(alpha = .9f))
                    })
                    .padding(6.dp), contentAlignment = Alignment.CenterStart) {
                    Box(Modifier.fillMaxWidth(0.65f).height(3.dp).clip(CircleShape).tgPalette(palette?.accentColors.orEmpty(), accent))
                }
                Box(Modifier.fillMaxWidth(0.78f).height(24.dp).align(Alignment.End).clip(bubble)
                    .tgPalette(palette?.outgoing.orEmpty(), theme.bubbleOut ?: theme.strong).padding(6.dp),
                    contentAlignment = Alignment.CenterEnd) {
                    Box(Modifier.fillMaxWidth(0.5f).height(3.dp).background(palette?.outbox?.let(TGTheme::hex) ?: theme.background, CircleShape))
                }
            }
        }
        Text((if (chosen) "✓ " else "") + title, style = theme.small(0.8f, if (chosen) theme.strong else theme.text),
            maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 4.dp))
    }
}

// ---- Creating and editing an account theme

@Composable
private fun ColumnScope.TGThemeEditor(
    store: TGStore, modern: Boolean, draft: TGThemeDraft, paletteId: String?,
    patterns: List<TGGalleryWallpaper>?, pattern: TGGalleryWallpaper?,
    valid: (Boolean) -> Unit, change: (TGThemeDraft) -> Unit,
) {
    val theme = LocalTGTheme.current
    var tab by remember { mutableIntStateOf(0) }
    val pager = rememberPagerState(pageCount = { 2 })
    val scope = rememberCoroutineScope()
    val turn = remember { Animatable(0f) }
    val short = LocalConfiguration.current.screenHeightDp < 560 || WindowInsets.ime.getBottom(LocalDensity.current) > 0
    val header: @Composable () -> Unit = {
        ThemeTabs(store, listOf("Background", "Accent", "Messages"), tab, true) { tab = it }
        ThemePreview(store, draft, paletteId, pattern, modern, tab == 2) { turn.value }
    }
    val controls: @Composable ColumnScope.() -> Unit = controls@{
        TGComposeField(store.t("Theme name"), draft.name, { change(draft.copy(name = it.take(128))) }, modern)
        val options = when (tab) {
            0 -> draft.colors
            1 -> listOf(draft.accent, draft.outbox)
            else -> draft.outgoing
        }
        var active by remember(tab) { mutableIntStateOf(0) }
        val index = if (tab == 1) pager.currentPage else active.coerceIn(options.indices)
        val limit = 4
        fun replace(values: List<String>) {
            change(when (tab) {
                0 -> draft.copy(colors = values)
                1 -> draft.copy(accent = values[0], outbox = values[1],
                    accentColors = draft.accentColors.mapIndexed { i, c -> if (i == 0) values[0] else c })
                else -> draft.copy(outgoing = values)
            })
        }
        if (tab == 0) {
            val photo = draft.photo.isNotEmpty()
            val mode = if (photo) 2 else if (draft.pattern.isNotEmpty()) 1 else 0
            val records = remember(patterns, draft.dark) { patterns.orEmpty().sortedBy { it.dark != draft.dark } }
            Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf("Color", "Pattern", "Image").forEachIndexed { at, label ->
                    val first = records.firstOrNull { it.pattern == (at == 1) }
                    TGButton(store.t(label), {
                        if (mode != at) change(when (at) {
                            1 -> draft.copy(pattern = first!!.id, photo = "", intensity = first.intensity ?: 50, blur = false)
                            2 -> draft.copy(photo = first!!.id, pattern = "", intensity = first.dimming ?: first.intensity?.coerceIn(0, 100) ?: 0,
                                motion = first.motion, blur = first.blur)
                            else -> draft.copy(pattern = "", photo = "", motion = false, blur = false)
                        })
                    }, primary = mode == at, enabled = at == 0 || first != null)
                }
                if (!photo && !theme.reduceMotion && options.size > 1) ThemeButton(store, modern, "Play gradient") {
                    scope.launch {
                        turn.snapTo(0f)
                        turn.animateTo(360f, tween(1800, easing = LinearEasing))
                    }
                }
            }
            if (patterns == null) TGSpinner(theme.strong)
            else if (patterns.isEmpty() || mode != 0 && pattern == null) {
                Text(store.t("No backgrounds available"), style = theme.small(0.85f, theme.muted))
            }
            if (mode != 0) {
                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    items(records.filter { it.pattern != photo }, key = { it.id }) { record ->
                        val selectedPattern = record.id == pattern?.id
                        Box(Modifier.width(56.dp).border(if (selectedPattern) 3.dp else 1.dp,
                            if (selectedPattern) theme.strong else theme.line, RoundedCornerShape(if (modern) 10.dp else 2.dp))
                            .semantics { selected = selectedPattern }.padding(3.dp)) {
                            TGGalleryTile(store, record, modern) {
                                if (photo) change(draft.copy(photo = record.id, intensity = record.dimming ?: record.intensity?.coerceIn(0, 100) ?: 0,
                                    blur = record.blur, motion = record.motion))
                                else change(draft.copy(pattern = record.id))
                            }
                        }
                    }
                }
                if (photo) TGComposeToggle(store.t("Blur"), draft.blur, { change(draft.copy(blur = it)) }, modern)
                else TGComposeToggle(store.t("Colored silhouettes"), draft.intensity < 0, { on ->
                    change(draft.copy(intensity = tgPatternSign(draft.intensity, on)))
                }, modern)
                val intensity = draft.intensity.coerceIn(if (photo) 0 else -100, 100)
                TGWallpaperSlider(store.t(if (photo) "Dimming" else "Intensity"), "$intensity%", intensity.toFloat(),
                    if (photo) 0f..100f else -100f..100f, steps = 0, modern) {
                    change(draft.copy(intensity = kotlin.math.round(it).toInt()))
                }
                TGComposeToggle(store.t("Motion"), draft.motion, { change(draft.copy(motion = it)) }, modern)
            }
            if (!photo && (options.size == 2 || options.size > 2 && draft.pattern.isNotEmpty()))
                TGWallpaperSlider(store.t("Rotation"), "${draft.rotation}°", draft.rotation.toFloat(),
                0f..315f, steps = 6, modern) { change(draft.copy(rotation = kotlin.math.round(it / 45f).toInt() * 45)) }
        } else if (tab == 1) {
            val labels = listOf(store.t("Accent color"), store.t("Color de burbujas enviadas") + " · " + store.t("Accent"))
            HorizontalPager(pager, Modifier.fillMaxWidth()) { page ->
                Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(24.dp).background(TGTheme.hex(options[page]), CircleShape))
                    Spacer(Modifier.width(8.dp))
                    Text(labels[page], style = theme.small(0.92f, theme.text, brush = theme.textBrush))
                }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center) {
                labels.forEachIndexed { at, label ->
                    Box(Modifier.size(42.dp).clickable(role = Role.Tab, onClickLabel = label) {
                        scope.launch { if (theme.reduceMotion) pager.scrollToPage(at) else pager.animateScrollToPage(at) }
                    }.semantics { selected = index == at }, contentAlignment = Alignment.Center) {
                        Box(Modifier.size(10.dp).background(if (index == at) theme.strong else theme.muted.copy(alpha = 0.4f), CircleShape))
                    }
                }
            }
        } else {
            TGComposeToggle(store.t("Animated"), draft.animated && options.size > 1, {
                change(draft.copy(animated = it))
            }, modern, enabled = options.size > 1)
        }
        if (tab == 0 && draft.photo.isNotEmpty()) {
            LaunchedEffect(Unit) { valid(true) }
            return@controls
        }
        if (tab != 1) {
            Text(store.t("Colors"), style = theme.small(0.88f, theme.secondary, brush = theme.secondaryBrush))
            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically) {
                options.forEachIndexed { at, value ->
                    TGColorSwatch(value, chosen = at == index, label = store.t("Color") + " ${at + 1}") { active = at }
                }
                if (options.size < limit) TGSymbolButton("+", store.t("Add"), {
                    val hsv = FloatArray(3)
                    android.graphics.Color.colorToHSV(android.graphics.Color.parseColor(options[index]), hsv)
                    replace(options + tgHsvHex((hsv[0] + 45f) % 360f, maxOf(0.2f, hsv[1]), maxOf(0.4f, hsv[2])))
                    active = options.size
                })
                if (options.size > 1) TGSymbolButton("×", store.t("Remove"), {
                    replace(options.filterIndexed { at, _ -> at != index })
                    active = maxOf(0, index - 1)
                })
            }
        }
        key(tab, index, options.size) {
            LaunchedEffect(Unit) { valid(true) }
            TGColourSpectrum(options[index], Color.Gray, modern, store.t("Color") + " ${index + 1}",
                brightnessLabel = store.t("Brightness"), clearLabel = store.t("Delete"), onValid = valid) { value ->
                replace(options.toMutableList().also { it[index] = value })
            }
        }
        if (tab == 1 && index == 0) {
            TGLocalPalette(store, modern, "Color / gradient", draft.accentColors, listOf(draft.accent, draft.outbox)) { colors ->
                change(draft.copy(accentColors = colors, accent = colors.firstOrNull() ?: draft.accent))
            }
        } else if (tab == 2) {
            val wallpapers by store.wallpapers.state.collectAsState()
            val option = if (draft.incomingChanged) draft.adaptiveIncoming else wallpapers.look.incoming.themes[paletteId]
            val source = if (draft.sourceChanged) draft.incomingSource else wallpapers.look.incoming.themeSources[paletteId]
            TGIncomingChoice(store, draft.dark, option, wallpapers.picker?.saving == false,
                change = { change(draft.copy(incomingChanged = true, adaptiveIncoming = it)) },
                source = source, onSource = { change(draft.copy(sourceChanged = true, incomingSource = it)) })
            TGLocalPalette(store, modern, "Color de burbujas recibidas", draft.incomingColors, listOf(draft.incoming)) { colors ->
                change(draft.copy(incomingColors = colors))
            }
        }
    }
    Column(Modifier.fillMaxWidth().weight(1f, fill = false).tgSheetCap(0.8f).padding(horizontal = 12.dp)) {
        if (!short) header()
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)) {
            if (short) header()
            controls()
        }
    }
}

/** The core's fill_image blends the top and bottom edges vertically. A three-colour fill repeats
 *  the first colour in the lower left. Playing the gradient cycles the corners and returns to that fill. */
private fun DrawScope.drawThemeCorners(colors: List<Color>, turn: Float) {
    val phase = (turn % 360f) / 90f
    val whole = phase.toInt()
    val progress = phase - whole
    fun stop(index: Int): Color = colors.getOrElse((index - whole).mod(4)) { colors.first() }
    fun corner(index: Int) = if (progress == 0f) stop(index) else lerp(stop(index), stop(index - 1), progress)
    drawRect(Brush.horizontalGradient(listOf(corner(0), corner(1))))
    val canvas = drawContext.canvas
    canvas.saveLayer(Rect(Offset.Zero, size), Paint())
    try {
        drawRect(Brush.horizontalGradient(listOf(corner(3), corner(2))))
        drawRect(Brush.verticalGradient(listOf(Color.Transparent, Color.Black)), blendMode = BlendMode.DstIn)
    } finally {
        canvas.restore()
    }
}

/** A local chat sample reacts immediately, even while the selected pattern is still downloading. */
@Composable
private fun ThemePreview(
    store: TGStore, draft: TGThemeDraft, paletteId: String?, pattern: TGGalleryWallpaper?, modern: Boolean,
    showMotion: Boolean, rotation: () -> Float,
) {
    val theme = LocalTGTheme.current
    val wallpapers by store.wallpapers.state.collectAsState()
    val active = if (draft.incomingChanged) draft.dark && (draft.adaptiveIncoming ?: wallpapers.look.incoming.enabled)
        else wallpapers.look.incoming.active(draft.dark, null, paletteId)
    val layer = if (active)
        remember(draft.photo, theme.background) { TGIncomingLayer(theme.background) } else null
    val radius = if (modern) 14 else theme.bubbleRadius
    val inShape = theme.chatShape(false, modern, regularRadius = radius)
    val outShape = theme.chatShape(true, modern, regularRadius = radius)
    val colors = remember(draft.colors) { draft.colors.map(TGTheme::hex) }
    val mode = if (draft.sourceChanged) draft.incomingSource ?: wallpapers.look.incoming.source
        else wallpapers.look.incoming.sourceFor(null, paletteId)
    val manual = draft.incomingColors.isNotEmpty() || draft.customIncomingBase
    val official = active && mode.official(manual || theme.bubbleIn != null || theme.incomingPaint != null)
    val own = active && !official && (theme.incomingPaint != null || mode == TGIncomingMode.AUTO && !manual && theme.bubbleIn != null)
    val incoming = when {
        official -> remember(draft) { TGTheme.hex(draft.officialIncoming()) }
        own -> theme.adaptiveFill
        else -> TGTheme.hex(draft.incoming)
    }
    val outgoing = remember(draft.outgoing) { draft.outgoing.map(TGTheme::hex) }
    val incomingStops = remember(incoming, draft.incomingColors, official, own, theme.incomingPaint) {
        when {
            official -> listOf(incoming)
            own -> theme.incomingPaint?.stops ?: listOf(incoming)
            else -> draft.incomingColors.map(TGTheme::hex).ifEmpty { listOf(incoming) }
        }
    }
    val incomingInk = remember(incomingStops) { TGTheme.gradientInk(incomingStops) }
    val outgoingInk = remember(outgoing) { TGTheme.gradientInk(outgoing) }
    val accent = TGTheme.hex(draft.accent).takeIf { shade -> incomingStops.all { shade.readableOver(it) } } ?: incomingInk
    val outbox = TGTheme.hex(draft.outbox).takeIf { outgoing.all { fill -> it.readableOver(fill) } } ?: outgoingInk
    val phase = if (draft.animated && outgoing.size > 1 && showMotion && !theme.reduceMotion) {
        rememberInfiniteTransition(label = "bubble").animateFloat(0f, 1f,
            infiniteRepeatable(tween(1900), RepeatMode.Reverse), label = "scroll")
    } else null
    val field: DrawScope.() -> Unit = {
        if (colors.size == 1) drawRect(colors.first())
        else if (colors.size >= 3 && draft.pattern.isEmpty()) drawThemeCorners(colors, rotation())
        else {
            val angle = Math.toRadians((rotation() + draft.rotation).toDouble())
            val axis = Offset(-sin(angle).toFloat() * size.width / 2f, cos(angle).toFloat() * size.height / 2f)
            drawRect(Brush.linearGradient(colors, center - axis, center + axis))
        }
    }
    Box(Modifier.fillMaxWidth().padding(vertical = 6.dp).clip(RoundedCornerShape(radius.dp)).drawBehind(field)
        .tgIncomingBackdrop(layer?.takeIf { draft.photo.isEmpty() })) {
        // Measure the two sample messages first. A full-size drawing must not consume the controls' height.
        if (pattern != null) key(pattern.id) {
            Box(Modifier.matchParentSize()) {
                if (pattern.pattern) TGThemePattern(store, pattern.id, draft.intensity, colors, draft.rotation)
                else {
                    val file by produceState<String?>(null, pattern.id, draft.intensity, draft.blur) {
                        kotlinx.coroutines.delay(275)
                        value = store.wallpapers.themePhoto(pattern.id, draft.intensity, draft.blur).orEmpty()
                    }
                    if (file == null) TGSpinner(theme.strong)
                    else if (file.isNullOrEmpty()) Text(store.t("No backgrounds available"), style = theme.small(0.8f, theme.danger))
                    else TGWallpaperPicture(store.wallpaperUrl(file.orEmpty(), preview = true), false, draft.motion, Modifier.fillMaxSize(), layer)
                }
            }
        }
        Column(Modifier.fillMaxWidth().padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            val fill = if (layer == null) Modifier.tgPalette(draft.incomingColors, incoming)
                else Modifier.tgIncomingBubble(layer, incomingStops.first(),
                    remember(incomingStops) { if (incomingStops.size > 1) Brush.linearGradient(incomingStops) else null }, field)
            Row(Modifier.clip(inShape).then(fill).tgTailInset(inShape).padding(horizontal = 12.dp, vertical = 7.dp),
                verticalAlignment = Alignment.CenterVertically) {
                if (draft.accentColors.isNotEmpty()) Box(Modifier.padding(end = 5.dp).size(12.dp).clip(CircleShape)
                    .tgPalette(draft.accentColors, accent))
                Text("TeleGraph", style = theme.small(0.88f, accent, bold = true))
                Text(" · " + store.t("Mensaje"), style = theme.small(0.88f, theme.messageInk(false) ?: incomingInk, brush = theme.messageBrush(false)))
            }
            Row(Modifier.align(Alignment.End).clip(outShape).drawBehind {
                if (outgoing.size == 1) drawRect(outgoing.first()) else {
                    val shift = phase?.value
                    val height = if (shift == null) size.height else size.height * 2f
                    val start = -(shift ?: 0f) * size.height
                    drawRect(Brush.verticalGradient(outgoing, start, start + height))
                }
            }.tgTailInset(outShape).padding(horizontal = 12.dp, vertical = 7.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(draft.name.ifBlank { store.t("Preview") }, maxLines = 1, overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f, fill = false), style = theme.small(0.88f, theme.messageInk(true) ?: outgoingInk, brush = theme.messageBrush(true)))
                Text("  ✓✓", style = theme.small(0.83f, theme.metadataInk(true) ?: outbox, brush = theme.metadataBrush(true)))
            }
        }
    }
}
