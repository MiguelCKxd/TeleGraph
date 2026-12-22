// 4.0 phase 3n: «Ajustes» in «Clásico» and «Moderno» (TGSettings.kt says what they show and does what they
// ask), and Telegram's notification settings over any screen (TGNotificationsHost). As
// native/ios/App/TGSettingsViews.swift.
package org.tgas.nativeui

import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.ProgressBarRangeInfo
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.progressBarRangeInfo
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.setProgress
import androidx.compose.ui.semantics.toggleableState
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.Create
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ScrollableTabRow
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRowDefaults
import androidx.compose.material3.TabRowDefaults.tabIndicatorOffset
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

/** The theme's colour the web names (--text, --bg, --strong...): what a colour row shows while it is unset. */
private fun TGTheme.named(name: String): Color = when (name) {
    "bg" -> background
    "strong" -> strong
    "panel" -> panel
    "selected" -> selected
    "muted" -> muted
    "line" -> line
    "chatSeparator" -> chatSeparatorColor
    "missedCall" -> missedCall
    else -> text
}

private fun Modifier.settingSwatch(row: TGSettingRow.Colour, theme: TGTheme): Modifier {
    theme.brush(row.paletteKey)?.let { return tgBrush(it) }
    val paint = when (row.key) {
        "s:accent_color", "s:accent_end_color" -> theme.accentPaint
        "s:bubble_in_color", "s:bubble_in_end_color" -> theme.incomingPaint
        "s:bubble_out_color", "s:bubble_out_end_color" -> theme.outgoingPaint
        else -> null
    }
    return paint?.let { tgBrush(it.brush) } ?: background(tgHex(row.value) ?: theme.named(row.fallback))
}

private fun tgHex(value: String): Color? = runCatching { Color(android.graphics.Color.parseColor(value)) }.getOrNull()

/** What a section heads while searching: its tab and its own title. */
private fun TGSettingMatch.title(store: TGStore): String = listOf(store.t(tab.label), section.title).filter { it.isNotEmpty() }.distinct().joinToString(" · ")

/** 5.1: the model of «Ajustes» as a bottom tab lives in the store (TGStore.tabModel), so going to another tab and back
 *  neither loads it from nothing nor leaves the section chosen; a pushed «Ajustes» keeps its own. */
@Composable
private fun rememberSettingsModel(store: TGStore, account: String?): TGSettings {
    val root = LocalTGTabRoot.current
    return remember(account, root) { if (root) store.tabModel("settings") { TGSettings(store) } else TGSettings(store).apply { pushed = true } }
}

/** 5.1: the search built ~200 rows (and their words) on the main thread at every keystroke; it is made on another
 *  thread now, the previous results staying until the new ones arrive. A section's own rows are still made here. */
@Composable
private fun rememberSettingSections(store: TGStore, settings: TGSettings, state: TGSettings.State, shell: TGState):
    List<Pair<String, TGSettingSection>>? {
    LaunchedEffect(settings) {
        store.wallpapers.state.map { it.look.incoming.enabled to it.look.incoming.source }.distinctUntilChanged()
            .collect { (enabled, source) -> settings.reflectIncoming(enabled, source) }
    }
    val searching = state.query.isNotBlank()
    val section = if (searching) null else remember(state, shell.texts, shell.accounts, shell.lock) {
        settings.sections(state.tab).map { it.title to it }
    }
    // 5.1: null until a search has its first results: «Sin resultados.» flashed at the first letter typed, and a new
    // search started from the last one's results.
    val found by produceState<List<Pair<String, TGSettingSection>>?>(null, searching, state, shell.texts, shell.accounts, shell.lock) {
        if (searching) value = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.Default) {
            settings.matches(state.query).map { it.title(store) to it.section }
        } else value = null
    }
    return section ?: found
}

/** 5.1: a first load that failed: its error and «Retry», instead of an endless «Cargando...». */
@Composable
private fun TGSettingsRetry(store: TGStore, settings: TGSettings, modern: Boolean) {
    val theme = LocalTGTheme.current
    Column(Modifier.fillMaxWidth().padding(vertical = 24.dp), horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(store.t("Error"), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
        if (modern) TextButton({ store.launch { settings.load() } }) {
            Text(store.t("Retry"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
        } else TGButton(store.t("Retry"), { store.launch { settings.load() } })
    }
}

// ---- Clásico

/** «Ajustes» in «Clásico»: «< Ajustes», the search, the tabs and the rows of the chosen one (settingsView). */
@Composable
internal fun TGSettingsScreen(store: TGStore, tab: TGSettingsTab?, openChat: (TGChat, Long) -> Unit, openDevices: () -> Unit,
                              close: () -> Unit) {
    val theme = LocalTGTheme.current
    val focus = LocalFocusManager.current
    val shell by store.state.collectAsState()
    val settings = rememberSettingsModel(store, shell.account)
    val state by settings.state.collectAsState()
    // 5.1: after «Usar», Settings of the new account opens on the section it was on.
    LaunchedEffect(settings) { settings.load(tab ?: store.keptSettingsTab(shell.account, pushed = false)) }
    TGSettingsRoute(settings, state.route, openDevices)
    val searching = state.query.isNotBlank()
    // The texts change with the language (shell.texts), so the sections are made again.
    val sections = rememberSettingSections(store, settings, state, shell)
    Box(Modifier.fillMaxSize()) {
        TGBackdrop(store)
        Column(Modifier.fillMaxSize()) {
            TGBar {
                // 4.0.1: a bottom tab's base has no way back.
                if (!LocalTGTabRoot.current) TGSymbolButton("<", store.t("Volver"), close)
                TGBarTitle(store.t("Ajustes"))
            }
            Box(Modifier.fillMaxWidth().tgPanel(theme).tgSeparator(theme, "solid", color = theme.line)
                .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.5f))) {
                TGInput(state.query, { settings.search(it) }, placeholder = store.t("Buscar en ajustes"), action = ImeAction.Search)
            }
            if (!searching) {
                TGTabs(store, TGSettingsTab.entries.map { it.key to it.label }, on = { it == state.tab.key }, select = { key ->
                    focus.clearFocus()
                    TGSettingsTab.entries.firstOrNull { it.key == key }?.let(settings::select)
                })
            }
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = theme.emDp(2f))) {
                if (!state.loaded && state.failed) item("retry") { TGSettingsRetry(store, settings, modern = false) }
                else if (!state.loaded || searching && sections.isNullOrEmpty()) item("empty") {
                    Box(Modifier.fillMaxWidth().height(120.dp)) {
                        if (!state.loaded || sections != null) TGEmpty(store.t(if (!state.loaded) "Cargando..." else "Sin resultados."), busy = !state.loaded)
                    }
                } else itemsIndexed(sections.orEmpty(), key = { index, _ -> "${state.tab}-$index-$searching" }) { _, (title, section) ->
                    Column(Modifier.fillMaxWidth().tgSeparator(theme, "dashed", color = theme.line)
                        .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.6f)),
                        verticalArrangement = Arrangement.spacedBy(theme.emDp(0.45f))) {
                        if (title.isNotEmpty()) Text(title, style = theme.small(0.95f, theme.title, bold = true, brush = theme.titleBrush), modifier = Modifier.semantics { heading() })
                        section.rows.forEach { row -> TGClassicSettingRow(store, settings, row) { focus.clearFocus() } }
                    }
                }
            }
        }
    }
    TGSettingsSheets(store, settings, modern = false, openChat)
}

/** Expose the whole setting once and retain each control's operation on the same focus stop. */
private fun Modifier.settingAccessibility(store: TGStore, settings: TGSettings, row: TGSettingRow, tap: () -> Unit) =
    clearAndSetSemantics {
        contentDescription = listOf(row.label, row.shown, row.note).filter { it.isNotBlank() }.distinct().joinToString(", ")
        if (row !is TGSettingRow.Info && row !is TGSettingRow.Note && row !is TGSettingRow.Picture) {
            role = if (row is TGSettingRow.Toggle) Role.Switch else Role.Button
            onClick { tap(); true }
        }
        when (row) {
            is TGSettingRow.Toggle -> toggleableState = androidx.compose.ui.state.ToggleableState(row.on)
            is TGSettingRow.Number -> {
                progressBarRangeInfo = ProgressBarRangeInfo(row.value.toFloat(), row.min.toFloat()..row.max.toFloat())
                setProgress { value -> store.launch { settings.number(row, value.roundToInt()) }; true }
            }
            is TGSettingRow.Colour -> if (row.value.isNotEmpty()) {
                customActions = listOf(CustomAccessibilityAction(store.t("Restablecer")) {
                    store.launch { settings.colour(row, "") }; true
                })
            }
            else -> Unit
        }
    }

