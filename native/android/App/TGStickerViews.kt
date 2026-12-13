// 4.0 phase 3h: the sticker and custom emoji picker (app.js stickerPicker) and «View pack» (packView)
// drawn over the native chat on Android, in «Clásico» and «Moderno»; TGStickers.kt holds what they show.
// As native/ios/App/TGStickers.swift.
package org.tgas.nativeui

import android.util.LruCache
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.SheetState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

/** The pictures of stickers and custom emoji already shown (a grid asks for many). */
internal val stickerCache = LruCache<String, ImageBitmap>(160)

/** A sticker's or custom emoji's picture (/sticker, the still one); its emoji while it comes or if it cannot. */
@Composable
internal fun TGStickerImage(store: TGStore, id: String, emoji: String, side: Dp, modifier: Modifier = Modifier, client: TGClient = store.client) {
    val url = client.resource("/sticker", mapOf("id" to id))
    val failed = remember(url) { mutableStateOf(false) }
    val picture by produceState(stickerCache.get(url), url) {
        // A new id must not keep the last picture (produceState's first value is only used once).
        value = stickerCache.get(url) ?: fetchImage(url)?.also { stickerCache.put(url, it) }
        if (value == null) failed.value = true
    }
    val size = with(LocalDensity.current) { (side * 0.6f).toSp() }
    Box(modifier.size(side).semantics { contentDescription = emoji }, contentAlignment = Alignment.Center) {
        picture?.let { Image(it, null, contentScale = ContentScale.Fit, modifier = Modifier.matchParentSize()) }
            ?: Text(emoji.ifEmpty { "◆" }, fontSize = size, modifier = Modifier.alpha(if (failed.value) 1f else 0.35f))
    }
}

/** A reaction's emoji, or the picture of a custom emoji reaction (app.js reactionEmoji). */
@Composable
internal fun TGReactionEmoji(store: TGStore, value: String, style: TextStyle, side: Dp) {
    if (tgCustomReaction(value)) TGStickerImage(store, value, "◆", side) else Text(value, style = style)
}

/** One cell of a grid of stickers or emoji: a tap uses it, holding it opens its pack. */
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun TGStickerCell(store: TGStore, doc: TGStickerDoc, side: Dp, use: () -> Unit, hold: (() -> Unit)?) {
    val haptic = LocalHapticFeedback.current
    val touch = Modifier.clip(RoundedCornerShape(8.dp)).combinedClickable(
        role = Role.Button, onClickLabel = doc.emoji,
        onLongClickLabel = if (hold != null) store.t("View pack") else null,
        onLongClick = hold?.let { open -> { haptic.performHapticFeedback(HapticFeedbackType.LongPress); open() } },
        onClick = use)
    val id = doc.docId
    if (doc.standard || id == null) {
        val size = with(LocalDensity.current) { (side * 0.7f).toSp() }
        Box(touch.size(side).semantics { contentDescription = doc.emoji }, contentAlignment = Alignment.Center) {
            Text(doc.emoji, fontSize = size)
        }
    } else {
        TGStickerImage(store, id, doc.emoji, side, touch)
    }
}

/** The documents in a grid that scrolls, at most [share] of the screen's height. */
@Composable
private fun TGStickerGrid(store: TGStore, docs: List<TGStickerDoc>, side: Dp, share: Float, use: (TGStickerDoc) -> Unit,
                          hold: ((TGStickerDoc) -> Unit)?, chosen: Set<String> = emptySet()) {
    LazyVerticalGrid(GridCells.Adaptive(side + 8.dp),
        Modifier.fillMaxWidth().heightIn(max = LocalConfiguration.current.screenHeightDp.dp * share),
        horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        itemsIndexed(docs) { _, doc ->
            val selectedValue = (doc.docId ?: doc.emoji) in chosen
            Box(Modifier.background(if (selectedValue) LocalTGTheme.current.strong.copy(alpha = 0.22f) else Color.Transparent,
                CircleShape).semantics { selected = selectedValue }, contentAlignment = Alignment.Center) {
                TGStickerCell(store, doc, side, { use(doc) }, hold?.takeIf { !doc.standard && doc.docId != null }?.let { open -> { open(doc) } })
            }
        }
    }
}

