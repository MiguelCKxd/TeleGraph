package org.tgas.nativeui

import android.content.Intent
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.zIndex
import android.app.DatePickerDialog
import android.graphics.BitmapFactory
import android.util.Base64
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Locale

internal class TGComposerSender(val picker: TGSendAsPicker, val state: TGSendAsState, val author: TGSendAsRow) {
    fun prompt(store: TGStore, chat: TGChat) = store.t(if (state.anonymous(chat.kind, chat.id)) "Send anonymously" else "Escribe un mensaje")
}

/** Owned by the chat, above search, selection, editing and the text field's own
 * revisions. Closing, switching chat/account or locking invalidates late replies. */
@Composable
internal fun rememberTGComposerSender(store: TGStore, chat: TGChat, shell: TGState, conversation: TGConversationState?): TGComposerSender? {
    val owner = shell.account ?: return null
    if (shell.locked || shell.stage != TGStage.READY || conversation?.account != owner ||
        !conversation.offersSender(chat) || !LocalTGChatActive.current) return null
    val topic = conversation.topic?.id
    val peer = chat.id
    val revision = shell.revision
    val session = store.conversation.chatSession
    val picker = remember(store, owner, revision, peer, topic, session) {
        val client = store.client.forAccount(owner)
        TGSendAsPicker(
            current = {
                store.state.value.let { it.account == owner && !it.locked && it.stage == TGStage.READY && it.revision == revision } &&
                    store.conversation.chatSession == session && store.conversation.state.value.let {
                        it.account == owner && it.topic?.id == topic && it.offersSender(store.chats.state.value.chat(peer) ?: chat)
                    }
            },
            request = { args ->
                val params = mutableMapOf<String, Any>("page" to "identity", "peer" to peer, "account" to owner, "args" to args)
                topic?.let { params["topic_id"] = it }
                client.callOnce("telegram_panel", params) as JSONObject
            },
            applied = { id, title -> store.chats.sendingAs(peer, id, title) },
            failed = { store.showToast(it?.takeIf(String::isNotBlank) ?: store.t("Error")) },
        )
    }
    LaunchedEffect(picker) { picker.load() }
    // Do not seed the selection with the cached chat value. The initial result
    // knows Telegram's current choice. Follow subsequent explicit changes only.
    var lastSender by remember(picker) { mutableStateOf(chat.senderId) }
    LaunchedEffect(picker, chat.senderId) {
        if (lastSender != chat.senderId) {
            lastSender = chat.senderId
            picker.follow(chat.senderId)
        }
    }
    val status by key(picker) { picker.state.collectAsState() }
    if (conversation.editing != null || conversation.scheduledEditing != null || LocalTGChatCovered.current) return null
    return status.author?.let { TGComposerSender(picker, status, it) }
}

@Composable
private fun TGSendAsAvatar(store: TGStore, row: TGSendAsRow, modern: Boolean, small: Boolean) {
    val size = if (small) 30.dp else 36.dp
    val chat = store.chats.state.value.chat(row.id)
    val owner = store.state.value
    if (chat?.isSelf == true || (row.id > 0L && owner.accounts.any { it.key == owner.account && it.userId == row.id })) {
        TGAccountAvatar(store, size)
    } else {
        val identity = chat ?: TGChat(id = row.id, name = row.title, photo = "")
        if (modern) TGModernChatAvatar(store, identity, size) else TGChatAvatar(store, identity, size)
    }
}