/** A row of «Clásico» (the web's `.setting`): its label, then its control. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGClassicSettingRow(store: TGStore, settings: TGSettings, row: TGSettingRow, leave: () -> Unit) {
    val theme = LocalTGTheme.current
    val links = LocalUriHandler.current
    val context = androidx.compose.ui.platform.LocalContext.current
    val tap: () -> Unit = {
        leave()
        // «Política de privacidad» is a page of the web, opened by the system.
        when (row.key) {
            "a:privacy" -> runCatching { links.openUri(TG_PRIVACY_URL) }
            "a:home_icons" -> if (!TGHomeIcons.openEditor(context)) store.showToast(store.t("Error"))
            else -> store.launch { settings.tap(row) }
        }
    }
    val line: @Composable (@Composable () -> Unit) -> Unit = { control ->
        FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f)),
            verticalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
            Text(row.label, style = theme.small(0.95f, theme.text, brush = theme.textBrush), modifier = Modifier.weight(1f).align(Alignment.CenterVertically))
            control()
        }
    }
    // A long value goes under its label instead of squeezing it into a narrow column.
    val stacked: @Composable (String, @Composable () -> Unit) -> Unit = { shown, control ->
        if (theme.scale >= 1.35f || androidx.compose.ui.platform.LocalDensity.current.fontScale >= 1.3f || row.label.length + shown.length > 36) Column(verticalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
            Text(row.label, style = theme.small(0.95f, theme.text, brush = theme.textBrush))
            control()
        } else line(control)
    }
    // Phase 5a: as the web's `<label class="setting">`, a tap anywhere on a switch's row flips it.
    val whole = if (row is TGSettingRow.Toggle) Modifier.clickable(remember { MutableInteractionSource() }, indication = null) { tap() } else Modifier
    Box(Modifier.fillMaxWidth().settingAccessibility(store, settings, row, tap).then(whole)) {
        when (row) {
            is TGSettingRow.Toggle -> Column {
                line { TGToggle(row.on, row.label, enabled = !row.waiting) { tap() } }
                if (row.note.isNotEmpty()) Text(row.note, style = theme.small(0.82f, theme.muted))
            }
            is TGSettingRow.Choice -> stacked(row.shown) {
                TGButton(row.shown.ifEmpty { "…" }, tap, enabled = !row.waiting, label = row.label + ": " + row.shown)
            }
            is TGSettingRow.Field -> stacked(row.shown) { TGButton(row.shown, tap, label = row.label + ": " + row.shown) }
            is TGSettingRow.Number -> stacked(row.shown) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
                    TGButton("−", { store.launch { settings.step(row, -1) } }, enabled = row.value > row.min, label = row.label + " −")
                    TGButton(row.value.toString(), tap, label = row.label + ": " + row.value)
                    TGButton("+", { store.launch { settings.step(row, 1) } }, enabled = row.value < row.max, label = row.label + " +")
                }
            }
            // The swatch opens the picker (TGColourPicker.kt); a colour chosen can go back to the theme's under it.
            is TGSettingRow.Colour -> Column(verticalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
                line {
                    Box(Modifier.size(28.dp).clip(theme.buttonShape).settingSwatch(row, theme)
                        .border(1.dp, theme.line, theme.buttonShape).clickable(role = Role.Button, onClickLabel = row.label, onClick = tap)
                        .semantics { contentDescription = row.label })
                }
                if (row.value.isNotEmpty()) TGButton(store.t("Restablecer"), { leave(); store.launch { settings.colour(row, "") } },
                    label = store.t("Restablecer") + ": " + row.label)
            }
            // The default reaction or the emoji status: the emoji itself, a custom one drawn (phase 3o).
            is TGSettingRow.Button -> if (row.shown.isNotEmpty()) line {
                Box(Modifier.size(44.dp).clickable(role = Role.Button, onClickLabel = row.label, onClick = tap)
                    .semantics { contentDescription = row.label }, contentAlignment = Alignment.Center) {
                    TGReactionEmoji(store, row.shown, theme.small(1.2f, theme.text, brush = theme.textBrush), 24.dp)
                }
            }
            else TGButton(row.label, tap, danger = row.danger)
            is TGSettingRow.Info -> line { Text(row.shown, style = theme.small(0.9f, theme.muted)) }
            is TGSettingRow.Note -> Text(row.text, style = theme.small(0.82f, theme.muted))
            is TGSettingRow.Link -> line {
                TGButton(if (row.value.isEmpty()) ">" else row.value + " >", tap,
                    label = row.label + if (row.value.isEmpty()) "" else ": " + row.value)
            }
            is TGSettingRow.Swatch -> line {
                if (row.colors.isEmpty()) TGButton(store.t("Default"), tap, label = row.label + ": " + store.t("Default"))
                else Box(Modifier.size(44.dp).clickable(role = Role.Button, onClickLabel = row.label, onClick = tap)
                    .semantics { contentDescription = row.label }, contentAlignment = Alignment.Center) {
                    TGSwatch(row.colors, 28.dp, round = false)
                }
            }
            is TGSettingRow.Picture -> TGSettingPicture(store, row)
        }
    }
}

/** Phase 3p: a picture the core draws (the logo being chosen), centred; «—» when it cannot be had. */
@Composable
private fun TGSettingPicture(store: TGStore, row: TGSettingRow.Picture) {
    val theme = LocalTGTheme.current
    val url = remember(LocalTGResourceKey.current, row.path, row.query) { store.client.resource(row.path, row.query) }
    var failed by remember(url) { mutableStateOf(false) }
    val image by produceState<ImageBitmap?>(null, url) {
        value = fetchImage(url)
        failed = value == null
    }
    Box(Modifier.fillMaxWidth().padding(vertical = 8.dp), contentAlignment = Alignment.Center) {
        Box(Modifier.size(180.dp).semantics { contentDescription = row.label }, contentAlignment = Alignment.Center) {
            val picture = image
            when {
                picture != null -> Image(picture, contentDescription = null, contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize())
                failed -> Text("—", style = theme.small(1.2f, theme.muted))
                else -> CircularProgressIndicator(color = theme.muted, strokeWidth = 2.dp, modifier = Modifier.size(24.dp))
            }
        }
    }
}

// ---- Moderno

