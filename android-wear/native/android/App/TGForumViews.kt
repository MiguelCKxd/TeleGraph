// 4.0 phase 3e: a group with topics in both designs, as native/ios/App/TGForum.swift and forums.js.
// «Clásico»: «< Group», the search with «[ Crear tema ]» and a row for each topic («(#) Name — Tema
// cerrado · Oculto ⌖ [3] [⋯]»), with a sheet of choices; «Moderno»: a rounded search, «+» to create one
// and a context menu on each topic. A topic opens as a chat screen (TGChatView.kt, TGModernChatView.kt).
package org.tgas.nativeui

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.pulltorefresh.PullToRefreshDefaults
import androidx.compose.material3.pulltorefresh.rememberPullToRefreshState
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

// ---- shared by both designs

/** A topic's icon: «#» on its colour (Telegram's custom emoji icons are not drawn yet). */
@Composable
internal fun TGTopicIcon(store: TGStore, topic: TGForumTopic, size: Dp, square: Boolean = false) {
    val id = topic.iconEmoji
    if (!id.isNullOrEmpty() && id != "0") {
        TGStickerImage(store, id, "#", size)
        return
    }
    val colour = TGTheme.hex(String.format("%06x", (topic.iconColor ?: 0x6fb9f0) and 0xffffff))
    Box(Modifier.size(size).clip(if (square) RoundedCornerShape(0.dp) else CircleShape).background(colour).clearAndSetSemantics {},
        contentAlignment = Alignment.Center) {
        Text("#", color = Color.White, fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold,
            fontSize = (size.value * 0.55f).sp)
    }
}

/** «Tema cerrado · Oculto» in the language of the app. */
private fun TGForumTopic.status(store: TGStore): String = statusKeys.joinToString(" · ") { store.t(it) }

@Composable
internal fun TGTopicDraftLabel(store: TGStore, topic: TGForumTopic) {
    if (!topic.hasDraft) return
    val theme = LocalTGTheme.current
    val label = store.t("Draft") + if (topic.draft.isBlank()) "" else " · " + topic.draft
    Text(label, style = theme.small(0.86f, theme.danger), maxLines = 1, overflow = TextOverflow.Ellipsis)
}

@Composable
internal fun TGUnsupportedDraftNotice(store: TGStore) {
    val theme = LocalTGTheme.current
    Text(store.t("Unsupported draft. Changes stay on this device."), style = theme.small(0.86f, theme.secondary, brush = theme.secondaryBrush),
        modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp))
}

/** The icon of a choice of a topic's menu in «Moderno». */
private fun topicIcon(name: String): ImageVector = when (name) {
    "chat" -> TGModernIcons.Chat
    "edit" -> Icons.Filled.Edit
    "lock" -> Icons.Filled.Lock
    "unlock" -> TGModernIcons.LockOpen
    "show" -> TGModernIcons.Eye
    "hide" -> TGModernIcons.EyeOff
    "delete" -> Icons.Filled.Delete
    else -> TGModernIcons.Pin
}

/** The search of the topics, after a pause so each letter does not ask Telegram. */
@Composable
private fun TGTopicSearch(forums: TGForums, state: TGForumsState, search: String) {
    LaunchedEffect(search) {
        delay(250)
        if (state.peer != null && search != forums.state.value.query) forums.load(search)
    }
}

// ---- Clásico