@Composable
internal fun TGSendAsButton(store: TGStore, sender: TGComposerSender, modern: Boolean) {
    val theme = LocalTGTheme.current
    val picker = sender.picker
    val model = sender.state
    val scope = rememberCoroutineScope()
    var expanded by remember(picker) { mutableStateOf(false) }
    val title = store.t("Send as")
    val description = title + " · " + sender.author.title
    Box {
        IconButton(onClick = { expanded = true }, enabled = !model.busy,
            modifier = Modifier.size(44.dp).semantics { contentDescription = description }) {
            TGSendAsAvatar(store, sender.author, modern, small = true)
            if (model.busy) CircularProgressIndicator(Modifier.size(34.dp), color = theme.controlStrong, strokeWidth = 2.dp)
        }
        DropdownMenu(expanded, { expanded = false }, modifier = Modifier.widthIn(min = 224.dp, max = 310.dp),
            containerColor = theme.panel, shape = if (modern) RoundedCornerShape(18.dp) else theme.buttonShape) {
            Text(title, modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp),
                style = theme.style(TGTextStyle.CAPTION, color = theme.muted))
            if (model.retry) DropdownMenuItem(
                text = { Text(store.t("Reintentar"), color = theme.controlStrong) },
                enabled = !model.busy, onClick = { scope.launch { picker.retry() } },
            )
            model.rows.forEach { row ->
                val active = row.id == sender.author.id
                DropdownMenuItem(
                    text = {
                        Column {
                            Text(row.title, maxLines = 1, overflow = TextOverflow.Ellipsis,
                                style = theme.style(TGTextStyle.BODY, color = if (active) theme.controlStrong else theme.text, bold = active))
                            if (row.detail.isNotBlank()) Text(row.detail, maxLines = 2, overflow = TextOverflow.Ellipsis,
                                style = theme.style(TGTextStyle.CAPTION, color = theme.muted))
                        }
                    },
                    leadingIcon = { TGSendAsAvatar(store, row, modern, small = false) },
                    trailingIcon = if (active) ({ Icon(Icons.Filled.Check, null, tint = theme.controlStrong) }) else null,
                    onClick = {
                        scope.launch {
                            if (picker.choose(row)) expanded = false
                        }
                    },
                    enabled = !model.busy && !model.retry,
                    modifier = Modifier.semantics { selected = active }
                        .background(if (active) theme.controlStrong.copy(alpha = 0.1f) else androidx.compose.ui.graphics.Color.Transparent),
                )
            }
        }
    }
}

@Composable
internal fun TGPanelComposer(store: TGStore, chat: TGChat, conversation: TGConversationState, words: String, modern: Boolean) {
    if (conversation.editing != null || conversation.discussion != null || conversation.preview || chat.kind == "secret") return
    val destination = chat
    val shortcut = destination.kind == "user" && !chat.isSelf && words.startsWith("/") &&
        words.length <= 64 && words.none(Char::isWhitespace)
    val bot = conversation.attachments.isEmpty() && !conversation.draftUnsupported && tgInlineQuery(words)
    val preview = conversation.attachments.isEmpty() && !conversation.draftUnsupported &&
        (words.contains("://") || words.contains("www.") || words.contains("t.me/") || conversation.composerFormats.any { it.style == "link" })
    val caption = conversation.movableCaption
    if (!shortcut && !bot && !caption && !preview) return
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
        if (bot) TGComposeButton(store.t("Search with bot"), modern, { store.composePanel("bot") },
            modifier = Modifier.weight(1f, fill = false))
        if (preview && !bot) TGComposeButton(store.t("Link preview"), modern, { store.composePanel("preview") },
            modifier = Modifier.weight(1f, fill = false))
        if (caption) TGComposeButton(store.t(if (conversation.captionAbove) "Caption below" else "Caption above"),
            modern, store.conversation::toggleCaption, modifier = Modifier.weight(1f, fill = false))
        if (shortcut) TGShortcutStrip(store, chat.id, conversation.account, words.drop(1), modern)
    }
}

/** A slash in a private conversation reads one list. Subsequent keystrokes filter it locally. */
@Composable
private fun TGShortcutStrip(store: TGStore, peer: Long, account: String?, filter: String, modern: Boolean) {
    if (account == null || !LocalTGChatActive.current || LocalTGChatCovered.current) return
    val revision by store.rememberShell { it.revision }
    var rows by remember(peer, account, revision) { mutableStateOf(emptyList<JSONObject>()) }
    fun current() = store.state.value.let { it.revision == revision && it.account == account && !it.locked } &&
        store.conversation.state.value.let { it.peer == peer && it.account == account && !it.preview && it.editing == null }
    LaunchedEffect(peer, account, revision) {
        kotlinx.coroutines.delay(220)
        if (!current() || store.panel.value != null) return@LaunchedEffect
        val page = try {
            store.client.forAccount(account).callOnce("telegram_panel",
                mapOf("page" to "shortcuts", "account" to account, "peer" to peer)) as? JSONObject
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            null
        }
        if (current()) rows = page?.panelList("rows").orEmpty().filter {
            val action = it.optJSONObject("action")
            action?.panelText("page") == "shortcut" && action.panelText("confirm").isBlank()
        }
    }
    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        TGComposeButton(store.t("Quick replies"), modern, { if (current()) store.openPanel("shortcuts", peer) })
        rows.filter { it.panelText("title").removePrefix("/").startsWith(filter, ignoreCase = true) }.take(12).forEach { row ->
            TGComposeButton(row.panelText("title"), modern, {
                if (current()) store.openPanel("shortcut", peer, args = row.getJSONObject("action").optJSONObject("args") ?: JSONObject())
            })
        }
    }
}