/** «Ajustes» in «Moderno»: Material's bar, a rounded search, the tabs and grouped cards of rows. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGModernSettingsScreen(store: TGStore, tab: TGSettingsTab?, openChat: (TGChat, Long) -> Unit, openDevices: () -> Unit,
                                    close: () -> Unit) {
    val theme = LocalTGTheme.current
    val haptic = LocalHapticFeedback.current
    val focus = LocalFocusManager.current
    val shell by store.state.collectAsState()
    val settings = rememberSettingsModel(store, shell.account)
    val state by settings.state.collectAsState()
    // 5.1: after «Usar», Settings of the new account opens on the section it was on.
    LaunchedEffect(settings) { settings.load(tab ?: store.keptSettingsTab(shell.account, pushed = false)) }
    TGSettingsRoute(settings, state.route, openDevices)
    val searching = state.query.isNotBlank()
    val sections = rememberSettingSections(store, settings, state, shell)
    val tabs = TGSettingsTab.entries
    val selected = tabs.indexOf(state.tab)
    TGModernMaterial {
        Column(Modifier.fillMaxSize().tgBackground(theme)) {
            Row(Modifier.fillMaxWidth().heightIn(min = 60.dp).tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 4.dp),
                verticalAlignment = Alignment.CenterVertically) {
                // 4.0.1: a bottom tab's base has no way back.
                if (!LocalTGTabRoot.current) IconButton(close) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong) }
                else androidx.compose.foundation.layout.Spacer(Modifier.padding(start = 12.dp))
                Text(store.t("Ajustes"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = tgReadableLines(),
                    modifier = Modifier.weight(1f).semantics { heading() })
            }
            Row(
                Modifier.tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 16.dp, vertical = 8.dp).fillMaxWidth().heightIn(min = 44.dp)
                    .clip(theme.modernFieldShape).background(theme.panel).padding(horizontal = 12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Filled.Search, null, tint = theme.muted, modifier = Modifier.size(20.dp))
                Spacer(Modifier.size(8.dp))
                BasicTextField(
                    value = state.query,
                    onValueChange = { settings.search(it) },
                    singleLine = true,
                    textStyle = theme.style(TGTextStyle.BODY),
                    cursorBrush = SolidColor(theme.strong),
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search, autoCorrectEnabled = false),
                    modifier = Modifier.weight(1f).semantics { contentDescription = store.t("Buscar en ajustes") },
                    decorationBox = { field ->
                        Box {
                            if (state.query.isEmpty()) Text(store.t("Buscar en ajustes"), style = theme.style(TGTextStyle.BODY, color = theme.muted))
                            field()
                        }
                    },
                )
                if (state.query.isNotEmpty()) {
                    // 5.1: a 36 dp target around the 20 dp cross (it was the cross alone), within the field's height.
                    Box(Modifier.size(36.dp).clip(CircleShape).clickable(role = Role.Button) { settings.search("") },
                        contentAlignment = Alignment.Center) {
                        Icon(Icons.Filled.Close, store.t("Cerrar"), tint = theme.muted, modifier = Modifier.size(20.dp))
                    }
                }
            }
            if (!searching) {
                ScrollableTabRow(selected, containerColor = theme.fill(theme.bar), contentColor = theme.strong, edgePadding = 8.dp,
                    indicator = { positions ->
                        if (selected < positions.size) TabRowDefaults.PrimaryIndicator(Modifier.tabIndicatorOffset(positions[selected]),
                            width = 36.dp, color = theme.strong)
                    },
                    divider = { Box(Modifier.fillMaxWidth().height(0.5.dp).background(theme.line)) }) {
                    tabs.forEachIndexed { index, item ->
                        val on = index == selected
                        Tab(on, {
                            if (!on) {
                                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                focus.clearFocus()
                                settings.select(item)
                            }
                        }, text = {
                            Text(store.t(item.label), style = theme.style(TGTextStyle.SUBHEADLINE, bold = on, color = if (on) theme.title else theme.secondary, brush = if (on) theme.titleBrush else theme.secondaryBrush))
                        })
                    }
                }
            }
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 12.dp, bottom = 32.dp),
                verticalArrangement = Arrangement.spacedBy(18.dp)) {
                if (!state.loaded && state.failed) item("retry") { TGSettingsRetry(store, settings, modern = true) }
                else if (!state.loaded || searching && sections.isNullOrEmpty()) item("empty") {
                    Row(Modifier.fillMaxWidth().height(120.dp), horizontalArrangement = Arrangement.Center,
                        verticalAlignment = Alignment.CenterVertically) {
                        if (!state.loaded) {
                            CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.size(10.dp))
                        }
                        if (!state.loaded || sections != null) {
                            Text(store.t(if (!state.loaded) "Cargando..." else "Sin resultados."), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                        }
                    }
                } else itemsIndexed(sections.orEmpty(), key = { index, _ -> "${state.tab}-$index-$searching" }) { _, (title, section) ->
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        if (title.isNotEmpty()) {
                            Text(title, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush), modifier = Modifier.semantics { heading() }.padding(start = 16.dp))
                        }
                        Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(theme.panel)) {
                            section.rows.forEachIndexed { index, row ->
                                if (index > 0) Box(Modifier.padding(start = 16.dp).fillMaxWidth().height(0.5.dp).background(theme.line))
                                TGModernSettingRow(store, settings, row) {
                                    haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                    focus.clearFocus()
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    TGSettingsSheets(store, settings, modern = true, openChat)
}

/** A row of «Moderno»'s cards: a switch, a value with its chevron, a slider, a swatch or an action. */
@Composable
private fun TGModernSettingRow(store: TGStore, settings: TGSettings, row: TGSettingRow, touched: () -> Unit) {
    val theme = LocalTGTheme.current
    val links = LocalUriHandler.current
    val context = androidx.compose.ui.platform.LocalContext.current
    val tap: () -> Unit = {
        touched()
        // «Política de privacidad» is a page of the web, opened by the system.
        when (row.key) {
            "a:privacy" -> runCatching { links.openUri(TG_PRIVACY_URL) }
            "a:home_icons" -> if (!TGHomeIcons.openEditor(context)) store.showToast(store.t("Error"))
            else -> store.launch { settings.tap(row) }
        }
    }
    val padding = Modifier.padding(horizontal = 16.dp, vertical = 12.dp)
    val chevron: @Composable () -> Unit = {
        Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = theme.muted, modifier = Modifier.size(20.dp))
    }
    Box(Modifier.fillMaxWidth().settingAccessibility(store, settings, row, tap)) {
        when (row) {
            is TGSettingRow.Toggle -> Row(Modifier.fillMaxWidth().heightIn(min = 48.dp)
                .clickable(enabled = !row.waiting, role = Role.Switch, onClick = tap).then(padding),
                verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(row.label, style = theme.style(TGTextStyle.BODY))
                    if (row.note.isNotEmpty()) Text(row.note, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
                }
                Spacer(Modifier.width(12.dp))
                // 5.1: greyed in its place while its value is still on its way.
                Switch(row.on, null, enabled = !row.waiting, colors = SwitchDefaults.colors(checkedTrackColor = theme.controlStrong, checkedThumbColor = Color.White,
                    uncheckedTrackColor = theme.secondary.copy(alpha = 0.4f), uncheckedThumbColor = Color.White,
                    uncheckedBorderColor = Color.Transparent))
            }
            is TGSettingRow.Choice, is TGSettingRow.Field -> {
                val target = Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(enabled = !row.waitingRow, role = Role.Button, onClick = tap).then(padding)
                if (theme.scale >= 1.35f || androidx.compose.ui.platform.LocalDensity.current.fontScale >= 1.3f) {
                    Column(target) {
                        Text(row.label, style = theme.style(TGTextStyle.BODY))
                        Text(row.shown, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                    }
                } else Row(target, verticalAlignment = Alignment.CenterVertically) {
                    Text(row.label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                    Text(row.shown, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush), maxLines = 1, overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.padding(start = 12.dp).widthIn(max = 200.dp))
                    chevron()
                }
            }
            is TGSettingRow.Number -> {
                // The slider moves at once and saves where it stops. 5.1: only while the finger is on it; then the
                // saved value shows (a value the core refused stayed on screen as if saved).
                var moving by remember(row) { mutableFloatStateOf(row.value.toFloat()) }
                var sliding by remember(row) { mutableStateOf(false) }
                val shownValue = if (sliding) moving else row.value.toFloat()
                Column(padding) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(row.label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                        Text(shownValue.roundToInt().toString(), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush),
                            modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable(role = Role.Button, onClickLabel = row.label, onClick = tap)
                                .padding(horizontal = 8.dp, vertical = 4.dp))
                    }
                    Slider(shownValue, { sliding = true; moving = it }, valueRange = row.min.toFloat()..row.sliderMax.toFloat(),
                        onValueChangeFinished = {
                            val chosen = moving.roundToInt()
                            // 5.1: the value let go stays until it is saved: the thumb jumped back to the old one
                            // for a frame or two, then forward again.
                            store.launch {
                                try {
                                    settings.number(row, chosen)
                                } finally {
                                    sliding = false
                                }
                            }
                        },
                        colors = SliderDefaults.colors(thumbColor = theme.controlStrong, activeTrackColor = theme.controlStrong,
                            inactiveTrackColor = theme.secondary.copy(alpha = 0.3f)),
                        modifier = Modifier.semantics { contentDescription = row.label })
                }
            }
            is TGSettingRow.Colour -> {
                val controls: @Composable () -> Unit = {
                    Box(Modifier.size(26.dp).clip(CircleShape).settingSwatch(row, theme)
                        .border(1.dp, theme.line, CircleShape))
                    if (row.value.isNotEmpty()) TextButton({ store.launch { settings.colour(row, "") } },
                        modifier = Modifier.semantics { contentDescription = store.t("Restablecer") + ": " + row.label }) {
                        Text(store.t("Restablecer"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    } else Spacer(Modifier.width(6.dp))
                    chevron()
                }
                val target = Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(role = Role.Button, onClick = tap).then(padding)
                // 5.1: with large text the swatch, «Restablecer» and the chevron squeezed the label into a sliver;
                // as the lists' choices, they go under it there.
                if (theme.scale >= 1.35f || androidx.compose.ui.platform.LocalDensity.current.fontScale >= 1.3f) {
                    Column(target) {
                        Text(row.label, style = theme.style(TGTextStyle.BODY))
                        Row(verticalAlignment = Alignment.CenterVertically) { controls() }
                    }
                } else Row(target, verticalAlignment = Alignment.CenterVertically) {
                    Text(row.label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                    controls()
                }
            }
            is TGSettingRow.Button -> Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(role = Role.Button, onClick = tap).then(padding),
                verticalAlignment = Alignment.CenterVertically) {
                Text(row.label, style = theme.style(TGTextStyle.BODY, color = if (row.danger) theme.danger else theme.controlStrong),
                    modifier = Modifier.weight(1f))
                if (row.shown.isNotEmpty()) TGReactionEmoji(store, row.shown, theme.style(TGTextStyle.BODY), 24.dp)
            }
            is TGSettingRow.Info -> Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).then(padding), verticalAlignment = Alignment.CenterVertically) {
                Text(row.label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                Text(row.shown, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush), textAlign = TextAlign.End,
                    modifier = Modifier.padding(start = 12.dp).widthIn(max = 220.dp))
            }
            is TGSettingRow.Note -> Text(row.text, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush), modifier = padding)
            is TGSettingRow.Link -> Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(role = Role.Button, onClick = tap).then(padding),
                verticalAlignment = Alignment.CenterVertically) {
                Text(row.label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                if (row.value.isNotEmpty()) {
                    Text(row.value, style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush), modifier = Modifier.padding(start = 12.dp))
                }
                chevron()
            }
            is TGSettingRow.Swatch -> Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(role = Role.Button, onClick = tap).then(padding)
                .semantics { if (row.colors.isEmpty()) contentDescription = row.label + ": " + store.t("Default") },
                verticalAlignment = Alignment.CenterVertically) {
                Text(row.label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                if (row.colors.isEmpty()) Text(store.t("Default"), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                else TGSwatch(row.colors, 26.dp)
                Spacer(Modifier.width(6.dp))
                chevron()
            }
            is TGSettingRow.Picture -> TGSettingPicture(store, row)
        }
    }
}

