// 4.0 phase 2b: the open chat on Android. The pieces both designs share (opening and closing the
// conversation, earlier pages, swipe to reply, what a message allows) and «Clásico»'s screen, drawn
// as app.js's chatView: «< Name» bar, the web's messages (`.msg`: who and time, «» forwarded», the
// reply quote, the text, reactions, «edited ✓✓»), the message's sheet and the composer «+ … >».
// «Moderno» draws its own screen with the same pieces (TGModernChatView.kt).
package org.tgas.nativeui

import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.onClick
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Animatable
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.DisposableEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.text
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.launch
import kotlin.math.abs
import kotlin.math.roundToInt

// ---- shared by both designs

/** Whether this chat screen is the newest on the stack: only that one holds the conversation. */
internal val LocalTGChatActive = compositionLocalOf { true }

/**
 * The conversation of [peer] while this screen shows it: opened here, closed when the screen goes
 * (its text stays as the draft). A chat opened over another one (from a profile, a group in common)
 * takes the conversation; the one under it keeps what it showed and opens again when that one has gone.
 * Null until the conversation is this chat's.
 */
@Composable
internal fun rememberConversation(store: TGStore, peer: Long, topic: TGForumTopic? = null): TGConversationState? {
    val state by store.conversation.state.collectAsState()
    val active = LocalTGChatActive.current
    val thread = topic?.id
    LaunchedEffect(peer, thread, state.peer, state.topic?.id, active) {
        // A group the core answered «forum» for: its screen shows its topics instead (phase 3e).
        if (topic == null && peer in store.forums.state.value.known) return@LaunchedEffect
        if (active && (state.peer != peer || state.topic?.id != thread || state.discussion != null)) store.conversation.open(peer, topic)
    }
    DisposableEffect(peer, thread) {
        onDispose {
            val now = store.conversation.state.value
            if (now.peer == peer && now.topic?.id == thread && now.discussion == null) store.conversation.close()
        }
    }
    val mine = state.takeIf { it.peer == peer && it.topic?.id == thread && it.discussion == null }
    val shown = remember(peer, thread) { mutableStateOf<TGConversationState?>(null) }
    SideEffect { if (mine != null) shown.value = mine }
    return mine ?: shown.value.takeIf { !active }
}

/** Phase 3j: the same for the comments of the channel [source]'s [post] (its discussion group's messages). */
@Composable
internal fun rememberComments(store: TGStore, source: Long, post: Long, channel: String): TGConversationState? {
    val state by store.conversation.state.collectAsState()
    val active = LocalTGChatActive.current
    fun TGConversationState.ours() = discussion?.source == source && discussion.post == post
    LaunchedEffect(source, post, state.discussion, active) {
        if (active && !state.ours()) store.conversation.openComments(source, post, channel)
    }
    DisposableEffect(source, post) {
        onDispose { if (store.conversation.state.value.ours()) store.conversation.close() }
    }
    val mine = state.takeIf { it.ours() }
    val shown = remember(source, post) { mutableStateOf<TGConversationState?>(null) }
    SideEffect { if (mine != null) shown.value = mine }
    return mine ?: shown.value.takeIf { !active }
}

/** One line of the conversation, newest first (the list is drawn upside down, from the composer up). */
internal sealed interface TGChatLine {
    val key: String
    data class Message(val message: TGMessage) : TGChatLine { override val key = "m" + message.id }
    data class Pending(val pending: TGPending) : TGChatLine { override val key = "p" + pending.key }
}

internal fun TGConversationState.lines(): List<TGChatLine> =
    pending.reversed().map { TGChatLine.Pending(it) } + messages.asReversed().map { TGChatLine.Message(it) }

/** Asks for the page before when the oldest messages come into view. */
@Composable
internal fun TGLoadOlder(store: TGStore, list: LazyListState, count: Int) {
    LaunchedEffect(list, count) {
        snapshotFlow { list.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0 }
            .distinctUntilChanged()
            .collect { last -> if (count > 0 && last >= count - 6) store.conversation.older() }
    }
}

/** New messages (and mine) bring the list down to them when it was already at the bottom. */
@Composable
internal fun TGFollowNewest(list: LazyListState, newest: String?) {
    LaunchedEffect(newest) {
        if (newest != null && list.firstVisibleItemIndex <= 2) list.animateScrollToItem(0)
    }
}

/**
 * Brings the message the conversation asks for into view (`focus`), towards the middle of the list, and
 * says which one is lit for a moment; with none asked for (back at the newest messages), the bottom.
 */
@Composable
internal fun rememberLitMessage(list: LazyListState, conversation: TGConversationState?, lines: List<TGChatLine>): Long? {
    var lit by remember { mutableStateOf<Long?>(null) }
    val rows by rememberUpdatedState(lines)
    val focus by rememberUpdatedState(conversation?.focus)
    val revision = conversation?.focusRevision ?: 0
    LaunchedEffect(conversation?.peer, revision) {
        if (revision == 0) return@LaunchedEffect
        val id = focus
        if (id == null) {
            runCatching { list.scrollToItem(0) }
            return@LaunchedEffect
        }
        // Once the rows are there: the messages around it may have just replaced the list.
        delay(120)
        val index = rows.indexOfFirst { it.key == "m$id" }
        if (index >= 0) runCatching { list.animateScrollToItem(index, -(list.layoutInfo.viewportSize.height * 2 / 5)) }
        lit = id
        delay(1500)
        if (lit == id) lit = null
    }
    return lit
}

/** Opens a link of a message in what the system has for it; nothing when nothing can. */
@Composable
internal fun rememberLinkOpener(): (String) -> Unit {
    val handler = LocalUriHandler.current
    return { link -> runCatching { handler.openUri(link) } }
}