/** The picker's search field, in «Clásico»'s frame or «Moderno»'s rounded bar. */
@Composable
private fun TGStickerSearchField(store: TGStore, value: String, onChange: (String) -> Unit, modern: Boolean) {
    val theme = LocalTGTheme.current
    val prompt = store.t("Search packs, keywords or an emoji")
    BasicTextField(value, onChange, singleLine = true,
        textStyle = theme.style(TGTextStyle.BODY),
        cursorBrush = SolidColor(if (modern) theme.strong else theme.text),
        keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.None, autoCorrectEnabled = false,
            imeAction = ImeAction.Search),
        modifier = Modifier.fillMaxWidth().semantics { contentDescription = prompt },
        decorationBox = { inner ->
            if (modern) {
                Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(theme.text.copy(alpha = 0.08f))
                    .padding(horizontal = 12.dp, vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Filled.Search, null, tint = theme.muted, modifier = Modifier.size(20.dp))
                    Spacer(Modifier.width(8.dp))
                    Box(Modifier.weight(1f)) {
                        if (value.isEmpty()) Text(prompt, style = theme.style(TGTextStyle.BODY, color = theme.muted), maxLines = 1,
                            overflow = TextOverflow.Ellipsis)
                        inner()
                    }
                }
            } else {
                Box(Modifier.fillMaxWidth().clip(theme.buttonShape).background(theme.fill(theme.panel))
                    .border(1.dp, theme.line, theme.buttonShape)
                    .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.45f))) {
                    if (value.isEmpty()) Text(prompt, style = theme.style(TGTextStyle.BODY, color = theme.muted), maxLines = 1,
                        overflow = TextOverflow.Ellipsis)
                    inner()
                }
            }
        })
}

/**
 * The composer's picker (app.js stickerPicker), in «Clásico»'s sheet or «Moderno»'s. With [TGMessageTool.Stickers.reactTo]
 * it only chooses a custom emoji to react with (no tabs). [then] closes the sheet and runs what follows;
 * [run] starts work in the chat screen's scope. Phase 3o: with [pick] it only chooses a custom emoji for something
 * else than a chat (Settings' «Emoji status»), headed [pickTitle].
 */