/** Phase 3o: where Settings sends the screen: «Dispositivos», or a page the system opens (my.telegram.org). */
@Composable
private fun TGSettingsRoute(settings: TGSettings, route: String?, openDevices: () -> Unit) {
    val links = LocalUriHandler.current
    LaunchedEffect(route) {
        when {
            route == null -> return@LaunchedEffect
            route == "devices" -> openDevices()
            else -> runCatching { links.openUri(route) }
        }
        settings.routed()
    }
}

// ---- the sheets over Settings

/** The sheet [settings] shows; «Ir al mensaje» opens its chat with [openChat]. */
@Composable
private fun TGSettingsSheets(store: TGStore, settings: TGSettings, modern: Boolean, openChat: (TGChat, Long) -> Unit) {
    val state by settings.state.collectAsState()
    val gone = { settings.dismiss() }
    when (val sheet = state.sheet) {
        null -> {}
        is TGSettingsSheet.Choose -> key(sheet) {
            TGSettingList(store, modern, sheet.row.label, sheet.row.options.map { option ->
                TGSettingItem(option.label, chosen = option.value == sheet.row.value) { settings.choose(sheet.row, option) }
            }, gone, search = sheet.row.key == "p:translation_language")
        }
        is TGSettingsSheet.Prompt -> key(sheet) { TGSettingPrompt(store, settings, sheet, modern, gone) }
        is TGSettingsSheet.Colour -> key(sheet) { TGSettingColour(store, settings, sheet.row, modern, gone) }
        is TGSettingsSheet.Reaction -> key(sheet) { TGSettingReaction(store, settings, sheet, modern, gone) }
        is TGSettingsSheet.Status -> key("status") { TGSettingStatus(store, settings, sheet, modern, gone) }
        is TGSettingsSheet.History -> key("history-" + sheet.kind) { TGSettingHistory(store, settings, sheet, modern, gone) }
        is TGSettingsSheet.Period -> key(sheet) { TGSettingPeriod(store, settings, sheet.kind, modern, gone) }
        is TGSettingsSheet.Download -> key(sheet) {
            TGSettingList(store, modern, sheet.row.title, settings.downloadChoices(sheet.row).map { (choice, label) ->
                TGSettingItem(label) {
                    val chat = settings.download(sheet.row, choice)
                    val id = sheet.row.messageId
                    if (chat != null && id != null) openChat(chat, id)
                }
            }, gone)
        }
        is TGSettingsSheet.Confirm -> key(sheet) { TGSettingQuestion(store, modern, sheet.text, sheet.danger, sheet.action, gone) }
        is TGSettingsSheet.Actions -> key(sheet) { TGSettingList(store, modern, sheet.title, sheet.items, gone) }
        is TGSettingsSheet.Pin -> key(sheet) { TGSettingPinForm(store, settings, sheet.form, modern, gone) }
        is TGSettingsSheet.Palette -> key(sheet) { TGSettingPaletteSheet(store, settings, sheet.palette, modern, gone) }
        is TGSettingsSheet.Siri -> key(sheet) { TGSettingSiriSheet(store, settings, sheet.chats, modern, gone) }
        TGSettingsSheet.EmojiStatus -> key(sheet) { TGSettingEmojiStatus(store, settings, modern, gone) }
        TGSettingsSheet.AccountEditor -> key(sheet) {
            TGAccountEditScreen(store, modern, addAccount = { store.launch { settings.accountAct("a:account_add") } }, onGone = gone)
        }
        is TGSettingsSheet.ProfileStyle -> key(sheet) {
            val close = { gone(); store.launch { settings.refreshPremium() }; Unit }
            Dialog(close, DialogProperties(usePlatformDefaultWidth = false)) { TGProfileStyleScreen(store, modern, sheet.field, close) }
        }
        TGSettingsSheet.TabOrder -> TGTabEditor(store, settings, gone)
        TGSettingsSheet.ListHeader -> TGHeaderEditor(store, settings, gone)
        is TGSettingsSheet.Menu -> key(sheet) {
            TGActionMenu.entries.firstOrNull { it.field == sheet.field }?.let { menu ->
                TGMenuEditor(store, menu, sheet.initial, modern, gone) { value ->
                    settings.current() && settings.set("p:" + menu.field, value) && settings.current()
                }
            }
        }
        TGSettingsSheet.Folders -> key(sheet) { TGFoldersScreen(store, modern, gone) }
        TGSettingsSheet.News -> key(sheet) { TGNewsSettingsScreen(store, modern, gone) }
        is TGSettingsSheet.Pick -> key(sheet) {
            // 5.1: «Cancelar», a swipe down or back return to the form it came from with its changes.
            TGSettingList(store, modern, sheet.title, sheet.items, gone, search = true,
                onCancel = sheet.back?.let { back -> { settings.show(back) } })
        }
        is TGSettingsSheet.Privacy -> key(sheet) { TGPrivacyForm(store, settings, sheet.rule, modern, gone) }
        is TGSettingsSheet.AutoSaveException -> key(sheet) { TGAutoSaveExceptionForm(store, settings, sheet.exception, modern, gone) }
    }
}

/** A list of choices in a sheet, the chosen one ticked; a choice closes it, then starts its work. Phase 3s: the
 *  calls' sheets use it too, with a [note] under the title (who is in a call, when it starts). */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGSettingList(store: TGStore, modern: Boolean, title: String, items: List<TGSettingItem>, onGone: () -> Unit,
                           note: String = "", search: Boolean = false, onCancel: (() -> Unit)? = null) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    // 4.3 (punto 21): a search field over the choices (a chat to add as an exception).
    var query by rememberSaveable { mutableStateOf("") }
    val wanted = query.trim()
    // 5.1: filtered once per list or search, not on every recomposition of the sheet (thousands of chats).
    val shown = remember(items, wanted, search) {
        if (!search || wanted.isEmpty()) items else items.filter { it.text.contains(wanted, ignoreCase = true) }
    }
    // 5.1: rows keyed by what they stand for, so typing in the search moves rows instead of redrawing them all.
    val rowKey: (Int) -> Any = { index -> shown[index].id ?: "row-$index" }
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // 5.1: a second tap while the sheet went down ran the choice's work twice.
    var chosen by remember { mutableStateOf(false) }
    // 5.1: closing without a choice may lead somewhere else than a plain close (back to the form it came from).
    val cancel = onCancel ?: onGone
    val then: (TGSettingItem?) -> Unit = { item ->
        if (!chosen) {
            chosen = true
            scope.launch { sheet.hide() }.invokeOnCompletion {
                if (item != null) {
                    onGone()
                    store.launch(item.work)
                } else cancel()
            }
        }
    }
    if (!modern) {
        TGSheet(cancel, sheet, title) {
            if (note.isNotEmpty()) {
                Text(note, style = theme.small(0.9f, theme.muted), modifier = Modifier.padding(horizontal = theme.emDp(0.4f))
                    .padding(bottom = theme.emDp(0.4f)))
            }
            if (search) TGComposeField(store.t("Buscar"), query, { query = it }, modern = false, capitalize = false)
            // 5.1: lazy: «Add exception» lists every chat, and composing them all at once froze the sheet.
            LazyColumn(Modifier.weight(1f, fill = false).tgSheetCap(0.6f)) {
                items(shown.size, key = rowKey) { index ->
                    val item = shown[index]
                    TGSheetItem((if (item.chosen) "✓ " else "") + item.text, item.danger) { then(item) }
                }
            }
            TGSheetItem(store.t("Cancelar")) { then(null) }
        }
    } else {
        TGToolModernSheet(sheet, title, store.t("Cancelar"), { then(null) }, cancel) {
            // 5.1: lazy: «Add exception» lists every chat, and composing them all at once froze the sheet.
            LazyColumn(Modifier.weight(1f, fill = false).tgSheetCap(0.7f),
                contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 24.dp)) {
                if (note.isNotEmpty()) item("note") {
                    Text(note, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush),
                        modifier = Modifier.padding(horizontal = 8.dp).padding(top = 4.dp, bottom = 8.dp))
                }
                if (search) item("search") { TGComposeField(store.t("Buscar"), query, { query = it }, modern = true, capitalize = false) }
                items(shown.size, key = rowKey) { index ->
                    val item = shown[index]
                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button) { then(item) }
                        .semantics { selected = item.chosen }.padding(horizontal = 8.dp, vertical = 13.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Text(item.text, style = theme.style(TGTextStyle.BODY, color = if (item.danger) theme.danger else theme.text),
                            textAlign = theme.presentation.menuAlign.text, modifier = Modifier.weight(1f))
                        if (theme.presentation.menuAlign != TGContentAlign.Auto) Spacer(Modifier.width(8.dp))
                        if (item.chosen) Text("✓", style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    }
                }
            }
        }
    }
}

