// Floating conversations and docked columns share the same content with the single-chat system task.
package org.tgas.nativeui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlin.math.roundToInt
import kotlinx.coroutines.launch

private val LocalTGCanOpenWindow = staticCompositionLocalOf { false }
internal val LocalTGWindowWide = staticCompositionLocalOf { false }
/** Phase 4a: the width of the window's workspace (dp), the web's innerWidth for the list beside the chat. */
internal val LocalTGWindowWidth = staticCompositionLocalOf { 0 }

@Composable
internal fun TGWindowHeaderButton(store: TGStore, chat: TGChat, modern: Boolean) {
    if (LocalTGCanOpenWindow.current) WindowTool(store, "⧉", "Open chat in new window", modern) {
        store.launch { store.windows.open(chat) }
    }
}

@Composable
private fun WindowTool(store: TGStore, symbol: String, key: String, modern: Boolean, action: () -> Unit) {
    val label = store.t(key)
    if (modern) Box(Modifier.size(44.dp).clip(RoundedCornerShape(8.dp))
        .clickable(role = Role.Button, onClickLabel = label, onClick = action).semantics { contentDescription = label },
        contentAlignment = Alignment.Center) {
        Text(symbol, style = LocalTGTheme.current.style(TGTextStyle.HEADLINE, bold = true, color = LocalTGTheme.current.controlStrong))
    } else TGSymbolButton(symbol, label, action)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGWindowWorkspace(store: TGStore, modern: Boolean, openMain: (TGChat) -> Unit, content: @Composable BoxScope.() -> Unit) {
    val state by store.windows.state.collectAsState()
    val shell by store.state.collectAsState()
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val width = maxWidth.value.toInt().coerceAtLeast(1)
        val height = maxHeight.value.toInt().coerceAtLeast(1)
        // The web's widths grow with its zoom; here, with the text (tgTextScale).
        val wide = state.layout != "single" && width / tgTextScale() >= if (state.layout == "double") 560 else 760
        SideEffect { store.windows.viewport(width, height) }
        val visible = state.items.filter { it.account == shell.account && !shell.locked && !it.system }
        val docked = visible.filter { it.docked && wide }
        // Docking depends on the whole window. The list and the detail must fit
        // in what remains after reserving the scrollable dock, in both designs.
        val column = (width / 2).coerceIn(260, 400)
        val dockWidth = minOf((width * 0.62f).toInt(), column * docked.size)
        val mainWidth = width - dockWidth
        val split = wide && mainWidth / tgTextScale() >= if (state.layout == "double") 560 else 760
        CompositionLocalProvider(LocalTGCanOpenWindow provides wide, LocalTGWindowWide provides split,
            LocalTGWindowWidth provides mainWidth) {
            Row(Modifier.fillMaxSize()) {
                // Phase 4a: the screen under one that covers it slides aside; in landscape with the camera's
                // cutout on the left it would show there, outside the safe area.
                Box(Modifier.weight(1f).fillMaxHeight().clipToBounds(), content = content)
                if (docked.isNotEmpty()) {
                    Row(Modifier.width(dockWidth.dp).fillMaxHeight()
                        .horizontalScroll(rememberScrollState())) {
                        docked.forEach { win -> key(win.token) {
                            TGWindowPane(store, win, modern, wide, docked = true, width, height,
                                Modifier.width(column.dp).fillMaxHeight(), openMain)
                        } }
                    }
                }
            }
            visible.filterNot { it.docked && wide }.forEach { win -> key(win.token) {
                val w = win.rect.w.coerceIn(minOf(240, width), width)
                val h = win.rect.h.coerceIn(minOf(180, height), height)
                val x = win.rect.x.coerceIn(0, width - w)
                val y = win.rect.y.coerceIn(0, (height - if (win.minimized) 46 else h).coerceAtLeast(0))
                val rect = TGWindowRect(x, y, w, h)
                TGWindowPane(store, win.copy(rect = rect), modern, wide, false, width, height,
                    Modifier.absoluteOffset(x.dp, y.dp).size(w.dp, if (win.minimized) 46.dp else h.dp), openMain)
            } }
        }
        if (state.listing && !shell.locked) {
            val close = { store.windows.listing(false) }
            if (!modern) {
                val theme = LocalTGTheme.current
                val scope = rememberCoroutineScope()
                val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
                fun finish(win: TGWindow? = null) {
                    scope.launch { sheet.hide() }.invokeOnCompletion {
                        close()
                        if (win != null) store.windows.raise(win.peer)
                    }
                }
                TGSheet(close, sheet, store.t("Windows")) {
                    if (visible.isEmpty()) Text(store.t("Sin resultados."), style = theme.small(0.9f, theme.muted),
                        modifier = Modifier.padding(theme.emDp(0.6f)))
                    visible.forEach { win ->
                        TGInlineLabel(store, win.chat.name, win.chat.nameEmoji, win.chat.emojiStatus, account = win.account,
                            style = theme.style(TGTextStyle.BODY, color = theme.control, brush = theme.controlBrush),
                            modifier = Modifier.fillMaxWidth().heightIn(min = maxOf(theme.presentation.buttonHeight, 48).dp)
                                .tgSeparator(theme, "dashed", color = theme.line)
                                .clickable(role = Role.Button) { finish(win) }
                                .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.5f)))
                    }
                    TGSheetItem(store.t("Cerrar")) { finish() }
                }
            } else {
                // The theme's colours, as the app's other dialogs (not Material's default purple).
                val theme = LocalTGTheme.current
                val list: @Composable () -> Unit = {
                    LazyColumn {
                        if (visible.isEmpty()) item { Text(store.t("Sin resultados."), color = theme.text) }
                        items(visible, key = { it.token }) { win ->
                            TextButton({ store.windows.raise(win.peer) }) {
                                TGInlineLabel(store, win.chat.name, win.chat.nameEmoji, win.chat.emojiStatus, account = win.account,
                                    style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                            }
                        }
                    }
                }
                AlertDialog(onDismissRequest = close, title = { Text(store.t("Windows")) }, containerColor = theme.panel,
                    titleContentColor = theme.title, textContentColor = theme.text, text = list,
                    confirmButton = { TextButton(close) { Text(store.t("Cerrar"), color = theme.controlStrong) } })
            }
        }
    }
}