@OptIn(ExperimentalMaterial3Api::class, androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
@Composable
internal fun TGStickerSheet(
    store: TGStore, sheet: SheetState, modern: Boolean, tool: TGMessageTool.Stickers,
    then: (() -> Unit) -> Unit, run: (suspend () -> Unit) -> Unit, gone: () -> Unit,
    pick: ((String) -> Unit)? = null, pickTitle: String? = null, reactions: TGMessageTool.Reactions? = null,
) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    // Only custom emoji count when reacting, or choosing one; choosing from the stickers (4.1, a profile photo) keeps them.
    val only = tool.reactTo != null || pick != null
    val picker = remember {
        val docs = reactions?.let { row ->
            row.custom.map { TGStickerDoc(it, "◆") } + row.values.map { TGStickerDoc(null, it, true) }
        }
        TGStickerPicker(store, tool.custom || tool.reactTo != null, scope, docs)
    }
    val state by picker.state.collectAsState()
    var text by remember { mutableStateOf("") }
    var choosing by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { picker.start() }
    DisposableEffect(Unit) { onDispose { picker.stop() } }
    val chosen = tool.reactTo?.let { store.conversation.state.value.message(it)?.reactions }
        ?.filter { it.chosen }?.map { it.value }?.toSet().orEmpty()
    val side = if (state.custom) 44.dp else 72.dp
    val title = pickTitle ?: store.t(if (state.custom) "Custom emoji" else "Stickers")
    val close: () -> Unit = {
        picker.stop()
        then {}
    }
    var cursor by remember(tool) { mutableStateOf(tool.at) }
    val choose: (() -> Unit) -> Unit = if (only || theme.closePicker) then else { work -> work() }
    val use: (TGStickerDoc) -> Unit = { doc ->
        if (only || theme.closePicker) picker.stop()
        val id = doc.docId
        val reactTo = tool.reactTo
        when {
            pick != null -> if (id != null && !doc.standard) then { pick(id) }
            reactTo != null -> {
                val value = if (doc.standard) doc.emoji.takeIf { reactions?.values?.contains(it) == true } else id
                if (value != null) then { run { store.conversation.react(reactTo, value) } }
            }
            doc.standard || id == null || state.custom -> choose {
                store.conversation.insertEmoji(doc.emoji, id.takeUnless { doc.standard }, cursor)
                cursor = store.conversation.state.value.composerCaret?.second
            }
            else -> choose { run { store.conversation.sendSticker(id) } }
        }
    }
    val hold: ((TGStickerDoc) -> Unit)? = if (only) null else { doc ->
        doc.docId?.let { id ->
            picker.stop()
            val custom = state.custom
            then { store.conversation.showTool(TGMessageTool.Pack(id, custom, cursor)) }
        }
    }
    val search: (String) -> Unit = { value ->
        text = value
        picker.search(value)
    }
    val tab: (Boolean) -> Unit = { custom ->
        text = ""
        scope.launch { picker.show(custom) }
    }
    if (!modern) {
        TGSheet(gone, sheet, if (only) title else null) {
            Column(Modifier.padding(horizontal = theme.emDp(0.4f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                if (!only) {
                    Row(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                        TGButton(store.t("Custom emoji"), { tab(true) }, primary = state.custom,
                            modifier = Modifier.semantics { selected = state.custom })
                        TGButton(store.t("Stickers"), { tab(false) }, primary = !state.custom,
                            modifier = Modifier.semantics { selected = !state.custom })
                    }
                }
                TGStickerSearchField(store, text, search, modern = false)
                Box {
                    Row(Modifier.fillMaxWidth().clip(theme.buttonShape).border(1.dp, theme.line, theme.buttonShape)
                        .clickable(enabled = state.choices.isNotEmpty(), role = Role.DropdownList) { choosing = true }
                        .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.35f)),
                        verticalAlignment = Alignment.CenterVertically) {
                        Text(state.choice?.label(store).orEmpty(), style = theme.small(0.95f, theme.text), maxLines = 1,
                            overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                        Text("▾", style = theme.small(0.95f, theme.text))
                    }
                    TGModernMaterial {
                        DropdownMenu(choosing, { choosing = false }, containerColor = theme.fill(theme.panel), shape = theme.buttonShape) {
                            state.choices.forEachIndexed { index, choice ->
                                DropdownMenuItem({
                                    Text(choice.label(store), style = theme.small(0.95f, if (index == state.chosen) theme.strong else theme.text,
                                        bold = index == state.chosen))
                                }, {
                                    choosing = false
                                    scope.launch { picker.choose(index) }
                                })
                            }
                        }
                    }
                }
                Text(state.status, style = theme.small(0.82f, theme.muted))
                TGStickerGrid(store, state.documents, side, 0.36f, use, hold, chosen)
                if (state.more) TGButton(store.t("More"), { scope.launch { picker.runSearch(page = true) } })
                if (state.custom) Text(store.t("Some emoji require Telegram Premium."), style = theme.small(0.82f, theme.muted))
            }
            Box(Modifier.padding(top = theme.emDp(0.3f))) { TGSheetItem(store.t("Cancelar"), onClick = close) }
        }
    } else {
        TGToolModernSheet(sheet, title, store.t("Cancelar"), close, gone) {
            Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (!only) {
                    // A segmented control: «Custom emoji» | «Stickers».
                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).background(theme.text.copy(alpha = 0.08f)).padding(2.dp)) {
                        listOf(true to "Custom emoji", false to "Stickers").forEach { (custom, label) ->
                            val on = state.custom == custom
                            Text(store.t(label), style = theme.style(TGTextStyle.SUBHEADLINE, bold = on, color = theme.text), maxLines = 1,
                                textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                                modifier = Modifier.weight(1f).clip(RoundedCornerShape(8.dp))
                                    .background(if (on) theme.fill(theme.panel) else Color.Transparent)
                                    .clickable(role = Role.Tab) { tab(custom) }.semantics { selected = on }
                                    .padding(vertical = 6.dp))
                        }
                    }
                }
                TGStickerSearchField(store, text, search, modern = true)
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    state.choices.forEachIndexed { index, choice ->
                        val on = index == state.chosen
                        Text(choice.label(store), style = theme.style(TGTextStyle.SUBHEADLINE, bold = on,
                            color = if (on) theme.background else theme.text), maxLines = 1,
                            modifier = Modifier.clip(CircleShape).background(if (on) theme.strong else theme.text.copy(alpha = 0.08f))
                                .clickable(role = Role.Button) { scope.launch { picker.choose(index) } }.semantics { selected = on }
                                .padding(horizontal = 12.dp, vertical = 6.dp))
                    }
                }
                Text(state.status, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                TGStickerGrid(store, state.documents, side, 0.5f, use, hold, chosen)
                if (state.more) {
                    TextButton({ scope.launch { picker.runSearch(page = true) } }, Modifier.fillMaxWidth()) {
                        Text(store.t("More"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong))
                    }
                }
                if (state.custom) Text(store.t("Some emoji require Telegram Premium."), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
            }
        }
    }
}