/** A question before something that cannot be undone (confirmThen). */
@Composable
internal fun TGSettingQuestion(store: TGStore, modern: Boolean, text: String, danger: Boolean, action: suspend () -> Unit, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    // 5.1: two quick taps on «Confirm» (while the sheet went down) did it twice: two sign-outs, two wipes.
    var confirmed by remember { mutableStateOf(false) }
    val confirm: () -> Unit = {
        if (!confirmed) {
            confirmed = true
            store.launch(action)
        }
    }
    if (!modern) {
        // The sheet's title is one line: a long question keeps its first sentence there and the rest underneath.
        val cut = Regex("(?<=[?.!])\\s+").find(text)?.range?.first
        val (title, note) = when {
            text.length <= 40 -> text to null
            cut != null && cut <= 40 -> text.substring(0, cut) to text.substring(cut).trim()
            else -> store.t("Confirm") to text
        }
        TGChoices(title, onGone, listOf(
            TGChoice(store.t("Confirm"), danger = danger) { confirm() },
            TGChoice(store.t("Cancelar")) {},
        ), note)
    } else {
        TGModernMaterial {
            AlertDialog(
                onDismissRequest = onGone,
                containerColor = theme.panel,
                title = { Text(text, style = theme.style(TGTextStyle.BODY, color = theme.title, brush = theme.titleBrush)) },
                confirmButton = {
                    TextButton({
                        onGone()
                        confirm()
                    }) {
                        Text(store.t("Confirm"), style = theme.style(TGTextStyle.BODY, bold = true,
                            color = if (danger) theme.danger else theme.controlStrong))
                    }
                },
                dismissButton = {
                    TextButton(onGone) { Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                },
            )
        }
    }
}

/** A text or a number typed in (promptThen): the app's name, the list's title, a size. */
@Composable
private fun TGSettingPrompt(store: TGStore, settings: TGSettings, prompt: TGSettingsSheet.Prompt, modern: Boolean, onGone: () -> Unit) {
    var text by remember { mutableStateOf(prompt.value) }
    TGComposeForm(store, prompt.title, store.t("Guardar"), modern, ready = true, { settings.submit(prompt, text) }, onGone) {
        TGComposeField(prompt.title, text, { text = it.take(prompt.limit) }, modern,
            prompt = if (prompt.numeric) "${prompt.min}–${prompt.max}" else prompt.placeholder.ifEmpty { null },
            keyboard = if (prompt.numeric) KeyboardType.Number else KeyboardType.Text, capitalize = !prompt.numeric)
    }
}

/** Native free colours only. Telegram's own palette editors keep their server limits and meanings. */
@Composable
private fun TGSettingColour(store: TGStore, settings: TGSettings, row: TGSettingRow.Colour, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val fallback = theme.named(row.fallback)
    val hex = remember(fallback) { "#%06x".format(java.util.Locale.ROOT, fallback.toArgb() and 0xffffff) }
    val original = remember(row) { settings.colourStops(row) }
    var animate by remember(row) { mutableStateOf(settings.colorMotion().on(row.paletteKey)) }
    var colors by remember(row) { mutableStateOf(when {
        !row.end || original.size >= 2 -> original
        else -> listOf(original.firstOrNull() ?: hex, row.value.takeIf(TG_COLOR::matches) ?: hex)
    }) }
    var typing by remember(row) { mutableStateOf(true) }
    var changed by remember(row) { mutableStateOf(false) }
    val ready = typing && colors.all(TG_COLOR::matches)
    TGComposeForm(store, row.label, store.t("Guardar"), modern, ready, { !changed || settings.colours(row, colors, animate) }, onGone) {
        TGPaletteControls(store, row.label, modern, colors, fallback, typing, { typing = it }, row.end,
            animate = animate, onMotion = { animate = it; changed = true }) {
            colors = it
            changed = true
        }
    }
}

/** The local contact card also uses these controls but keeps all edits in its parent draft. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun TGPaletteControls(
    store: TGStore, label: String, modern: Boolean, colors: List<String>, fallback: Color,
    typing: Boolean, onValid: (Boolean) -> Unit, selectEnd: Boolean = false,
    animate: Boolean = false, onMotion: ((Boolean) -> Unit)? = null, change: (List<String>) -> Unit,
) {
    val theme = LocalTGTheme.current
    val hex = remember(fallback) { "#%06x".format(java.util.Locale.ROOT, fallback.toArgb() and 0xffffff) }
    var index by remember { mutableStateOf(if (selectEnd && colors.isNotEmpty()) colors.lastIndex else 0) }
    var revision by remember { mutableStateOf(0) }
    val values = colors.ifEmpty { listOf(hex) }
    val swatch = values.map { tgHex(it) ?: fallback }
    val shape = RoundedCornerShape(if (modern) 12.dp else 4.dp)
    val preview = remember(swatch, animate, theme.gradientClock) {
        when {
            swatch.size == 1 -> SolidColor(swatch.first())
            animate -> tgGradient(swatch, theme.gradientClock)
            else -> Brush.horizontalGradient(swatch)
        }
    }
    Box(Modifier.fillMaxWidth().heightIn(min = 56.dp).clip(shape)
        .tgBrush(preview)
        .border(1.dp, theme.line, shape), contentAlignment = Alignment.Center) {
        if (colors.isEmpty()) Text(store.t("Default"), style = theme.style(TGTextStyle.FOOTNOTE,
            color = if (fallback.luminance() > 0.5f) Color.Black else Color.White))
    }
    FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp)) {
        values.forEachIndexed { at, color ->
            Box(Modifier.size(48.dp), contentAlignment = Alignment.Center) {
                TGColorSwatch(color, index == at, store.t("Color") + " ${at + 1} · $color") {
                    if (typing) index = at
                }
            }
        }
        if (values.size < 4) TGSymbolButton("+", store.t("Add"), {
            val hsv = FloatArray(3)
            android.graphics.Color.colorToHSV(swatch.last().toArgb(), hsv)
            change(values + tgHsvHex((hsv[0] + 45f) % 360f, maxOf(0.25f, hsv[1]), maxOf(0.4f, hsv[2])))
            index = values.size
        }, enabled = typing)
        if (values.size > 1) TGSymbolButton("−", store.t("Remove"), {
            change(colors.filterIndexed { at, _ -> at != index })
            index = minOf(index, colors.lastIndex - 1)
            onValid(true)
            revision++
        })
    }
    if (values.size > 1 && onMotion != null) TGComposeToggle(store.t("Animate gradient"), animate, onMotion, modern)
    // A partial HEX closes neither the editor nor the current stop. Explicit removal/reset discards it.
    key(index, revision) {
        TGColourSpectrum(colors.getOrNull(index).orEmpty(), fallback, modern, label, onValid = onValid) { color ->
            change(values.mapIndexed { at, old -> if (at == index) color else old })
        }
    }
    if (colors.isNotEmpty() || !typing) {
        val restore = {
            change(emptyList())
            index = 0
            revision++
            onValid(true)
        }
        if (modern) TextButton(restore) {
            Text(store.t("Restablecer"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
        } else TGButton(store.t("Restablecer"), restore)
    }
}

/** «Default reaction»: the standard reactions, then the custom emoji used lately. */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun TGSettingReaction(store: TGStore, settings: TGSettings, sheet: TGSettingsSheet.Reaction, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val state = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // 5.1: one choice, even with a second tap while the sheet went down (it saved, and synced, twice).
    var picked by remember { mutableStateOf(false) }
    val choose: (String?) -> Unit = { value ->
        if (!picked) {
            picked = true
            scope.launch { state.hide() }.invokeOnCompletion {
                onGone()
                if (value != null) store.launch { settings.react(value) }
            }
        }
    }
    val grid: @Composable (List<String>) -> Unit = { values ->
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            values.forEach { value ->
                val chosen = value == sheet.current
                Box(Modifier.size(48.dp).clip(RoundedCornerShape(10.dp))
                    .background(if (chosen) theme.selected else Color.Transparent)
                    .clickable(role = Role.Button) { choose(value) }.semantics { selected = chosen },
                    contentAlignment = Alignment.Center) {
                    TGReactionEmoji(store, value, theme.style(TGTextStyle.BODY).copy(fontSize = 26.sp), 34.dp)
                }
            }
        }
    }
    val content: @Composable () -> Unit = {
        Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            grid(sheet.standard)
            if (sheet.custom.isNotEmpty()) {
                Text(store.t("Custom emoji"), style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.85f, theme.muted))
                grid(sheet.custom)
            }
        }
    }
    if (!modern) {
        TGSheet(onGone, state, store.t("Default reaction")) {
            Box(Modifier.weight(1f, fill = false).tgSheetCap(0.6f).padding(horizontal = theme.emDp(0.6f))) { content() }
            TGSheetItem(store.t("Cancelar")) { choose(null) }
        }
    } else {
        TGToolModernSheet(state, store.t("Default reaction"), store.t("Cancelar"), { choose(null) }, onGone) {
            Box(Modifier.weight(1f, fill = false).tgSheetCap(0.7f).padding(horizontal = 16.dp).padding(bottom = 24.dp)) { content() }
        }
    }
}

