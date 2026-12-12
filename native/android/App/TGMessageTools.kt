// 4.0 phase 3g: what a message's menu and the outbox raise over the native chat on Android, as app.js:
// «Select text» (selectTextSheet), «Translation» (chooseLanguage, resultSheet), «Summarize with Telegram
// AI» and «Transcribe audio» (resultSheet), «Denunciar mensaje» (reportMessage), «Reactions»
// (reactionPicker) and «Editar» for a message still in the outbox (editPending). Phase 3h adds the sticker
// picker and «View pack» (TGStickerViews.kt) and the custom emoji reactions.
// As native/ios/App/TGMessageTools.swift; the calls live in TGConversation.kt.
package org.tgas.nativeui

import androidx.compose.ui.semantics.heading
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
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
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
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

/** One of the tools, in «Clásico»'s sheet or «Moderno»'s. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGMessageToolSheet(store: TGStore, tool: TGMessageTool, modern: Boolean, run: (suspend () -> Unit) -> Unit) {
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = !modern)
    val gone: () -> Unit = { store.conversation.showTool(null) }
    /** Closes the sheet, then runs [after] (which may raise another). */
    val then: (() -> Unit) -> Unit = { after ->
        scope.launch { sheet.hide() }.invokeOnCompletion {
            gone()
            after()
        }
    }
    /** A choice: closes the sheet, then starts [work]. */
    val go: (suspend () -> Unit) -> () -> Unit = { work -> { then { run(work) } } }
    val close: () -> Unit = { then {} }
    var written by remember { mutableStateOf((tool as? TGMessageTool.EditPending)?.pending?.let { it.full.ifEmpty { it.text } }
        ?: if (tool is TGMessageTool.FormatLink) "https://" else "") }
    when (tool) {
        is TGMessageTool.SelectText -> TGToolReading(store, sheet, modern, store.t("Select text"), tool.text, store.t("Copy text"), gone, close)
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
        is TGMessageTool.Reactions -> TGToolReactions(store, sheet, modern, tool, go, then, gone, close)
        is TGMessageTool.Stickers -> TGStickerSheet(store, sheet, modern, tool, then, run, gone)
        is TGMessageTool.Pack -> TGPackSheet(store, sheet, modern, tool, then, run, gone)
        is TGMessageTool.Search -> TGChatSearchSheet(store, sheet, modern, tool, then, run, gone, close)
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
    trailing: (@Composable () -> Unit)? = null, content: @Composable ColumnScope.() -> Unit,
) {
    val theme = LocalTGTheme.current
    TGModernMaterial {
        ModalBottomSheet(onDismissRequest = gone, sheetState = sheet, containerColor = theme.fill(theme.panel),
            shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                TextButton(close) { Text(leading, style = theme.style(TGTextStyle.BODY, color = theme.controlStrong)) }
                Text(title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.strong), maxLines = 1,
                    overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center, modifier = Modifier.weight(1f).semantics { heading() })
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
    copyLabel: String, gone: () -> Unit, close: () -> Unit,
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
        // Read-only, so its words can be chosen (and «Copy» knows which) but not changed.
        BasicTextField(field, { field = it.copy(text = text) }, readOnly = true,
            textStyle = if (modern) theme.style(TGTextStyle.BODY) else theme.small(1f, theme.text),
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
            TextButton(copy) { Text(copyLabel, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong)) }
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
) {
    val theme = LocalTGTheme.current
    if (!modern) {
        TGSheet(gone, sheet, title) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.55f).verticalScroll(rememberScrollState())) {
                items.forEach { (text, action) -> TGSheetItem(text, onClick = action) }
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
            }
        }
    }
}

/** Every reaction the chat allows (reactionPicker): the chosen ones stand out. */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun TGToolReactions(
    store: TGStore, sheet: androidx.compose.material3.SheetState, modern: Boolean, tool: TGMessageTool.Reactions,
    go: (suspend () -> Unit) -> () -> Unit, then: (() -> Unit) -> Unit, gone: () -> Unit, close: () -> Unit,
) {
    val theme = LocalTGTheme.current
    val state by store.conversation.state.collectAsState()
    val chosen = state.message(tool.id)?.reactions?.filter { it.chosen }?.map { it.value }?.toSet().orEmpty()
    val react: (String) -> Unit = { value -> go { store.conversation.react(tool.id, value) }() }
    // Phase 3h: the custom emoji reactions used lately and «+» for any custom emoji (Telegram Premium).
    val more: () -> Unit = { then { store.conversation.showTool(TGMessageTool.Stickers(custom = true, reactTo = tool.id)) } }
    val customRow: @Composable (Dp) -> Unit = { side ->
        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(if (modern) 8.dp else theme.emDp(0.3f)),
            verticalAlignment = Alignment.CenterVertically) {
            tool.custom.forEach { value ->
                val picked = value in chosen
                Box(Modifier.clip(if (modern) CircleShape else theme.buttonShape)
                    .background(if (picked) theme.strong.copy(alpha = 0.25f) else Color.Transparent)
                    .clickable(role = Role.Button, onClickLabel = store.t("Custom emoji")) { react(value) }
                    .semantics { selected = picked }.padding(4.dp)) {
                    TGStickerImage(store, value, "◆", side)
                }
            }
            if (modern) {
                Box(Modifier.size(side + 8.dp).clip(CircleShape).background(theme.text.copy(alpha = 0.08f))
                    .clickable(role = Role.Button, onClickLabel = store.t("Custom emoji"), onClick = more),
                    contentAlignment = Alignment.Center) {
                    Icon(Icons.Filled.Add, store.t("Custom emoji"), tint = theme.controlStrong)
                }
            } else {
                TGButton("+", more, label = store.t("Custom emoji"))
            }
        }
    }
    if (!modern) {
        TGSheet(gone, sheet, store.t("Reactions")) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.5f).verticalScroll(rememberScrollState())
                .padding(horizontal = theme.emDp(0.4f))) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                    tool.values.forEach { value ->
                        val picked = value in chosen
                        TGButton(value, { react(value) }, label = value,
                            modifier = (if (picked) Modifier.border(1.dp, theme.strong, theme.buttonShape) else Modifier)
                                .semantics { selected = picked })
                    }
                }
            }
            Box(Modifier.padding(horizontal = theme.emDp(0.4f)).padding(top = theme.emDp(0.4f))) { customRow(theme.emDp(1.6f)) }
            Box(Modifier.padding(top = theme.emDp(0.4f))) { TGSheetItem(store.t("Cancelar"), onClick = close) }
        }
    } else {
        TGToolModernSheet(sheet, store.t("Reactions"), store.t("Cancelar"), close, gone) {
            Box(Modifier.padding(horizontal = 16.dp).padding(top = 4.dp, bottom = 12.dp)) { customRow(36.dp) }
            LazyVerticalGrid(GridCells.Adaptive(52.dp), Modifier.fillMaxWidth().tgSheetCap(0.6f).padding(horizontal = 16.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(tool.values) { value ->
                    val picked = value in chosen
                    Box(Modifier.size(52.dp).clip(CircleShape).background(if (picked) theme.strong.copy(alpha = 0.25f) else Color.Transparent)
                        .clickable(role = Role.Button, onClickLabel = value) { react(value) }.semantics { selected = picked },
                        contentAlignment = Alignment.Center) {
                        Text(value, fontSize = 28.sp)
                    }
                }
            }
            Spacer(Modifier.size(1.dp, 24.dp))
        }
    }
}