/** The Activity supplies the account-bound TGStore, lifecycle and the same theme as the primary host. */
@Composable
fun TGSystemChatWindow(store: TGStore, peer: Long, account: String, modern: Boolean, close: () -> Unit) {
    val shell by store.state.collectAsState()
    val state by store.windows.state.collectAsState()
    val ready = shell.started && !shell.locked && shell.account == account && shell.stage == TGStage.READY
    val item = state.items.firstOrNull { it.peer == peer && it.account == account }
    LaunchedEffect(peer, account, ready, shell.revision) {
        if (ready) store.windows.openSystem(peer, account)
    }
    val finish = { store.launch { if (store.windows.close(peer)) close() }; Unit }
    BackHandler { if (ready && item?.topic != null) store.launch { store.windows.topics(peer) } else finish() }
    if (ready && item != null) {
        // 5.1: ChatWindowActivity already keeps this view clear of the bars and the keyboard (reserveInsets); padding
        // for the keyboard again here left the composer a whole keyboard's height above it.
        TGWindowPane(store, item, modern, false, false, 1, 1, Modifier.fillMaxSize(), {}, closeSystem = finish)
    } else Column(Modifier.fillMaxSize().padding(16.dp)) {
        WindowTool(store, "×", "Close chat", modern, close)
        Text(store.t(if (shell.started && !ready) "Bloqueado" else "Cargando..."), style = LocalTGTheme.current.style(TGTextStyle.BODY))
    }
}

private fun Modifier.windowDrag(model: TGWindows, item: TGWindow, screenW: Int, screenH: Int, resize: Boolean): Modifier =
    pointerInput(item.token, screenW, screenH, item.minimized) {
        var before = item.rect
        var live = before
        var dx = 0f
        var dy = 0f
        detectDragGestures(
            onDragStart = {
                before = model.state.value.items.find { it.token == item.token }?.rect ?: item.rect
                val w = before.w.coerceIn(minOf(240, screenW), screenW)
                val h = before.h.coerceIn(minOf(180, screenH), screenH)
                before = TGWindowRect(before.x.coerceIn(0, screenW - w),
                    before.y.coerceIn(0, (screenH - if (item.minimized) 46 else h).coerceAtLeast(0)), w, h)
                live = before
                dx = 0f
                dy = 0f
                model.front(item.peer)
            },
            onDragEnd = { model.geometry(item.peer, live, done = true) },
            onDragCancel = { model.geometry(item.peer, live, done = true) },
        ) { change, delta ->
            change.consume()
            dx += delta.x / density
            dy += delta.y / density
            live = if (resize) before.copy(
                w = (before.w + dx.roundToInt()).coerceIn(minOf(240, screenW), maxOf(minOf(240, screenW), screenW - before.x)),
                h = (before.h + dy.roundToInt()).coerceIn(minOf(180, screenH), maxOf(minOf(180, screenH), screenH - before.y)))
            else before.copy(x = (before.x + dx.roundToInt()).coerceIn(0, screenW - before.w),
                y = (before.y + dy.roundToInt()).coerceIn(0, (screenH - if (item.minimized) 46 else before.h).coerceAtLeast(0)))
            model.geometry(item.peer, live, done = false)
        }
    }