/** `.topic-list`: «< Group», the search with «[ Crear tema ]», and a row for each topic. */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalFoundationApi::class)
@Composable
internal fun TGForumScreen(store: TGStore, chats: TGChatsState, seed: TGChat, open: (TGRoute) -> Unit, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val chat = chats.chat(seed.id) ?: seed
    val forums = store.forums
    val state by forums.state.collectAsState()
    val shell by store.state.collectAsState()
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    var search by remember { mutableStateOf("") }
    var menu by remember { mutableStateOf<TGForumTopic?>(null) }
    var prompt by remember { mutableStateOf<TGTopicPrompt?>(null) }
    var refreshing by remember { mutableStateOf(false) }
    val mine = state.peer == chat.id
    LaunchedEffect(chat.id) {
        forums.show(chat.id)
        if (chat.forumAsMessages && store.panel.value == null) store.openPanel("forum_timeline", chat.id)
    }
    TGTopicSearch(forums, state, search)
    val openTopic: (TGForumTopic) -> Unit = { open(TGRoute.Topic(chat, it)) }

    Box(Modifier.fillMaxSize()) {
        TGBackdrop(store)
        Column(Modifier.fillMaxSize()) {
            TGBar {
                TGSymbolButton("<", store.t("Volver"), close)
                TGBarTitle(chat.name,
                    modifier = Modifier.clickable(role = Role.Button, onClickLabel = store.t("Profile")) { open(TGRoute.Profile(chat)) },
                    leading = { TGChatAvatar(store, chat, theme.emDp(2.1f)) })
                TGSymbolButton("☷", store.t("Forum view"), { store.openPanel("forum_view", chat.id) })
                TGConnectionStatus(store, shell.connection) { scope.launch { store.chats.reconnect() } }
            }
            Row(
                Modifier.fillMaxWidth().tgPanel(theme).tgSeparator(theme, "solid", color = theme.line)
                    .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.5f)),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f)),
            ) {
                Box(Modifier.weight(1f)) {
                    TGInput(search, { search = it }, placeholder = store.t("Buscar temas"), action = ImeAction.Search,
                        trailing = if (mine && state.busy) { { TGSpinner(theme.strong) } } else null)
                }
                if (mine && state.canCreate) TGButton(store.t("Crear tema"), { prompt = TGTopicPrompt.Create })
            }
            val pull = rememberPullToRefreshState()
            PullToRefreshBox(
                isRefreshing = refreshing,
                onRefresh = { scope.launch { refreshing = true; forums.load(state.query); refreshing = false } },
                modifier = Modifier.fillMaxSize(),
                state = pull,
                indicator = {
                    PullToRefreshDefaults.Indicator(pull, refreshing, Modifier.align(Alignment.TopCenter),
                        containerColor = theme.panel, color = theme.strong)
                },
            ) {
                val rows = if (mine) state.topics else null
                LazyColumn(Modifier.fillMaxSize()) {
                    if (rows.isNullOrEmpty()) item("empty") {
                        Box(Modifier.fillMaxWidth().height(120.dp)) {
                            TGEmpty(if (rows == null) store.t("Cargando...") else state.failed ?: store.t("Sin resultados."),
                                busy = rows == null)
                        }
                    }
                    items(rows.orEmpty(), key = { it.id }) { topic ->
                        val interaction = remember { MutableInteractionSource() }
                        val pressed by interaction.collectIsPressedAsState()
                        val status = topic.status(store)
                        Row(
                            Modifier.fillMaxWidth().animateItem()
                                .background(if (pressed) theme.selected else Color.Transparent)
                                .tgSeparator(theme),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Row(
                                Modifier.weight(1f)
                                    .combinedClickable(interaction, indication = null, role = Role.Button,
                                        onLongClickLabel = store.t("More options"),
                                        onLongClick = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); menu = topic }) {
                                        openTopic(topic)
                                    }
                                    .padding(start = theme.emDp(0.7f), top = theme.emDp(0.6f), bottom = theme.emDp(0.6f)),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f)),
                            ) {
                                TGTopicIcon(store, topic, theme.emDp(1.9f), square = true)
                                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.1f))) {
                                    Text(topic.title, style = theme.style(TGTextStyle.BODY, color = theme.title, brush = theme.titleBrush).copy(fontWeight = theme.titleWeight),
                                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    TGTopicDraftLabel(store, topic)
                                    if (status.isNotEmpty()) {
                                        Text(status, style = theme.small(0.82f, theme.muted), maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    }
                                }
                                if (topic.pinned) {
                                    Text("⌖", style = theme.small(1f, theme.muted),
                                        modifier = Modifier.semantics { contentDescription = store.t("Fijar") })
                                }
                                if (topic.mentions > 0) {
                                    Text("@" + topic.mentions, style = theme.small(0.85f, theme.controlStrong, brush = theme.controlStrongBrush),
                                        modifier = Modifier.semantics { contentDescription = store.t("Unread mentions") + " · " + topic.mentions })
                                }
                                if (topic.pollVotes > 0) {
                                    Text("✓" + topic.pollVotes, style = theme.small(0.85f, theme.controlStrong, brush = theme.controlStrongBrush),
                                        modifier = Modifier.semantics { contentDescription = store.t("Unread poll votes") + " · " + topic.pollVotes })
                                }
                                if (topic.reactions > 0) {
                                    Text("♡" + topic.reactions, style = theme.small(0.85f, theme.controlStrong, brush = theme.controlStrongBrush))
                                }
                                if (topic.unread > 0) {
                                    Text(topic.unread.toString(), style = theme.small(0.85f, theme.background).copy(fontWeight = FontWeight.Bold),
                                        modifier = Modifier.background(theme.strong).padding(horizontal = theme.emDp(0.4f)))
                                }
                            }
                            Box(Modifier.padding(end = theme.emDp(0.3f))) {
                                TGSymbolButton("⋯", store.t("More options") + " · " + topic.title, { menu = topic })
                            }
                        }
                    }
                    if (mine && state.more) item("more") {
                        TGSheetItem(store.t("Cargar más")) { if (!state.busy) scope.launch { forums.loadMore() } }
                    }
                }
            }
        }
    }
    menu?.let { topic ->
        TGChoices(topic.title, { menu = null },
            forums.choices(topic, open = { openTopic(topic) }, ask = { prompt = it }).map { TGChoice(it.text, it.danger, it.action) } +
                TGChoice(store.t("Cancelar")) {})
    }
    prompt?.let { what ->
        androidx.compose.runtime.key(what) {
            TGTopicPromptSheet(store, what, modern = false, peer = chat.id, onGone = { prompt = null }, created = openTopic)
        }
    }
}

