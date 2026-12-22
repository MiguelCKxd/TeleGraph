// 4.0 phase 3g: what a message's menu and the outbox raise over the native chat on Android, as app.js:
// «Select text» (selectTextSheet), «Translation» (chooseLanguage, resultSheet), «Summarize with Telegram
// AI» and «Transcribe audio» (resultSheet), «Denunciar mensaje» (reportMessage), «Reactions»
// (reactionPicker) and «Editar» for a message still in the outbox (editPending). Phase 3h adds the sticker
// picker and «View pack» (TGStickerViews.kt) and the custom emoji reactions.
// As native/ios/App/TGMessageTools.swift; the calls live in TGConversation.kt.
package org.tgas.nativeui

import androidx.compose.ui.semantics.heading
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

/**
 * The sheet a message's menu or the outbox raised (`conversation.tool`), over the open chat: each design's
 * screen shows it. [run] starts a choice in the screen's own scope, which outlives the sheet.
 */
@Composable
internal fun TGMessageTools(store: TGStore, conversation: TGConversationState?, modern: Boolean, run: (suspend () -> Unit) -> Unit) {
    val tool = conversation?.tool ?: return
    key(tool) { TGMessageToolSheet(store, tool, modern, run) }
}

/** At most [share] of the screen's height: a long list scrolls instead of rising under the status bar. */
@Composable
internal fun Modifier.tgSheetCap(share: Float): Modifier = heightIn(max = LocalConfiguration.current.screenHeightDp.dp * share)

/** «12:30 · No enviado: why» or «12:30 · Pendiente de envio» (app.js drawOutbox). */
internal fun TGPending.note(store: TGStore): String {
    val clock = created?.let { seconds ->
        java.text.DateFormat.getTimeInstance(java.text.DateFormat.SHORT, tgLocale(store.state.value.language))
            .format(java.util.Date(seconds * 1000)) + " · "
    }.orEmpty()
    return clock + if (failed) store.t("No enviado") + (if (error.isEmpty()) "" else ": $error") else store.t("Pendiente de envio")
}

