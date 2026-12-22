// 4.0 phase 3h: the sticker and custom emoji picker (app.js stickerPicker) and «View pack» (packView)
// drawn over the native chat on Android, in «Clásico» and «Moderno»; TGStickers.kt holds what they show.
// As native/ios/App/TGStickers.swift.
package org.tgas.nativeui

import androidx.compose.foundation.interaction.collectIsDraggedAsState

import android.util.LruCache
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardArrowUp
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.IconButton
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.ui.text.style.TextAlign
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.detectVerticalDragGestures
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
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Search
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
                            client: TGClient = store.client, label: String? = null,
                            tint: androidx.compose.ui.graphics.Color? = null) {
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
        (if (moving || still != null) Box(Modifier.matchParentSize().tgStickerFrame(frame, still, tint)) else null)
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
            if (hold != null) Text("↑ " + store.t("View pack"), style = theme.small(0.9f, theme.controlStrong, brush = theme.controlStrongBrush))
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
                Row(Modifier.fillMaxWidth().clip(CircleShape).background(theme.text.copy(alpha = 0.08f))
                    .padding(horizontal = 12.dp, vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Filled.Search, null, tint = theme.muted, modifier = Modifier.size(20.dp))
                    Spacer(Modifier.width(8.dp))
                    Box(Modifier.weight(1f)) {
                        if (value.isEmpty()) Text(prompt, style = theme.style(TGTextStyle.BODY, color = theme.muted), maxLines = 1,
                            overflow = TextOverflow.Ellipsis)
                        inner()
                    }
                    if (value.isNotEmpty()) IconButton({ onChange("") }, Modifier.size(26.dp)) {
                        Icon(Icons.Filled.Close, store.t("Cerrar"), tint = theme.muted)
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
        TGStickerPicker(store, tool.custom || tool.reactTo != null, scope, docs).apply { continuous = true }
    }
    val state by picker.state.collectAsState()
    var expanded by remember { mutableStateOf(false) }
    val gifRevision by store.gifRevision.collectAsState()
    LaunchedEffect(gifRevision) {
        if (state.gifs && picker.current()) picker.runSearch(false)
    }
    LaunchedEffect(Unit) { picker.start() }
    DisposableEffect(Unit) { onDispose { picker.stop() } }
    val chosen = tool.reactTo?.let { store.conversation.state.value.message(it)?.reactions }
        ?.filter { it.chosen }?.map { it.value }?.toSet().orEmpty()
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
    val use: (TGStickerDoc) -> Unit = use@{ doc ->
        if (!picker.current() || pick != null && (doc.standard || doc.docId == null)) return@use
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
    val hold: ((TGStickerDoc) -> Unit)? = if (only) null else if (state.gifs) { doc ->
        val peer = store.conversation.state.value.peer
        if (picker.current() && peer != null && doc.docId != null && store.chats.state.value.chat(peer)?.kind != "secret") {
            val topic = store.conversation.state.value.topic?.id
            store.openPanel("gif", peer, topic, org.json.JSONObject().put("document_id", doc.docId))
        }
    } else { doc ->
        doc.docId?.let { id ->
            picker.stop()
            val custom = state.custom
            leave { store.conversation.showTool(TGMessageTool.Pack(id, custom, cursor)) }
        }
    }
    val changeTab: (Int) -> Unit = { index -> scope.launch { picker.show(index == 2, gifs = index == 0) } }
    val expand = { expanded = !expanded }
    val height = LocalConfiguration.current.screenHeightDp.dp * (if (expanded) .78f else .39f)
    if (!modern) {
        TGSheet(gone, sheet, if (only) title else null) {
            TGStickerGrid(store, picker, state, only, false, tool, use, hold, chosen, picker::search, changeTab,
                expand, expanded, Modifier.weight(1f, fill = false).height(height))
            TGSheetItem(store.t("Cancelar"), onClick = close)
        }
    } else {
        TGToolModernSheet(sheet, title, store.t("Cancelar"), close, gone) {
            TGStickerGrid(store, picker, state, only, true, tool, use, hold, chosen, picker::search, changeTab,
                expand, expanded, Modifier.weight(1f, fill = false).height(height))
        }
    }
}

/** One section per pack, with a header and cells in the same virtualized grid.
 * Reserve the size advertised by Telegram until this part of the list is visible. */
private data class StickerSection(
    val choice: TGStickerChoice, val start: Int, val docs: List<TGStickerDoc>?, val count: Int,
    val create: Boolean, val failed: Boolean,
) {
    val key = (choice as? TGStickerChoice.Pack)?.let { "pack-${it.pack.id}" } ?: choice.toString()
}

@Composable
internal fun TGPackCover(store: TGStore, pack: TGStickerPack, side: Dp) {
    val client = store.client
    val owner = store.state.value.account
    val cover = pack.cover
    // Opaque revision tokens are for the still endpoint alone. They never enter the
    // animation or send paths, both of which expect numeric document identifiers.
    val url = remember(client, owner, LocalTGResourceKey.current, cover) {
        cover?.let { (owner?.let(client::forAccount) ?: client).resource("/sticker", mapOf("id" to it)) }
    }
    val image = url?.let { rememberStickerPicture(it) }
    if (image != null) Image(image, null, Modifier.size(side), contentScale = ContentScale.Fit)
    else Icon(TGModernIcons.StickerPack, null, Modifier.size(side), tint = LocalTGTheme.current.muted)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGStickerGrid(
    store: TGStore, picker: TGStickerPicker, state: TGStickerPickerState, only: Boolean, modern: Boolean,
    tool: TGMessageTool.Stickers, use: (TGStickerDoc) -> Unit, hold: ((TGStickerDoc) -> Unit)?,
    chosen: Set<String>, search: (String) -> Unit, changeTab: (Int) -> Unit, expand: () -> Unit,
    expanded: Boolean, modifier: Modifier = Modifier,
) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val grid = rememberLazyGridState()
    val strip = rememberLazyListState()
    val tab = if (state.gifs) 0 else if (state.custom) 2 else 1
    val side = if (state.gifs) 94.dp else if (state.custom) 40.dp else 64.dp
    var library by remember { mutableStateOf<Boolean?>(null) }
    var clear by remember { mutableStateOf(false) }
    var epoch by remember { mutableIntStateOf(0) }
    var loaded by remember(tab, state.query, epoch) {
        mutableStateOf<Map<TGStickerChoice, List<TGStickerDoc>?>>(emptyMap())
    }
    // Keep exact heights for visited packs even after dropping their documents.
    val sizes = remember(tab, state.query, epoch) { mutableMapOf<TGStickerChoice, Int>() }
    val sections = remember(state.choices, state.documents, state.more, loaded, only) {
        var index = 1 // the search field
        state.choices.map { choice ->
            val single = choice == TGStickerChoice.Results || choice == TGStickerChoice.Gifs
            val docs = if (single) state.documents.distinct() else loaded[choice]
            val failed = !single && choice in loaded && docs == null
            val create = !only && choice == TGStickerChoice.Recent
            val count = if (failed) 0 else (docs?.size ?: sizes[choice] ?: (choice as? TGStickerChoice.Pack)?.pack?.count?.coerceIn(1, 200) ?: 1)
            val item = StickerSection(choice, index, docs, count, create, failed)
            index += 1 + count + (if (create) 1 else 0) + (if (single && state.more) 1 else 0)
            item
        }
    }

    // Only the visible packs are loaded. Each pending request is cancelled if
    // its section disappears or a new search, account, tab or order takes over.
    val visible by remember(grid, sections) {
        derivedStateOf {
            val info = grid.layoutInfo.visibleItemsInfo
            val first = sections.indexOfLast { it.start <= grid.firstVisibleItemIndex }.coerceAtLeast(0)
            val last = sections.indexOfLast { it.start <= (info.lastOrNull()?.index ?: 0) }
            first..last
        }
    }
    var target by remember(tab, state.query, epoch, state.choices) { mutableStateOf<TGStickerChoice?>(null) }
    val dragging by grid.interactionSource.collectIsDraggedAsState()
    LaunchedEffect(dragging) { if (dragging) target = null }
    val targetIndex = sections.indexOfFirst { it.choice == target }
    val destination = sections.getOrNull(targetIndex)
    val activeIndex = if (targetIndex >= 0) targetIndex else visible.first
    // A neighbouring section can change length while our target is loading.
    // Use its latest start and re-anchor when the real cells arrive.
    LaunchedEffect(target, destination?.start, destination?.docs != null, destination?.failed) {
        val section = destination ?: return@LaunchedEffect
        if (dragging) return@LaunchedEffect
        grid.scrollToItem(if (targetIndex == 0) 0 else section.start)
        if (section.docs != null || section.failed) target = null
    }
    for (index in if (destination == null || targetIndex in visible) visible.toList() else visible.toList() + targetIndex) {
        val section = sections.getOrNull(index) ?: continue
        key(section.key) {
            if (section.docs == null && !section.failed) LaunchedEffect(section.choice, epoch) {
                try {
                    if (section.choice is TGStickerChoice.Pack && section.choice != target) delay(50)
                    val docs = picker.page(section.choice)
                    if (section.choice is TGStickerChoice.Pack) sizes[section.choice] = docs.size
                    // All visible sections, plus at most four packs on either side.
                    val keep = (visible.first - 4)..(visible.last + 4)
                    loaded = (loaded + (section.choice to docs)).filterKeys { choice ->
                        choice == target || choice !is TGStickerChoice.Pack || sections.indexOfFirst { it.choice == choice } in keep
                    }
                } catch (error: Exception) {
                    if (error is CancellationException) throw error
                    loaded = loaded + (section.choice to null)
                }
            }
        }
    }
    LaunchedEffect(tab, state.query, epoch) {
        grid.scrollToItem(0)
        if (!state.gifs) strip.scrollToItem(0)
    }
    val featured = !only && tab == 1
    LaunchedEffect(activeIndex, tab) {
        val target = activeIndex + if (featured) 1 else 0
        if (strip.layoutInfo.visibleItemsInfo.none { it.index == target } && target < strip.layoutInfo.totalItemsCount) {
            strip.scrollToItem((target - 2).coerceAtLeast(0))
        }
    }
    val before = store.conversation.state.value
    val photo = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        val chat = store.conversation.state.value
        val owner = chat.account
        val peer = chat.peer
        if (uri?.scheme == "content" && owner != null && peer != null && owner == before.account && peer == before.peer &&
            chat.threadRoot == before.threadRoot && chat.topic?.id == before.topic?.id && picker.current() &&
            chat.tool == tool && chat.composesAttachments) {
            store.conversation.showTool(TGMessageTool.CreateSticker(peer, owner, selectedImage = uri.toString()))
        }
    }

    Column(modifier.fillMaxWidth()) {
        val resize = if (only) Modifier else Modifier.pointerInput(expanded) {
            var drag = 0f
            detectVerticalDragGestures(
                onDragStart = { drag = 0f },
                onDragEnd = {
                    if (drag < -40.dp.toPx() && !expanded || drag > 40.dp.toPx() && expanded) expand()
                },
                onVerticalDrag = { change, distance -> change.consume(); drag += distance },
            )
        }
        if (!state.gifs) LazyRow(Modifier.fillMaxWidth().then(resize), state = strip, contentPadding = PaddingValues(horizontal = 8.dp),
            verticalAlignment = Alignment.CenterVertically) {
            if (featured) item("featured") {
                IconButton({ library = true }) { Icon(Icons.Filled.Add, store.t("Add stickers"), tint = theme.text) }
            }
            itemsIndexed(sections, key = { _, section -> section.key }) { index, section ->
                val choice = section.choice
                val on = index == activeIndex
                Column(Modifier.width(if (strip.isScrollInProgress) 58.dp else 44.dp)
                    .clip(RoundedCornerShape(18.dp)).background(if (on) theme.text.copy(alpha = .14f) else Color.Transparent)
                    .clickable(role = Role.Tab) { target = section.choice }
                    .semantics { selected = on; contentDescription = choice.label(store) }.padding(vertical = 7.dp),
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    when (choice) {
                        is TGStickerChoice.Pack -> TGPackCover(store, choice.pack, if (strip.isScrollInProgress) 35.dp else 29.dp)
                        else -> Icon(when (choice) {
                            TGStickerChoice.Results -> Icons.Filled.Search
                            TGStickerChoice.Favourites -> Icons.Filled.Star
                            TGStickerChoice.Reactions -> TGModernIcons.Smiley
                            else -> TGModernIcons.Clock
                        }, null, Modifier.size(27.dp), tint = theme.text)
                    }
                    if (strip.isScrollInProgress) Text(choice.label(store), style = theme.small(0.65f, theme.muted),
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        }

        LazyVerticalGrid(GridCells.Adaptive(side), state = grid, modifier = Modifier.fillMaxWidth().weight(1f),
            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            item("search", span = { GridItemSpan(maxLineSpan) }) {
                TGStickerSearchField(store, state.query, search, modern)
            }
            for (section in sections) {
                item("header-${section.key}", span = { GridItemSpan(maxLineSpan) }) {
                    if (section.failed) {
                        TextButton({ loaded = loaded - section.choice }) { Text(store.t("Reintentar")) }
                    } else if (section.create || section.count > 0) {
                        Box(Modifier.fillMaxWidth().heightIn(min = 32.dp), contentAlignment = Alignment.Center) {
                            Text(section.choice.label(store).uppercase(), style = theme.style(TGTextStyle.CAPTION,
                                bold = true, color = theme.muted), maxLines = 1, overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.padding(horizontal = 34.dp))
                            val recent = section.choice == TGStickerChoice.Recent || section.choice == TGStickerChoice.RecentEmoji
                            if (!only && recent && !section.docs.isNullOrEmpty()) {
                                IconButton({ clear = true }, Modifier.align(Alignment.CenterEnd).size(34.dp)) {
                                    Icon(Icons.Filled.Close, store.t(if (state.custom) "Clear recent emoji" else "Clear recent stickers"),
                                        Modifier.size(18.dp), tint = theme.muted)
                                }
                            }
                        }
                    }
                }
                if (section.create) item("create") {
                    Column(Modifier.size(side).clip(RoundedCornerShape(18.dp)).background(theme.text.copy(alpha = .08f))
                        .clickable(role = Role.Button) {
                            photo.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                        }, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                        Icon(Icons.Filled.Add, null, tint = theme.muted)
                        Text(store.t("Create sticker"), style = theme.style(TGTextStyle.CAPTION2, color = theme.muted),
                            textAlign = TextAlign.Center, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    }
                }
                items(section.count, key = { "${section.key}-$it" }, contentType = { "doc" }) { index ->
                    val doc = section.docs?.getOrNull(index)
                    if (doc == null) {
                        Box(Modifier.size(side).clip(RoundedCornerShape(12.dp)).background(theme.text.copy(alpha = .04f)))
                    } else {
                        val on = (doc.docId ?: doc.emoji) in chosen
                        val mark = if (on) Modifier.background(theme.strong.copy(alpha = .22f), CircleShape) else Modifier
                        Box(mark.semantics { selected = on }, contentAlignment = Alignment.Center) {
                            TGStickerCell(store, doc, side, { use(doc) }, hold?.takeIf { !doc.standard && doc.docId != null }
                                ?.let { open -> { open(doc) } })
                        }
                    }
                }
                if (state.more && (section.choice == TGStickerChoice.Results || section.choice == TGStickerChoice.Gifs)) {
                    item("more", span = { GridItemSpan(maxLineSpan) }) {
                        TextButton({ scope.launch { picker.runSearch(page = true) } }) { Text(store.t("More")) }
                    }
                }
            }
            if (state.failed || sections.isEmpty() || sections.singleOrNull()?.count == 0) {
                item("status", span = { GridItemSpan(maxLineSpan) }) {
                    if (state.failed) TextButton({ scope.launch { picker.retry() } }) { Text(store.t("Reintentar")) }
                    else Text(if (sections.isEmpty()) state.status else store.t("No results."), style = theme.small(.9f, theme.muted))
                }
            }
            if (state.custom) item("premium", span = { GridItemSpan(maxLineSpan) }) {
                Text(store.t("Some emoji require Telegram Premium."), style = theme.small(.82f, theme.muted))
            }
        }
        if (!only) Row(Modifier.fillMaxWidth().padding(6.dp), verticalAlignment = Alignment.CenterVertically) {
            IconButton(expand) {
                Icon(if (expanded) Icons.Filled.KeyboardArrowDown else Icons.Filled.KeyboardArrowUp,
                    store.t(if (expanded) "Collapse picker" else "Expand picker"), tint = theme.text)
            }
            Row(Modifier.weight(1f).clip(CircleShape).background(theme.text.copy(alpha = .09f)).padding(3.dp)) {
                listOf("GIF", store.t("Stickers"), store.t("Emojis")).forEachIndexed { index, label ->
                    val on = tab == index
                    Text(label, style = theme.style(TGTextStyle.SUBHEADLINE, bold = on, color = theme.text, brush = theme.textBrush), maxLines = 1,
                        overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center,
                        modifier = Modifier.weight(1f).clip(CircleShape)
                            .background(if (on) theme.text.copy(alpha = .14f) else Color.Transparent)
                            .clickable(role = Role.Tab) { changeTab(index) }.semantics { selected = on }
                            .padding(vertical = 10.dp))
                }
            }
            IconButton({ library = false }) {
                Icon(Icons.Filled.Settings, store.t("Stickers and emojis"), tint = theme.text)
            }
        }
    }
    if (clear) AlertDialog(onDismissRequest = { clear = false }, title = {
        Text(store.t(if (state.custom) "Clear recent emoji" else "Clear recent stickers"))
    }, confirmButton = {
        TextButton({
            clear = false
            scope.launch {
                try {
                    picker.clearRecent()
                    epoch++
                } catch (error: Exception) {
                    if (error is CancellationException) throw error
                    if (picker.current()) store.showToast(store.t("Error"))
                }
            }
        }) { Text(store.t("Eliminar"), color = theme.danger) }
    }, dismissButton = { TextButton({ clear = false }) { Text(store.t("Cancelar")) } })
    library?.let { showFeatured ->
        TGStickerSettings(store, showFeatured) {
            library = null
            epoch++
            scope.launch { picker.refresh() }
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
                notice?.let { Text(it, style = theme.small(0.85f, theme.text, brush = theme.textBrush)) }
            }
            Box(Modifier.padding(top = theme.emDp(0.3f))) { TGSheetItem(store.t("Cancelar"), onClick = close) }
        }
    } else {
        TGToolModernSheet(sheet, info?.pack?.title ?: store.t("View pack"), store.t("Cancelar"), close, gone) {
            Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                packHeader()
                if (failed && info == null) {
                    TextButton({ attempt++ }, Modifier.fillMaxWidth()) {
                        Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    }
                }
                TGStickerGrid(store, info?.documents.orEmpty(), side, 0.5f, use, null)
                notice?.let { Text(it, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.text, brush = theme.textBrush)) }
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