/** «View pack» (app.js packView): the pack a sticker or custom emoji belongs to; a tap sends the sticker or
 *  puts the emoji in the text, and «Save pack» saves it (what saving said shows in the sheet). */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGPackSheet(
    store: TGStore, sheet: SheetState, modern: Boolean, tool: TGMessageTool.Pack,
    then: (() -> Unit) -> Unit, run: (suspend () -> Unit) -> Unit, gone: () -> Unit,
) {
    val theme = LocalTGTheme.current
    var info by remember { mutableStateOf<TGPackInfo?>(null) }
    var status by remember { mutableStateOf(store.t("Cargando...")) }
    var saving by remember { mutableStateOf(false) }
    var notice by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(tool.id) {
        try {
            val found = store.conversation.packOf(tool.id)
            info = found
            status = found.pack.title + " · ${found.documents.size} · " + store.t(if (found.pack.emoji) "Custom emoji" else "Stickers")
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            status = (error as? TGClientError.Core)?.message ?: store.t("Pack unavailable.")
        }
    }
    val emoji = info?.pack?.emoji ?: tool.custom
    val side = if (emoji) 44.dp else 72.dp
    val installed = info?.installed == true
    val close: () -> Unit = { then {} }
    var cursor by remember(tool) { mutableStateOf(tool.at) }
    val choose: (() -> Unit) -> Unit = if (theme.closePicker) then else { work -> work() }
    val use: (TGStickerDoc) -> Unit = { doc ->
        doc.docId?.let { id ->
            if (emoji) choose {
                store.conversation.insertEmoji(doc.emoji, id, cursor)
                cursor = store.conversation.state.value.composerCaret?.second
            } else choose { run { store.conversation.sendSticker(id) } }
        }
    }
    val save: () -> Unit = save@{
        val pack = info?.pack ?: return@save
        if (saving || installed) return@save
        saving = true
        notice = null
        // In the chat's scope: the pack is saved even if the sheet closes meanwhile.
        run {
            try {
                val archived = store.conversation.installPack(pack.id)
                info = info?.copy(installed = true)
                if (archived) notice = store.t("Telegram archived older packs to make room for this pack.")
            } catch (error: Exception) {
                if (error is kotlinx.coroutines.CancellationException) throw error
                notice = (error as? TGClientError.Core)?.message ?: store.t("Error")
                store.play(TGHaptic.ERROR)
            }
            saving = false
        }
    }
    val label = store.t(if (installed) "Pack saved" else "Save pack")
    if (!modern) {
        TGSheet(gone, sheet, store.t("View pack")) {
            Column(Modifier.padding(horizontal = theme.emDp(0.4f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                Text(status, style = theme.small(0.82f, theme.muted))
                TGStickerGrid(store, info?.documents.orEmpty(), side, 0.4f, use, null)
                if (info != null) TGButton(label, save, primary = true, enabled = !installed && !saving)
                notice?.let { Text(it, style = theme.small(0.85f, theme.text)) }
            }
            Box(Modifier.padding(top = theme.emDp(0.3f))) { TGSheetItem(store.t("Cancelar"), onClick = close) }
        }
    } else {
        TGToolModernSheet(sheet, info?.pack?.title ?: store.t("View pack"), store.t("Cancelar"), close, gone) {
            Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(status, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                TGStickerGrid(store, info?.documents.orEmpty(), side, 0.5f, use, null)
                notice?.let { Text(it, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.text)) }
                if (info != null) {
                    Text(label, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.background),
                        textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                        modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp))
                            .background(theme.strong.copy(alpha = if (installed) 0.45f else 1f))
                            .clickable(enabled = !installed && !saving, role = Role.Button, onClick = save)
                            .padding(vertical = 12.dp))
                }
            }
        }
    }
}