@Composable
private fun TGWindowPane(store: TGStore, item: TGWindow, modern: Boolean, wide: Boolean, docked: Boolean,
                         width: Int, height: Int, modifier: Modifier, openMain: (TGChat) -> Unit,
                         closeSystem: (() -> Unit)? = null) {
    TGProtectedWindow(item.chat.protected || item.messages.any { it.protected })
    val model = store.windows
    val theme = LocalTGTheme.current
    val shape = RoundedCornerShape(if (modern && !docked && !item.system) 14.dp else 0.dp)
    val draggable = !docked && !item.system
    val peer = item.peer
    val close = closeSystem ?: { store.launch { model.close(peer) }; Unit }
    Column(modifier.shadow(if (draggable) 8.dp else 0.dp, shape).clip(shape).tgBackground(theme).border(1.dp, theme.line, shape)) {
        Row(Modifier.fillMaxWidth().tgPanel(theme), verticalAlignment = Alignment.CenterVertically) {
            val drag = if (draggable) Modifier.windowDrag(model, item, width, height, false) else Modifier
            if (modern) TGModernChatAvatar(store, item.chat, 24.dp) else TGChatAvatar(store, item.chat, 24.dp)
            if (item.topic != null) WindowTool(store, "‹", "Todos los temas", modern) { store.launch { model.topics(peer) } }
            TGInlineLabel(store, item.topic?.title ?: item.chat.name, item.chat.nameEmoji, if (item.topic == null) item.chat.emojiStatus else null, account = item.account, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush),
                maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f).then(drag)
                    .heightIn(min = 40.dp).padding(horizontal = 8.dp, vertical = 7.dp))
            if (draggable) WindowTool(store, if (item.minimized) "▢" else "−", if (item.minimized) "Open chat" else "Minimize", modern) {
                model.minimize(peer)
            }
            if (wide) WindowTool(store, if (docked) "⧉" else "⇥", if (docked) "Float" else "Dock to the side", modern) { model.dock(peer) }
            if (item.opened && !item.forum && item.chat.kind != "secret" && "chat_translation" !in store.state.value.featuresOff) {
                var languages by remember { mutableStateOf(false) }
                WindowTool(store, "⇄", "Automatic translation (Premium)", modern) {
                    val target = store.conversation.translationTarget
                    when {
                        item.language != null -> store.launch { model.setLanguage(item, null) }
                        target != null -> store.launch { model.setLanguage(item, target) }
                        else -> languages = true
                    }
                }
                if (languages) WindowChoices(store, modern, "Automatic translation (Premium)",
                    TGMessageTool.languages.map { (code, name) -> TGChoice(name) { store.launch { model.setLanguage(item, code) } } }) { languages = false }
            }
            if (!item.system) WindowTool(store, "↗", "Open chat", modern) { openMain(item.chat) }
            WindowTool(store, "×", "Close chat", modern, close)
        }
        if (item.minimized && draggable) return@Column
        when {
            item.error != null -> Column(Modifier.weight(1f).fillMaxWidth().padding(8.dp)) {
                Text(item.error, style = theme.small(0.9f, theme.danger))
                ProfileButton(store, "Reintentar", modern) { store.launch { model.retry(peer) } }
            }
            !item.opened -> Box(Modifier.weight(1f).fillMaxWidth()) { TGEmpty(store.t("Cargando..."), busy = true) }
            item.forum && item.topic == null -> LazyColumn(Modifier.weight(1f).fillMaxWidth()) {
                items(item.topics, key = { it.id }) { topic ->
                    Row(Modifier.fillMaxWidth().clickable(enabled = !item.busy, role = Role.Button) {
                        store.launch { model.topic(peer, topic) }
                    }.padding(8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        TGTopicIcon(store, topic, 28.dp)
                        Column(Modifier.weight(1f)) {
                            Text(topic.title, style = theme.style(TGTextStyle.BODY))
                            TGTopicDraftLabel(store, topic)
                        }
                    }
                }
                if (item.topics.isEmpty() && !item.busy) item { Text(store.t("Sin resultados."), style = theme.style(TGTextStyle.BODY)) }
                if (item.next != null) item { ProfileButton(store, "More", modern, !item.busy) { store.launch { model.topics(peer, more = true) } } }
            }
            else -> {
                Box(Modifier.weight(1f).fillMaxWidth()) {
                    val shell by store.state.collectAsState()
                    if (item.account == shell.account) TGChatThemeProvider(store, peer) {
                        TGChatBackdropView(store, peer)
                        TGWindowMessages(store, item, modern)
                    } else TGWindowMessages(store, item, modern)
                }
                item.draft.reply?.let { id ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        val target = item.messages.find { it.id == id }
                        val quoted = target?.quote()?.take(90) ?: id.toString()
                        TGInlineLabel(store, store.t("Responder") + " · " + quoted, target?.emoji.orEmpty(), account = item.account, style = theme.small(0.9f, theme.muted),
                            maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f).padding(start = 8.dp))
                        WindowTool(store, "×", "Cancelar", modern) { model.reply(peer, null) }
                    }
                }
                if (item.draftUnsupported) TGUnsupportedDraftNotice(store)
                if (item.draft.files.isNotEmpty()) {
                    Text(item.draft.files.joinToString(" · ") { it.name }, maxLines = 1,
                        overflow = TextOverflow.Ellipsis, style = theme.small(0.85f, theme.muted))
                    if (item.movableCaption) ProfileButton(store, if (item.captionAbove) "Caption below" else "Caption above",
                        modern, !item.sending) { model.toggleCaption(peer) }
                    if (item.draft.files.any { it.isPhoto }) {
                        var choosing by remember(item.token) { mutableStateOf(false) }
                        val choices = TGAttachment.QUALITIES.map { (value, label) ->
                            TGChoice(store.t(label)) { model.quality(peer, value) }
                        }
                        val selected = TGAttachment.QUALITIES.firstOrNull { it.first == item.draft.quality }?.second
                        Text(listOfNotNull(store.t("Photo quality"), selected?.let(store::t)).joinToString(" · "),
                            style = theme.small(0.85f, theme.control, brush = theme.controlBrush), modifier = Modifier.clickable(enabled = !item.sending,
                                role = Role.Button) { choosing = true }.padding(4.dp))
                        if (choosing) WindowChoices(store, modern, "Photo quality", choices) { choosing = false }
                    }
                }
                Row(Modifier.fillMaxWidth().background(theme.panel).padding(horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    val enabled = !item.sending && !item.busy && item.composes
                    val prompt = store.t("Escribe un mensaje")
                    // 5.1: the field keeps its own text and caret (as TGInput); the window's draft comes back a frame
                    // later and, typed into quickly, could drop letters or move the caret to the end.
                    val (draft, typed) = tgEchoField(item.draft.text) { model.edit(peer, it) }
                    BasicTextField(draft, typed, enabled = enabled, maxLines = 4,
                        textStyle = theme.style(TGTextStyle.BODY), cursorBrush = SolidColor(theme.strong),
                        modifier = Modifier.weight(1f).padding(6.dp).semantics { contentDescription = prompt },
                        decorationBox = { inside -> Box { if (draft.text.isEmpty()) Text(prompt, style = theme.small(0.9f, theme.muted)); inside() } })
                    if (modern) TextButton({ store.launch { model.send(peer) } }, enabled = enabled) {
                        Text(store.t("Enviar"), color = if (enabled) theme.controlStrong else theme.secondary)
                    }
                    else TGSymbolButton(">", store.t("Enviar"), { store.launch { model.send(peer) } }, enabled = enabled)
                }
            }
        }
        if (draggable) Box(Modifier.fillMaxWidth().height(22.dp), contentAlignment = Alignment.CenterEnd) {
            Text("◢", color = theme.muted, modifier = Modifier.width(48.dp).fillMaxHeight()
                .windowDrag(model, item, width, height, true).semantics { contentDescription = store.t("Resize") })
        }
    }
}