/** «Comprobar notificaciones»: what the registration says, «Actualizar» and «Close». */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGSettingStatus(store: TGStore, settings: TGSettings, sheet: TGSettingsSheet.Status, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val state = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val close: () -> Unit = { scope.launch { state.hide() }.invokeOnCompletion { onGone() } }
    val refresh: () -> Unit = { store.launch { settings.checkNotifications() } }
    val content: @Composable () -> Unit = {
        Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            val lines = sheet.lines
            if (lines == null) Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (modern) CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(16.dp))
                else TGSpinner(theme.muted)
                Text(store.t("Cargando..."), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
            } else lines.forEach { line ->
                Text(line.text, style = when (line.kind) {
                    "error" -> theme.style(TGTextStyle.BODY, color = theme.danger)
                    "muted" -> theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush)
                    else -> theme.style(TGTextStyle.BODY)
                })
            }
            Text(store.t("Esta comprobación consulta el registro. No envía una notificación de prueba."),
                style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
        }
    }
    if (!modern) {
        TGSheet(onGone, state, store.t("Comprobar notificaciones")) {
            Box(Modifier.weight(1f, fill = false).tgSheetCap(0.6f).padding(horizontal = theme.emDp(0.6f))) { content() }
            Row(Modifier.fillMaxWidth().padding(top = theme.emDp(0.4f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f), Alignment.CenterHorizontally)) {
                TGButton(store.t("Actualizar"), refresh, enabled = sheet.lines != null)
                TGButton(store.t("Close"), close)
            }
        }
    } else {
        TGToolModernSheet(state, store.t("Comprobar notificaciones"), store.t("Close"), close, onGone, trailing = {
            TextButton(refresh, enabled = sheet.lines != null) {
                Text(store.t("Actualizar"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush))
            }
        }) {
            Box(Modifier.weight(1f, fill = false).tgSheetCap(0.7f).padding(horizontal = 20.dp).padding(bottom = 24.dp)) { content() }
        }
    }
}