/** A message slides towards its start to be answered (as app.js: 60 dp, a tap when it is enough). */
internal fun Modifier.tgSwipeToReply(enabled: Boolean, rtl: Boolean, onReply: () -> Unit): Modifier = this.then(
    if (!enabled) Modifier else Modifier.composedSwipe(rtl, onReply)
)

private fun Modifier.composedSwipe(rtl: Boolean, onReply: () -> Unit): Modifier = composed {
    val shift = remember { Animatable(0f) }
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    val limit = with(LocalDensity.current) { 90.dp.toPx() }
    val enough = with(LocalDensity.current) { 60.dp.toPx() }
    val direction = if (rtl) 1f else -1f
    var ready by remember { mutableStateOf(false) }
    this
        .offset { IntOffset((shift.value * direction).roundToInt(), 0) }
        .pointerInput(rtl) {
            detectHorizontalDragGestures(
                onDragEnd = {
                    if (ready) onReply()
                    ready = false
                    scope.launch { shift.animateTo(0f) }
                },
                onDragCancel = {
                    ready = false
                    scope.launch { shift.animateTo(0f) }
                },
            ) { change, amount ->
                val next = (shift.value + amount * direction).coerceIn(0f, limit)
                if (next > 0f || shift.value > 0f) change.consume()
                scope.launch { shift.snapTo(next) }
                val now = next > enough
                if (now && !ready) haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                ready = now
            }
        }
}

/** «Eliminar para todos» where Telegram allows it (app.js deleteChoices). */
internal fun TGChat.deletesForEveryone(message: TGMessage): Boolean =
    kind == "user" || kind == "bot" || kind == "secret" || (kind in setOf("group", "channel") && (message.out || deleteReceived))

/** «Delete for me» where there is a copy of one's own (not in channels). */
internal fun TGChat.deletesForMe(): Boolean = deleteLocal && kind != "channel"

/** Who wrote [this]: «Tú» for mine, the sender, or the chat's name in a private chat. */
internal fun TGMessage.who(store: TGStore, chat: TGChat): String =
    if (out) store.t("Tú") else sender.ifEmpty { chat.name }

/** What a reply quote says about [message]: its text on one line, or its media. */
internal fun TGMessage.quote(): String =
    body.replace(Regex("\\s+"), " ").ifEmpty { kind?.let { "[$it]" } ?: "" }

// ---- «Clásico»

