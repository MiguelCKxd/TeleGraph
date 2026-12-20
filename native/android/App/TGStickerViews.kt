// 4.0 phase 3h: the sticker and custom emoji picker (app.js stickerPicker) and «View pack» (packView)
// drawn over the native chat on Android, in «Clásico» and «Moderno»; TGStickers.kt holds what they show.
// As native/ios/App/TGStickers.swift.
package org.tgas.nativeui

import android.util.LruCache
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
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
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.itemsIndexed
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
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
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.input.pointer.AwaitPointerEventScope
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.PointerInputChange
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.onLongClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.window.Popup
import androidx.compose.ui.window.PopupPositionProvider
import androidx.compose.ui.window.PopupProperties
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** Cache at most 160 small emoji. A full-size 512 px sticker uses about 1 MiB decoded. */
private const val STICKER_CACHE_BYTES = 32 * 1024 * 1024
internal val stickerCache = object : LruCache<String, ImageBitmap>(STICKER_CACHE_BYTES) {
    override fun sizeOf(key: String, value: ImageBitmap): Int =
        maxOf(STICKER_CACHE_BYTES / 160, value.width * value.height * 4)
}

// Composition effects run on the UI dispatcher. A reply, a reaction and the picker can
// request the very same document at once. Wait for its download, then recheck the cache.
private val stickerLoads = mutableMapOf<String, Mutex>()

@Composable
internal fun rememberStickerPicture(url: String, onFailure: () -> Unit = {}): ImageBitmap? {
    var value by remember(url) { mutableStateOf(stickerCache.get(url)) }
    if (value == null) LaunchedEffect(url) {
        val gate = stickerLoads.getOrPut(url) { Mutex() }
        gate.withLock {
            try {
                value = stickerCache.get(url) ?: fetchImage(url)?.also { stickerCache.put(url, it) }
                if (value == null) onFailure()
            } finally {
                if (stickerLoads[url] === gate) stickerLoads.remove(url)
            }
        }
    }
    return value
}

/** A sticker's or custom emoji's picture (/sticker, the still one); its emoji while it comes or if it cannot. */
@Composable
internal fun TGStickerImage(store: TGStore, id: String, emoji: String, side: Dp, modifier: Modifier = Modifier,
                            client: TGClient = store.client, label: String? = null) {
    val owner = client.windowAccount ?: store.state.value.account
    val url = remember(client, LocalTGResourceKey.current, owner, id) {
        (owner?.let(client::forAccount) ?: client).resource("/sticker", mapOf("id" to id))
    }
    val failed = remember(url) { mutableStateOf(false) }
    val still = rememberStickerPicture(url) { failed.value = true }
    // 5.1: the frames are read while drawing only, so an animated emoji redraws instead of composing its row again.
    val frame = stickerFrame(store, url, if (side > 56.dp) 128 else 64)
    val moving = rememberHasFrame(frame)
    val size = with(LocalDensity.current) { (side * 0.6f).toSp() }
    Box(modifier.size(side).semantics { contentDescription = label ?: emoji }, contentAlignment = Alignment.Center) {
        (if (moving || still != null) Box(Modifier.matchParentSize().tgStickerFrame(frame, still)) else null)
            ?: label?.let { Text(it, style = LocalTGTheme.current.small(0.9f, LocalTGTheme.current.muted)) }
            ?: Text(emoji.ifEmpty { "◆" }, fontSize = size, modifier = Modifier.alpha(if (failed.value) 1f else 0.35f))
    }
}

/** A reaction's emoji, or the picture of a custom emoji reaction (app.js reactionEmoji). */
@Composable
internal fun TGReactionEmoji(store: TGStore, value: String, style: TextStyle, side: Dp, client: TGClient = store.client) {
    // 5.0.1: TalkBack read the placeholder «◆» aloud.
    if (tgCustomReaction(value)) TGStickerImage(store, value, store.t("Reactions"), side, client = client)
    else {
        val frame = standardFrame(store, value, client = client)
        if (rememberHasFrame(frame)) Box(Modifier.size(side).semantics { contentDescription = value }.tgStickerFrame(frame))
        else Text(value, style = style)
    }
}