/** 4.3 (point 17): a pack's sheet raised outside a chat (a profile's emoji status), with its own state, so the
 *  chat that may lie underneath does not show it a second time. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGPackSheetHost(store: TGStore, id: String, modern: Boolean, onGone: () -> Unit) {
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = !modern)
    val then: (() -> Unit) -> Unit = { after ->
        scope.launch { sheet.hide() }.invokeOnCompletion { cause ->
            onGone()
            // 5.1: a sheet that left the screen half way (its scope cancelled) does not start its choice.
            if (cause == null) after()
        }
    }
    TGPackSheet(store, sheet, modern, TGMessageTool.Pack(id, custom = true), then, { work -> scope.launch { work() } }, onGone)
}

/** One of the tools, in «Clásico»'s sheet or «Moderno»'s. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGMessageToolSheet(store: TGStore, tool: TGMessageTool, modern: Boolean, run: (suspend () -> Unit) -> Unit) {
    val scope = rememberCoroutineScope()
    // The picker already owns its two heights. Material's intermediate stop
    // would otherwise push the bottom tabs below the viewport after expanding.
    val picker = tool is TGMessageTool.Stickers || tool is TGMessageTool.Reactions
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = !modern || picker)
    // 5.1: only this sheet's own tool is taken down. invokeOnCompletion also runs when the scope is cancelled
    // because another tool replaced this one, and cleared that new tool before it was seen.
    val gone: () -> Unit = { if (store.conversation.state.value.tool == tool) store.conversation.showTool(null) }
    /** Closes the sheet, then runs [after] (which may raise another), unless the sheet was cancelled first. */
    val then: (() -> Unit) -> Unit = { after ->
        scope.launch { sheet.hide() }.invokeOnCompletion { cause ->
            gone()
            if (cause == null) after()
        }
    }
    /** A choice: closes the sheet, then starts [work]. */
    val go: (suspend () -> Unit) -> () -> Unit = { work ->
        { then { run(work) } }
    }
    val close: () -> Unit = { then {} }
    var written by remember { mutableStateOf((tool as? TGMessageTool.EditPending)?.pending?.let { it.full.ifEmpty { it.text } }
        ?: if (tool is TGMessageTool.FormatLink) "https://" else "") }
    when (tool) {
        is TGMessageTool.SavedTags -> TGSavedTagEditor(store, tool.peer, tool.message, modern, gone)
        is TGMessageTool.SelectText -> TGToolReading(store, sheet, modern, store.t(if (tool.quote == null) "Select text" else "Quote selection"), tool.text, store.t("Copy text"), gone, close,
            tool.quote?.let { message -> { start, end -> then { store.composePanel("quote", message, start, end) } } })
        is TGMessageTool.Result -> TGToolReading(store, sheet, modern, tool.title, tool.text, store.t("Copy"), gone, close)
        is TGMessageTool.Languages -> TGToolChoices(store, sheet, modern, store.t("Translation"),
            store.conversation.translationLanguages.map { (code, name) -> name to go { store.conversation.translate(tool.message, code) } },
            gone, close)
        // Phase 3l: the language the whole chat is translated into as its messages arrive.
        TGMessageTool.ChatLanguages -> TGToolChoices(store, sheet, modern, store.t("Automatic translation (Premium)"),
            store.conversation.translationLanguages.map { (code, name) -> name to go { store.conversation.translateChat(code) } },
            gone, close)
        is TGMessageTool.ReportReasons -> TGToolChoices(store, sheet, modern, tool.title.ifEmpty { store.t("Denunciar mensaje") },
            tool.reasons.map { reason -> reason.text to go { store.conversation.report(tool.id, option = reason.option) } }, gone, close)
        is TGMessageTool.ReportComment -> TGComposeForm(store, store.t("Denunciar mensaje"), store.t("Enviar"), modern,
            ready = tool.optional || written.isNotBlank(),
            submit = { store.conversation.report(tool.id, option = tool.option, comment = written.trim()) }, onGone = gone) {
            TGComposeField(store.t("Comentario"), written, { written = it }, modern, lines = 3)
        }
        is TGMessageTool.Reactions -> TGStickerSheet(store, sheet, modern, TGMessageTool.Stickers(custom = true, reactTo = tool.id),
            then, run, gone, pickTitle = store.t("Reactions"), reactions = tool)
        is TGMessageTool.Reactors -> TGReactorsSheet(store, sheet, modern, tool, then, gone)
        is TGMessageTool.CreateSticker -> TGStickerEditor(store, tool, gone)
        is TGMessageTool.Stickers -> TGStickerSheet(store, sheet, modern, tool, then, run, gone)
        is TGMessageTool.Pack -> TGPackSheet(store, sheet, modern, tool, then, run, gone)
        is TGMessageTool.Search -> TGChatSearchSheet(store, sheet, modern, tool, then, run, gone, close)
        TGMessageTool.Scheduled -> TGScheduledSheet(store, modern, gone)
        is TGMessageTool.FormatLink -> TGComposeForm(store, store.t("Link"), store.t("Guardar"), modern,
            ready = written.isNotBlank(), submit = { store.conversation.formatLink(tool.start, tool.end, written) },
            onGone = gone) {
            TGComposeField(store.t("Link"), written, { written = it }, modern,
                keyboard = androidx.compose.ui.text.input.KeyboardType.Uri, capitalize = false)
        }
        is TGMessageTool.EditPending -> TGComposeForm(store, store.t("Editar"), store.t("Guardar"), modern,
            ready = written.isNotBlank(), submit = { store.conversation.editPending(tool.pending.key, written) }, onGone = gone) {
            TGComposeField(store.t("Mensaje"), written, { written = it }, modern, lines = 3)
        }
    }
}