@Composable
private fun TGWindowMessages(store: TGStore, item: TGWindow, modern: Boolean) {
    val theme = LocalTGTheme.current
    val list = rememberLazyListState()
    val messages = item.messages.takeLast(200)
    val client = remember(store.client, item.account) { store.client.forAccount(item.account) }
    LaunchedEffect(item.token, item.language, item.messages, item.translationRound) {
        if (item.language != null) store.windows.translateMissing(item)
    }
    var selected by remember(item.token, item.topic?.id) { mutableStateOf<Long?>(null) }
    var confirm by remember(item.token) { mutableStateOf<Pair<Long, Boolean>?>(null) }
    var gallery by remember(item.token) { mutableStateOf<TGViewerRequest?>(null) }
    val clipboard = LocalClipboardManager.current
    var last by remember(item.token, item.topic?.id) { mutableLongStateOf(0L) }
    LaunchedEffect(item.token, item.topic?.id, messages.lastOrNull()?.id) {
        val id = messages.lastOrNull()?.id ?: return@LaunchedEffect
        val wasAtEnd = list.layoutInfo.visibleItemsInfo.lastOrNull()?.index?.let { it >= messages.lastIndex - 2 } ?: true
        if (last == 0L || messages.last().out || wasAtEnd) list.scrollToItem(messages.lastIndex)
        last = id
    }
    LazyColumn(Modifier.fillMaxSize(), state = list, contentPadding = PaddingValues(6.dp)) {
        if (messages.isEmpty()) item { Text(store.t("No hay mensajes en este chat."), style = theme.small(0.9f, theme.muted)) }
        itemsIndexed(messages, key = { _, msg -> msg.id }) { index, msg ->
            val bubble = (theme.chatColors != null || theme.bubblePaint(msg.out) != null) && theme.bubbles && !msg.service
            val group = if (bubble && theme.tails) TGBubbleGroup.of(
                index > 0 && tgJoinMessages(messages[index - 1], msg, item.chat.isSelf),
                index < messages.lastIndex && tgJoinMessages(msg, messages[index + 1], item.chat.isSelf)) else TGBubbleGroup.Alone
            val shape = theme.chatShape(msg.out, modern, group, bare = msg.round || msg.kind == "round" || msg.kind == "sticker")
            val ink = if (msg.service) null else theme.bubbleInk(msg.out, bubble)
            val metadata = theme.metadataInk(msg.out)
            val accent = if (msg.out) theme.chatColors?.outbox else theme.chatColors?.accent
            val fill = if (msg.out) theme.bubbleOut ?: theme.strong else theme.bubbleIn ?: theme.panel
            Column(Modifier.fillMaxWidth().then(if (bubble) Modifier.padding(vertical = 2.dp)
                .clip(shape).tgChatBubble(theme, msg.out, fill).tgTailInset(shape) else Modifier)
                .clickable(enabled = !msg.service, role = Role.Button) { selected = msg.id }.padding(5.dp)) {
                if (!msg.service) Text(listOf(msg.sender, msg.attribution, msg.effectEmoji, msg.time).filter(String::isNotBlank).joinToString(" · "),
                    style = theme.small(0.8f, metadata ?: accent ?: ink ?: theme.muted, brush = theme.metadataBrush(msg.out)))
                if (msg.replyQuote.isNotBlank()) Text("↩ " + msg.replyQuote, maxLines = 2,
                    overflow = TextOverflow.Ellipsis, style = theme.small(0.85f, ink ?: theme.secondary))
                val caption: @Composable () -> Unit = {
                    if (msg.body.isNotBlank()) {
                        val translation = item.translations[msg.id]?.takeIf { item.language != null && it.text.isNotBlank() }
                        var original by remember(item.language, item.translationRound, msg.body) { mutableStateOf(false) }
                        val shown = translation?.takeUnless { original }
                        TGRichText(theme, shown?.text ?: msg.body, shown?.formats ?: msg.formats,
                            theme.style(TGTextStyle.BODY, color = ink ?: theme.text, brush = theme.messageBrush(msg.out)), linkColor = accent ?: ink,
                            store = store, client = client, emoji = if (shown == null) msg.emoji else emptyList())
                        if (translation != null) Text(store.t(if (original) "Translation" else "Show original"), style = theme.small(0.8f, metadata ?: ink ?: theme.muted, brush = theme.metadataBrush(msg.out)),
                            modifier = Modifier.clickable(role = Role.Button) { original = !original })
                    }
                }
                if (msg.captionAbove) caption()
                if (msg.kind == "sticker" && msg.stickerId != null && store.state.value.inlineMedia) {
                    TGStickerImage(store, msg.stickerId, "", 120.dp, client = client, label = store.t("Stickers"))
                } else if (msg.visual && msg.viewable) {
                    val thumb = client.resource("/media", mapOf("peer" to item.peer.toString(),
                        "id" to msg.id.toString(), "thumb" to "1"))
                    val picture by key(thumb) { produceState<ImageBitmap?>(null, thumb) { if (store.state.value.inlineMedia) value = fetchImage(thumb) } }
                    Box(Modifier.fillMaxWidth().heightIn(min = 32.dp, max = 120.dp).clickable(role = Role.Button) {
                        gallery = TGViewerRequest(item.peer, item.chat.name, msg, { messages })
                    }) {
                        picture?.let { Image(it, store.t("Foto"), contentScale = ContentScale.Fit, modifier = Modifier.fillMaxWidth()) }
                            ?: Text(store.t(if (msg.kind == "video") "Vídeo" else "Foto"), style = theme.small(0.9f, theme.muted))
                    }
                }
                if (!msg.captionAbove) caption()
                if (!msg.visual && msg.fileBox && !msg.protected && !item.chat.protected) ProfileButton(store, "Open", modern) {
                    store.launch { store.downloads.start(item.peer, msg, "file", panel = false) }
                }
                // Phase 3w: «Join call» under a conference invitation, as in the chat (calls are the active account's).
                if (msg.kind == "conference" && item.account == store.state.value.account) TGConferenceButton(store, item.peer, msg.id, modern)
                if (msg.reactions.isNotEmpty()) {
                    val style = theme.small(0.8f, accent ?: ink ?: theme.strong)
                    Row(Modifier.horizontalScroll(rememberScrollState()), verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                        msg.reactions.forEachIndexed { index, reaction ->
                            if (index > 0) Text("·", style = style)
                            TGReactionEmoji(store, reaction.value, style, 16.dp, client)
                            Text(reaction.count.toString(), style = style)
                        }
                    }
                }
            }
        }
    }
    gallery?.let { TGViewer(store, it, modern) { gallery = null } }
    selected?.let { id -> messages.firstOrNull { it.id == id } }?.let { msg ->
        val close = { selected = null }
        val choices = buildList {
            if (item.composes) add(TGChoice(store.t("Responder")) {
                val current = store.windows.liveWindow(item)
                if (current != null && current.composes && current.messages.any { it.id == msg.id }) store.windows.reply(item.peer, msg.id)
            })
            if (!msg.protected && !item.chat.protected) add(TGChoice(store.t("Copiar")) {
                val current = store.windows.liveWindow(item)
                val latest = current?.messages?.firstOrNull { it.id == msg.id }
                if (latest != null && !latest.protected && current?.chat?.protected == false) clipboard.setText(AnnotatedString(latest.body))
            })
            for (emoji in listOf("👍", "❤", "😂", "😮", "😢", "🔥", "👏", "🎉")) add(TGChoice(emoji) {
                store.launch { store.windows.react(item, msg.id, emoji) }
            })
            if (item.chat.deletesForMe()) add(TGChoice(store.t("Delete for me"), true) { confirm = msg.id to false })
            if (item.chat.deletesForEveryone(msg)) add(TGChoice(store.t("Eliminar para todos"), true) { confirm = msg.id to true })
        }
        WindowChoices(store, modern, "Mensaje", choices, close)
    }
    confirm?.let { (id, everyone) ->
        TGSettingQuestion(store, modern, store.t(if (everyone) "Eliminar para todos" else "Delete for me") + "?", true,
            action = { store.windows.delete(item, id, everyone) }, onGone = { confirm = null })
    }
}


@Composable
private fun WindowChoices(store: TGStore, modern: Boolean, title: String, choices: List<TGChoice>, close: () -> Unit) {
    val theme = LocalTGTheme.current
    if (modern) AlertDialog(onDismissRequest = close, title = { Text(store.t(title)) }, containerColor = theme.panel,
        titleContentColor = theme.title, textContentColor = theme.text, text = {
        LazyColumn { items(choices) { option -> TextButton({ close(); option.action() }) { Text(option.text, color = theme.controlStrong) } } }
    }, confirmButton = { TextButton(close) { Text(store.t("Cerrar"), color = theme.controlStrong) } })
    else TGChoices(store.t(title), close, choices + TGChoice(store.t("Cancelar")) {})
}