/** Observe after the grid. A second finger, a drag or an event taken by a scroll cancels the cell
 *  even if the finger comes back to the same sticker. No down or move is consumed here. */
private suspend fun AwaitPointerEventScope.stickerReleased(down: PointerInputChange): Boolean {
    val slop = viewConfiguration.touchSlop
    while (true) {
        val change = awaitPointerEvent(PointerEventPass.Final).changes.singleOrNull() ?: return false
        if (change.id != down.id || change.isConsumed || (change.position - down.position).getDistance() > slop) return false
        if (!change.pressed) return true
    }
}

private object StickerPreviewPosition : PopupPositionProvider {
    override fun calculatePosition(anchorBounds: androidx.compose.ui.unit.IntRect, windowSize: androidx.compose.ui.unit.IntSize,
                                   layoutDirection: androidx.compose.ui.unit.LayoutDirection, popupContentSize: androidx.compose.ui.unit.IntSize) =
        IntOffset((windowSize.width - popupContentSize.width) / 2, (windowSize.height - popupContentSize.height) / 3)
}

/** A hold previews without sending. Sliding up from the preview opens the set. */
@Composable
private fun TGStickerCell(store: TGStore, doc: TGStickerDoc, side: Dp, use: () -> Unit, hold: (() -> Unit)?) {
    val haptic = LocalHapticFeedback.current
    var preview by remember(doc) { mutableStateOf(false) }
    val currentUse by rememberUpdatedState(use)
    val currentHold by rememberUpdatedState(hold)
    val touch = Modifier
        .semantics(mergeDescendants = true) {
            role = Role.Button
            onClick(doc.emoji) { use(); true }
            if (hold != null) onLongClick(store.t("View pack")) { hold(); true }
        }
        .onKeyEvent { event ->
            if (event.key != Key.Enter && event.key != Key.NumPadEnter && event.key != Key.DirectionCenter &&
                event.key != Key.Spacebar) return@onKeyEvent false
            if (event.type == KeyEventType.KeyUp) use()
            true
        }
        .focusable()
        .pointerInput(doc, hold != null) {
            awaitEachGesture {
                val down = awaitFirstDown(pass = PointerEventPass.Final)
                val tap = withTimeoutOrNull(viewConfiguration.longPressTimeoutMillis) { stickerReleased(down) }
                if (tap == true) currentUse()
                if (tap == null) currentHold.let { open ->
                    haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                    preview = true
                    try {
                        while (true) {
                            val finger = awaitPointerEvent(PointerEventPass.Final).changes.singleOrNull() ?: break
                            if (finger.id != down.id) break
                            if (!finger.pressed) {
                                if (down.position.y - finger.position.y > 64.dp.toPx()) open?.invoke()
                                break
                            }
                        }
                    } finally {
                        preview = false
                    }
                }
            }
        }
    if (preview) Popup(StickerPreviewPosition, properties = PopupProperties(focusable = false)) {
        val theme = LocalTGTheme.current
        Column(Modifier.clip(RoundedCornerShape(24.dp)).background(theme.panel).padding(18.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            val size = minOf(200.dp, LocalConfiguration.current.screenHeightDp.dp * .36f)
            if (doc.standard || doc.docId == null) TGReactionEmoji(store, doc.emoji,
                theme.style(TGTextStyle.BODY).copy(fontSize = with(LocalDensity.current) { (size * .72f).toSp() }), size)
            else TGStickerImage(store, doc.docId, doc.emoji, size)
            if (doc.emoji.isNotBlank() && doc.emoji != "◆") {
                val font = with(LocalDensity.current) { 28.dp.toSp() }
                Text(doc.emoji, style = theme.style(TGTextStyle.BODY).copy(fontSize = font, lineHeight = font * 1.25f),
                    modifier = Modifier.padding(vertical = 5.dp), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            if (hold != null) Text("↑ " + store.t("View pack"), style = theme.small(0.9f, theme.controlStrong))
        }
    }
    val id = doc.docId
    if (doc.standard || id == null) {
        val size = with(LocalDensity.current) { (side * 0.7f).toSp() }
        Box(touch.size(side).semantics { contentDescription = doc.emoji }, contentAlignment = Alignment.Center) {
            val frame = standardFrame(store, doc.emoji)
            if (rememberHasFrame(frame)) Box(Modifier.size(side).tgStickerFrame(frame)) else Text(doc.emoji, fontSize = size)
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
        itemsIndexed(docs, contentType = { _, doc -> doc.standard || doc.docId == null }) { _, doc ->
            val selectedValue = (doc.docId ?: doc.emoji) in chosen
            val mark = if (selectedValue) Modifier.background(LocalTGTheme.current.strong.copy(alpha = 0.22f), CircleShape) else Modifier
            Box(mark.semantics { selected = selectedValue }, contentAlignment = Alignment.Center) {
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
    /** 4.2: an emoji chosen with the text it stands for (a folder's name): its document id ("" for a standard one) and it. */
    pickEmoji: ((String, String) -> Unit)? = null,
) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    // Only custom emoji count when reacting, or choosing one; choosing from the stickers (4.1, a profile photo) keeps them.
    // 4.3: and while a message for later is edited: only custom emoji go into its words (a sticker is a new message).
    val only = tool.reactTo != null || pick != null || pickEmoji != null || store.conversation.state.value.editing != null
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
    val side = if (state.custom) 44.dp else if (state.gifs) 104.dp else 84.dp
    val title = pickTitle ?: if (state.gifs) "GIF" else store.t(if (state.custom) "Custom emoji" else "Stickers")
    // 5.1: the sheet takes a moment to go; a second tap meanwhile sent the sticker twice or took the reaction back.
    var leaving by remember { mutableStateOf(false) }
    val leave: (() -> Unit) -> Unit = { after ->
        if (!leaving) {
            leaving = true
            then(after)
        }
    }
    val close: () -> Unit = {
        picker.stop()
        leave {}
    }
    var cursor by remember(tool) { mutableStateOf(tool.at) }
    val choose: (() -> Unit) -> Unit = if (only || theme.closePicker) leave else { work -> work() }
    val use: (TGStickerDoc) -> Unit = { doc ->
        if (only || theme.closePicker) picker.stop()
        val id = doc.docId
        val reactTo = tool.reactTo
        when {
            pickEmoji != null -> leave { pickEmoji(if (doc.standard) "" else id.orEmpty(), doc.emoji) }
            pick != null -> if (id != null && !doc.standard) leave { pick(id) }
            reactTo != null -> {
                val value = if (doc.standard) doc.emoji.takeIf { reactions?.values?.contains(it) == true } else id
                if (value != null) leave { run { store.conversation.react(reactTo, value) } }
            }
            doc.standard || id == null || state.custom -> choose {
                store.conversation.insertEmoji(doc.emoji, id.takeUnless { doc.standard }, cursor)
                cursor = store.conversation.state.value.composerCaret?.second
            }
            else -> choose { run { store.conversation.sendSticker(id) } }
        }
    }
    val hold: ((TGStickerDoc) -> Unit)? = if (only || state.gifs) null else { doc ->
        doc.docId?.let { id ->
            picker.stop()
            val custom = state.custom
            leave { store.conversation.showTool(TGMessageTool.Pack(id, custom, cursor)) }
        }
    }
    val search: (String) -> Unit = { value ->
        text = value
        picker.search(value)
    }
    val tabs = listOf("GIF", store.t("Stickers"), store.t("Emoji"))
    val tab = if (state.gifs) 0 else if (state.custom) 2 else 1
    val changeTab: (Int) -> Unit = { index ->
        if (index != tab) {
            text = ""
            scope.launch { picker.show(index == 2, gifs = index == 0) }
        }
    }
    if (!modern) {
        TGSheet(gone, sheet, if (only) title else null) {
            Column(Modifier.weight(1f, fill = false).verticalScroll(rememberScrollState()).padding(horizontal = theme.emDp(0.4f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                TGStickerSearchField(store, text, search, modern = false)
                if (!state.gifs) Box {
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
                                    // 5.0.1: Clásico marks the chosen set in bold, as the web; Material's check is Moderno's.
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
                if (state.failed) TGButton(store.t("Reintentar"), { scope.launch { picker.retry() } })
                TGStickerGrid(store, state.documents, side, 0.36f, use, hold, chosen)
                if (state.more) TGButton(store.t("More"), { scope.launch { picker.runSearch(page = true) } })
                if (state.custom) Text(store.t("Some emoji require Telegram Premium."), style = theme.small(0.82f, theme.muted))
                if (!only) Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    tabs.forEachIndexed { index, label ->
                        TGButton(label, { changeTab(index) }, primary = index == tab,
                            modifier = Modifier.weight(1f).semantics { selected = index == tab })
                    }
                }
            }
            Box(Modifier.padding(top = theme.emDp(0.3f))) { TGSheetItem(store.t("Cancelar"), onClick = close) }
        }
    } else {
        TGToolModernSheet(sheet, title, store.t("Cancelar"), close, gone) {
            Column(Modifier.verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                if (!state.gifs) LazyRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    itemsIndexed(state.choices) { index, choice ->
                        val on = index == state.chosen
                        Text(choice.label(store), style = theme.style(TGTextStyle.SUBHEADLINE, bold = on,
                            color = if (on) theme.background else theme.text), maxLines = 1,
                            modifier = Modifier.clip(CircleShape).background(if (on) theme.strong else theme.text.copy(alpha = 0.08f))
                                .clickable(role = Role.Button) { scope.launch { picker.choose(index) } }.semantics { selected = on }
                                .padding(horizontal = 12.dp, vertical = 6.dp))
                    }
                }
                TGStickerSearchField(store, text, search, modern = true)
                if (state.documents.isEmpty() || state.failed) Text(state.status, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                if (state.failed) {
                    TextButton({ scope.launch { picker.retry() } }, Modifier.fillMaxWidth()) {
                        Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong))
                    }
                }
                TGStickerGrid(store, state.documents, side, if (only) 0.5f else 0.39f, use, hold, chosen)
                if (state.more) {
                    TextButton({ scope.launch { picker.runSearch(page = true) } }, Modifier.fillMaxWidth()) {
                        Text(store.t("More"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong))
                    }
                }
                if (state.custom) Text(store.t("Some emoji require Telegram Premium."), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                if (!only) Row(Modifier.fillMaxWidth().clip(CircleShape).background(theme.text.copy(alpha = 0.08f)).padding(3.dp)) {
                    tabs.forEachIndexed { index, label ->
                        val on = index == tab
                        Text(label, style = theme.style(TGTextStyle.SUBHEADLINE, bold = on, color = theme.text), maxLines = 1,
                            textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                            modifier = Modifier.weight(1f).clip(CircleShape)
                                .background(if (on) theme.fill(theme.panel) else Color.Transparent)
                                .clickable(role = Role.Tab) { changeTab(index) }.semantics { selected = on }
                                .padding(vertical = 10.dp))
                    }
                }
            }
        }
    }
}

/** Only a visible message menu resolves packs. Do not fetch a set for every row in history. */
@Composable
internal fun tgMessagePacks(store: TGStore, message: TGMessage): TGMessageTool.Pack? {
    val ids = remember(message) {
        (message.albumItems.ifEmpty { listOf(message) }).flatMap { item ->
            if (item.kind == "sticker") listOfNotNull(item.stickerId) else (item.emoji + item.editEmoji).map { it.id }
        }.distinct()
    }
    if (ids.isEmpty()) return null
    var loaded by remember(ids) { mutableStateOf(emptyList<TGPackInfo>()) }
    LaunchedEffect(ids) {
        try {
            loaded = store.conversation.messagePacks(ids)
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            // The sheet retries when the user explicitly opens it.
        }
    }
    return TGMessageTool.Pack(ids.first(), custom = message.kind != "sticker", ids = ids, loaded = loaded)
}

internal fun TGMessageTool.Pack.actionLabel(store: TGStore): String = when {
    loaded.size > 1 -> store.t("View {count} packs").replace("{count}", loaded.size.toString())
    loaded.size == 1 -> loaded.single().pack.title
    else -> store.t("View pack")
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
    var packs by remember(tool.ids) { mutableStateOf(tool.loaded) }
    var selectedPack by remember(tool.ids) { mutableStateOf(0) }
    val info = packs.getOrNull(selectedPack)
    var status by remember { mutableStateOf(store.t("Cargando...")) }
    var saving by remember { mutableStateOf(false) }
    var notice by remember { mutableStateOf<String?>(null) }
    // 5.1: a pack that did not come can be asked for again.
    var attempt by remember { mutableStateOf(0) }
    var failed by remember { mutableStateOf(false) }
    LaunchedEffect(tool.id, attempt) {
        failed = false
        status = store.t("Cargando...")
        try {
            if (packs.isEmpty()) packs = if (tool.ids.size == 1) listOf(store.conversation.packOf(tool.id))
                else store.conversation.messagePacks(tool.ids)
            if (packs.isEmpty()) throw TGClientError.Core(store.t("Pack unavailable."))
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            status = (error as? TGClientError.Core)?.message ?: store.t("Pack unavailable.")
            failed = true
        }
    }
    val emoji = info?.pack?.emoji ?: tool.custom
    val side = if (emoji) 44.dp else 72.dp
    val installed = info?.installed == true
    // 5.1: one tap while the sheet goes; a second one sent the sticker twice.
    var leaving by remember { mutableStateOf(false) }
    val leave: (() -> Unit) -> Unit = { after ->
        if (!leaving) {
            leaving = true
            then(after)
        }
    }
    val close: () -> Unit = { leave {} }
    var cursor by remember(tool) { mutableStateOf(tool.at) }
    val choose: (() -> Unit) -> Unit = if (theme.closePicker) leave else { work -> work() }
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
                packs = packs.map { if (it.pack.id == pack.id) it.copy(installed = true) else it }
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
    val packHeader: @Composable () -> Unit = {
        if (packs.size > 1) LazyRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            itemsIndexed(packs) { index, item ->
                val on = index == selectedPack
                Text(item.pack.title, style = theme.small(0.95f, if (on) theme.background else theme.text, bold = on), maxLines = 1,
                    modifier = Modifier.clip(theme.buttonShape).background(if (on) theme.strong else theme.text.copy(alpha = .08f))
                        .clickable(enabled = !saving, role = Role.Tab) { selectedPack = index; notice = null }
                        .semantics { selected = on }.padding(horizontal = 12.dp, vertical = 10.dp))
            }
        }
        Text(info?.let { it.pack.title + " · ${it.documents.size} · " + store.t(if (emoji) "Custom emoji" else "Stickers") }
            ?: status, style = theme.small(0.9f, theme.muted))
    }
    if (!modern) {
        TGSheet(gone, sheet, store.t("View pack")) {
            Column(Modifier.padding(horizontal = theme.emDp(0.4f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                packHeader()
                if (failed && info == null) TGButton(store.t("Reintentar"), { attempt++ })
                TGStickerGrid(store, info?.documents.orEmpty(), side, 0.4f, use, null)
                if (info != null) TGButton(label, save, primary = true, enabled = !installed && !saving)
                notice?.let { Text(it, style = theme.small(0.85f, theme.text)) }
            }
            Box(Modifier.padding(top = theme.emDp(0.3f))) { TGSheetItem(store.t("Cancelar"), onClick = close) }
        }
    } else {
        TGToolModernSheet(sheet, info?.pack?.title ?: store.t("View pack"), store.t("Cancelar"), close, gone) {
            Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                packHeader()
                if (failed && info == null) {
                    TextButton({ attempt++ }, Modifier.fillMaxWidth()) {
                        Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong))
                    }
                }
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