/** The open chat as the web draws it. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun TGChatScreen(store: TGStore, chats: TGChatsState, seed: TGChat, open: (TGRoute) -> Unit, close: () -> Unit,
                          topic: TGForumTopic? = null, comments: Long? = null) {
    // Phase 3j: a post's «Comments» and a bot's profile answer open over this screen.
    val channel = chats.chat(seed.id) ?: seed
    val routes = remember(channel, open) {
        TGChatRoutes(comments = { open(TGRoute.Comments(channel, it.id)) }, profile = { open(TGRoute.Profile(it)) })
    }
    CompositionLocalProvider(LocalTGChatRoutes provides routes) {
        TGChatAudioProvider(store) {
            TGTranslationProvider(store) { TGChatScreenBody(store, chats, seed, open, close, topic, comments) }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGChatScreenBody(store: TGStore, chats: TGChatsState, seed: TGChat, open: (TGRoute) -> Unit, close: () -> Unit,
                             topic: TGForumTopic?, comments: Long?) {
    val theme = LocalTGTheme.current
    val audio = LocalTGChatAudio.current
    val channel = chats.chat(seed.id) ?: seed
    val conversation = if (comments != null) rememberComments(store, channel.id, comments, channel.name)
        else rememberConversation(store, channel.id, topic)
    // In a post's comments the messages are its discussion group's (their pictures and polls are there).
    val group = conversation?.peer
    val chat = if (comments == null) channel
        else remember(group, channel.name) { TGChat(id = group ?: channel.id, name = channel.name, kind = "group") }
    // In a topic: its name (as the core last said it) over the group's.
    val shownTopic = conversation?.topic ?: topic
    val shell by store.state.collectAsState()
    val typing = chats.typing(chat.id)
    var menu by remember { mutableStateOf<TGMessage?>(null) }
    var viewer by remember { mutableStateOf<TGViewerRequest?>(null) }
    // Phase 3c: the selection's «Actions», the pinned messages' list and the question before deleting several.
    var acting by remember { mutableStateOf(false) }
    var pinnedList by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf<Boolean?>(null) }
    var chatMenu by remember { mutableStateOf(false) }
    // Phase 3j: «Clear history», «Leave» or «Delete chat» asked for in the chat's menu.
    var ending by remember { mutableStateOf<TGEnding?>(null) }
    val list = rememberLazyListState()
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    val clipboard = LocalClipboardManager.current
    // Phase 3l: the chat's own background (or the interface's picture).
    Box(Modifier.fillMaxSize()) { TGChatBackdropView(store, chat.id) }
    Column(Modifier.fillMaxSize().imePadding()) {
        TGBar {
            TGSymbolButton("<", store.t("Volver"), close)
            if (comments != null) {
                // A post's comments: «Comments» over the channel's name (app.js drawHeaderStatus).
                TGBarTitle(store.t("Comments"), sub = channel.name,
                    modifier = Modifier.clickable(role = Role.Button, onClickLabel = store.t("Profile")) { open(TGRoute.Profile(channel, fromChat = true)) },
                    leading = { TGChatAvatar(store, channel, theme.emDp(2.1f)) })
            } else if (shownTopic != null) {
                TGBarTitle(shownTopic.title, sub = chat.name,
                    modifier = Modifier.clickable(role = Role.Button, onClickLabel = store.t("Profile")) { open(TGRoute.Profile(chat, fromChat = true)) },
                    leading = { TGTopicIcon(shownTopic, theme.emDp(2.1f), square = true) })
            } else TGBarTitle(if (chat.isSelf) store.t("Saved Messages") else chat.name, sub = when {
                typing -> store.t("Typing…")
                !conversation?.status.isNullOrEmpty() -> conversation!!.status
                chat.online -> store.t("Online")
                else -> null
            }, subColor = if (typing) theme.strong else null,
                modifier = Modifier.clickable(role = Role.Button, onClickLabel = store.t("Profile")) { open(TGRoute.Profile(chat, fromChat = true)) },
                leading = { TGChatAvatar(store, chat, theme.emDp(2.1f)) })
            if (comments == null && shownTopic == null) TGWindowHeaderButton(store, chat, modern = false)
            // Phase 3k: a secret chat's key and timer (app.js chatView's 🔒).
            if (chat.kind == "secret" && comments == null) {
                TGSymbolButton("🔒", store.t("Clave de cifrado y autodestrucción"), { scope.launch { store.secrets.show(chat) } })
            }
            // Phase 3i: the chat's menu (app.js conversationMenu): «Buscar en el chat» and what this screen has.
            TGSymbolButton("⋯", store.t("More options"), { chatMenu = true })
        }
        // `.pinned`: «📌 Pinned messages (2): the latest one»; a tap goes to it, or lists them when there are several.
        conversation?.pinned?.firstOrNull()?.let { latest ->
            val count = conversation.pinned.size
            Text(buildAnnotatedString {
                withStyle(SpanStyle(color = theme.muted)) {
                    append("📌 " + store.t("Pinned messages") + (if (count > 1) " ($count)" else "") + ": ")
                }
                append(latest.quote().take(120))
            }, style = theme.small(0.9f, theme.text), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis,
                modifier = Modifier.fillMaxWidth().background(theme.bar).tgSeparator(theme, "solid", color = theme.line)
                    .clickable(role = Role.Button, onClickLabel = store.t("Go to message")) {
                        if (count > 1) pinnedList = true else scope.launch { store.conversation.jump(latest.id) }
                    }
                    .padding(horizontal = theme.emDp(0.7f), vertical = theme.emDp(0.45f)))
        }
        // `.selection-bar`: how many, «Select all», «Actions» and «x».
        conversation?.selection?.let { chosen ->
            FlowRow(Modifier.fillMaxWidth().background(theme.bar).tgSeparator(theme, "solid", color = theme.line)
                .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.4f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                Text(store.t("Selected") + ": " + chosen.size, style = theme.small(0.9f, theme.text),
                    modifier = Modifier.align(Alignment.CenterVertically))
                TGButton(store.t("Select all"), { store.conversation.selectAll() })
                TGButton(store.t("Actions"), { acting = true }, primary = true)
                TGSymbolButton("x", store.t("Cancelar"), { store.conversation.clearSelection() })
            }
        }
        Box(Modifier.weight(1f).fillMaxWidth()) {
            val lines = conversation?.lines().orEmpty()
            val lit = rememberLitMessage(list, conversation, lines)
            when {
                conversation == null || (conversation.loading && conversation.messages.isEmpty()) ->
                    TGEmpty(store.t("Cargando..."), busy = true)
                lines.isEmpty() -> TGEmpty(store.t("No hay mensajes en este chat."))
                else -> {
                    TGLoadOlder(store, list, lines.size)
                    TGFollowNewest(list, lines.firstOrNull()?.key)
                    LazyColumn(Modifier.fillMaxSize(), state = list, reverseLayout = true,
                        contentPadding = androidx.compose.foundation.layout.PaddingValues(theme.emDp(0.5f)),
                        verticalArrangement = Arrangement.spacedBy(theme.emDp(0.45f))) {
                        items(lines, key = { it.key }) { line ->
                            when (line) {
                                is TGChatLine.Message -> {
                                    val message = line.message
                                    val chosen = conversation.selection
                                    val row = Modifier.animateItem().background(
                                        if (lit == message.id || chosen?.contains(message.id) == true) theme.selected else Color.Transparent)
                                    if (chosen != null) {
                                        // While choosing: «☐ » / «☑ » before each message, and a tap chooses it.
                                        val picked = message.id in chosen
                                        Box(row) {
                                            Row {
                                                if (!message.service) {
                                                    Text(if (picked) "☑ " else "☐ ",
                                                        style = theme.small(1.1f, if (picked) theme.strong else theme.muted))
                                                }
                                                TGChatMessageView(store, chat, message, conversation.message(message.replyTo), shell.rtl,
                                                    menu = {}, reply = {}, quickReact = {}, react = {}, view = {})
                                            }
                                            Box(Modifier.matchParentSize().semantics { selected = picked }.clickable(role = Role.Checkbox) {
                                                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                                store.conversation.toggleSelected(message.id)
                                            })
                                        }
                                    } else {
                                        TGChatMessageView(store, chat, message, conversation.message(message.replyTo), shell.rtl,
                                            menu = { menu = message },
                                            reply = { store.conversation.reply(message.id) },
                                            quickReact = { conversation.reactionChoices.firstOrNull()?.let { value ->
                                                scope.launch { store.conversation.react(message.id, value) } } },
                                            react = { value -> scope.launch { store.conversation.react(message.id, value) } },
                                            view = {
                                                val pack = message.packTool()
                                                if (pack != null) store.conversation.showTool(pack) else {
                                                    audio.stop()
                                                    viewer = tgChatViewer(store, chat, message)
                                                }
                                            },
                                            jump = { message.replyTo?.let { id -> scope.launch { store.conversation.jump(id) } } },
                                            modifier = row)
                                    }
                                }
                                is TGChatLine.Pending -> TGPendingView(store, line.pending, { work -> scope.launch { work() } },
                                    Modifier.animateItem())
                            }
                        }
                        if (conversation.loadingOlder) item(key = "older") {
                            Box(Modifier.fillMaxWidth().padding(theme.emDp(0.5f)), contentAlignment = Alignment.Center) { TGSpinner() }
                        }
                    }
                    // After going to an old message: back to the newest ones (`.down`).
                    if (conversation.detached) {
                        Box(Modifier.align(Alignment.BottomEnd).padding(theme.emDp(0.6f)).background(theme.bar)) {
                            TGButton("v", { scope.launch { store.conversation.latest() } }, label = store.t("Bajar"))
                        }
                    }
                }
            }
        }
        if (conversation != null) {
            if (conversation.canWrite) TGChatComposer(store, chat, conversation)
            else Text(store.t(if (conversation.topicGone) "This topic is no longer available." else "No puedes enviar mensajes a este tema"),
                style = theme.small(0.9f, theme.muted),
                modifier = Modifier.fillMaxWidth().background(theme.bar).tgTopLine(theme.line)
                    .padding(horizontal = theme.emDp(0.8f), vertical = theme.emDp(0.8f)))
        }
    }
    menu?.let { message ->
        TGMessageSheet(store, chat, message, conversation, run = { work -> scope.launch { work() } }, onDismiss = { menu = null })
    }
    viewer?.let { request ->
        TGViewer(store, request, modern = false, jumpInChat = { id ->
            val revision = shell.revision
            store.launch { jumpFromGallery(store, revision, request.peer, channel.id, topic?.id, comments, id) }
        }) { viewer = null }
    }
    // Phase 3f: an article read whole.
    conversation?.reading?.let { reading -> TGArticleSheet(store, chat.id, reading, modern = false) { store.conversation.read(null) } }
    // Phase 3g: what the message's menu or the outbox raised.
    TGMessageTools(store, conversation, modern = false) { work -> scope.launch { work() } }
    // «Selected: n»: the tools for the chosen messages (app.js selectionMenu).
    if (acting && conversation != null) {
        val chosen = conversation.selected
        TGChoices(store.t("Selected") + ": " + chosen.size, { acting = false }, buildList {
            add(TGChoice(store.t("Select all")) { store.conversation.selectAll() })
            add(TGChoice(store.t("Copy text")) {
                clipboard.setText(AnnotatedString(store.conversation.transcript(chosen, chat)))
                store.showToast(store.t("Copiado."))
                store.conversation.clearSelection()
            })
            if (chat.forwards(chosen)) {
                add(TGChoice(store.t("Forward message")) {
                    store.sharing.show(TGShareRequest.Messages(chat.id, chosen.map { it.id }))
                    store.conversation.clearSelection()
                })
                add(TGChoice(store.t("Save to Saved Messages")) {
                    scope.launch { if (store.conversation.saveToSaved(chosen.map { it.id })) store.conversation.clearSelection() }
                })
            }
            if (chat.deletesForMe()) add(TGChoice(store.t("Delete for me"), danger = true) { deleting = false })
            if (chosen.all { chat.deletesForEveryone(it) }) add(TGChoice(store.t("Delete for everyone"), danger = true) { deleting = true })
            add(TGChoice(store.t("Cancelar")) {})
        })
    }
    if (chatMenu) {
        val title = if (comments != null) store.t("Comments") else shownTopic?.title ?: if (chat.isSelf) store.t("Saved Messages") else chat.name
        // The chat itself (not a topic nor a post's comments) can also be cleared, left or deleted.
        val whole = comments == null && shownTopic == null
        TGChoices(title, { chatMenu = false }, listOfNotNull(
            TGChoice(store.t("Buscar en el chat")) { store.conversation.showTool(TGMessageTool.Search()) },
            TGChoice(store.t("Profile")) { open(TGRoute.Profile(channel, fromChat = true)) },
            TGChoice(store.t("Pinned messages")) { pinnedList = true }.takeIf { !conversation?.pinned.isNullOrEmpty() },
            TGChoice(store.t("Debate vinculado")) {
                scope.launch { store.chats.linkedDiscussion(chat)?.let { open(TGRoute.Chat(it)) } }
            }.takeIf { whole && chat.hasLink },
        ) + (if (whole) store.chatTools(chat, inChat = true) { open(TGRoute.Chat(it)) }.map { tool -> TGChoice(tool.title(modern = false)) { store.launch(tool.work) } }
            else emptyList())
            + (if (whole) store.endings(chat).map { (label, asked) -> TGChoice(store.t(label), danger = true) { ending = asked } } else emptyList())
            + TGChoice(store.t("Cancelar")) {})
    }
    ending?.let { asked ->
        TGEndingQuestion(store, asked, modern = false, scope = scope, onDismiss = { ending = null }) { if (!it.clear) close() }
    }
    if (pinnedList && conversation != null) {
        TGChoices(store.t("Pinned messages"), { pinnedList = false }, conversation.pinned.map { message ->
            TGChoice(message.quote().take(90).ifEmpty { "…" }) { scope.launch { store.conversation.jump(message.id) } }
        } + TGChoice(store.t("Cancelar")) {})
    }
    deleting?.let { everyone ->
        TGChoices(store.t(if (everyone) "Delete this message for everyone?" else "Delete this message for you?") +
            " (" + (conversation?.selection?.size ?: 0) + ")", { deleting = null }, listOf(
            TGChoice(store.t("Confirm"), danger = true) { scope.launch { store.conversation.deleteSelected(everyone) } },
            TGChoice(store.t("Cancelar")) {},
        ))
    }
}

/** The viewer over a chat: its pictures and videos from [message]; older pages load as it reaches them. */
internal fun tgChatViewer(store: TGStore, chat: TGChat, message: TGMessage): TGViewerRequest =
    TGViewerRequest(chat.id, if (chat.isSelf) store.t("Saved Messages") else chat.name, message,
        items = { store.conversation.state.value.messages },
        more = {
            store.conversation.older()
            !store.conversation.state.value.reachedStart
        })