@Composable
private fun TGPanelAvatar(store: TGStore, id: Long, name: String, modern: Boolean) {
    val chat = store.chats.state.value.chat(id) ?: TGChat(id, name, photo = "")
    if (modern) TGModernChatAvatar(store, chat, 30.dp) else TGChatAvatar(store, chat, 30.dp)
}

@Composable
internal fun TGTelegramPanelHost(store: TGStore, modern: Boolean, navigate: (TGChat, TGForumTopic?, Boolean) -> Unit) {
    val request by store.panel.collectAsState()
    val revision by store.rememberShell { it.revision }
    var story by remember(revision) { mutableStateOf<TGStories?>(null) }
    story?.let { stories ->
        val state by stories.state.collectAsState()
        if (state.viewing) {
            val open: (TGChat, Boolean) -> Unit = { chat, profile -> story = null; navigate(chat, null, profile) }
            TGStoryViewer(store, stories, state, modern, open)
            TGStorySheets(store, stories, state, modern) { open(it, false) }
        } else LaunchedEffect(stories) { story = null }
    }
    val start = request ?: return
    val postsOwner by store.rememberShell { it.publicPostsOwner }
    if (revision != start.revision || store.state.value.locked || start.account != store.state.value.account ||
        (tgPublicPostPage(start.page) && postsOwner != start.account)) {
        LaunchedEffect(start) { store.panel.compareAndSet(start, null) }
        return
    }
    val open by rememberUpdatedState(navigate)
    key(start) {
        val machine = remember(start) {
            val client = store.client.forAccount(start.account)
            fun active() = store.panel.value === start && store.state.value.let {
                it.account == start.account && it.revision == start.revision && !it.locked && it.stage == TGStage.READY
            }
            TGPanelMachine(TGPanelQuery(start.page, start.args), ::active, { query ->
                check(active() && (!tgPublicPostPage(query.page) || store.state.value.publicPostsOwner == start.account))
                val params = mutableMapOf<String, Any>("page" to query.page, "account" to start.account,
                    "peer" to start.peer, "args" to query.args)
                start.topic?.let { params["topic_id"] = it }
                val result = client.callOnce("telegram_panel", params) as JSONObject
                check(!tgPublicPostPage(query.page) || store.state.value.publicPostsOwner == start.account)
                result
            }, { body ->
                if (body.optBoolean("sent") && start.input != null && body.optLong("peer", start.peer) == start.peer)
                    store.conversation.panelSent(start.input, start.peer, start.topic, start.reply)
                if (body.has("gif_saved")) store.gifRevision.value++
                if (start.peer != 0L) store.chats.panelChanged(start.peer, body)
                if (body.has("sender_id") && start.peer != 0L) {
                    store.chats.sendingAs(start.peer, body.optLong("sender_id").takeIf { it != 0L }, body.panelText("sender_name"))
                }
                body.panelText("notice").takeIf { it.isNotBlank() }?.let { store.showToast(it) }
            }, finish@{ destination ->
                if (!active() || !store.panel.compareAndSet(start, null) || destination == null) return@finish
                val id = destination.optLong("peer").takeIf { it != 0L } ?: return@finish
                val chat = store.chats.state.value.chat(id) ?: TGChat(id, destination.panelText("name").ifBlank { id.toString() },
                    kind = destination.panelText("kind"))
                if (destination.optLong("story") > 0) {
                    val item = TGStory.from(destination.optJSONObject("story_info"))
                    if (item != null && item.id == destination.optLong("story")) {
                        story = TGStories(store).apply { openStory(chat, item, destination.optBoolean("own")) }
                    } else store.showToast(store.t("No disponible"))
                    return@finish
                }
                val topic = destination.optLong("topic_id").takeIf { it > 0L }?.let { TGForumTopic(it, "") }
                val profile = destination.optBoolean("profile")
                open(chat, topic, profile)
                val message = destination.optLong("id")
                if (!profile && message > 0L) store.launch {
                    jumpFromGallery(store, start.revision, id, id, topic?.id, null, message)
                }
            }, { tgFailure(store, it) })
        }
        TGPanelDialog(store, machine, modern, start, postsOwner)
    }
}