/**
 * The notification or the download history (historySheet): «Select», «Delete selected», «Delete by period…»,
 * each entry with «Delete» (and «Ir a la descarga»), and «Clear history».
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun TGSettingHistory(store: TGStore, settings: TGSettings, sheet: TGSettingsSheet.History, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val state = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val close: () -> Unit = { scope.launch { state.hide() }.invokeOnCompletion { onGone() } }
    val downloads = sheet.kind == "downloads"
    val title = store.t(if (downloads) "Historial de descargas" else "Historial de notificaciones")
    val action: @Composable (String, Boolean, Boolean, () -> Unit) -> Unit = { label, danger, enabled, work ->
        if (modern) {
            Text(label, style = theme.style(TGTextStyle.SUBHEADLINE, color = if (danger) theme.danger else theme.controlStrong),
                modifier = Modifier.alpha(if (enabled) 1f else 0.45f).clip(CircleShape)
                    .background((if (danger) theme.danger else theme.controlStrong).copy(alpha = 0.1f))
                    .clickable(enabled = enabled, role = Role.Button, onClick = work).padding(horizontal = 12.dp, vertical = 7.dp))
        } else TGButton(label, work, danger = danger, enabled = enabled)
    }
    val content: @Composable () -> Unit = {
        // 5.1: lazy, with each entry keyed: a 90-day history composed every entry at once (the sheet froze), and
        // after a delete the entries below kept the pictures of the ones that had been above them.
        LazyColumn(verticalArrangement = Arrangement.spacedBy(if (modern) 10.dp else theme.emDp(0.4f))) {
            item("actions") { if (sheet.rows.isNotEmpty()) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    action(store.t(if (sheet.selecting) "Cancel" else "Select"), false, true) { settings.selecting(!sheet.selecting) }
                    if (sheet.selecting) action(store.t("Delete selected"), true, sheet.chosen.isNotEmpty()) {
                        store.launch { settings.delete(sheet.kind, sheet.chosen) }
                    }
                    action(store.t("Delete by period…"), false, true) { settings.askPeriod(sheet.kind) }
                    // «Moderno» keeps the sheet's title whole: «Clear history» joins these instead of the bar.
                    if (modern && !sheet.selecting) action(store.t("Clear history"), true, true) { settings.askClear(sheet.kind) }
                }
            } else {
                Text(store.t(if (downloads) "No hay descargas." else "No hay notificaciones recientes."),
                    style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
            } }
            itemsIndexed(sheet.rows, key = { index, row -> row.id?.let { "id-$it" } ?: "at-$index" }) { _, row ->
                val id = row.id
                val chosen = id != null && id in sheet.chosen
                Column(Modifier.fillMaxWidth()
                    .then(if (modern) Modifier.clip(RoundedCornerShape(12.dp)).background(theme.text.copy(alpha = 0.05f))
                    else Modifier.tgSeparator(theme, "dashed", color = theme.line))
                    .then(if (sheet.selecting && id != null) Modifier.clickable(role = Role.Checkbox) { settings.choose(id) }
                        .semantics { selected = chosen } else Modifier)
                    .padding(if (modern) 12.dp else theme.emDp(0.4f)),
                    verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(verticalAlignment = Alignment.Top, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        if (sheet.selecting && id != null) {
                            Text(if (chosen) "[x] " else "[ ] ", style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                        }
                        // 4.1: what the entry was, at a glance: the picture, or the kind of file or a bell.
                        if (row.thumbnail != null || row.symbol != null) TGHistoryPicture(row, modern)
                        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text(row.title, style = theme.style(TGTextStyle.BODY, bold = true), maxLines = 2, overflow = TextOverflow.Ellipsis)
                            if (row.content.isNotEmpty()) {
                                Text(row.content, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.text.copy(alpha = 0.85f)),
                                    maxLines = 3, overflow = TextOverflow.Ellipsis)
                            }
                        }
                    }
                    if (row.line.isNotEmpty()) Text(row.line, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
                    if (!sheet.selecting) Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        if (downloads) action(store.t("Ir a la descarga"), false, true) { settings.goToDownload(row) }
                        if (id != null) action(store.t("Delete"), true, true) { store.launch { settings.delete(sheet.kind, listOf(id)) } }
                    }
                }
            }
        }
    }
    if (!modern) {
        TGSheet(onGone, state, title) {
            Box(Modifier.weight(1f, fill = false).tgSheetCap(0.65f).padding(horizontal = theme.emDp(0.6f))) { content() }
            Row(Modifier.fillMaxWidth().padding(top = theme.emDp(0.4f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f), Alignment.CenterHorizontally)) {
                if (sheet.rows.isNotEmpty()) TGButton(store.t("Clear history"), { settings.askClear(sheet.kind) }, danger = true)
                TGButton(store.t("Close"), close)
            }
        }
    } else {
        TGToolModernSheet(state, title, store.t("Close"), close, onGone) {
            Box(Modifier.weight(1f, fill = false).tgSheetCap(0.75f).padding(horizontal = 16.dp).padding(bottom = 24.dp)) { content() }
        }
    }
}

/** 4.1: a history entry's picture: the downloaded photo or video, or a symbol for the file or the notification. */
@Composable
private fun TGHistoryPicture(row: TGHistoryRow, modern: Boolean) {
    val theme = LocalTGTheme.current
    val shape = RoundedCornerShape(if (modern) 8.dp else 2.dp)
    val url = row.thumbnail
    // 5.1: started again from this url's cache, not from the picture of the entry drawn here before.
    val picture by produceState(url?.let { mediaCache.get(it) }, url) {
        value = url?.let { mediaCache.get(it) }
        if (value == null && url != null) value = fetchImage(url)?.also { mediaCache.put(url, it) }
    }
    Box(Modifier.size(44.dp).clip(shape).background(theme.text.copy(alpha = 0.08f)), contentAlignment = Alignment.Center) {
        val image = picture
        if (image != null) {
            Image(image, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        } else {
            // A notification gets a bell; a file its extension («PDF», «ZIP»), as Telegram marks documents.
            val extension = row.title.substringAfterLast('.', "").take(4).uppercase()
            if (row.symbol == "bell" || extension.isEmpty()) {
                Icon(if (row.symbol == "bell") Icons.Filled.Notifications else Icons.Filled.Create, null,
                    tint = theme.controlStrong, modifier = Modifier.size(22.dp))
            } else {
                Text(extension, style = theme.style(TGTextStyle.CAPTION, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush), maxLines = 1)
            }
        }
    }
}

/** «Delete by period»: the last hour… all time, or two days. */
@Composable
private fun TGSettingPeriod(store: TGStore, settings: TGSettings, kind: String, modern: Boolean, onGone: () -> Unit) {
    var period by remember { mutableStateOf("hour") }
    val today = remember { java.text.SimpleDateFormat("yyyy-MM-dd", java.util.Locale.ROOT).format(java.util.Date()) }
    var from by remember { mutableStateOf(today) }
    var to by remember { mutableStateOf(today) }
    val presets = listOf("hour" to "Last hour", "day" to "Last 24 hours", "week" to "Last 7 days", "month" to "Last 4 weeks",
        "all" to "All time", "range" to "Between two dates").map { TGSettingOption(it.first, store.t(it.second)) }
    TGComposeForm(store, store.t("Delete by period"), store.t("Delete"), modern, ready = true, {
        if (!settings.askDeletePeriod(kind, period, from, to)) store.showToast(store.t("Invalid date"))
        false
    }, onGone) {
        TGSettingRadio("", presets, period, { period = it }, modern)
        if (period == "range") {
            TGComposeField(store.t("From"), from, { from = it.take(10) }, modern, prompt = "yyyy-mm-dd", keyboard = KeyboardType.Number,
                capitalize = false)
            TGComposeField(store.t("To"), to, { to = it.take(10) }, modern, prompt = "yyyy-mm-dd", keyboard = KeyboardType.Number,
                capitalize = false)
        }
    }
}

/** Choices of a form, one of them chosen: buttons in «Clásico» (the chosen one bold), a ticked list in «Moderno». */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGSettingRadio(label: String, options: List<TGSettingOption>, chosen: String, choose: (String) -> Unit, modern: Boolean) {
    val theme = LocalTGTheme.current
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        if (label.isNotEmpty()) Text(label, style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.85f, theme.muted))
        if (modern) {
            Column(Modifier.clip(RoundedCornerShape(12.dp)).background(theme.text.copy(alpha = 0.06f))) {
                options.forEach { option ->
                    Row(Modifier.fillMaxWidth().clickable(role = Role.RadioButton) { choose(option.value) }
                        .semantics { selected = option.value == chosen }.padding(horizontal = 14.dp, vertical = 12.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        Text(option.label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                        if (option.value == chosen) Text("✓", style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    }
                }
            }
        } else {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                options.forEach { option ->
                    TGButton(option.label, { choose(option.value) }, primary = option.value == chosen,
                        modifier = Modifier.semantics { selected = option.value == chosen })
                }
            }
        }
    }
}

// ---- Telegram's notification settings, over any screen

/** The sheet of [TGNotifications]: from Settings, a chat's menu or a profile. */
@Composable
internal fun TGNotificationsHost(store: TGStore, modern: Boolean) {
    val model = store.notifications
    val state by model.state.collectAsState()
    val gone = { model.dismiss() }
    val t = store::t
    when (val sheet = state.sheet) {
        null -> {}
        TGNotifySheet.Menu -> key(sheet) {
            TGSettingList(store, modern, t("Telegram settings (synchronized)"), listOf(
                TGSettingItem(t("Private chats")) { model.kind("private", t("Private chats")) },
                TGSettingItem(t("Groups")) { model.kind("groups", t("Groups")) },
                TGSettingItem(t("Channels")) { model.kind("channels", t("Channels")) },
                TGSettingItem(t("Exceptions")) { model.exceptions() },
                TGSettingItem(t("Reactions")) { model.reactions() },
                TGSettingItem(t("Notification sounds")) { model.sounds() },
                TGSettingItem(t("Reset all notifications"), danger = true) { model.askReset() },
            ), gone)
        }
        TGNotifySheet.Sounds -> key(sheet) { TGToneLibrary(store, modern, gone) }
        is TGNotifySheet.Exceptions -> key(sheet) {
            // 4.3 (punto 21): «Add exception», the chats (🔕 when muted) and «Delete all exceptions», as in Telegram.
            TGSettingList(store, modern, t("Exceptions"),
                listOf(TGSettingItem(t("Add exception")) { model.addException(sheet.chats) }) +
                    sheet.chats.map { chat -> TGSettingItem(chat.name + if (chat.muted) " 🔕" else "") { model.chat(chat.id, chat.name) } } +
                    (if (sheet.chats.isEmpty()) emptyList() else listOf(TGSettingItem(t("Delete all exceptions"), danger = true) {
                        model.askClearExceptions()
                    })),
                gone, search = sheet.chats.size > 8)
        }
        is TGNotifySheet.Pick -> key(sheet) { TGSettingList(store, modern, t("Add exception"), sheet.items, gone, search = true) }
        is TGNotifySheet.Form -> key(sheet) { TGNotifyForm(store, model, sheet, modern, gone) }
        is TGNotifySheet.Reactions -> key(sheet) { TGReactionNotifyForm(store, model, sheet, modern, gone) }
        is TGNotifySheet.Confirm -> key(sheet) { TGSettingQuestion(store, modern, sheet.text, true, sheet.action, gone) }
    }
}

/** A kind of chat's or one chat's form (notificationForm): «Mute until», four switches and both sounds. */
@Composable
private fun TGNotifyForm(store: TGStore, model: TGNotifications, form: TGNotifySheet.Form, modern: Boolean, onGone: () -> Unit) {
    val current = form.current
    val format = remember { java.text.SimpleDateFormat("yyyy-MM-dd HH:mm", java.util.Locale.ROOT).apply { isLenient = false } }
    var mute by remember { mutableStateOf("keep") }
    var date by remember { mutableStateOf(format.format(java.util.Date(System.currentTimeMillis() + 86_400_000L))) }
    var previews by remember { mutableStateOf(current.showPreviews) }
    var silent by remember { mutableStateOf(current.silent) }
    var storiesMuted by remember { mutableStateOf(current.storiesMuted) }
    var hideSender by remember { mutableStateOf(current.storiesHideSender) }
    var sound by remember { mutableStateOf("") }
    var storiesSound by remember { mutableStateOf("") }
    var choices by remember { mutableStateOf(form.ringtones) }
    var library by remember { mutableStateOf<Boolean?>(null) }
    library?.let { stories ->
        TGToneLibrary(store, modern, { library = null },
            if (stories) storiesSound.ifBlank { current.storiesSound.orEmpty() } else sound.ifBlank { current.sound.orEmpty() },
            onCatalog = { rows ->
                choices = rows
                if (sound.startsWith("ringtone:") && rows.none { it.id == sound }) sound = ""
                if (storiesSound.startsWith("ringtone:") && rows.none { it.id == storiesSound }) storiesSound = ""
            }, choose = { id ->
                if (stories) storiesSound = id.takeUnless { it == current.storiesSound }.orEmpty()
                else sound = id.takeUnless { it == current.sound }.orEmpty()
            })
        return
    }
    TGComposeForm(store, form.title, store.t("Guardar"), modern, ready = true, {
        val stamp = if (mute == "date") runCatching { format.parse(date.trim())?.time?.div(1000) }.getOrNull() ?: 0L else null
        model.save(form, mapOf("show_previews" to previews, "silent" to silent, "stories_muted" to storiesMuted,
            "stories_hide_sender" to hideSender), sound, storiesSound, mute, stamp)
    }, onGone) {
        TGSettingRadio(store.t("Mute until"), model.muteChoices(current), mute, { mute = it }, modern)
        if (mute == "date") TGComposeField(store.t("Date"), date, { date = it.take(16) }, modern, prompt = "yyyy-mm-dd hh:mm",
            capitalize = false)
        TGComposeToggle(store.t("Preview"), previews, { previews = it }, modern)
        TGComposeToggle(store.t("Silent"), silent, { silent = it }, modern)
        TGComposeToggle(store.t("Mute stories"), storiesMuted, { storiesMuted = it }, modern)
        TGComposeToggle(store.t("Hide sender"), hideSender, { hideSender = it }, modern)
        TGSettingRadio(store.t("Sound"), model.soundChoices(current.sound, choices), sound, { sound = it }, modern)
        TGComposeButton(store.t("Manage sounds"), modern, { library = false })
        TGSettingRadio(store.t("Stories") + " · " + store.t("Sound"), model.soundChoices(current.storiesSound, choices),
            storiesSound, { storiesSound = it }, modern)
        TGComposeButton(store.t("Manage sounds"), modern, { library = true })
        val peer = form.target as? Long
        if (peer != null) {
            // 4.3 (punto 21): the chat stops being an exception.
            TGButton(store.t("Remove"), { onGone(); store.launch { model.removeException(peer) } }, danger = true)
        }
    }
}

/** 4.3 (punto 21): a privacy setting: who may, and the people always or never allowed (each with «Remove» and «Add exception»). */
@Composable
private fun TGPrivacyForm(store: TGStore, settings: TGSettings, start: TGPrivacyRule, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    var rule by remember { mutableStateOf(start) }
    val t = store::t
    val bases = TG_PRIVACY_BASES.filter { !(rule.everyoneOrContacts && it == "Nobody") }.map { TGSettingOption(it, t(it)) }
    TGComposeForm(store, t(rule.key), t("Guardar"), modern, ready = true, { settings.savePrivacy(rule) }, onGone) {
        TGSettingRadio(t(rule.key), bases, rule.base, { rule = rule.copy(base = it) }, modern)
        listOf(false, true).forEach { allow ->
            if (if (allow) rule.showsAllow else rule.showsDeny) {
                val list = if (allow) rule.allow else rule.deny
                val chats = if (allow) rule.allowChats else rule.denyChats
                val title = t(if (allow) "Always allow" else "Never allow")
                Text(title + if (list.isEmpty() && chats == 0) "" else " · ${list.size + chats}",
                    style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.85f, theme.muted))
                // 5.1: keyed, so removing one person does not redraw (and re-measure) everyone after it.
                list.forEach { person -> key(person.id) {
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        Text(person.name, style = if (modern) theme.style(TGTextStyle.BODY) else theme.small(0.95f, theme.text, brush = theme.textBrush),
                            modifier = Modifier.weight(1f))
                        TGButton(t("Remove"), {
                            rule = if (allow) rule.copy(allow = rule.allow - person) else rule.copy(deny = rule.deny - person)
                        }, danger = modern)
                    }
                } }
                TGButton(t("Add exception"), { settings.pickPerson(rule, allow) })
            }
        }
    }
}