/** Phase 3h: a sticker opens its whole pack instead of the viewer (app.js mediaNode), and its menu offers «View pack». */
internal fun TGMessage.packTool(): TGMessageTool.Pack? =
    stickerId?.takeIf { kind == "sticker" }?.let { TGMessageTool.Pack(it, custom = false) }

/** A file, song or voice message under its bubble (the web's fileNode). */
internal val TGMessage.fileBox: Boolean get() = !visual && !service && (kind == "file" || kind == "audio")

/** «Voice message · 0:12», «Performer – Title» or «name · 48 KB». */
internal fun TGMessage.fileLabel(store: TGStore): String = when {
    voice -> store.t("Voice message") + (duration?.let { " · %d:%02d".format(it / 60, it % 60) } ?: "")
    kind == "audio" && (title != null || performer != null) -> listOfNotNull(performer, title).joinToString(" – ")
    else -> (filename ?: store.t("File")) + (size?.let { " · " + TGDownload.size(it) } ?: "")
}

/** `.file`: what it is and [Open] [Save] [Share]; the core fetches it once through the downloads. */
@OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
@Composable
private fun TGFileBox(store: TGStore, peer: Long, message: TGMessage, ink: androidx.compose.ui.graphics.Color?) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    Column(
        Modifier.fillMaxWidth().padding(vertical = theme.emDp(0.2f))
            .border(1.dp, theme.line, theme.buttonShape).padding(theme.emDp(0.35f)),
    ) {
        if (message.kind == "audio") TGChatAudioControls(store, peer, message, ink ?: theme.text, modern = false)
        Text(message.fileLabel(store), style = theme.small(0.9f, ink ?: theme.text), maxLines = 2,
            overflow = TextOverflow.Ellipsis)
        androidx.compose.foundation.layout.FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
            listOf("Open" to "file", "Save" to "save", "Share" to "share").forEach { (key, action) ->
                TGButton(store.t(key), { scope.launch { store.downloads.start(peer, message, action) } })
            }
        }
    }
}