/** «Moderno»'s sheet: «Cancelar» (or «Cerrar»), the title, and what it holds. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGToolModernSheet(
    sheet: androidx.compose.material3.SheetState, title: String, leading: String, close: () -> Unit, gone: () -> Unit,
    trailing: (@Composable () -> Unit)? = null, collapseOnIme: Boolean = false,
    content: @Composable ColumnScope.() -> Unit,
) {
    val theme = LocalTGTheme.current
    TGModernMaterial {
        ModalBottomSheet(onDismissRequest = gone, sheetState = sheet, containerColor = theme.fill(theme.panel),
            shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
            if (!collapseOnIme || !tgKeyboardUp()) Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                TextButton(close) { Text(leading, style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                Text(title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush),
                    maxLines = if (LocalConfiguration.current.screenHeightDp < 420) 1 else 2,
                    overflow = TextOverflow.Ellipsis, textAlign = theme.presentation.sheetAlign.orCentered,
                    modifier = Modifier.weight(1f).semantics { heading() })
                Box(Modifier.heightIn(min = 40.dp), contentAlignment = Alignment.Center) {
                    trailing?.invoke() ?: Spacer(Modifier.size(64.dp, 1.dp))
                }
            }
            content()
        }
    }
}

/** A text to read, select and copy (selectTextSheet, resultSheet): «Copy» takes the selection, or all of it. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGToolReading(
    store: TGStore, sheet: androidx.compose.material3.SheetState, modern: Boolean, title: String, text: String,
    copyLabel: String, gone: () -> Unit, close: () -> Unit, quote: ((Int, Int) -> Unit)? = null,
) {
    val theme = LocalTGTheme.current
    val clipboard = LocalClipboardManager.current
    var field by remember(text) { mutableStateOf(TextFieldValue(text, TextRange(0))) }
    val copy: () -> Unit = {
        val chosen = field.selection
        clipboard.setText(AnnotatedString(if (chosen.collapsed) text else text.substring(chosen.min, chosen.max)))
        store.showToast(store.t("Copiado."))
        close()
    }
    val reading: @Composable () -> Unit = {
        if (quote != null) {
            val selection = field.selection
            val start = if (selection.collapsed) 0 else selection.min
            val end = if (selection.collapsed) text.length else selection.max
            TGComposeButton(store.t("Quote"), modern, { quote(start, end) },
                enabled = tgQuoteRange(text, start, end) != null, modifier = Modifier.fillMaxWidth())
        }
        // Read-only, so its words can be chosen (and «Copy» knows which) but not changed.
        BasicTextField(field, { field = it.copy(text = text) }, readOnly = true,
            textStyle = if (modern) theme.style(TGTextStyle.BODY) else theme.small(1f, theme.text, brush = theme.textBrush),
            cursorBrush = SolidColor(Color.Transparent), modifier = Modifier.fillMaxWidth())
    }
    if (!modern) {
        TGSheet(gone, sheet, title) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.5f).verticalScroll(rememberScrollState())
                .padding(horizontal = theme.emDp(0.4f))) {
                reading()
            }
            Row(Modifier.fillMaxWidth().padding(top = theme.emDp(0.5f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f), Alignment.CenterHorizontally)) {
                TGButton(copyLabel, copy, primary = true)
                TGButton(store.t("Cancelar"), close)
            }
        }
    } else {
        TGToolModernSheet(sheet, title, store.t("Cerrar"), close, gone, trailing = {
            TextButton(copy) { Text(copyLabel, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
        }) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.7f).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp)
                .padding(top = 6.dp, bottom = 24.dp)) {
                reading()
            }
        }
    }
}

/** A list to choose from (chooseLanguage, the report's reasons). */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGToolChoices(
    store: TGStore, sheet: androidx.compose.material3.SheetState, modern: Boolean, title: String,
    items: List<Pair<String, () -> Unit>>, gone: () -> Unit, close: () -> Unit,
    footer: @Composable () -> Unit = {},
) {
    val theme = LocalTGTheme.current
    if (!modern) {
        TGSheet(gone, sheet, title) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.55f).verticalScroll(rememberScrollState())) {
                items.forEach { (text, action) -> TGSheetItem(text, onClick = action) }
                footer()
            }
            TGSheetItem(store.t("Cancelar"), onClick = close)
        }
    } else {
        TGToolModernSheet(sheet, title, store.t("Cancelar"), close, gone) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.7f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)
                .padding(bottom = 24.dp)) {
                items.forEach { (text, action) ->
                    Text(text, style = theme.style(TGTextStyle.BODY),
                        modifier = Modifier.fillMaxWidth().clip(androidx.compose.foundation.shape.RoundedCornerShape(12.dp))
                            .clickable(role = Role.Button, onClick = action).padding(horizontal = 8.dp, vertical = 13.dp))
                }
                footer()
            }
        }
    }
}