@Composable
private fun TGPanelDialog(store: TGStore, machine: TGPanelMachine, modern: Boolean, start: TGPanelRequest, postsOwner: String?) {
    val state by machine.state.collectAsState()
    val top = state.top
    if (postsOwner != start.account && state.history.any { tgPublicPostPage(it.query.page) }) {
        // A pending confirmation can sit above multiple pages. Close them together on revocation.
        LaunchedEffect(start) { store.panel.compareAndSet(start, null) }
        return
    }
    val initialOwner = remember(machine) { postsOwner }
    if (start.page == "home" && start.peer == 0L && top?.query?.page == "home" &&
        initialOwner != postsOwner && !state.busy) {
        // Only refresh the idle tools index. Preserve any open editor until the user returns.
        LaunchedEffect(start, postsOwner) {
            store.panel.compareAndSet(start, TGPanelRequest(start.account, start.revision, start.page,
                start.peer, start.topic, start.args))
        }
        return
    }
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val saved = rememberSaveableStateHolder()
    LaunchedEffect(machine) { machine.start() }
    val click: (JSONObject) -> Unit = { action ->
        if (top != null && !state.busy) scope.launch { machine.press(top, action) }
    }
    val window = LocalConfiguration.current
    val composing = state.history.firstOrNull()?.query?.page == "compose"
    val compact = window.screenWidthDp < 600 || window.screenHeightDp < 480
    Dialog(machine::back, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = !compact)) {
        // On phones, keep the search page underneath from peeking through the panel margins.
        val surface = if (compact && composing && window.screenHeightDp >= 520) {
            Modifier.fillMaxSize().systemBarsPadding().imePadding().padding(top = 56.dp)
                .clip(RoundedCornerShape(topStart = 24.dp, topEnd = 24.dp)).tgBackground(theme)
        } else if (compact) {
            Modifier.fillMaxSize().tgBackground(theme).systemBarsPadding().imePadding()
        } else {
            Modifier.systemBarsPadding().imePadding().padding(10.dp).widthIn(max = 620.dp).fillMaxWidth()
                .fillMaxHeight(0.94f).clip(RoundedCornerShape(if (modern) 24.dp else 6.dp)).tgBackground(theme)
        }
        Column(surface.padding(14.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                if (top?.friends != null && window.screenWidthDp >= 360 && window.fontScale <= 1.25f) {
                    TGComposeButton(store.t("Cancelar"), modern, machine::back, modifier = Modifier.heightIn(min = 44.dp))
                    Spacer(Modifier.width(8.dp))
                } else TGSymbolButton(if (state.history.size > 1 && top?.friends == null) "‹" else "×",
                    store.t(if (state.history.size > 1 && top?.friends == null) "Back" else "Cancelar"), machine::back)
                Text(top?.body?.panelText("title") ?: store.t("Telegram tools"), Modifier.weight(1f).tgHeading(),
                    textAlign = theme.presentation.sheetAlign.text,
                    style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = 2,
                    overflow = TextOverflow.Ellipsis)
                if (top?.friends?.contacts?.isNotEmpty() == true) {
                    top.body.optJSONObject("submit")?.let { save ->
                        TGComposeButton(save.panelText("title"), modern, { click(save) }, primary = true,
                            enabled = !state.busy, modifier = Modifier.heightIn(min = 44.dp))
                    }
                }
            }
            if (state.busy) LinearProgressIndicator(Modifier.fillMaxWidth(), color = theme.controlStrong)
            state.error?.let {
                Text(it, color = theme.danger)
                if (top == null) TGComposeButton(store.t("Retry"), modern, { scope.launch { machine.start() } })
            }
            if (top != null) saved.SaveableStateProvider(top.position) {
                DisposableEffect(top.position) {
                    onDispose {
                        if (machine.state.value.history.none { it.position == top.position }) saved.removeState(top.position)
                    }
                }
                if (top.friends != null) {
                    TGPanelFriendsList(store, machine, top, top.friends, modern, !state.busy)
                    return@SaveableStateProvider
                }
                val buttons = top.body.panelList("buttons")
                val month = top.body.panelText("month")
                val days = remember(top.rows, month) {
                    if (month.isEmpty()) emptyList() else top.rows.filter { it.optInt("day") in 1..31 }
                }
                val rows = remember(top.rows, days, postsOwner) {
                    val list = if (days.isEmpty()) top.rows else top.rows.filter { it.optInt("day") !in 1..31 }
                    if (postsOwner != null || top.query.page != "home") list
                    else list.filterNot { it.optJSONObject("action")?.panelText("page") == "posts" }
                }
                LazyColumn(Modifier.fillMaxWidth().weight(1f), contentPadding = PaddingValues(vertical = 10.dp),
                    verticalArrangement = Arrangement.spacedBy(11.dp)) {
                    val info = top.body.panelText("info")
                    if (info.isNotBlank()) item { Text(info, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush)) }
                    if (top.body.has("matrix")) item {
                        val matrix = remember(top.body) { tgPanelMatrix(top.body) }
                        if (matrix.isNotEmpty()) Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                            TGQRCode(matrix, Modifier.widthIn(max = 300.dp).fillMaxWidth()
                                .background(androidx.compose.ui.graphics.Color.White).padding(20.dp))
                        }
                    }
                    val qr = top.body.panelText("qr")
                    if (qr.isNotEmpty()) item {
                        val clipboard = androidx.compose.ui.platform.LocalClipboardManager.current
                        val context = LocalContext.current
                        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            TGComposeButton(store.t("Copy link"), modern, {
                                clipboard.setText(androidx.compose.ui.text.AnnotatedString(qr))
                                store.showToast(store.t("Copiado."))
                            }, modifier = Modifier.weight(1f))
                            TGComposeButton(store.t("Share"), modern, {
                                val share = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, qr)
                                runCatching { context.startActivity(Intent.createChooser(share, null)) }
                                    .onFailure { store.showToast(store.t("No disponible")) }
                            }, modifier = Modifier.weight(1f))
                        }
                    }
                    itemsIndexed(top.fields) { _, field ->
                        TGPanelField(store, top, field, modern, !state.busy, machine)
                    }
                    top.body.optJSONObject("submit")?.let { action ->
                        item { TGPanelButton(action, modern, !state.busy, true, click) }
                    }
                    if (buttons.isNotEmpty()) item {
                        Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            for (action in buttons) TGPanelButton(action, modern, !state.busy, false, click)
                        }
                    }
                    if (month.isNotBlank()) item { TGPanelCalendar(store, month, days, click) }
                    if (top.body.panelText("reorder_token").isNotBlank() && rows.size > 1) item {
                        TGPinnedTopics(store, top, !state.busy, click) { order ->
                            scope.launch { machine.moveTopics(top, order) }
                        }
                    } else itemsIndexed(rows) { _, row -> TGPanelRow(store, row, modern, click) }
                    top.more?.let { action -> item { TGPanelButton(action, modern, !state.busy, false, click) } }
                }
            }
        }
    }
    state.prompt?.let { prompt ->
        AlertDialog(onDismissRequest = machine::back, containerColor = theme.panel,
            titleContentColor = theme.title, textContentColor = theme.text,
            title = { Text(prompt.action.panelText("title")) },
            text = { Text(prompt.action.panelText("confirm"), Modifier.verticalScroll(rememberScrollState())) },
            dismissButton = { TextButton(onClick = machine::back) { Text(store.t("Cancelar"), color = theme.text) } },
            confirmButton = { TextButton(onClick = { scope.launch { machine.confirm(prompt) } }) {
                Text(store.t("Confirm"), color = if (prompt.action.optBoolean("danger")) theme.danger else theme.controlStrong)
            } })
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ColumnScope.TGPanelFriendsList(store: TGStore, machine: TGPanelMachine, page: TGPanelPage,
                                          friends: TGPanelFriends, modern: Boolean, enabled: Boolean) {
    val theme = LocalTGTheme.current
    var query by remember(friends) { mutableStateOf("") }
    val shown = remember(friends, query) { friends.matching(query) }
    val info = page.body.panelText("info")
    LazyColumn(Modifier.fillMaxWidth().weight(1f), contentPadding = PaddingValues(vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)) {
        if (info.isNotBlank()) item { Text(info, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush)) }
        if (friends.contacts.isNotEmpty()) {
            item {
                TGComposeField(store.t("Buscar"), query, { query = it }, modern, capitalize = false, outlined = true)
            }
            item {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    TGComposeButton(store.t("Select all"), modern, { machine.chooseFriends(page, true) }, enabled = enabled)
                    TGComposeButton(store.t("Desmarcar todos"), modern, { machine.chooseFriends(page, false) }, enabled = enabled)
                }
            }
        }
        if (shown.isEmpty()) item {
            Text(store.t("Sin resultados."), style = theme.style(TGTextStyle.BODY, color = theme.muted))
        }
        itemsIndexed(shown, key = { _, contact -> contact.key }) { _, contact ->
            val checked by contact.checked.collectAsState()
            TGComposeToggle(contact.label, checked, { machine.chooseFriends(page, it, contact.key) }, modern, enabled)
        }
    }
}