/** A message (`.msg`), as app.js's messageNode draws it. */
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun TGChatMessageView(
    store: TGStore, chat: TGChat, message: TGMessage, replied: TGMessage?, rtl: Boolean,
    menu: () -> Unit, reply: () -> Unit, quickReact: () -> Unit, react: (String) -> Unit, view: () -> Unit,
    modifier: Modifier = Modifier,
    /** Goes to the message this one answers. */
    jump: (() -> Unit)? = null,
) {
    val theme = LocalTGTheme.current
    val haptic = LocalHapticFeedback.current
    if (message.service) {
        Column(modifier.fillMaxWidth().padding(vertical = theme.emDp(0.2f)), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(message.text, style = theme.small(0.85f, theme.muted), textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
            // Phase 3s: a conference invitation (a service message from Telegram) can be joined from here.
            if (message.kind == "conference") TGConferenceButton(store, chat.id, message.id, modern = false)
        }
        return
    }
    val bubble = RoundedCornerShape(theme.bubbleRadius.dp)
    // The chosen bubble colour's ink for the text, who and time (app.js: --bubble-in-ink, --bubble-out-ink).
    val ink = theme.bubbleInk(message.out).takeIf { theme.bubbles }
    Box(modifier.fillMaxWidth(), contentAlignment = if (theme.bubbles && message.out) Alignment.CenterEnd else Alignment.CenterStart) {
        Column(
            Modifier
                .then(if (theme.bubbles) Modifier.fillMaxWidth(0.88f) else Modifier.fillMaxWidth())
                .tgSwipeToReply(true, rtl, reply)
                .then(if (theme.bubbles) Modifier.clip(bubble)
                    .background((if (message.out) theme.bubbleOut else theme.bubbleIn) ?: if (message.out) theme.selected else theme.panel)
                    .border(1.dp, theme.line, bubble) else Modifier)
                .drawBehind {
                    if (message.out && !theme.bubbles) drawLine(theme.line, Offset(1.dp.toPx(), 0f), Offset(1.dp.toPx(), size.height), strokeWidth = 2.dp.toPx())
                }
                .semantics(mergeDescendants = true) {
                    onClick(store.t("More options")) { menu(); true }
                    customActions = listOf(
                        CustomAccessibilityAction(store.t("Responder")) { reply(); true },
                        CustomAccessibilityAction(store.t("React")) { quickReact(); true },
                    )
                }
                .combinedClickable(
                    onClick = {},
                    onDoubleClick = quickReact,
                    onLongClick = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); menu() },
                    onLongClickLabel = store.t("More options"),
                )
                .padding(horizontal = theme.emDp(0.45f), vertical = theme.emDp(0.35f)),
            verticalArrangement = Arrangement.spacedBy(theme.emDp(0.15f)),
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f))) {
                Text(message.who(store, chat), style = theme.small(0.82f, ink ?: theme.strong, bold = true),
                    maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f, fill = false))
                // With «Burbujas» the time goes to the footer (app.css: .bubbles .header-clock).
                if (!theme.bubbles) Text(message.time, style = theme.small(0.82f, ink ?: theme.muted))
            }
            message.forwarded?.let { Text("» " + store.t("reenviado"), style = theme.small(0.8f, ink ?: theme.muted)) }
            if (message.replyTo != null) {
                Text(replied?.let { it.who(store, chat) + ": " + it.quote() } ?: "↩",
                    style = theme.small(0.82f, ink ?: theme.muted), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.fillMaxWidth()
                        .then(if (jump != null) Modifier.clickable(role = Role.Button, onClickLabel = store.t("Go to message"), onClick = jump) else Modifier)
                        .drawBehind {
                            drawLine(theme.line, Offset(0f, 0f), Offset(0f, size.height), strokeWidth = 2.dp.toPx())
                        }.padding(start = theme.emDp(0.4f)))
            }
            if (message.visual) {
                TGMediaPreview(store, chat.id, message, theme.emDp(if (message.kind == "sticker") 9f else 22f),
                    fill = theme.panel, ink = ink ?: theme.muted,
                    shape = RoundedCornerShape(if (theme.bubbles) maxOf(0, theme.bubbleRadius - 4).dp else 0.dp),
                    border = theme.line, modifier = Modifier.padding(vertical = theme.emDp(0.3f))
                        .then(if (message.viewable || message.packTool() != null) Modifier.combinedClickable(
                            onClick = view,
                            onLongClick = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); menu() },
                            onClickLabel = store.t(if (message.viewable) "Open" else "View pack"),
                        ) else Modifier))
            }
            if (message.fileBox) TGFileBox(store, chat.id, message, ink)
            // A poll is drawn instead of its text (app.js: !message.poll).
            val poll = message.poll
            if (poll != null) TGPollBox(store, chat.id, message, poll, modern = false, ink = ink, quiet = ink?.copy(alpha = 0.75f))
            else if (message.body.isNotEmpty()) TGMessageBody(store, message, theme.style(TGTextStyle.BODY, color = ink ?: theme.text),
                linkColor = ink ?: theme.strong, quiet = ink?.copy(alpha = 0.75f) ?: theme.muted)
            if (message.keyboard.isNotEmpty()) TGBotKeyboard(store, message, modern = false, ink = ink)
            if (message.kind == "article") TGArticleButton(store, message, modern = false, ink = ink)
            if (message.kind == "conference") TGConferenceButton(store, chat.id, message.id, modern = false, ink = ink)
            TGCommentsButton(store, message, modern = false, ink = ink)
            if (message.reactions.isNotEmpty()) TGReactionsRow(store, message.reactions, react)
            val said = listOfNotNull(store.t("editado").takeIf { message.edited }, message.time.takeIf { theme.bubbles })
            val footer = said + listOfNotNull((if (message.read) "✓✓" else "✓").takeIf { message.out })
            if (footer.isNotEmpty()) {
                // Phase 4b: TalkBack does not read the ticks as marks (the menu has the read time).
                Text(footer.joinToString(" "), style = theme.small(0.78f, ink ?: theme.muted), modifier = Modifier.align(Alignment.End)
                    .clearAndSetSemantics { if (said.isNotEmpty()) text = AnnotatedString(said.joinToString(" ")) })
            }
        }
    }
}