/** 4.3 (punto 21): a chat's exception of «Guardar en la galería»: photos, videos up to a size, and «Remove» once it exists. */
@Composable
private fun TGAutoSaveExceptionForm(store: TGStore, settings: TGSettings, start: TGAutoSaveException, modern: Boolean,
                                    onGone: () -> Unit) {
    var exception by remember { mutableStateOf(start) }
    val t = store::t
    TGComposeForm(store, exception.name, t("Guardar"), modern, ready = true, { settings.saveAutoSaveException(exception) }, onGone) {
        TGComposeToggle(t("Photos"), exception.photos, { exception = exception.copy(photos = it) }, modern)
        TGComposeToggle(t("Videos"), exception.videos, { exception = exception.copy(videos = it) }, modern)
        if (exception.videos) {
            // 5.1: a size set elsewhere is among the choices (none was ticked).
            TGSettingRadio(t("Maximum video size"), remember(start.size) { tgSizeOptions(start.size) }, exception.size.toString(), { value -> value.toLongOrNull()?.let { exception = exception.copy(size = it) } }, modern)
        }
        if (exception.existing) {
            TGButton(t("Remove"), { onGone(); store.launch { settings.removeAutoSaveException(exception.peer) } }, danger = true)
        }
    }
}

/** «Reactions» (reactionNotifications): who for messages, stories and polls, the preview, the sound and «Contact joined Telegram». */
@Composable
private fun TGReactionNotifyForm(store: TGStore, model: TGNotifications, form: TGNotifySheet.Reactions, modern: Boolean, onGone: () -> Unit) {
    val current = form.current
    val scopes = listOf("off" to "Off", "contacts" to "Contacts only", "all" to "Everyone").map { TGSettingOption(it.first, store.t(it.second)) }
    var messages by remember { mutableStateOf(current.messages) }
    var stories by remember { mutableStateOf(current.stories) }
    var polls by remember { mutableStateOf(current.pollVotes) }
    var preview by remember { mutableStateOf(current.showPreviews) }
    var sound by remember { mutableStateOf("") }
    var contacts by remember { mutableStateOf(form.contacts) }
    var choices by remember { mutableStateOf(form.ringtones) }
    var library by remember { mutableStateOf(false) }
    if (library) {
        TGToneLibrary(store, modern, { library = false }, sound.ifBlank { current.sound.orEmpty() },
            onCatalog = { rows ->
                choices = rows
                if (sound.startsWith("ringtone:") && rows.none { it.id == sound }) sound = ""
            }, choose = { id -> sound = id.takeUnless { it == current.sound }.orEmpty() })
        return
    }
    TGComposeForm(store, store.t("Reactions"), store.t("Guardar"), modern, ready = true, {
        model.saveReactions(form, mapOf("messages" to messages, "stories" to stories, "poll_votes" to polls), preview, sound, contacts)
    }, onGone) {
        TGSettingRadio(store.t("Messages"), scopes, messages, { messages = it }, modern)
        TGSettingRadio(store.t("Stories"), scopes, stories, { stories = it }, modern)
        TGSettingRadio(store.t("Polls"), scopes, polls, { polls = it }, modern)
        TGComposeToggle(store.t("Preview"), preview, { preview = it }, modern)
        TGSettingRadio(store.t("Sound"), model.soundChoices(current.sound, choices), sound, { sound = it }, modern)
        TGComposeButton(store.t("Manage sounds"), modern, { library = true })
        TGComposeToggle(store.t("Contact joined Telegram"), contacts, { contacts = it }, modern)
    }
}

/** One draft until Apply: an account switch or a failed save must not overwrite the old order. */
@Composable
private fun TGTabEditor(store: TGStore, settings: TGSettings, gone: () -> Unit) {
    val theme = LocalTGTheme.current
    val current = TGTab.ordered(theme.presentation.tabOrder).ifEmpty { TGTab.entries }
    var order by remember(settings) { mutableStateOf(current.filter { it.name !in TGHiddenTabs.names }) }
    var applying by remember(settings) { mutableStateOf(false) }
    val close = { if (!applying) gone() }
    fun move(index: Int, by: Int) {
        if (index !in order.indices || index + by !in order.indices) return
        order = order.toMutableList().apply { add(index + by, removeAt(index)) }
    }
    TGModernMaterial {
        AlertDialog(onDismissRequest = close, containerColor = theme.panel,
            title = { Text(store.t("Tab order"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush)) },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    (order + TGTab.entries.filterNot { it in order }).forEach { tab -> key(tab) {
                        val index = order.indexOf(tab)
                        val active = index >= 0
                        val label = store.t(tab.label)
                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                            Text(label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                            if (active) {
                                IconButton({ move(index, -1) }, enabled = !applying && index > 0) {
                                    Icon(androidx.compose.material.icons.Icons.Filled.KeyboardArrowUp, store.t("Move up") + " " + label)
                                }
                                IconButton({ move(index, 1) }, enabled = !applying && index < order.lastIndex) {
                                    Icon(androidx.compose.material.icons.Icons.Filled.KeyboardArrowDown, store.t("Move down") + " " + label)
                                }
                            }
                            Switch(active, { order = if (active) order - tab else order + tab }, enabled = !applying,
                                modifier = Modifier.semantics { contentDescription = label })
                        }
                    } }
                    TextButton({ order = TGTab.entries }, enabled = !applying) { Text(store.t("Restablecer")) }
                }
            },
            dismissButton = { TextButton(close, enabled = !applying) { Text(store.t("Cancelar")) } },
            confirmButton = {
                TextButton({
                    applying = true
                    val value = if (order == TGTab.entries) "" else order.joinToString(",") { it.name.lowercase() }
                    store.launch {
                        try {
                            if (settings.set("p:tab_order", value) && settings.current()) {
                                TGHiddenTabs.set(emptySet())
                                gone()
                            }
                        } finally { applying = false }
                    }
                }, enabled = !applying && (TGTab.Chats in order || TGTab.Settings in order)) {
                    Text(store.t("Apply"))
                }
            })
    }
}