@Composable
private fun TGPanelButton(action: JSONObject, modern: Boolean, enabled: Boolean, primary: Boolean, press: (JSONObject) -> Unit) {
    TGComposeButton(action.panelText("title"), modern, { press(action) }, primary = primary,
        danger = action.optBoolean("danger"), enabled = enabled, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp))
}

@Composable
private fun TGPanelField(store: TGStore, page: TGPanelPage, field: JSONObject, modern: Boolean, enabled: Boolean,
                         model: TGPanelMachine) {
    val key = field.panelText("key")
    val value = page.values[key]
    val label = field.panelText("label")
    val theme = LocalTGTheme.current
    val kind = field.panelText("kind")
    fun edit(item: Any) = model.edit(page, key, item)
    when (kind) {
        "toggle" -> TGComposeToggle(label, value == true, ::edit, modern, enabled)
        "choice" -> {
            val options = field.panelList("options")
            var showing by remember(page.position, key) { mutableStateOf(false) }
            val chosen = options.firstOrNull { it.panelText("value") == value }?.panelText("title").orEmpty()
            Box {
                TGComposeButton(listOf(label, chosen).filter(String::isNotBlank).joinToString(" · "), modern,
                    { showing = true }, enabled = enabled, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp))
                DropdownMenu(expanded = showing, onDismissRequest = { showing = false }, containerColor = theme.panel) {
                    options.forEach { option ->
                        DropdownMenuItem(text = { Text(option.panelText("title"), color = theme.text,
                            textAlign = theme.presentation.menuAlign.text, modifier = Modifier.tgAlignedWidth(theme.presentation.menuAlign)) },
                            onClick = { showing = false; edit(option.panelText("value")) })
                    }
                }
            }
        }
        "date" -> {
            val context = LocalContext.current
            var pick by remember(page.position, key) { mutableStateOf(false) }
            val day = value as? String ?: ""
            Row(verticalAlignment = Alignment.CenterVertically) {
                TGComposeButton(listOf(label, day).filter(String::isNotBlank).joinToString(" · "), modern,
                    { pick = true }, enabled = enabled, modifier = Modifier.weight(1f).heightIn(min = 48.dp))
                if (day.isNotBlank()) TGSymbolButton("×", store.t("Clear"), { edit("") })
            }
            if (pick) DisposableEffect(page.position, key, context) {
                val cal = Calendar.getInstance()
                val iso = SimpleDateFormat("yyyy-MM-dd", Locale.ROOT).also { it.isLenient = false }
                runCatching { iso.parse(day) }.getOrNull()?.let { cal.time = it }
                val dialog = DatePickerDialog(context, { _, y, m, d ->
                    cal.set(y, m, d)
                    edit(iso.format(cal.time))
                }, cal.get(Calendar.YEAR), cal.get(Calendar.MONTH), cal.get(Calendar.DAY_OF_MONTH))
                dialog.setOnDismissListener { pick = false }
                dialog.show()
                onDispose { dialog.dismiss() }
            }
        }
        else -> {
            TGComposeField(label, value as? String ?: "", { edit(it) }, modern,
                prompt = if (modern) "" else null, outlined = true,
                lines = if (kind == "multiline") 3 else 1,
                keyboard = if (kind == "number") KeyboardType.Number else KeyboardType.Text,
                capitalize = kind == "multiline")
        }
    }
}