/** The reactions under a message: «👍 2», mine framed; a tap toggles it. Phase 3h: a custom emoji one shows its picture. */
@Composable
internal fun TGReactionsRow(store: TGStore, reactions: List<TGReaction>, react: (String) -> Unit) {
    val theme = LocalTGTheme.current
    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
        reactions.forEach { reaction ->
            val style = theme.small(0.85f, if (reaction.chosen) theme.strong else theme.text)
            Row(Modifier
                    .clip(theme.buttonShape)
                    .border(1.dp, if (reaction.chosen) theme.strong else theme.line, theme.buttonShape)
                    .clickable(role = Role.Button) { react(reaction.value) }
                    .padding(horizontal = theme.emDp(0.35f), vertical = theme.emDp(0.1f)),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
                TGReactionEmoji(store, reaction.value, style, theme.emDp(1.1f))
                Text(reaction.count.toString(), style = style)
            }
        }
    }
}

/** A message on its way: «◷ text», or «⚠ text» when it failed; when it was written and why it did not go,
 *  and once it is not going «Reintentar», «Editar» and «Eliminar» (app.js drawOutbox). */
@Composable
private fun TGPendingView(store: TGStore, pending: TGPending, run: (suspend () -> Unit) -> Unit, modifier: Modifier = Modifier) {
    val theme = LocalTGTheme.current
    Column(modifier.fillMaxWidth().padding(horizontal = theme.emDp(0.45f)), horizontalAlignment = Alignment.End,
        verticalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
        Text((if (pending.failed) "⚠ " else "◷ ") + (if (pending.files) "📎 " else "") + pending.text,
            style = theme.small(0.95f, if (pending.failed) theme.danger else theme.muted))
        Text(pending.note(store), style = theme.small(0.8f, if (pending.failed) theme.danger else theme.muted))
        if (pending.settled) {
            Row(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
                if (pending.failed) TGButton(store.t("Reintentar"), { run { store.conversation.retryPending(pending.key) } })
                if (!pending.files) TGButton(store.t("Editar"), { store.conversation.showTool(TGMessageTool.EditPending(pending)) })
                TGButton(store.t("Eliminar"), { run { store.conversation.removePending(pending.key) } }, danger = true)
            }
        }
    }
}