// ---- Moderno

/** The topics in «Moderno»: a rounded search, «+» to create one, the colour, name and state of each,
 *  the pin and what is unread, and a context menu for what each one allows. */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalFoundationApi::class)
@Composable
internal fun TGModernForumScreen(store: TGStore, chats: TGChatsState, seed: TGChat, open: (TGModernRoute) -> Unit, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val chat = chats.chat(seed.id) ?: seed
    val forums = store.forums
    val state by forums.state.collectAsState()
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    var search by remember { mutableStateOf("") }
    var menu by remember { mutableStateOf<Long?>(null) }
    var prompt by remember { mutableStateOf<TGTopicPrompt?>(null) }
    var refreshing by remember { mutableStateOf(false) }
    val mine = state.peer == chat.id
    LaunchedEffect(chat.id) {
        forums.show(chat.id)
        if (chat.forumAsMessages && store.panel.value == null) store.openPanel("forum_timeline", chat.id)
    }
    TGTopicSearch(forums, state, search)
    val focus = LocalFocusManager.current
    val openTopic: (TGForumTopic) -> Unit = {
        // The search lets go of the keyboard, as the list does when a chat opens.
        focus.clearFocus()
        open(TGModernRoute.Topic(chat, it))
    }

    TGModernMaterial {
        Box(Modifier.fillMaxSize().tgBackground(theme)) {
            Column(Modifier.fillMaxSize()) {
                Row(Modifier.fillMaxWidth().heightIn(min = 60.dp).tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 4.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    IconButton(close) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong) }
                    Row(Modifier.weight(1f).height(52.dp).clip(RoundedCornerShape(12.dp))
                        .clickable(role = Role.Button, onClickLabel = store.t("Profile")) { open(TGModernRoute.Profile(chat)) },
                        verticalAlignment = Alignment.CenterVertically) {
                        TGModernChatAvatar(store, chat, 40.dp)
                        Spacer(Modifier.size(10.dp))
                        Text(chat.name, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = tgReadableLines(),
                            overflow = TextOverflow.Ellipsis, modifier = Modifier.tgHeading())
                    }
                    IconButton({ store.openPanel("forum_view", chat.id) }) {
                        Icon(TGModernIcons.Chat, store.t("Forum view"), tint = theme.controlStrong)
                    }
                    if (mine && state.canCreate) {
                        IconButton({ prompt = TGTopicPrompt.Create }) { Icon(Icons.Filled.Add, store.t("Crear tema"), tint = theme.controlStrong) }
                    }
                }
                Row(
                    Modifier.padding(horizontal = 16.dp, vertical = 8.dp).fillMaxWidth().height(44.dp).clip(theme.modernFieldShape)
                        .background(theme.panel).padding(horizontal = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(Icons.Filled.Search, null, tint = theme.muted, modifier = Modifier.size(20.dp))
                    Spacer(Modifier.size(8.dp))
                    BasicTextField(
                        value = search,
                        onValueChange = { search = it },
                        singleLine = true,
                        textStyle = theme.style(TGTextStyle.BODY),
                        cursorBrush = SolidColor(theme.strong),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search, autoCorrectEnabled = false),
                        modifier = Modifier.weight(1f).semantics { contentDescription = store.t("Buscar temas") },
                        decorationBox = { field ->
                            Box {
                                if (search.isEmpty()) Text(store.t("Buscar temas"), style = theme.style(TGTextStyle.BODY, color = theme.muted))
                                field()
                            }
                        },
                    )
                    if (mine && state.busy) CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(16.dp))
                    else if (search.isNotEmpty()) {
                        Icon(Icons.Filled.Close, store.t("Cerrar"), tint = theme.muted, modifier = Modifier.size(20.dp)
                            .clip(CircleShape).clickable(role = Role.Button) { search = "" })
                    }
                }
                PullToRefreshBox(refreshing, { scope.launch { refreshing = true; forums.load(state.query); refreshing = false } },
                    Modifier.fillMaxSize()) {
                    val rows = if (mine) state.topics else null
                    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 16.dp)) {
                        if (rows.isNullOrEmpty()) item("empty") {
                            Row(Modifier.fillMaxWidth().height(120.dp), horizontalArrangement = Arrangement.Center,
                                verticalAlignment = Alignment.CenterVertically) {
                                if (rows == null) CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                                else Text(state.failed ?: store.t("Sin resultados."), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                            }
                        }
                        items(rows.orEmpty(), key = { it.id }) { topic ->
                            val status = topic.status(store)
                            Box(Modifier.animateItem()) {
                                Row(
                                    Modifier.fillMaxWidth()
                                        .combinedClickable(role = Role.Button, onLongClickLabel = store.t("More options"),
                                            onLongClick = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); menu = topic.id }) {
                                            openTopic(topic)
                                        }
                                        .padding(horizontal = 16.dp, vertical = 10.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                                ) {
                                    TGTopicIcon(store, topic, 40.dp)
                                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                        Text(topic.title, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.title, brush = theme.titleBrush),
                                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                                        TGTopicDraftLabel(store, topic)
                                        if (status.isNotEmpty()) {
                                            Text(status, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush),
                                                maxLines = 1, overflow = TextOverflow.Ellipsis)
                                        }
                                    }
                                    if (topic.pinned) {
                                        Icon(TGModernIcons.Pin, store.t("Fijar"), tint = theme.secondary, modifier = Modifier.size(16.dp))
                                    }
                                    if (topic.mentions > 0) {
                                        Text("@" + topic.mentions, style = theme.small(0.85f, theme.controlStrong, brush = theme.controlStrongBrush),
                                            modifier = Modifier.semantics { contentDescription = store.t("Unread mentions") + " · " + topic.mentions })
                                    }
                                    if (topic.pollVotes > 0) {
                                        Text("✓" + topic.pollVotes, style = theme.small(0.85f, theme.controlStrong, brush = theme.controlStrongBrush),
                                            modifier = Modifier.semantics { contentDescription = store.t("Unread poll votes") + " · " + topic.pollVotes })
                                    }
                                    if (topic.reactions > 0) {
                                        Text("♡" + topic.reactions, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.controlStrong, brush = theme.controlStrongBrush))
                                    }
                                    if (topic.unread > 0) {
                                        Text(topic.unread.toString(), style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = theme.background),
                                            modifier = Modifier.clip(CircleShape).background(theme.strong).padding(horizontal = 8.dp, vertical = 2.dp))
                                    }
                                }
                                TGActionDropdown(menu == topic.id, { menu = null }, containerColor = theme.fill(theme.panel),
                                    shape = theme.modernFieldShape, modifier = Modifier.tgPanelEffects(theme, theme.modernFieldShape)) {
                                    forums.choices(topic, open = { openTopic(topic) }, ask = { prompt = it }).forEach { choice ->
                                        item(choice.text, topicIcon(choice.icon), danger = choice.danger) {
                                            menu = null
                                            choice.action()
                                        }
                                    }
                                }
                            }
                            Box(Modifier.padding(start = 68.dp).fillMaxWidth().height(0.5.dp).background(theme.line))
                        }
                        if (mine && state.more) item("more") {
                            TextButton({ scope.launch { forums.loadMore() } }, Modifier.fillMaxWidth(), enabled = !state.busy) {
                                Text(store.t("Cargar más"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                            }
                        }
                    }
                }
            }
        }
    }
    prompt?.let { what ->
        androidx.compose.runtime.key(what) {
            TGTopicPromptSheet(store, what, modern = true, peer = chat.id, onGone = { prompt = null }, created = openTopic)
        }
    }
}