@Composable
private fun TGPanelThumbnail(data: String, modifier: Modifier) {
    // Keep the text aligned while decoding, and never reuse another row's last frame.
    Box(modifier) { key(data) { TGPanelBitmap(data) } }
}

@Composable
private fun TGPanelBitmap(data: String) {
    val image by produceState<ImageBitmap?>(null, data) {
        value = withContext(Dispatchers.Default) {
            if (!data.startsWith("data:image/") || data.length > 1_000_000) return@withContext null
            runCatching {
                val bytes = Base64.decode(data.substringAfter(',', ""), Base64.DEFAULT)
                val options = BitmapFactory.Options().also { it.inJustDecodeBounds = true }
                BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)
                if (options.outWidth !in 1..8192 || options.outHeight !in 1..8192) return@runCatching null
                options.inJustDecodeBounds = false
                while (maxOf(options.outWidth, options.outHeight) / options.inSampleSize.coerceAtLeast(1) > 160)
                    options.inSampleSize = options.inSampleSize.coerceAtLeast(1) * 2
                BitmapFactory.decodeByteArray(bytes, 0, bytes.size, options)?.asImageBitmap()
            }.getOrNull()
        }
    }
    image?.let { Image(it, null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop) }
}

@Composable
private fun TGPanelRow(store: TGStore, row: JSONObject, modern: Boolean, press: (JSONObject) -> Unit) {
    val theme = LocalTGTheme.current
    val primary = row.optJSONObject("action")
    val menu = row.panelList("actions")
    val title = row.panelText("title")
    var showing by remember(row) { mutableStateOf(false) }
    val secondary = row.panelText("detail")
    val selected = row.optBoolean("selected")
    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).clip(RoundedCornerShape(if (modern) 16.dp else 4.dp))
        .background(if (selected) theme.controlStrong.copy(alpha = 0.13f) else theme.fill(theme.panel))
        .clickable(enabled = primary != null || menu.isNotEmpty(), role = Role.Button) {
            if (primary != null) press(primary) else showing = true
        }.padding(9.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(9.dp)) {
        val thumb = row.panelText("thumb")
        if (thumb.isNotEmpty()) TGPanelThumbnail(thumb, Modifier.size(46.dp).clip(RoundedCornerShape(8.dp)))
        else if (row.optLong("avatar") != 0L) TGPanelAvatar(store, row.optLong("avatar"), title, modern)
        else if (row.panelText("emoji").isNotEmpty()) Text(row.panelText("emoji"), style = theme.style(TGTextStyle.HEADLINE))
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
            Text(title, style = theme.style(TGTextStyle.BODY, bold = selected, color = if (selected) theme.strong else theme.text))
            if (secondary.isNotBlank()) Text(secondary, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
            (row.opt("value") as? Number)?.toFloat()?.takeIf { it.isFinite() }?.let { ratio ->
                LinearProgressIndicator(progress = { ratio.coerceIn(0f, 1f) }, modifier = Modifier.fillMaxWidth(), color = theme.controlStrong)
            }
        }
        if (selected) Text("✓", color = theme.controlStrong)
        if (menu.isNotEmpty()) Box {
            TGSymbolButton("⋯", store.t("More options"), { showing = true })
            DropdownMenu(expanded = showing, onDismissRequest = { showing = false }, containerColor = theme.panel) {
                menu.forEach { action ->
                    DropdownMenuItem(text = {
                        Text(action.panelText("title"), color = if (action.optBoolean("danger")) theme.danger else theme.text,
                            textAlign = theme.presentation.menuAlign.text, modifier = Modifier.tgAlignedWidth(theme.presentation.menuAlign))
                    }, onClick = { showing = false; press(action) })
                }
            }
        }
    }
}

