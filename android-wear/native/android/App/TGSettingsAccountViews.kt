// 4.0 phase 3o: the sheets of «Cuenta» and «Telegram Premium» (TGSettingsAccount.kt), in «Clásico» and
// «Moderno»: the app lock's forms, Telegram's colours, «Nombres de chats para Siri» and the custom emoji of
// «Emoji status». As native/ios/App/TGSettingsAccountViews.swift.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch

private fun tgColour(value: String): Color? = runCatching { Color(android.graphics.Color.parseColor(value)) }.getOrNull()

/**
 * One of Telegram's colours: up to three in diagonal bands (the web's linear-gradient), or ∅ for the default.
 * «Clásico» draws it square ([round] false), like the colour rows of Appearance.
 */
@Composable
internal fun TGSwatch(colors: List<String>, side: Dp = 28.dp, chosen: Boolean = false, round: Boolean = true) {
    val theme = LocalTGTheme.current
    val shape = if (round) CircleShape else RectangleShape
    val bands = colors.mapNotNull(::tgColour)
    val base = Modifier.size(side).clip(shape)
    Box(
        (if (bands.isEmpty()) base else base.background(
            // Hard edges between bands, as Telegram draws a name of two or three colours.
            Brush.linearGradient(*bands.flatMapIndexed { index, colour ->
                listOf(index.toFloat() / bands.size to colour, (index + 1).toFloat() / bands.size to colour)
            }.toTypedArray(), start = Offset.Zero, end = Offset.Infinite),
        )).border(if (chosen) 3.dp else 1.dp, if (chosen) theme.strong else theme.line, shape),
        contentAlignment = Alignment.Center,
    ) {
        if (bands.isEmpty()) Text("∅", style = theme.style(TGTextStyle.BODY, color = theme.muted).copy(fontSize = (side.value * 0.55f).sp))
    }
}

/** Turning the app lock on, changing its password or turning it off (enableLock, changeLock, disableLock). */
@Composable
internal fun TGSettingPinForm(store: TGStore, settings: TGSettings, form: TGPinForm, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val typed = remember { mutableStateListOf(*Array(form.fields.size) { "" }) }
    TGComposeForm(store, form.title, form.action, modern, ready = typed.none { it.isEmpty() }, { settings.pin(form, typed.toList()) }, onGone) {
        form.fields.forEachIndexed { index, field ->
            TGComposeField(field.label, typed[index], { typed[index] = it.take(64) }, modern, prompt = field.hint.ifEmpty { null },
                capitalize = false, secure = true)
        }
        if (form.note.isNotEmpty()) {
            Text(form.note, style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.82f, theme.muted))
        }
    }
}

/** «Name color» or «Profile color»: the default, then Telegram's choices; one closes the sheet and is saved. */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
internal fun TGSettingPaletteSheet(store: TGStore, settings: TGSettings, palette: TGPalette, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // 5.1: one choice, even with a second tap while the sheet went down (two colours were sent to Telegram).
    var done by remember { mutableStateOf(false) }
    val choose: (Boolean, Int?) -> Unit = { chosen, id ->
        if (!done) {
            done = true
            scope.launch { sheet.hide() }.invokeOnCompletion {
                onGone()
                if (chosen) store.launch { settings.setColor(palette.field, id) }
            }
        }
    }
    val swatch: @Composable (List<String>, Int?, String) -> Unit = { colors, id, label ->
        val on = palette.current == id
        Box(Modifier.size(48.dp).clip(if (modern) CircleShape else RectangleShape)
            .clickable(role = Role.Button, onClickLabel = label) { choose(true, id) }
            .semantics { contentDescription = label; selected = on }, contentAlignment = Alignment.Center) {
            TGSwatch(colors, 38.dp, chosen = on, round = modern)
        }
    }
    val swatches: @Composable () -> Unit = {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            swatch(emptyList(), null, store.t("Default"))
            palette.options.forEach { option -> swatch(option.colors, option.id, option.colors.joinToString(" ")) }
        }
    }
    if (!modern) {
        TGSheet(onGone, sheet, palette.title) {
            Box(Modifier.weight(1f, fill = false).tgSheetCap(0.6f).padding(horizontal = theme.emDp(0.6f))) { swatches() }
            TGSheetItem(store.t("Cancelar")) { choose(false, null) }
        }
    } else {
        TGToolModernSheet(sheet, palette.title, store.t("Cancelar"), { choose(false, null) }, onGone) {
            Box(Modifier.weight(1f, fill = false).tgSheetCap(0.7f).padding(horizontal = 16.dp).padding(bottom = 24.dp)) { swatches() }
        }
    }
}

/** «Nombres de chats para Siri» (chooseSiriChats): the account's chats to tick, with a search, all or none and «Guardar». */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun TGSettingSiriSheet(store: TGStore, settings: TGSettings, chats: List<TGSiriChat>, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    var chosen by remember { mutableStateOf(chats.filter { it.selected }.map { it.id }.toSet()) }
    var query by remember { mutableStateOf("") }
    val words = tgSearchWords(query)
    val shown = if (words.isEmpty()) chats else chats.filter { chat -> tgSearchWords(chat.name).joinToString(" ").let { name -> words.all { it in name } } }
    TGComposeForm(store, store.t("Nombres de chats para Siri"), store.t("Guardar"), modern, ready = true, { settings.saveSiri(chosen) }, onGone) {
        Text(store.t("Siri podrá usar los nombres de los chats que selecciones en esta cuenta."),
            style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.9f, theme.text, brush = theme.textBrush))
        TGComposeField(store.t("Buscar"), query, { query = it }, modern, capitalize = false)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(if (modern) 16.dp else theme.emDp(0.3f))) {
            val all = { chosen = chosen + chats.map { it.id } }
            val none = { chosen = emptySet() }
            if (modern) {
                TextButton(all) { Text(store.t("Select all"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                TextButton(none) { Text(store.t("Desmarcar todos"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
            } else {
                TGButton(store.t("Select all"), all)
                TGButton(store.t("Desmarcar todos"), none)
            }
        }
        if (shown.isEmpty()) Text(store.t("Sin resultados."), style = theme.style(TGTextStyle.BODY, color = theme.muted))
        shown.forEach { chat ->
            TGComposeToggle(chat.name, chat.id in chosen, { on -> chosen = if (on) chosen + chat.id else chosen - chat.id }, modern)
        }
    }
}

/** «Emoji status»: the composer's picker of custom emoji; one chosen asks for how long. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGSettingEmojiStatus(store: TGStore, settings: TGSettings, modern: Boolean, onGone: () -> Unit) {
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = !modern)
    val then: (() -> Unit) -> Unit = { after ->
        scope.launch { sheet.hide() }.invokeOnCompletion {
            onGone()
            after()
        }
    }
    TGStickerSheet(store, sheet, modern, TGMessageTool.Stickers(custom = true), then, { work -> store.launch(work) }, onGone,
        pick = { id -> settings.statusChosen(id) }, pickTitle = store.t("Emoji status"))
}