/** The message's sheet: reactions and its dates, then «> Responder», «> Copy text», «> Select text», the
 *  translation and Telegram AI, its file, «> Editar», its link, «> Reenviar», «> Save to Saved Messages»,
 *  «> Fijar», «> Denunciar mensaje», «> Select», «> Reactions» and the deletions (app.js messageMenu). */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGMessageSheet(
    store: TGStore, chat: TGChat, message: TGMessage, conversation: TGConversationState?,
    /** Runs what was chosen in the screen's own scope: this sheet's ends when it goes, and would stop it halfway. */
    run: (suspend () -> Unit) -> Unit,
    onDismiss: () -> Unit,
) {
    val theme = LocalTGTheme.current
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val scope = rememberCoroutineScope()
    val clipboard = LocalClipboardManager.current
    val openLink = rememberLinkOpener()
    val finish: (suspend () -> Unit) -> Unit = { work ->
        scope.launch { sheet.hide() }.invokeOnCompletion {
            onDismiss()
            run(work)
        }
    }
    val secret = chat.kind == "secret"
    // Phase 3g: when it was edited and read (mobile_controls.js showMessageDates).
    var dates by remember(message.id) { mutableStateOf(listOfNotNull(store.conversation.editedLine(message))) }
    LaunchedEffect(message.id) { store.conversation.readLine(message, chat)?.let { read -> dates = listOf(read) + dates } }
    TGSheet(onDismiss, sheet, null) {
        if (!message.service && conversation != null) {
            Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(bottom = theme.emDp(0.3f)),
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.2f))) {
                conversation.reactionChoices.forEach { value ->
                    val chosen = message.reactions.any { it.value == value && it.chosen }
                    TGButton(value, { finish { store.conversation.react(message.id, value) } },
                        modifier = if (chosen) Modifier.border(1.dp, theme.strong, theme.buttonShape) else Modifier)
                }
            }
        }
        Column(Modifier.weight(1f, fill = false).tgSheetCap(0.62f).verticalScroll(rememberScrollState())) {
            Text(message.quote().take(60).ifEmpty { store.t("Mensaje") }, style = theme.small(1f, theme.strong),
                modifier = Modifier.padding(theme.emDp(0.6f)))
            dates.forEach { line ->
                Text(line, style = theme.small(0.8f, theme.muted),
                    modifier = Modifier.padding(horizontal = theme.emDp(0.6f)).padding(bottom = theme.emDp(0.2f)))
            }
            if (!secret && message.editable) TGSheetItem(store.t("Editar")) { finish { store.conversation.startEditing(message.id) } }
            if (!message.service) TGSheetItem(store.t("Responder")) { finish { store.conversation.reply(message.id) } }
            if (message.body.isNotEmpty()) {
                TGSheetItem(store.t("Copy text")) {
                    finish {
                        clipboard.setText(AnnotatedString(message.body))
                        store.showToast(store.t("Copiado."))
                    }
                }
                TGSheetItem(store.t("Select text")) { finish { store.conversation.showTool(TGMessageTool.SelectText(message.body)) } }
            }
            message.packTool()?.let { pack -> TGSheetItem(store.t("View pack")) { finish { store.conversation.showTool(pack) } } }
            if (!secret && !message.service && message.body.isNotEmpty() && message.poll == null) {
                TGSheetItem(store.t("Translation")) { finish { store.conversation.showTool(TGMessageTool.Languages(message)) } }
                TGSheetItem(store.t("Summarize with Telegram AI")) { finish { store.conversation.summarize(message) } }
            }
            if (!secret && (message.voice || message.round)) {
                TGSheetItem(store.t("Transcribe audio")) { finish { store.conversation.transcribe(message) } }
            }
            if (message.kind != null && !message.service && message.poll == null) {
                listOf("Open" to "file", "Save" to "save", "Share" to "share").forEach { (label, action) ->
                    TGSheetItem(store.t(label)) { finish { store.downloads.start(chat.id, message, action) } }
                }
            }
            message.link?.let { link ->
                TGSheetItem(store.t("Open link")) { finish { openLink(link) } }
                TGSheetItem(store.t("Copy link")) {
                    finish {
                        clipboard.setText(AnnotatedString(link))
                        store.showToast(store.t("Copiado."))
                    }
                }
            }
            if (!message.service) {
                if (chat.forwards(listOf(message))) {
                    TGSheetItem(store.t("Reenviar")) { finish { store.sharing.show(TGShareRequest.Messages(chat.id, listOf(message.id))) } }
                    TGSheetItem(store.t("Save to Saved Messages")) { finish { store.conversation.saveToSaved(listOf(message.id)) } }
                }
                if (!secret) {
                    val pinned = conversation?.isPinned(message.id) == true
                    TGSheetItem(store.t(if (pinned) "Desfijar" else "Fijar")) { finish { store.conversation.pin(message.id, unpin = pinned) } }
                }
                if (!secret && !message.out) TGSheetItem(store.t("Denunciar mensaje")) { finish { store.conversation.report(message.id) } }
                TGSheetItem(store.t("Select")) { finish { store.conversation.toggleSelected(message.id) } }
                if (!secret) TGSheetItem(store.t("Reactions")) { finish { store.conversation.showReactions(message) } }
            }
            if (chat.deletesForMe()) TGSheetItem(store.t("Eliminar"), danger = true) {
                finish { store.conversation.delete(message.id, everyone = false) }
            }
            if (chat.deletesForEveryone(message)) TGSheetItem(store.t("Eliminar para todos"), danger = true) {
                finish { store.conversation.delete(message.id, everyone = true) }
            }
        }
        TGSheetItem(store.t("Cancelar")) { finish {} }
    }
}