@Composable
private fun TGPanelCalendar(store: TGStore, month: String, days: List<JSONObject>, press: (JSONObject) -> Unit) {
    val theme = LocalTGTheme.current
    val language by store.rememberShell { it.language }
    val locale = remember(language) { TGJoined.locale(language) }
    val cell = tgCalendarCellWidth(LocalDensity.current.fontScale).dp
    val calendar = remember(month, locale) {
        runCatching {
            java.util.GregorianCalendar(locale).apply {
                clear()
                set(month.substringBefore('-').toInt(), month.substringAfter('-').toInt() - 1, 1)
            }
        }.getOrNull()
    } ?: return
    val offset = (calendar.get(Calendar.DAY_OF_WEEK) - calendar.firstDayOfWeek + 7) % 7
    val count = calendar.getActualMaximum(Calendar.DAY_OF_MONTH)
    val map = remember(days) { tgCalendarDays(days) }
    val names = remember(locale) { java.text.DateFormatSymbols.getInstance(locale).shortWeekdays }
    Text(java.text.SimpleDateFormat("LLLL yyyy", locale).format(calendar.time),
        style = theme.style(TGTextStyle.BODY, bold = true))
    BoxWithConstraints(Modifier.fillMaxWidth()) {
      Column(Modifier.horizontalScroll(rememberScrollState()).width(maxWidth.coerceAtLeast(cell * 7))) {
        Row(Modifier.fillMaxWidth()) {
            repeat(7) { i ->
                Box(Modifier.weight(1f).heightIn(min = 28.dp), contentAlignment = Alignment.Center) {
                    Text(names[(calendar.firstDayOfWeek - 1 + i) % 7 + 1], style = theme.style(TGTextStyle.CAPTION),
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        }
        repeat((offset + count + 6) / 7) { week ->
            Row(Modifier.fillMaxWidth()) {
                repeat(7) { weekday ->
                    val n = week * 7 + weekday - offset + 1
                    val day = map[n]
                    val action = day?.optJSONObject("action")
                    val info = if (day == null) "" else day.panelText("title") + " " + day.panelText("detail")
                    Box(Modifier.weight(1f).heightIn(min = cell)
                        .then(if (action != null) Modifier.semantics { contentDescription = info }
                            .clickable(role = Role.Button) { press(action) } else Modifier)
                        .padding(2.dp).clip(RoundedCornerShape(9.dp))
                        .then(if (action != null) Modifier.background(theme.controlStrong.copy(alpha = 0.2f)) else Modifier),
                        contentAlignment = Alignment.Center) {
                        val image = day?.panelText("thumb").orEmpty()
                        if (image.isNotBlank()) TGPanelThumbnail(image, Modifier.matchParentSize())
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            if (n in 1..count) Text(n.toString(), Modifier.clip(CircleShape)
                                .background(theme.background.copy(alpha = 0.78f)).padding(horizontal = 4.dp),
                                style = theme.style(TGTextStyle.CAPTION, bold = day != null, color = if (day != null) theme.strong else theme.muted))
                            if (day != null && day.panelText("detail").isNotBlank()) Text(day.panelText("detail"),
                                Modifier.clip(CircleShape).background(theme.controlStrong).padding(horizontal = 3.dp),
                                maxLines = 1, style = theme.small(0.7f, theme.background, bold = true))
                        }
                    }
                }
            }
        }
      }
    }
}

/** The drag operates on one immutable server snapshot. Up and down remain available to TalkBack. */
@Composable
private fun TGPinnedTopics(store: TGStore, page: TGPanelPage, enabled: Boolean, click: (JSONObject) -> Unit,
                           reorder: (List<Long>) -> Unit) {
    val theme = LocalTGTheme.current
    var rows by remember(page) { mutableStateOf(page.rows) }
    var selected by remember(page) { mutableStateOf<Long?>(null) }
    var drag by remember(page) { mutableFloatStateOf(0f) }
    val submit by rememberUpdatedState(reorder)
    fun reset() { rows = page.rows; selected = null; drag = 0f }
    Column(Modifier.fillMaxWidth()) {
        for (row in rows) key(row.optLong("topic_id")) {
            val id = row.optLong("topic_id")
            var height by remember { mutableIntStateOf(0) }
            val moving = selected == id
            Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).onSizeChanged { height = it.height }
                .zIndex(if (moving) 1f else 0f)
                .graphicsLayer { translationY = if (moving) drag else 0f }
                .background(if (moving) theme.selected else theme.panel, RoundedCornerShape(12.dp))
                .padding(start = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(row.panelText("title"), Modifier.weight(1f), color = theme.text, maxLines = 1, overflow = TextOverflow.Ellipsis)
                for (action in row.panelList("actions")) {
                    val arrow = action.panelText("title")
                    TGSymbolButton(arrow, store.t(if (arrow == "↑") "Move up" else "Move down"), { if (enabled) click(action) })
                }
                Box(Modifier.size(48.dp).semantics { contentDescription = store.t("Reorder") }
                    .pointerInput(page.position, id, enabled) {
                        if (enabled) detectDragGestures(
                            onDragStart = { selected = id; drag = 0f },
                            onDragEnd = {
                                if (rows != page.rows) submit(rows.map { it.optLong("topic_id") })
                                reset()
                            },
                            onDragCancel = ::reset,
                        ) { change, delta ->
                            change.consume()
                            val step = height.coerceAtLeast(1)
                            val from = rows.indexOf(row)
                            if (from < 0) return@detectDragGestures
                            drag = (drag + delta.y).coerceIn(-step * from.toFloat(), step * (rows.lastIndex - from).toFloat())
                            val to = (from + kotlin.math.round(drag / step).toInt()).coerceIn(0, rows.lastIndex)
                            if (to != from) {
                                rows = rows.toMutableList().apply { add(to, removeAt(from)) }
                                drag -= (to - from) * step
                            }
                        }
                    }, contentAlignment = Alignment.Center) { Text("☰", color = theme.secondary) }
            }
        }
    }
}