// ---- the name of a topic, and deleting one

/**
 * «Nombre del tema» for a new topic or to rename one, and the question before deleting one, in both
 * designs. What fails shows here (the app's short notice would stay under the sheet). [onGone] runs once
 * it has gone; a new topic then opens ([created]).
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGTopicPromptSheet(store: TGStore, prompt: TGTopicPrompt, modern: Boolean, peer: Long, onGone: () -> Unit,
                                created: (TGForumTopic) -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var title by remember { mutableStateOf((prompt as? TGTopicPrompt.Rename)?.topic?.title.orEmpty()) }
    var busy by remember { mutableStateOf(false) }
    var problem by remember { mutableStateOf<String?>(null) }
    val focus = remember { FocusRequester() }
    val deleting = prompt is TGTopicPrompt.Delete
    val heading = when (prompt) {
        TGTopicPrompt.Create -> store.t("Crear tema")
        is TGTopicPrompt.Rename -> store.t("Cambiar nombre")
        is TGTopicPrompt.Delete -> store.t("Eliminar tema") + ": " + prompt.topic.title
    }
    val ready = !busy && (deleting || title.isNotBlank())
    val leave: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    val submit: () -> Unit = submit@{
        if (!ready) return@submit
        busy = true
        problem = null
        store.dismissToast()
        scope.launch {
            var made: TGForumTopic? = null
            val name = title.trim()
            val done = when (prompt) {
                TGTopicPrompt.Create -> store.forums.create(name).also { made = it } != null
                is TGTopicPrompt.Rename -> store.forums.manage(prompt.topic, "edit", title = name, peer = peer)
                is TGTopicPrompt.Delete -> store.forums.manage(prompt.topic, "delete", peer = peer)
            }
            if (done) {
                // 5.1: `busy` stays on while the sheet slides away; a second tap meanwhile made a second topic.
                // Once this sheet has gone: the new topic opens.
                scope.launch { sheet.hide() }.invokeOnCompletion {
                    onGone()
                    made?.let(created)
                }
            } else {
                busy = false
                store.state.value.toast?.let { text ->
                    problem = text
                    store.dismissToast(text)
                }
            }
        }
    }
    LaunchedEffect(Unit) {
        if (deleting) return@LaunchedEffect
        // After the sheet has risen: focusing during its animation may leave the keyboard down.
        delay(300)
        runCatching { focus.requestFocus() }
    }

    if (!modern) {
        TGSheet(onGone, sheet, heading) {
            Column(Modifier.padding(horizontal = theme.emDp(0.4f)).imePadding(), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.6f))) {
                if (!deleting) {
                    TGLabeledField(store.t("Nombre del tema"), null) {
                        TGInput(title, { title = it; problem = null }, Modifier.focusRequester(focus), label = store.t("Nombre del tema"),
                            action = ImeAction.Done, onAction = submit, readOnly = busy)
                    }
                } else {
                    Text(store.t("Eliminar tema y todos sus mensajes"), style = theme.small(0.9f, theme.muted))
                }
                problem?.let { Text(it, style = theme.small(0.9f, theme.danger)) }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f), Alignment.CenterHorizontally),
                    verticalAlignment = Alignment.CenterVertically) {
                    if (busy) TGSpinner(theme.strong)
                    TGButton(store.t(if (deleting) "Confirm" else "Save"), submit, primary = true, danger = deleting, enabled = ready)
                    TGButton(store.t("Cancelar"), leave)
                }
            }
        }
    } else {
        TGModernMaterial {
            ModalBottomSheet(onDismissRequest = onGone, sheetState = sheet, containerColor = theme.fill(theme.panel),
                shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
                Column(Modifier.padding(horizontal = 20.dp).padding(bottom = 20.dp).imePadding(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(heading, style = theme.style(TGTextStyle.TITLE3, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = 2,
                            overflow = TextOverflow.Ellipsis, modifier = Modifier.tgHeading().weight(1f))
                        TextButton(leave) { Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                    }
                    if (!deleting) {
                        BasicTextField(
                            value = title,
                            onValueChange = { title = it; problem = null },
                            singleLine = true,
                            readOnly = busy,
                            textStyle = theme.style(TGTextStyle.BODY),
                            cursorBrush = SolidColor(theme.strong),
                            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                            keyboardActions = KeyboardActions(onAny = { submit() }),
                            modifier = Modifier.fillMaxWidth().focusRequester(focus).tgPanelEffects(theme, theme.modernFieldShape)
                                .clip(theme.modernFieldShape).tgBackground(theme).padding(14.dp)
                                .semantics { contentDescription = store.t("Nombre del tema") },
                            decorationBox = { inner ->
                                Box {
                                    if (title.isEmpty()) Text(store.t("Nombre del tema"), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                                    inner()
                                }
                            },
                        )
                    } else {
                        Text(store.t("Eliminar tema y todos sus mensajes"), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush))
                    }
                    problem?.let { Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger)) }
                    TGModernPrimaryButton(submit, Modifier.fillMaxWidth().heightIn(min = 48.dp), enabled = ready) {
                        if (busy) CircularProgressIndicator(color = theme.accentInk, strokeWidth = 2.dp, modifier = Modifier.size(20.dp))
                        else Text(store.t(if (deleting) "Eliminar tema" else "Save"), style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
                    }
                }
            }
        }
    }
}