/** The composer (`.composer`): what it answers or edits, then the field and «>». */
@Composable
private fun TGChatComposer(store: TGStore, chat: TGChat, conversation: TGConversationState) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var field by remember(conversation.peer, conversation.composerRevision) { mutableStateOf(conversation.composerField()) }
    val target = conversation.message(conversation.editing ?: conversation.replyTo)
    val focus = remember { FocusRequester() }
    // Answering or editing a message brings the keyboard, as the web's field takes the focus.
    LaunchedEffect(conversation.editing, conversation.replyTo) {
        if (conversation.editing != null || conversation.replyTo != null) runCatching { focus.requestFocus() }
    }
    TGComposerFocus(conversation, focus)
    // Phase 3d: «Adjuntar»'s sheet and the voice message's; phase 3f: the sheets that make a poll, a card,
    // an article or a checklist, and holding «Enviar».
    var attaching by remember { mutableStateOf(false) }
    var recording by remember { mutableStateOf(false) }
    var composing by remember { mutableStateOf<TGAttachKind?>(null) }
    var sending by remember { mutableStateOf<TGSendSheet?>(null) }
    val haptic = LocalHapticFeedback.current
    val attach = rememberAttach(store, { recording = true }) { composing = it }
    Column(Modifier.fillMaxWidth().tgTopLine(theme.line).padding(theme.emDp(0.4f)),
        verticalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
        if (conversation.editing == null) TGAttachmentsBar(store, conversation)
        AnimatedVisibility(target != null) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                val what = if (conversation.editing != null) store.t("Editando mensaje")
                    else store.t("Respondiendo a") + " " + target?.who(store, chat).orEmpty()
                Text(what + ": " + target?.quote().orEmpty(), style = theme.small(0.82f, theme.muted), maxLines = tgReadableLines(),
                    overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                TGSymbolButton("x", store.t("Cancelar"), {
                    if (conversation.editing != null) store.conversation.cancelEditing() else store.conversation.reply(null)
                })
            }
        }
        Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
            if (conversation.editing == null) {
                TGSymbolButton("+", store.t("Adjuntar"), { attaching = true }, enabled = conversation.attachmentRoom > 0)
                // Phase 3h: stickers and custom emoji (app.js stickerPicker, custom emoji first), where the cursor is.
                TGSymbolButton("☺", store.t("Custom emoji") + " / " + store.t("Stickers"), {
                    store.conversation.showTool(TGMessageTool.Stickers(custom = true, at = field.selection.min))
                })
            }
            TGComposerField(field, {
                field = it
                if (it.text != conversation.composerText) store.conversation.edited(it.text)
            }, store.t("Escribe un mensaje"), Modifier.weight(1f).focusRequester(focus),
                art = tgComposerArt(store, conversation, field))
            // Holding it: without sound, for later, the messages for later (app.js sendOptions).
            val ready = conversation.uploading == 0 &&
                (field.text.isNotBlank() || (conversation.editing == null && conversation.attachments.isNotEmpty()))
            if (field.text.isBlank() && conversation.editing == null && conversation.attachments.isEmpty()) {
                TGSymbolButton("🎙", store.t("Voice message"), { recording = true }, enabled = conversation.uploading == 0)
            } else TGButton(if (conversation.editing == null) ">" else "✓",
                { if (ready) scope.launch { store.conversation.submit() } }, Modifier.alpha(if (ready) 1f else 0.45f),
                primary = true, label = store.t(if (conversation.editing == null) "Enviar" else "Save"), longClickLabel = store.t("More options"),
                onLongClick = {
                    if (conversation.sendChoices(chat).isNotEmpty()) {
                        haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                        sending = TGSendSheet.OPTIONS
                    }
                })
        }
        // Phase 3i: the format bar, while words are chosen or the text has formatting; under the field, so
        // the system's own menu over the chosen words does not hide it.
        TGFormatBar(store, conversation, field, modern = false) { field = it }
    }
    if (attaching) {
        TGChoices(store.t("Adjuntar"), { attaching = false },
            TGAttachKind.offered(store, chat).map { kind -> TGChoice(kind.label(store)) { attach(kind) } } + TGChoice(store.t("Cancelar")) {})
    }
    if (recording) TGVoiceSheet(store, conversation, modern = false) { recording = false }
    composing?.let { kind -> TGComposeSheet(store, kind, modern = false) { composing = null } }
    TGSendSheets(store, chat, conversation, modern = false, sending) { sending = it }
}

/** The composer's text as it is replaced: the cursor after an emoji that went in (phase 3h), else at the end. */
internal fun TGConversationState.composerField(): TextFieldValue {
    val at = composerCaret?.takeIf { it.first == composerRevision }?.second?.coerceIn(0, composerText.length) ?: composerText.length
    return TextFieldValue(composerText, TextRange(at))
}

/** Phase 3h: the composer takes the focus (and the keyboard) when an emoji went in; not when it only comes back. */
@Composable
internal fun TGComposerFocus(conversation: TGConversationState, focus: FocusRequester) {
    val seen = remember { intArrayOf(conversation.composerFocus) }
    LaunchedEffect(conversation.composerFocus) {
        if (conversation.composerFocus != seen[0]) {
            seen[0] = conversation.composerFocus
            runCatching { focus.requestFocus() }
        }
    }
}

/** The composer's field: several lines, the panel colour, the text colour's line while focused. */
@Composable
internal fun TGComposerField(value: TextFieldValue, onValueChange: (TextFieldValue) -> Unit, placeholder: String, modifier: Modifier = Modifier,
                             art: TGComposerArt) {
    val theme = LocalTGTheme.current
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    BasicTextField(
        value = value,
        onValueChange = onValueChange,
        textStyle = theme.style(TGTextStyle.BODY),
        cursorBrush = SolidColor(theme.text),
        maxLines = art.lines,
        onTextLayout = art.layout,
        interactionSource = interaction,
        visualTransformation = art.transformation,
        keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
        modifier = modifier.semantics { contentDescription = placeholder },
        decorationBox = { inner ->
            Box(
                Modifier
                    .fillMaxWidth()
                    .heightIn(min = theme.presentation.buttonHeight.dp)
                    .clip(theme.buttonShape)
                    .background(theme.fill(theme.panel))
                    .border(1.dp, if (focused) theme.text else theme.line, theme.buttonShape)
                    .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.45f)),
                contentAlignment = Alignment.CenterStart,
            ) {
                if (value.text.isEmpty()) Text(placeholder, style = theme.style(TGTextStyle.BODY, color = theme.muted), maxLines = 1)
                art.content(inner)
            }
        },
    )
}
