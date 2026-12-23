// 4.0 phase 2b: the open chat in «Moderno». The same conversation as «Clásico» (TGChatView.kt) with
// the system's look: bubbles with the person's «Bubble corners», who wrote in groups, the answered
// message inside the bubble, ticks as icons, reactions as chips; a long press lifts the message
// with its reactions and actions, a swipe answers it, and the composer is a round field and «send».
@file:OptIn(ExperimentalMaterial3Api::class, ExperimentalFoundationApi::class)

package org.tgas.nativeui

import androidx.compose.material3.HorizontalDivider
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.onClick
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.ColumnScope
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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.runtime.key
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.boundsInRoot
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ExitToApp
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material.icons.filled.Face
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

@Composable
private fun TGChatPopup(
    open: Boolean, dismiss: () -> Unit, rounded: Boolean = false,
    label: (@Composable (Int, String) -> Unit)? = null, items: () -> List<TGSystemItem>,
) {
    val theme = LocalTGTheme.current
    TGModernMaterial {
        val content: @Composable ColumnScope.() -> Unit = {
            items().forEachIndexed { index, item ->
                val choose = { dismiss(); item.action() }
                // 5.0.1: the divider callers ask for (before the endings, before Select) was dropped here.
                if (item.dividerBefore && index > 0) HorizontalDivider(color = theme.muted.copy(alpha = 0.25f))
                when {
                    // A line that only informs (a pending message's state) reads as a caption, not a dead action.
                    !item.enabled && item.icon == null -> Text(item.text, style = theme.style(TGTextStyle.CAPTION, color = theme.muted),
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 8.dp))
                    !item.enabled -> TGModernMenuItem(item.text, item.icon, item.danger, enabled = false, action = {})
                    label != null -> DropdownMenuItem({ label(index, item.text) }, choose,
                        trailingIcon = if (item.checked == true) ({ Icon(Icons.Filled.Check, null, tint = theme.strong) }) else null)
                    else -> TGModernMenuItem(item.text, item.icon, item.danger, checked = item.checked == true, action = choose)
                }
            }
        }
        if (rounded) {
            DropdownMenu(open, dismiss, containerColor = theme.fill(theme.panel), shape = theme.modernFieldShape,
                modifier = Modifier.tgPanelEffects(theme, theme.modernFieldShape), content = content)
        } else DropdownMenu(open, dismiss, containerColor = theme.fill(theme.panel), content = content)
    }
}

/** 5.1: [content] in a recomposition scope of its own. The glass header's measured height ([glassTop]) is read
 *  inside one, so each change of it recomposes the list's padding, not the whole chat screen a frame late. */
@Composable
private fun TGRecomposeScope(content: @Composable () -> Unit) = content()

/** The open chat in «Moderno». */
@Composable
internal fun TGModernChatScreen(store: TGStore, chats: TGChatsState, seed: TGChat, open: (TGModernRoute) -> Unit, close: () -> Unit,
                                topic: TGForumTopic? = null, comments: Long? = null) {
    // Phase 3j: a post's «Comments» and a bot's profile answer open over this screen.
    val channel = chats.chat(seed.id) ?: seed
    // LocalTGChatRoutes is static. A new preview or unread count must not invalidate the entire chat.
    val latestChannel by rememberUpdatedState(channel)
    val latestOpen by rememberUpdatedState(open)
    val routes = remember(channel.id) {
        TGChatRoutes(comments = { latestOpen(TGModernRoute.Comments(latestChannel, it.id)) },
            profile = { latestOpen(TGModernRoute.Profile(it)) })
    }
    CompositionLocalProvider(LocalTGChatRoutes provides routes) {
        TGChatAudioProvider(store) {
            TGTranslationProvider(store) {
                val conversation = if (comments != null) rememberComments(store, channel.id, comments, channel.name)
                    else rememberConversation(store, channel.id, topic, retainPreview = true)
                TGProtectedWindow(channel.protected || conversation?.messages?.any { it.protected } == true)
                TGChatThemeProvider(store, conversation?.peer ?: channel.id) {
                    TGVideoLayer(store, conversation) {
                        TGSavedTagProvider(store, channel.isSelf, conversation) {
                            TGMessageMenuHost(store, conversation, modern = true) { menu ->
                                TGModernChatScreenBody(store, chats, channel, open, close, topic, comments, conversation, menu)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun TGModernChatScreenBody(store: TGStore, chats: TGChatsState, channel: TGChat, open: (TGModernRoute) -> Unit, close: () -> Unit,
                                   topic: TGForumTopic?, comments: Long?, conversation: TGConversationState?, menu: TGMessageMenuState) {
    val theme = LocalTGTheme.current
    val audio = LocalTGChatAudio.current
    val video = LocalTGVideo.current
    // In a post's comments the messages are its discussion group's (their pictures and polls are there).
    val group = conversation?.peer
    val chat = if (comments == null) channel
        else remember(group, channel.name) { TGChat(id = group ?: channel.id, name = channel.name, kind = "group") }
    // Phase 3j: the chat's «⋯» menu and «Clear history», «Leave» or «Delete chat» asked for there.
    var more by remember { mutableStateOf(false) }
    var ending by remember { mutableStateOf<TGEnding?>(null) }
    // In a topic: its name (as the core last said it) over the group's.
    val shownTopic = conversation?.topic ?: topic
    val shell by store.state.collectAsState()
    val sender = rememberTGComposerSender(store, chat, shell, conversation)
    val typing = chats.typing(chat.id)
    var viewer by remember { mutableStateOf<TGViewerRequest?>(null) }
    // Phase 3c: the pinned messages' menu and the question before deleting the chosen messages.
    var pinnedMenu by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf(false) }
    val list = key(channel.id, topic?.id, comments) { rememberLazyListState() }
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    val clipboard = LocalClipboardManager.current
    // 5.1.1: Telegram's search in the chat; back ends it first.
    val finder = store.conversation.finder
    val searching = rememberChatSearching(store, conversation)
    TGChatSearchBack(finder, searching)
    val saved = rememberSavedNavigation(store, chat.isSelf && comments == null && shownTopic == null,
        conversation?.focus, conversation?.focusRevision ?: 0)
    val goBack: () -> Unit = { if (saved?.history == true) saved.back() else close() }
    // Phase 3l: the chat's own background (or the interface's picture).
    Box(Modifier.fillMaxSize()) { TGChatBackdropView(store, chat.id) }
    Column(Modifier.fillMaxSize().imePadding()) content@{
        val lines = rememberChatLines(conversation)
        val lit = rememberLitMessage(list, conversation, lines)
        // 4.0.2: with «Transparente» and «Translúcido» the messages run up to the top, under a pill and circles
        // of glass instead of a bar.
        val headerBlur = theme.presentation.telegramBlur && theme.presentation.chatTopGradient
        val glassChat = theme.glassChat || headerBlur
        val density = LocalDensity.current
        var glassTop by remember { mutableStateOf(0.dp) }
        // What scrolls under them, blurred behind them (Android 12 and later).
        val backdrop = rememberTGGlassBackdrop().takeIf { glassChat }
        val hero = LocalTGHero.current
        var photoBounds by remember { mutableStateOf<androidx.compose.ui.geometry.Rect?>(null) }
        val top: @Composable () -> Unit = header@{
        // 4.0.1: «Modo transparente»: the header is an island of glass.
        val headerBar = Modifier.fillMaxWidth()
            .then(if (headerBlur) Modifier.tgHeaderBlur(backdrop, theme.background).padding(bottom = 8.dp)
                else if (theme.presentation.chatTopGradient) Modifier.tgChatHeaderShade(theme) else Modifier)
            .then(if (glassChat) Modifier.padding(horizontal = 8.dp, vertical = 6.dp)
                else if (theme.presentation.chatTopGradient && !theme.transparent) Modifier
                else if (theme.transparent) Modifier.padding(horizontal = 10.dp, vertical = 6.dp)
                .tgGlass(theme, RoundedCornerShape(26.dp)) else Modifier.tgPanel(theme, theme.fill(theme.bar)))
            .heightIn(min = 60.dp).padding(horizontal = if (glassChat) 0.dp else 4.dp)
        // 5.1.1: while searching, the arrow back and the field take the place of the chat's name and buttons.
        TGChatSearchSwap(searching, "header", search = {
            TGModernChatSearchHeader(store, finder, headerBar,
                field = if (glassChat) Modifier.padding(start = 6.dp).tgGlass(theme, RoundedCornerShape(percent = 50), backdrop) else Modifier,
                circle = if (glassChat) Modifier.tgGlass(theme, CircleShape, backdrop) else Modifier)
        }) {
        Row(headerBar, verticalAlignment = Alignment.CenterVertically) {
            IconButton(goBack, if (glassChat) Modifier.tgGlass(theme, CircleShape, backdrop) else Modifier) {
                Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong)
            }
            if (glassChat) Spacer(Modifier.width(6.dp))
            Box(Modifier.weight(1f), contentAlignment = theme.presentation.chatHeaderAlign.center) {
            val profile = Modifier.clickable(role = Role.Button, onClickLabel = store.t("Profile")) {
                // 4.3 (point 16): the card grows out of the header's photo.
                if (shownTopic == null) photoBounds?.let { hero?.markAt(channel.id, it) }
                open(TGModernRoute.Profile(channel, fromChat = true))
            }
            Row((if (glassChat) Modifier.heightIn(min = 48.dp).tgGlass(theme, RoundedCornerShape(percent = 50), backdrop)
                    else Modifier.fillMaxWidth().heightIn(min = 60.dp).clip(RoundedCornerShape(12.dp)))
                .then(if (saved == null) profile else Modifier)
                .then(if (glassChat) Modifier.padding(start = 4.dp, end = 16.dp) else Modifier),
                verticalAlignment = Alignment.CenterVertically) {
                if (shownTopic != null) TGTopicIcon(store, shownTopic, 40.dp)
                else Box(Modifier.onGloballyPositioned { photoBounds = it.boundsInRoot() }
                    .then(if (saved == null) Modifier else profile)) { TGModernChatAvatar(store, channel, 40.dp) }
                Spacer(Modifier.size(10.dp))
                Column((if (glassChat) Modifier.weight(1f, fill = false) else Modifier.weight(1f))
                    .then(if (saved == null) Modifier else Modifier.heightIn(min = 44.dp)
                        .clickable(role = Role.Button, onClickLabel = store.t(saved.choice)) { saved.display(!saved.chats, persist = false) }),
                    verticalArrangement = Arrangement.Center, horizontalAlignment = theme.presentation.chatHeaderAlign.horizontal) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                    if (comments == null && shownTopic == null) TGVerificationIcon(store, chat.verificationIcon)
                    val peerTitle = if (comments == null && shownTopic == null && !chat.isSelf)
                        theme.peer(shell.peerPalette.apply(chat.peerStyle)).nameColor(theme.dark) else null
                    TGInlineLabel(store, if (comments != null) store.t("Comments") else shownTopic?.title ?: if (chat.isSelf) store.t("Saved Messages") else chat.name,
                        chat.nameEmoji, if (comments == null && shownTopic == null) chat.emojiStatus else null,
                        modifier = Modifier.semantics { heading() }, style = theme.style(TGTextStyle.HEADLINE, bold = true,
                            color = peerTitle ?: theme.title, brush = if (peerTitle == null) theme.titleBrush else null).copy(textAlign = theme.presentation.chatHeaderAlign.text), maxLines = tgReadableLines(),
                        overflow = TextOverflow.Ellipsis)
                    }
                    val status = when {
                        saved != null -> saved.source?.title(store)
                        comments != null || shownTopic != null -> channel.name
                        typing -> store.t("Typing…")
                        chat.activeUsers != null -> store.botAudience(chat.activeUsers)
                    !conversation?.status.isNullOrEmpty() -> conversation!!.status
                        chat.online -> store.t("Online")
                        // 5.1: an empty line of the same height until the core's header says there is none: the
                        // header grew (and the chat moved down) when the status came.
                        conversation?.headed != true && !chat.isSelf -> ""
                        else -> null
                    }
                    AnimatedContent(status, transitionSpec = { fadeIn(theme.spring()) togetherWith fadeOut(theme.spring()) },
                        label = "status") { text ->
                        if (text != null) Text(text.ifEmpty { "\u00A0" }, style = theme.style(TGTextStyle.CAPTION,
                            color = if (typing) theme.strong else theme.secondary), textAlign = theme.presentation.chatHeaderAlign.text, maxLines = tgReadableLines())
                    }
                }
            }
            }
            if (glassChat) Spacer(Modifier.width(6.dp))
            Row(if (glassChat) Modifier.tgGlass(theme, RoundedCornerShape(percent = 50), backdrop) else Modifier,
                verticalAlignment = Alignment.CenterVertically) {
            if (comments == null && shownTopic == null) TGWindowHeaderButton(store, chat, modern = true)
            // Phase 3k: a secret chat's key and timer (app.js chatView's 🔒).
            if (chat.kind == "secret" && comments == null) {
                IconButton({ scope.launch { store.secrets.show(chat) } }) {
                    Icon(Icons.Filled.Lock, store.t("Clave de cifrado y autodestrucción"), tint = theme.controlStrong)
                }
            }
            // Phase 3i: «Buscar en el chat» (app.js searchInChat). 5.1.1: Telegram's, in the chat itself, unless
            // «Classic in-chat search» keeps the sheet.
            IconButton({
                if (saved != null) saved.browse(null)
                else store.conversation.findInChat(classic = theme.presentation.classicChatSearch)
            }) {
                Icon(Icons.Filled.Search, store.t(if (saved == null) "Buscar en el chat" else "Search Saved Messages"), tint = theme.controlStrong)
            }
            // Phase 3j: the chat itself (not a topic nor a post's comments): its linked discussion, and to clear,
            // leave or delete it (app.js conversationMenu).
            if (comments == null && shownTopic != null) Box {
                IconButton({ more = true }) { Icon(Icons.Filled.MoreVert, store.t("More options"), tint = theme.controlStrong) }
                TGChatPopup(more, { more = false }) {
                    theme.presentation.menu(TGActionMenu.Conversation).arrange(chat.panelItems().map { (page, label) ->
                        page to TGSystemItem(store.t(label), TGModernIcons.Chat) { store.openPanel(page, chat.id, shownTopic.id) }
                    }).ifEmpty { listOf(TGSystemItem(store.t("Cancelar"), Icons.Filled.Close) {}) }
                }
            }
            if (comments == null && shownTopic == null) Box {
                IconButton({ more = true }) { Icon(Icons.Filled.MoreVert, store.t("More options"), tint = theme.controlStrong) }
                TGChatPopup(more, { more = false }) {
                    theme.presentation.menu(TGActionMenu.Conversation).arrange(buildList {
                        if (saved != null) {
                            add("as_messages" to TGSystemItem(saved.menuLabel(false), TGModernIcons.Chat) { saved.display(false) })
                            add("as_chats" to TGSystemItem(saved.menuLabel(true), TGModernIcons.Chat) { saved.display(true) })
                            add("search" to TGSystemItem(store.t("Buscar en el chat"), Icons.Filled.Search) {
                                saved.messages()
                                store.conversation.findInChat(classic = theme.presentation.classicChatSearch)
                            })
                        }
                        // 4.3: «Scheduled messages» left «Enviar»'s menu for the chat's own.
                        if (chat.kind != "secret") add("scheduled" to TGSystemItem(store.t(if (chat.isSelf) "Reminders" else "Scheduled messages"), TGModernIcons.Calendar) {
                            store.conversation.showTool(TGMessageTool.Scheduled)
                        })
                        if (chat.hasLink) add("discussion" to TGSystemItem(store.t("Debate vinculado"), TGModernIcons.Chat) {
                            scope.launch { store.chats.linkedDiscussion(chat)?.let { open(TGModernRoute.Chat(it)) } }
                        })
                        chat.panelItems().forEach { (page, label) ->
                            add(page to TGSystemItem(store.t(label), if (page == "calendar") TGModernIcons.Calendar else TGModernIcons.Chat) {
                                store.openPanel(page, chat.id)
                            })
                        }
                        store.chatTools(chat, inChat = true) { open(TGModernRoute.Chat(it)) }.forEach { tool ->
                            add(tool.menuId(chat) to TGSystemItem(tool.title(modern = true), tool.icon(), checked = true.takeIf { tool.checked }) {
                                store.launch(tool.work)
                            })
                        }
                        store.endings(chat).forEach { (label, asked) ->
                            val icon = if (asked.clear) Icons.Filled.Delete else Icons.AutoMirrored.Filled.ExitToApp
                            add((if (asked.clear) "clear" else "delete") to TGSystemItem(store.t(label), icon, danger = true) { ending = asked })
                        }
                    }).ifEmpty { listOf(TGSystemItem(store.t("Cancelar"), Icons.Filled.Close) {}) }
                }
            }
            }
        }
        }
        if (saved?.shown == true) return@header
        // The pinned messages under the bar: the latest one; a tap goes to it, or offers them all.
        TGVideoBar(store, chat)
        if (conversation?.preview == true) {
            TGPreviewStrip(store, Modifier.fillMaxWidth().then(if (glassChat) Modifier.padding(horizontal = 10.dp, vertical = 4.dp)
                    .tgGlass(theme, RoundedCornerShape(20.dp), backdrop) else Modifier.tgPanel(theme, theme.fill(theme.bar)))
                .padding(horizontal = 14.dp, vertical = 8.dp),
                theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush), theme.style(TGTextStyle.FOOTNOTE, bold = true, color = theme.strong))
        }
        // 5.1: the pinned bar slides in and out instead of pushing the chat down in one frame.
        val pinnedNow = conversation?.pinned.orEmpty()
        val pinnedKept = remember(channel.id, topic?.id, comments) { arrayOf(pinnedNow) }
        if (pinnedNow.isNotEmpty()) pinnedKept[0] = pinnedNow
        androidx.compose.animation.AnimatedVisibility(pinnedNow.isNotEmpty(),
            enter = androidx.compose.animation.expandVertically(theme.spring()) + fadeIn(theme.spring()),
            exit = androidx.compose.animation.shrinkVertically(theme.spring()) + fadeOut(theme.spring())) {
            val pinned = pinnedKept[0]
            val latest = pinned.firstOrNull() ?: return@AnimatedVisibility
            val count = pinned.size
            Box {
                Row(Modifier.fillMaxWidth().then(if (glassChat) Modifier.padding(horizontal = 10.dp, vertical = 4.dp)
                        .tgGlass(theme, RoundedCornerShape(20.dp), backdrop) else Modifier.tgPanel(theme, theme.fill(theme.bar)))
                    .clickable(role = Role.Button, onClickLabel = store.t("Go to message")) {
                        if (count > 1) pinnedMenu = true else scope.launch { store.conversation.jump(latest.id) }
                    }
                    .padding(horizontal = 14.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(TGModernIcons.Pin, null, tint = theme.strong, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(10.dp))
                    Box(Modifier.width(2.dp).height(30.dp).tgAccentFill(theme))
                    Spacer(Modifier.width(8.dp))
                    Column(Modifier.weight(1f)) {
                        Text(store.t("Pinned messages") + if (count > 1) " ($count)" else "",
                            style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = theme.strong), maxLines = tgReadableLines())
                        TGInlineLabel(store, latest.quote(), latest.emoji, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush), maxLines = tgReadableLines(),
                            overflow = TextOverflow.Ellipsis)
                    }
                    if (count > 1) Icon(Icons.Filled.Menu, null, tint = theme.secondary, modifier = Modifier.size(18.dp))
                }
                TGChatPopup(pinnedMenu, { pinnedMenu = false },
                    label = { index, text ->
                        TGInlineLabel(store, text, pinned.getOrNull(index)?.emoji.orEmpty(), style = theme.style(TGTextStyle.BODY),
                            maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
                    }) {
                    pinned.map { message ->
                        TGSystemItem(message.quote().take(60).ifEmpty { "…" }) {
                            scope.launch { store.conversation.jump(message.id) }
                        }
                    }
                }
            }
        }
        }
        if (saved?.shown == true) {
            top()
            TGSavedBrowser(saved, true, Modifier.weight(1f).fillMaxWidth())
            return@content
        }
        if (!glassChat) top()
        Box(Modifier.weight(1f).fillMaxWidth()) {
            val days = rememberDayLabels(store, shell.language)
            // 5.1: the rows' actions read the conversation when they run, and the bubbles get the chat without what
            // changes with each new message: every bubble on screen was composed again on any change of the chat.
            val shownConversation by rememberUpdatedState(conversation)
            val bubbleChat = rememberBubbleChat(chat)
            when {
                conversation == null || (conversation.loading && conversation.messages.isEmpty()) -> TGChatLoading(store)
                // 5.1: opening failed with nothing to show: «Retry», not «No messages» for ever.
                conversation.openFailed && lines.size == 0 -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    TGHistoryEdge(store.t("Retry"), busy = false) { store.conversation.retryOpen() }
                }
                lines.size == 0 -> TGEmptyConversation(store, chat, conversation)
                else -> TGRecomposeScope {
                    // The lifted bubble is still drawn by its original row. Do not move
                    // that row behind the menu or page a different chat under this one.
                    val follow = LocalTGChatActive.current && !LocalTGChatCovered.current && menu.lifted == null
                    val fadeNewest = if (follow) {
                        TGLoadOlder(store, list, lines.size)
                        TGLoadNewer(store, list, conversation)
                        TGPlaceUnread(store, list, conversation, lines)
                        !conversation.detached && TGFollowNewest(list, lines.key(0), conversation.focusRevision)
                    } else false
                    val unreadRow = conversation.firstUnread?.let { lines.rowMessage(it) }
                    // 5.1: no swipe to answer where there is no composer to answer in (not a member, a closed topic).
                    val answers = conversation.composes
                    LazyColumn(Modifier.fillMaxSize().tgGlassSource(backdrop), state = list, reverseLayout = true,
                        contentPadding = PaddingValues(start = 10.dp, end = 10.dp, top = 8.dp + if (glassChat) glassTop else 0.dp, bottom = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        items(lines.size, key = lines::key, contentType = lines::type) { index ->
                            when (val line = lines[index]) {
                                is TGChatLine.Message -> {
                                    val message = line.message
                                    val group = if (theme.tails) lines.bubbleGroup(index, line, bubbleChat.isSelf, unreadRow, pendingBubbles = true)
                                        else TGBubbleGroup.Alone
                                    val chosen = conversation.selection
                                    // Only a new arrival fades in. History and an outbox replacement
                                    // keep their measured position, with no transparent layer on every row.
                                    val arrival = if (index == 0 && fadeNewest)
                                        Modifier.animateItem(fadeInSpec = theme.spring(), placementSpec = null, fadeOutSpec = null)
                                    else Modifier
                                    // 4.3: an album is chosen when all its photos are.
                                    val whole = chosen != null && message.albumIds.all { it in chosen }
                                    val row = if (lit == message.id || whole)
                                        Modifier.background(theme.selected.copy(alpha = 0.6f), RoundedCornerShape(10.dp)) else Modifier
                                    // 5.1: the day over its first message and «Unread messages» over the first unread one,
                                    // in the row itself (the item's root, where its fade belongs).
                                    Column(arrival) {
                                        lines.dayStart(index, conversation.reachedStart)?.let { TGChatDivider(days.label(it)) }
                                        if (message.id == unreadRow) TGChatDivider(store.t("Unread messages"))
                                        if (chosen != null) {
                                            // While choosing: a mark before each message, and a tap chooses it. An album's
                                            // photos have a mark each: a tap on one chooses that photo alone.
                                            val picked = whole
                                            val toggle = {
                                                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                                store.conversation.toggleSelected(message.albumIds)
                                            }
                                            Box(if (message.visualAlbum) row.semantics { selected = picked }.clickable(role = Role.Checkbox, onClick = toggle) else row) {
                                                Row(verticalAlignment = Alignment.CenterVertically) {
                                                    if (!message.service) {
                                                        if (picked) Icon(Icons.Filled.CheckCircle, null, tint = theme.controlStrong, modifier = Modifier.size(24.dp))
                                                        else Box(Modifier.size(24.dp).padding(2.dp).border(2.dp, theme.secondary, CircleShape))
                                                        Spacer(Modifier.width(8.dp))
                                                    }
                                                    TGModernMessageView(store, bubbleChat, message, conversation.message(message.replyTo),
                                                        Modifier.weight(1f), group = group, picked = chosen,
                                                        pick = { id -> store.conversation.toggleSelected(listOf(id)) })
                                                }
                                                if (!message.visualAlbum) Box(Modifier.matchParentSize().semantics { selected = picked }
                                                    .clickable(role = Role.Checkbox, onClick = toggle))
                                            }
                                        } else {
                                            val anchor = remember(menu, message.id) { TGMessageAnchor(menu) }
                                            val reactor = message.albumReactor.id
                                            Box(row) {
                                                TGModernMessageView(store, bubbleChat, message, conversation.message(message.replyTo),
                                                    modifier = Modifier.tgSwipeToReply(!message.service && answers, shell.rtl) { store.conversation.reply(message.id) },
                                                    anchor = anchor, group = group, canReply = answers, menu = { shownConversation?.let { anchor.show(bubbleChat, message, it) } },
                                                    quickReact = { store.conversation.state.value.doubleTapReaction.let { value ->
                                                        scope.launch { store.conversation.react(reactor, value) } } },
                                                    react = { value -> scope.launch { store.conversation.react(reactor, value) } },
                                                    viewItem = { item ->
                                                        audio.stop()
                                                        video.stopPlayback()
                                                        viewer = tgChatViewer(store, bubbleChat, item)
                                                    },
                                                    holdItem = { item -> shownConversation?.let { anchor.show(bubbleChat, message, it, item.id) } },
                                                    view = {
                                                        val pack = message.packTool()
                                                        if (pack != null) store.conversation.showTool(pack) else {
                                                            audio.stop()
                                                            video.stopPlayback()
                                                            viewer = tgChatViewer(store, bubbleChat, message)
                                                        }
                                                    },
                                                    jump = { message.replyTo?.let { id ->
                                                        val source = message.quotePeer?.takeUnless { it == chat.id }
                                                        if (source == null) scope.launch { store.conversation.jump(id) }
                                                        else store.launch {
                                                            val target = store.chats.state.value.chat(source)
                                                                ?: TGChat(source, message.replySender.orEmpty())
                                                            open(TGModernRoute.Chat(target))
                                                            store.conversation.jumpWhenOpen(source, id)
                                                        }
                                                    } },
                                                    forward = { store.conversation.openForwardOrigin(message.id) { open(TGModernRoute.Chat(it)) } })
                                            }
                                        }
                                    }
                                }
                                is TGChatLine.Pending -> Column(if (theme.reduceMotion) Modifier
                                        else Modifier.animateItem(fadeInSpec = theme.spring(), placementSpec = null, fadeOutSpec = null)) {
                                    lines.dayStart(index, conversation.reachedStart)?.let { TGChatDivider(days.label(it)) }
                                    TGModernPendingView(store, line.pending, { work -> scope.launch { work() } },
                                        group = if (theme.tails) lines.bubbleGroup(index, line, bubbleChat.isSelf, unreadRow, pendingBubbles = true)
                                            else TGBubbleGroup.Alone)
                                }
                            }
                        }
                        // 5.0.1.1: the top of what is loaded says what lies above it, before the reader gets there:
                        // shown only once the request began, the row came a second before the page did.
                        if (conversation.messages.isNotEmpty() && !conversation.reachedStart) item(key = "older") {
                            TGOlderEdge(store, conversation)
                        } else if (conversation.reachedStart && !conversation.detached && conversation.messages.isNotEmpty()) {
                            item(key = "start") { TGHistoryEdge(store.t("Beginning of the conversation"), busy = false) }
                        }
                    }
                    // Back to the newest ones: 5.1: also once the reader scrolled up, not only after going to an old message.
                    TGUnreadControls(Modifier.align(Alignment.BottomEnd).padding(12.dp), if (glassChat) glassTop else 0.dp) {
                        TGUnreadReactions(store, chats.chat(chat.id) ?: chat, conversation, lines, list, lit,
                            !searching && menu.lifted == null && viewer == null && !more && !pinnedMenu,
                            if (glassChat) glassTop else 0.dp)
                        androidx.compose.animation.AnimatedVisibility(rememberShowsDown(list, conversation.detached),
                            enter = fadeIn(theme.spring()), exit = fadeOut(theme.spring())) {
                            Box(Modifier.size(42.dp).clip(CircleShape).background(theme.fill(theme.panel))
                                .clickable(role = Role.Button, onClickLabel = store.t("Bajar")) { scope.launch { tgGoDown(store, list, theme.reduceMotion) } },
                                contentAlignment = Alignment.Center) {
                                Icon(Icons.Filled.KeyboardArrowDown, store.t("Bajar"), tint = theme.controlStrong)
                            }
                        }
                    }
                }
            }
            // 5.1.1: the results as a list, over the messages (under the glass header when there is one).
            if (searching && finder.listing) TGRecomposeScope {
                TGChatSearchResults(store, finder, modern = true, Modifier.matchParentSize(), top = if (glassChat) glassTop else 0.dp)
            }
            if (glassChat) Column(Modifier.align(Alignment.TopCenter).fillMaxWidth()
                .onSizeChanged { glassTop = with(density) { it.height.toDp() } }) { top() }
            TGRecomposeScope { TGFloatingVideo(store, Modifier.matchParentSize().padding(top = if (glassChat) glassTop else 0.dp)) }
        }
        // 5.1.1: while searching, the bar of results takes the place of the composer (or «Join», the selection's tools,
        // or why one cannot write).
        if (conversation != null) TGChatSearchSwap(searching, "composer", search = { TGChatSearchBar(store, finder, modern = true) }) {
            val chosen = conversation.selection
            val readOnly = conversation.readOnly
            if (conversation.awaitingThread) Unit
            else if (chosen == null && conversation.canJoin && conversation.topic == null) {
                TGJoinBar(store, conversation, modern = true)
            } else if (chosen == null && readOnly != null) {
                // 5.1: a chat one cannot write in says why (a channel one reads offers to mute it) instead of a composer.
                TGReadOnlyBar(store, chat, readOnly, modern = true)
            } else if (chosen == null && !conversation.canWrite) {
                // A closed topic, or one deleted while it was open.
                Row(Modifier.fillMaxWidth().tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 16.dp, vertical = 14.dp),
                    horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Filled.Lock, null, tint = theme.secondary, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(8.dp))
                    Text(store.t(if (conversation.topicGone) "This topic is no longer available." else "No puedes enviar mensajes a este tema"),
                        style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush))
                }
            } else if (chosen == null) TGModernComposer(store, chat, conversation, menu, sender) else {
                // While choosing: how many, select all and cancel; then copy, forward, save and delete.
                val picked = conversation.selected
                val order = theme.presentation.menu(TGActionMenu.MessageSelection)
                Column(Modifier.fillMaxWidth().tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 16.dp, vertical = 6.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(store.t("Selected") + ": " + chosen.size, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true),
                            maxLines = tgReadableLines(), modifier = Modifier.weight(1f))
                        if (!order.customized) TextButton({ store.conversation.selectAll() }) {
                            Text(store.t("Select all"), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.controlStrong, brush = theme.controlStrongBrush), maxLines = tgReadableLines())
                        }
                        TextButton({ store.conversation.clearSelection() }) {
                            Text(store.t("Cancelar"), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.controlStrong, brush = theme.controlStrongBrush), maxLines = tgReadableLines())
                        }
                    }
                    val buttons = TGEditableMenu().apply {
                        if (order.customized) row("select_all").item(store.t("Select all"), Icons.Filled.CheckCircle) {
                            store.conversation.selectAll()
                        }
                        if (!chat.protected && picked.none { it.protected }) row("copy").item(store.t("Copy text"), TGModernIcons.Copy) {
                            clipboard.setText(AnnotatedString(store.conversation.transcript(picked, chat)))
                            store.showToast(store.t("Copiado."))
                            store.conversation.clearSelection()
                        }
                        if (chat.forwards(picked)) {
                            row("forward").item(store.t("Forward message"), TGModernIcons.Forwarded) {
                                store.sharing.show(TGShareRequest.Messages(chat.id, picked.map { it.id }))
                                store.conversation.clearSelection()
                            }
                            row("save_messages").item(store.t("Save to Saved Messages"), TGModernIcons.Bookmark) {
                                scope.launch { if (store.conversation.saveToSaved(picked.map { it.id })) store.conversation.clearSelection() }
                            }
                        }
                        if (chat.deletesForMe() || picked.all { chat.deletesForEveryone(it) }) {
                            row("delete").item(store.t("Eliminar"), Icons.Filled.Delete, danger = true) { deleting = true }
                        }
                    }.ordered(order)
                    if (buttons.isNotEmpty()) BoxWithConstraints(Modifier.fillMaxWidth()) {
                        val overflow = maxWidth < 48.dp * buttons.size
                        Row(if (overflow) Modifier.horizontalScroll(rememberScrollState()) else Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceEvenly) {
                            buttons.forEach { option ->
                                IconButton(option.action) {
                                    Icon(requireNotNull(option.icon), option.text, tint = if (option.danger) theme.danger else theme.controlStrong)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    viewer?.let { request ->
        TGViewer(store, request, modern = true, jumpInChat = { id ->
            val revision = shell.revision
            store.launch { jumpFromGallery(store, revision, request.peer, channel.id, topic?.id, comments, id) }
        }) { viewer = null }
    }
    // Phase 3f: an article read whole.
    conversation?.reading?.let { reading -> TGArticleSheet(store, chat.id, reading, modern = true) { store.conversation.read(null) } }
    // Phase 3g: what the message's menu or the outbox raised.
    TGMessageTools(store, conversation, modern = true) { work -> scope.launch { work() } }
    ending?.let { asked ->
        TGEndingQuestion(store, asked, modern = true, scope = scope, onDismiss = { ending = null }) { if (!it.clear) close() }
    }
    if (deleting && conversation != null) {
        val picked = conversation.selected
        val go: (Boolean) -> Unit = { everyone ->
            deleting = false
            scope.launch { store.conversation.deleteSelected(everyone) }
        }
        val title = store.t("Selected") + ": " + picked.size
        val options = buildList {
            if (chat.deletesForMe()) add(TGSystemItem(store.t("Delete for me"), danger = true) { go(false) })
            if (picked.all { chat.deletesForEveryone(it) }) {
                add(TGSystemItem(store.t("Delete for everyone"), danger = true) { go(true) })
            }
        }
        TGModernMaterial {
            AlertDialog(
                onDismissRequest = { deleting = false },
                containerColor = theme.fill(theme.panel),
                title = { Text(title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush)) },
                confirmButton = {
                    Column(horizontalAlignment = Alignment.End) {
                        options.forEach { option ->
                            TextButton(option.action) {
                                Text(option.text, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.danger))
                            }
                        }
                        TextButton({ deleting = false }) {
                            Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                        }
                    }
                },
            )
        }
    }
}

/** A file, song or voice message: its icon and name (a tap opens it) and a menu to open, save or share. */
@Composable
private fun TGModernFileBox(store: TGStore, peer: Long, message: TGMessage, ink: Color, quiet: Color) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var more by remember { mutableStateOf(false) }
    val exportable = !message.protected && store.chats.state.value.chat(peer)?.protected != true
    val start: (String) -> Unit = { action -> scope.launch { store.downloads.start(peer, message, action) } }
    Row(Modifier.padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        if (message.kind == "audio") {
            Column(Modifier.weight(1f)) {
                Text(message.fileLabel(store), style = theme.style(TGTextStyle.BODY, color = ink), maxLines = 2,
                    overflow = TextOverflow.Ellipsis)
                TGChatAudioControls(store, peer, message, ink, modern = true)
            }
        } else {
            Row(
                Modifier.weight(1f, fill = false).clip(RoundedCornerShape(10.dp))
                    .clickable(enabled = exportable, role = Role.Button, onClickLabel = store.t("Open")) { start("file") }.padding(2.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(TGModernIcons.File, null, tint = ink,
                    modifier = Modifier.size(40.dp).background(ink.copy(alpha = 0.12f), CircleShape).padding(9.dp))
                Spacer(Modifier.size(10.dp))
                Text(message.fileLabel(store), style = theme.style(TGTextStyle.BODY, color = ink), maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
        }
        if (exportable) Box {
            IconButton({ more = true }, Modifier.semantics { contentDescription = store.t("Más") }) {
                Icon(Icons.Filled.MoreVert, null, tint = quiet)
            }
            TGChatPopup(more, { more = false }, label = { _, text ->
                Text(text, style = theme.style(TGTextStyle.BODY))
            }) {
                listOf("Open" to "file", "Save" to "save", "Share" to "share").map { (key, action) ->
                    TGSystemItem(store.t(key)) { start(action) }
                }
            }
        }
    }
}

/** A message: a bubble (or the web's plain line without «Burbujas»), a centred note for services. */
@Composable
private fun TGModernMessageView(
    store: TGStore, chat: TGChat, message: TGMessage, replied: TGMessage?, modifier: Modifier = Modifier,
    menu: (() -> Unit)? = null, quickReact: () -> Unit = {}, react: (String) -> Unit = {}, view: (() -> Unit)? = null,
    anchor: TGMessageAnchor? = null, canReply: Boolean = false,
    group: TGBubbleGroup = TGBubbleGroup.Alone,
    /** Goes to the message this one answers. */
    jump: (() -> Unit)? = null,
    /** 5.1.1: opens the chat or channel it was forwarded from («Reenviado de X»). */
    forward: (() -> Unit)? = null,
    /** 4.3: opens one picture of an album in the viewer, and a picture's long press (the menu, knowing which). */
    viewItem: ((TGMessage) -> Unit)? = null,
    holdItem: ((TGMessage) -> Unit)? = null,
    /** 4.3: while choosing messages, the chosen ones; an album's pictures can then be chosen one by one. */
    picked: Set<Long>? = null,
    pick: ((Long) -> Unit)? = null,
) {
    val theme = LocalTGTheme.current
    val haptic = LocalHapticFeedback.current
    // 4.3: an album shows the text of its first photo that has one, and the reactions of the one that has them.
    val shown = message.albumCarrier
    val reactions = message.albumReactor.reactions
    if (message.service) {
        Column(modifier.fillMaxWidth().padding(vertical = 4.dp), horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(message.text, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush),
                modifier = Modifier.clip(RoundedCornerShape(12.dp)).background(theme.fill(theme.panel))
                    .padding(horizontal = 10.dp, vertical = 4.dp))
            // Phase 3s: a conference invitation (a service message from Telegram) can be joined from here.
            if (message.kind == "conference") TGConferenceButton(store, chat.id, message.id, modern = true)
        }
        return
    }
    val author = theme.peer(store.peerPalette.apply(message.authorStyle(chat)))
    val round = message.round || message.kind == "round"
    val photo = tgPhotoGeometry(store, message)
    val overlayTime = photo != null && theme.bubbles && shown.body.isEmpty() && message.keyboard.isEmpty()
    val emoji = remember(message.body, message.formats, message.kind, message.emoji) { message.largeEmoji() }.takeIf { theme.presentation.largeEmoji }
    val effect = rememberMessageEffect(store, chat.id, message, emoji)
    val bare = round || emoji != null || message.kind == "sticker" && message.body.isEmpty()
    val bubble = theme.chatShape(message.out, modern = true, group = group, bare = bare)
    val tailSpace = if (theme.tails && !bare) 6.dp else 0.dp
    val filled = theme.bubbles && message.out && !bare
    // A user-selected text colour wins even with a gradient or a plain line.
    val chosen = (if (message.out) theme.bubbleOut else theme.bubbleIn)?.takeIf { theme.bubbles && !bare }
    val ink = theme.bubbleInk(message.out, theme.bubbles && !bare) ?: if (filled) theme.background else theme.text
    val tinted = filled || chosen != null
    val accent = if (message.out) theme.chatColors?.outbox else theme.chatColors?.accent
    val quiet = theme.metadataInk(message.out) ?: if (tinted) accent ?: ink.copy(alpha = 0.72f) else theme.muted
    Box(modifier.fillMaxWidth(), contentAlignment = if (message.out && theme.bubbles) Alignment.CenterEnd else Alignment.CenterStart) {
        Column(
            Modifier.then(if (photo != null) Modifier.width(photo.width.dp + 4.dp + tailSpace) else Modifier.widthIn(max = 330.dp)).tgMessageSource(anchor)
                .clip(bubble)
                .tgChatBubble(theme, message.out && !bare, when {
                    bare -> Color.Transparent
                    chosen != null -> chosen
                    filled -> theme.strong
                    theme.bubbles -> theme.fill(theme.panel)
                    else -> Color.Transparent
                }).tgTailInset(bubble)
                .then(if (message.out && !theme.bubbles && !bare) Modifier.drawBehind {
                    drawLine(theme.line, Offset(1.5.dp.toPx(), 0f), Offset(1.5.dp.toPx(), size.height),
                        strokeWidth = 3.dp.toPx(), cap = StrokeCap.Round)
                } else Modifier)
                .then(if (menu == null) Modifier else Modifier.semantics(mergeDescendants = true) {
                    onClick(store.t("More options")) { menu(); true }
                    customActions = buildList {
                        if (canReply) add(CustomAccessibilityAction(store.t("Responder")) { store.conversation.reply(message.id); true })
                        add(CustomAccessibilityAction(store.t("React")) { quickReact(); true })
                    }
                }.combinedClickable(
                    onClick = { effect?.restart() },
                    onDoubleClick = quickReact,
                    onLongClick = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); menu() },
                    onLongClickLabel = store.t("More options"),
                ))
                .then(if (photo != null) Modifier.padding(2.dp) else Modifier.padding(horizontal = 12.dp, vertical = 7.dp)),
            verticalArrangement = Arrangement.spacedBy(3.dp),
        ) {
            if (!theme.bubbles || (!message.out && chat.kind == "group") || message.attribution.isNotEmpty()) {
                Text(if (message.attribution.isBlank()) message.who(store, chat) else message.who(store, chat) + " · " + message.attribution, style = theme.style(TGTextStyle.SUBHEADLINE, bold = true,
                    color = author.nameColor(theme.dark) ?: accent ?: theme.strong), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis,
                    modifier = if (photo != null) Modifier.padding(horizontal = 8.dp, vertical = 4.dp) else Modifier)
            }
            message.forwarded?.let {
                Row(Modifier.tgForwardHeader(store, forward, menu), verticalAlignment = Alignment.CenterVertically) {
                    Icon(TGModernIcons.Forwarded, null, tint = quiet, modifier = Modifier.size(14.dp))
                    Spacer(Modifier.width(4.dp))
                    // 5.1: who it came from, when Telegram says («reenviado · Python News»).
                    Text(store.t("reenviado") + (message.forwardFrom?.let { from -> " · $from" } ?: ""),
                        style = theme.style(TGTextStyle.FOOTNOTE, color = quiet, brush = theme.metadataBrush(message.out)), maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis)
                }
            }
            if (message.replyTo != null) {
                TGReplyPreview(store, chat, replied, message, modern = true, fallback = if (tinted) ink else theme.strong,
                    quiet = quiet, jump = jump, menu = menu)
            }
            val aboveMedia = shown.captionAbove && shown.visual && shown.webpage == null && shown.poll == null && emoji == null
            if (aboveMedia && shown.body.isNotEmpty()) Box(
                Modifier.align(theme.presentation.messageAlign.horizontal)
                    .then(if (photo != null) Modifier.padding(horizontal = 8.dp, vertical = 3.dp) else Modifier)) {
                TGMessageBody(store, shown, theme.messageBody(ink, message.out),
                    linkColor = accent ?: if (tinted) ink else theme.strong, quiet = quiet, quoteStyle = author)
            }
            if (shown.captionAbove) message.webpage?.let { page ->
                TGLinkPreviewCard(store, chat, message, page, author, modern = true, fallback = if (tinted) ink else theme.strong,
                    ink = ink, menu = menu)
            }
            if (message.round || message.kind == "round") {
                TGVideoNote(store, chat, message, menu, quickReact)
                if (message.transcriptOpen) Box(Modifier.padding(top = 6.dp)
                    .background(theme.panel.copy(alpha = 0.9f), RoundedCornerShape(14.dp)).padding(10.dp)) {
                    TGTranscript(store, message, theme.text)
                }
            } else if (message.visualAlbum || message.visual) Box {
                if (message.visualAlbum) {
                    TGAlbumGrid(store, chat.id, message.albumItems, photo?.width?.dp ?: 280.dp, fill = ink.copy(alpha = 0.08f), ink = quiet,
                        shape = RoundedCornerShape(10.dp), modern = true, open = { viewItem?.invoke(it) },
                        hold = holdItem ?: menu?.let { m -> { _: TGMessage -> m() } }, picked = picked, pick = pick)
                } else if (message.visual) {
                    TGMediaPreview(store, chat.id, message, photo?.width?.dp ?: if (message.kind == "sticker") 150.dp else 280.dp,
                        photoHeight = photo?.height?.dp, fit = photo?.fit == true,
                        fill = ink.copy(alpha = 0.08f), ink = quiet, shape = RoundedCornerShape(10.dp), modern = true,
                        modifier = if (view != null && (message.viewable || message.packTool() != null)) Modifier.combinedClickable(
                            onClick = if (effect == null) view else effect::restart,
                            onLongClick = { if (menu != null) { haptic.performHapticFeedback(HapticFeedbackType.LongPress); menu() } },
                            onClickLabel = store.t(if (message.viewable) "Open" else "View pack"),
                        ) else Modifier)
                }
                if (overlayTime) TGPhotoClock(store, message)
            }
            if (message.albumItems.size > 1 && !message.visualAlbum) TGAlbumFiles(message.albumItems) {
                TGModernFileBox(store, chat.id, it, ink, quiet)
            } else if (message.fileBox) TGModernFileBox(store, chat.id, message, ink, quiet)
            // A poll is drawn instead of its text (app.js: !message.poll).
            val poll = message.poll
            if (poll != null) TGPollBox(store, chat.id, message, poll, modern = true, ink = ink, quiet = quiet)
            else if (emoji != null) TGLargeEmoji(store, emoji, message)
            else if (!aboveMedia && shown.body.isNotEmpty()) Box(
                Modifier.align(theme.presentation.messageAlign.horizontal)
                    .then(if (photo != null) Modifier.padding(horizontal = 8.dp, vertical = 3.dp) else Modifier)) {
                TGMessageBody(store, shown, theme.messageBody(ink, message.out),
                    linkColor = accent ?: if (tinted) ink else theme.strong, quiet = quiet, quoteStyle = author)
            }
            if (!shown.captionAbove) message.webpage?.let { page ->
                TGLinkPreviewCard(store, chat, message, page, author, modern = true, fallback = if (tinted) ink else theme.strong,
                    ink = ink, menu = menu)
            }
            if (message.effectId.isNotBlank()) {
                Text(message.effectEmoji.ifBlank { "✦" }, style = theme.style(TGTextStyle.BODY),
                    modifier = Modifier.clickable(role = Role.Button, onClickLabel = store.t("Message effects")) {
                        effect?.restart()
                    }.padding(horizontal = 8.dp, vertical = 4.dp))
            }
            if (message.keyboard.isNotEmpty()) TGBotKeyboard(store, message, modern = true, ink = if (tinted) ink else null)
            if (message.kind == "article") TGArticleButton(store, message, modern = true, ink = if (tinted) ink else null)
            if (message.kind == "conference") TGConferenceButton(store, chat.id, message.id, modern = true, ink = if (tinted) ink else null)
            TGCommentsButton(store, message, modern = true, ink = if (tinted) ink else null)
            if (reactions.isNotEmpty()) {
                val haptics = androidx.compose.ui.platform.LocalHapticFeedback.current
                Row(Modifier.tgReactionPulse(message).horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    reactions.forEach { reaction ->
                        // Phase 3h: a custom emoji reaction shows its picture.
                        val style = theme.style(TGTextStyle.FOOTNOTE, bold = reaction.chosen,
                            color = if (!reaction.chosen) ink else if (tinted) chosen ?: theme.strong else theme.background)
                        Row(Modifier.clip(CircleShape)
                                .background(if (reaction.chosen) (if (tinted) ink else theme.strong) else ink.copy(alpha = 0.1f))
                                // 4.3 (point 10): a long press lists who reacted.
                                .combinedClickable(role = Role.Button, onLongClickLabel = store.t("Reactions"), onLongClick = {
                                    haptics.performHapticFeedback(androidx.compose.ui.hapticfeedback.HapticFeedbackType.LongPress)
                                    if (chat.isSelf && message.albumReactor.savedTags.isNotEmpty())
                                        store.conversation.showTool(TGMessageTool.SavedTags(chat.id, message.albumReactor))
                                    else store.conversation.showReactors(message.albumReactor, reaction.value)
                                }) { react(reaction.value) }
                                .padding(horizontal = 8.dp, vertical = 3.dp),
                            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(3.dp)) {
                            TGReactionEmoji(store, reaction.value, style, 17.dp)
                            TGReactionCaption(message, reaction, style)
                        }
                    }
                }
            }
            // A standalone sticker has no bubble behind its time. Give it contrast on any wallpaper.
            val footer = if (bare) theme.metadataInk(message.out) ?: Color.White else quiet
            if (!overlayTime) Row(Modifier.align(Alignment.End)
                .then(if (photo != null) Modifier.padding(end = 6.dp, bottom = 3.dp) else Modifier)
                .then(if (bare) Modifier.background(Color.Black.copy(alpha = 0.6f), CircleShape)
                .padding(horizontal = 7.dp, vertical = 2.dp) else Modifier), verticalAlignment = Alignment.CenterVertically) {
                if (message.edited) Text(store.t("editado") + " ", style = theme.style(TGTextStyle.CAPTION2, color = footer, brush = theme.metadataBrush(message.out)))
                Text(message.displayTime(), style = theme.style(TGTextStyle.CAPTION2, color = footer, brush = theme.metadataBrush(message.out)))
                if (message.out) {
                    Spacer(Modifier.width(4.dp))
                    Icon(if (message.read) TGModernIcons.Read else Icons.Filled.Check,
                        null, tint = footer, modifier = Modifier.size(15.dp))
                }
            }
        }
        TGMessageEffect(store, message.out && theme.bubbles, effect)
    }
}

/** A message on its way: my bubble, faded, with the clock (or the warning and its error). Once it is not
 *  going, touching it offers when it was written, «Reintentar», «Editar» and «Eliminar» (app.js drawOutbox). */
@Composable
private fun TGModernPendingView(store: TGStore, pending: TGPending, run: (suspend () -> Unit) -> Unit,
                                modifier: Modifier = Modifier, group: TGBubbleGroup = TGBubbleGroup.Alone) {
    val theme = LocalTGTheme.current
    val filled = theme.bubbles
    val bubble = theme.chatShape(true, modern = true, group = group)
    val ink = theme.bubbleInk(true) ?: if (filled) theme.background else theme.text
    val metadata = theme.metadataInk(true) ?: ink.copy(alpha = 0.72f)
    var open by remember { mutableStateOf(false) }
    Box(modifier.fillMaxWidth(), contentAlignment = if (theme.bubbles) Alignment.CenterEnd else Alignment.CenterStart) {
        Box {
            Column(
                Modifier.widthIn(max = 330.dp).alpha(if (pending.failed) 1f else 0.75f).clip(bubble)
                    .tgChatBubble(theme, true, if (filled) theme.bubbleOut ?: theme.strong else Color.Transparent).tgTailInset(bubble)
                    .clickable(enabled = pending.settled, role = Role.Button, onClickLabel = store.t("More options")) { open = true }
                    .semantics(mergeDescendants = true) { stateDescription = pending.note(store) }
                    .padding(horizontal = 12.dp, vertical = 7.dp),
            ) {
                if (pending.senderName.isNotBlank()) Text(pending.senderName, style = theme.style(TGTextStyle.CAPTION, color = ink))
                if (pending.text.isNotEmpty()) TGMessageText(theme, pending.text, theme.messageBody(ink, true))
                Row(Modifier.align(Alignment.End), verticalAlignment = Alignment.CenterVertically) {
                    if (pending.files) Icon(TGModernIcons.Attach, null, tint = metadata, modifier = Modifier.padding(end = 4.dp).size(15.dp))
                    if (pending.failed && pending.error.isNotEmpty()) {
                        Text(pending.error + " ", style = theme.style(TGTextStyle.CAPTION2, color = if (filled) ink else theme.danger), maxLines = tgReadableLines())
                    }
                    Icon(if (pending.failed) Icons.Filled.Warning else TGModernIcons.Clock, null,
                        tint = if (pending.failed && !filled) theme.danger else metadata, modifier = Modifier.size(15.dp))
                }
            }
            TGChatPopup(open && pending.settled, { open = false }, rounded = true) {
                buildList {
                    add(TGSystemItem(pending.note(store), enabled = false) {})
                    if (pending.failed) add(TGSystemItem(store.t("Reintentar"), Icons.Filled.Refresh) {
                        run { store.conversation.retryPending(pending.key) }
                    })
                    if (!pending.files) add(TGSystemItem(store.t("Editar"), Icons.Filled.Edit) {
                        store.conversation.showTool(TGMessageTool.EditPending(pending))
                    })
                    add(TGSystemItem(store.t("Eliminar"), Icons.Filled.Delete, danger = true) {
                        run { store.conversation.removePending(pending.key) }
                    })
                }
            }
        }
    }
}

/** 5.1: the quick reactions last offered in each chat (account|peer). */
private val quickReactionsSeen = android.util.LruCache<String, List<String>>(64)

/** One bounded row, with the disclosure button always reachable. */
@Composable
internal fun TGQuickReactions(store: TGStore, message: TGMessage, conversation: TGConversationState, expand: Boolean,
                              finish: (suspend () -> Unit) -> Unit) {
    val theme = LocalTGTheme.current
    // 5.1: the chat's own quick reactions came after the menu opened and the emoji changed under the finger. The last
    // ones of this chat show at once; with none known yet, empty places of the same size wait for them.
    val chatKey = "${conversation.account}|${conversation.peer}"
    var allowed by remember(chatKey, message.id) { mutableStateOf(quickReactionsSeen.get(chatKey)) }
    var asked by remember(chatKey, message.id) { mutableStateOf(!expand || allowed != null) }
    LaunchedEffect(chatKey, message.id, expand) {
        if (!expand) return@LaunchedEffect
        store.conversation.quickReactions(message)?.let { fresh ->
            quickReactionsSeen.put(chatKey, fresh)
            // A list already on screen stays under the finger; the fresh one is shown the next time.
            if (allowed == null || !asked) allowed = fresh
        }
        asked = true
    }
    Row(Modifier.fillMaxWidth().padding(horizontal = 6.dp, vertical = 4.dp)
        .clip(CircleShape).background(theme.text.copy(alpha = 0.07f)).padding(3.dp),
        verticalAlignment = Alignment.CenterVertically) {
        if (!asked) repeat(7) { Spacer(Modifier.weight(1f).height(44.dp)) }
        else (allowed ?: conversation.reactionChoices).take(7).forEach { value ->
            val chosen = message.reactions.any { it.value == value && it.chosen }
            Box(Modifier.weight(1f).height(44.dp).clip(CircleShape)
                .then(if (chosen) Modifier.background(theme.selected) else Modifier)
                .clickable(role = Role.Button) { finish { store.conversation.react(message.id, value) } }
                .semantics { selected = chosen }, contentAlignment = Alignment.Center) {
                TGReactionEmoji(store, value, theme.style(TGTextStyle.TITLE2), 26.dp)
            }
        }
        if (expand) {
            Box(Modifier.size(36.dp).clip(CircleShape).background(theme.text.copy(alpha = 0.12f))
                .clickable(role = Role.Button) { finish { store.conversation.showReactions(message) } },
                contentAlignment = Alignment.Center) {
                Icon(Icons.Filled.KeyboardArrowDown, store.t("Reactions"), tint = theme.text)
            }
        }
    }
}

/** Actions for the lifted message. Keep the pressed photo when an album owns the menu. */
@Composable
internal fun TGModernMessageActions(
    store: TGStore, chat: TGChat, message: TGMessage, conversation: TGConversationState,
    picture: Long?, finish: (suspend () -> Unit) -> Unit,
) {
    val clipboard = LocalClipboardManager.current
    val openLink = rememberLinkOpener()
    val secret = chat.kind == "secret"
    val shown = message.albumCarrier
    val ids = message.albumIds
    val exportable = !chat.protected && !message.protected && !shown.protected && message.albumItems.none { it.protected }
    val album = ids.size > 1
    val theme = LocalTGTheme.current
    val order = theme.presentation.menu(TGActionMenu.Message)
    val packs = if (order.hidden("pack")) null else tgMessagePacks(store, message)
    val available = TGEditableMenu().apply {
        if (!message.service && conversation.composes) {
            row("reply").item(store.t("Responder"), TGModernIcons.Reply) {
                finish { if (store.conversation.state.value.composes) store.conversation.reply(message.id) }
            }
            // Pressed on one photo of an album: answer that photo alone, as Telegram.
            if (album && picture != null && picture in ids) {
                row("reply_photo").item(store.t("Reply to photo"), TGModernIcons.Reply) { finish { if (store.conversation.state.value.composes) store.conversation.reply(picture) } }
            }
        }
        if (!secret && exportable && message.gif) row("gif").item(store.t("Saved GIFs"), TGModernIcons.StickerPack) {
            finish { store.openPanel("gif", chat.id, conversation.topic?.id, org.json.JSONObject().put("message_id", message.id)) }
        }
        if (!secret && !message.service && chat.kind == "group" && (chat.canAdmin || message.out) &&
            message.senderId != null && message.senderId > 0) row("tags").item(store.t("Member tags"), TGModernIcons.Person) {
            finish { store.openPanel("tags", chat.id, args = org.json.JSONObject().put("user_id", message.senderId)) }
        }
        if (exportable && shown.body.isNotEmpty()) {
            row("copy").item(store.t("Copy text"), TGModernIcons.Copy) {
                finish {
                    clipboard.setText(AnnotatedString(shown.body))
                    store.showToast(store.t("Copiado."))
                }
            }
            row("select_text").item(store.t("Select text"), TGModernIcons.SelectText) {
                finish { store.conversation.showTool(TGMessageTool.SelectText(shown.body)) }
            }
            if (!secret && !shown.service && shown.poll == null && conversation.composes && conversation.discussion == null &&
                !conversation.preview && !conversation.draftUnsupported && conversation.editing == null && conversation.attachments.isEmpty()) {
                row("quote").item(store.t("Quote selection"), TGModernIcons.Reply) {
                    finish { store.conversation.showTool(TGMessageTool.SelectText(shown.body, shown)) }
                }
            }
        }
        if (!secret && exportable && message.profileSong) row("profile_music").item(store.t("Add to profile"), TGModernIcons.Waveform) {
            finish { store.saveProfileSong(chat.id, message) }
        }
        packs?.let { pack ->
            val openPack = { finish { store.conversation.showTool(pack) } }
            if (pack.loaded.isEmpty()) row("pack").item(store.t("View pack"), TGModernIcons.StickerPack, action = openPack)
            else row("pack").item(pack.actionLabel(store), TGModernIcons.StickerPack, action = openPack)
        }
        if (!secret && exportable && !message.service && shown.body.isNotEmpty() && message.poll == null) {
            row("translate").item(store.t("Translation"), TGModernIcons.Translate) {
                finish { store.conversation.requestTranslation(shown, conversation) }
            }
            row("summarize").item(store.t("Summarize with Telegram AI"), TGModernIcons.Summary) { finish { store.conversation.summarize(shown) } }
        }
        if (!secret && (message.voice || message.round || message.kind == "round")) {
            row("transcribe").item(store.t("Transcribe audio"), TGModernIcons.Waveform) { finish { store.conversation.transcribe(message) } }
        }
        if (!secret && exportable && !message.service && message.kind == "audio") row("tone").item(store.t("Save for notifications"), TGModernIcons.Music) {
            finish { store.notifications.saveSound(conversation.account, chat.id, message.id) }
        }
        if (chat.isSelf && !message.service) row("saved_tags").item(store.t("Edit tags"), TGModernIcons.Bookmark) {
            val target = picture?.takeIf { it in ids }?.let(conversation::message) ?: message.albumReactor
            finish { store.conversation.showTool(TGMessageTool.SavedTags(chat.id, target)) }
        }
        if (!secret && shown.editable) row("edit").item(store.t("Editar"), Icons.Filled.Edit) {
            finish { store.conversation.startEditing(shown.id) }
        }
        chat.stickerSource(message, picture, conversation)?.let { tool ->
            row("sticker").item(store.t("Create sticker"), TGModernIcons.StickerPack) { finish { store.conversation.showTool(tool) } }
        }
        // An album's files are opened, saved and shared one by one, from the viewer.
        if (exportable && !album && message.kind != null && !message.service && message.poll == null) {
            row("open").item(store.t("Open"), TGModernIcons.OpenFile) { finish { store.downloads.start(chat.id, message, "file") } }
            row("save").item(store.t("Save"), TGModernIcons.Download) { finish { store.downloads.start(chat.id, message, "save") } }
            row("share").item(store.t("Share"), Icons.Filled.Share) { finish { store.downloads.start(chat.id, message, "share") } }
        }
        if (exportable) message.link?.let { link ->
            row("open_link").item(store.t("Open link"), TGModernIcons.Link) { finish { openLink(link) } }
            row("copy_link").item(store.t("Copy link"), TGModernIcons.Copy) {
                finish {
                    clipboard.setText(AnnotatedString(link))
                    store.showToast(store.t("Copiado."))
                }
            }
        }
        if (!message.service) {
            if (chat.forwards(if (album) message.albumItems else listOf(message))) {
                row("forward").item(store.t("Reenviar"), TGModernIcons.Forwarded) {
                    finish { store.sharing.show(TGShareRequest.Messages(chat.id, ids)) }
                }
                row("save_messages").item(store.t("Save to Saved Messages"), TGModernIcons.Bookmark) {
                    finish { store.conversation.saveToSaved(ids) }
                }
            }
            if (!secret) {
                val pinned = conversation.isPinned(message.id)
                row("pin").item(store.t(if (pinned) "Desfijar" else "Fijar"), TGModernIcons.Pin) {
                    finish { store.conversation.pin(message.id, unpin = pinned) }
                }
            }
            if (!secret && !message.out) {
                row("report").item(store.t("Denunciar mensaje"), TGModernIcons.Report) { finish { store.conversation.report(message.id) } }
            }
            if (!secret) {
                row("react").item(store.t("Reactions"), Icons.Filled.Face) { finish { store.conversation.showReactions(message.albumReactor) } }
            }
        }
        // «Eliminar» where 5.0 had it, among the tools: Miguel prefers that menu as it was.
        if (chat.deletesForMe()) row("delete").item(store.t("Eliminar"), Icons.Filled.Delete, danger = true) {
            finish { store.conversation.delete(ids, everyone = false) }
        }
        if (chat.deletesForEveryone(message)) row("delete_everyone").item(store.t("Eliminar para todos"), Icons.Filled.Delete, danger = true) {
            finish { store.conversation.delete(ids, everyone = true) }
        }
        if (!message.service) {
            val selectedItem = picture?.takeIf { it in ids } ?: message.id
            // 5.0.1.1: no line before Select. The 5.0 menu drew none, and Miguel wants its compact height back.
            row("select").item(store.t("Select"), Icons.Filled.CheckCircle) {
                finish { store.conversation.toggleSelected(listOf(selectedItem)) }
            }
            if (album) row("select_album").item(store.t("Select {count} items").replace("{count}", ids.size.toString()), Icons.Filled.CheckCircle) {
                finish { store.conversation.toggleSelected(ids) }
            }
        }
    }
    val items = available.ordered(order).ifEmpty {
        listOf(TGSystemItem(store.t("Cancelar"), Icons.Filled.Close) { finish {} })
    }
    items.forEach { option ->
        if (option.dividerBefore) androidx.compose.material3.HorizontalDivider(color = theme.line)
        TGMenuAction(option.text, option.icon, option.danger, option.action)
    }
}

@Composable
private fun TGMenuAction(text: String, icon: androidx.compose.ui.graphics.vector.ImageVector?,
                         danger: Boolean = false, action: () -> Unit) {
    val theme = LocalTGTheme.current
    DropdownMenuItem(text = { Text(text, style = theme.style(TGTextStyle.BODY, color = if (danger) theme.danger else theme.text),
        textAlign = theme.presentation.menuAlign.text, modifier = Modifier.tgAlignedWidth(theme.presentation.menuAlign)) },
        leadingIcon = { if (icon != null) Icon(icon, null, tint = if (danger) theme.danger else theme.secondary) }, onClick = action)
}

/** The composer: what it answers or edits over a round field, and the round «send». */
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun TGModernComposer(store: TGStore, chat: TGChat, conversation: TGConversationState, menu: TGMessageMenuState,
                              sender: TGComposerSender?) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    var field by remember(conversation.peer, conversation.composerRevision) { mutableStateOf(conversation.composerField()) }
    val writer = remember(conversation.account, conversation.peer) { TGAIWriterAccess() }
    val formatting = tgComposerFormatting(store, conversation, field) { field = it }
    val target = conversation.scheduledEditing ?: conversation.message(conversation.editing ?: conversation.replyTo)
    val focus = remember { FocusRequester() }
    // Answering or editing a message brings the keyboard, as the web's field takes the focus.
    TGComposerTargetFocus(conversation, focus)
    TGComposerFocus(conversation, focus)
    // Phase 3d: «Adjuntar»'s menu and the voice message's sheet; phase 3f: the sheets that make a poll, a
    // card, an article or a checklist, and the send button's menu.
    var attaching by remember { mutableStateOf(false) }
    var recording by remember { mutableStateOf(false) }
    var composing by remember { mutableStateOf<TGAttachKind?>(null) }
    var sending by remember { mutableStateOf<TGSendSheet?>(null) }
    var sendMenu by remember { mutableStateOf(false) }
    val haptic = LocalHapticFeedback.current
    val attach = rememberAttach(store, { recording = true }) { composing = it }
    if (recording) TGVoiceSheet(store, conversation, modern = true) { recording = false }
    composing?.let { kind -> TGComposeSheet(store, kind, modern = true) { composing = null } }
    TGSendSheets(store, chat, conversation, modern = true, sending) { sending = it }
    // 4.0.1: «Modo transparente»: no strip under the composer; its field is an island of glass.
    Column(Modifier.fillMaxWidth().background(if (theme.transparent) Color.Transparent else theme.fill(theme.bar))
        .padding(horizontal = 8.dp, vertical = 6.dp)) {
        if (conversation.draftUnsupported && conversation.editing == null) TGUnsupportedDraftNotice(store)
        if (conversation.editing == null && !conversation.draftUnsupported) conversation.unsent.firstOrNull()?.let { draft ->
            TGButton(store.t("Resume draft"), { store.conversation.resumeUnsent(draft) },
                enabled = field.text.isEmpty() && conversation.uploading == 0 && conversation.attachments.isEmpty() && conversation.replyTo == null)
        }
        TGPanelComposer(store, chat, conversation, field.text, modern = true)
        AnimatedVisibility(target != null) {
            Row(Modifier.fillMaxWidth().padding(start = 8.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(if (conversation.editing != null) Icons.Filled.Edit else TGModernIcons.Reply, null, tint = theme.strong,
                    modifier = Modifier.size(20.dp))
                Spacer(Modifier.width(10.dp))
                if (target != null) TGReplyTarget(store, chat, target, conversation.editing != null,
                    modern = true, modifier = Modifier.weight(1f))
                IconButton({ if (conversation.editing != null) store.conversation.cancelEditing() else store.conversation.reply(null) }) {
                    Icon(Icons.Filled.Close, store.t("Cancelar"), tint = theme.muted)
                }
            }
        }
        if (chat.kind == "bot" && conversation.editing == null) TGMiniAppButton(store, chat, modern = true)
        if (conversation.composesAttachments) TGModernAttachmentsBar(store, conversation)
        if (formatting.focused) TGStickerSuggestions(store, conversation, field)
        if (theme.presentation.formatPosition == "above") TGFormatBar(store, formatting, modern = true)
        Row(verticalAlignment = Alignment.Bottom) {
            val prompt = sender?.prompt(store, chat) ?: store.t("Escribe un mensaje")
            if (!conversation.savingEdit) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    writer.Button(store, chat, field.text, modern = true)
                    if (conversation.composesAttachments) Box {
                        IconButton({ attaching = true }, Modifier.size(46.dp).then(if (theme.glassChat) Modifier.tgGlass(theme, CircleShape) else Modifier),
                            enabled = conversation.attachmentRoom > 0) {
                            Icon(TGModernIcons.Attach, store.t("Adjuntar"), tint = theme.controlStrong)
                        }
                        TGChatPopup(attaching, { attaching = false }, rounded = true) {
                            TGAttachKind.offered(store, chat).map { kind ->
                                TGSystemItem(kind.label(store), kind.icon) { attach(kind) }
                            }
                        }
                    }
                }
            }
            Row(Modifier.weight(1f).heightIn(min = 46.dp).then(if (theme.transparent) Modifier.tgGlass(theme, RoundedCornerShape(23.dp))
                else Modifier.clip(RoundedCornerShape(23.dp)).background(theme.fill(theme.panel))),
                verticalAlignment = Alignment.Bottom) {
                if (sender != null) TGSendAsButton(store, sender, modern = true)
                val art = writer.observe(tgComposerArt(store, conversation, field))
                BasicTextField(
                    value = field,
                    onValueChange = {
                        if (!conversation.savingEdit && menu.lifted == null) {
                            field = it
                            store.conversation.edited(it.text)
                        }
                    },
                    textStyle = theme.style(TGTextStyle.BODY).copy(textAlign = theme.presentation.composerAlign.text),
                    cursorBrush = SolidColor(theme.strong),
                    maxLines = art.lines,
                    onTextLayout = art.layout,
                    visualTransformation = art.transformation,
                    keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Sentences),
                    modifier = Modifier.weight(1f).focusRequester(focus).then(formatting.modifier).semantics { contentDescription = prompt },
                    decorationBox = { inner ->
                        Box(Modifier.fillMaxWidth().heightIn(min = 46.dp)
                            .padding(start = if (sender == null) 16.dp else 2.dp, end = if (conversation.composesAttachments) 4.dp else 16.dp, top = 11.dp, bottom = 11.dp),
                            contentAlignment = theme.presentation.composerAlign.center) {
                            // Phase 4b: with large system text the prompt ends in «…» instead of being cut mid-sentence.
                            if (field.text.isEmpty()) Text(prompt, style = theme.style(TGTextStyle.BODY, color = theme.muted),
                                textAlign = theme.presentation.composerAlign.text, maxLines = 1,
                                overflow = TextOverflow.Ellipsis)
                            art.content(inner)
                        }
                    },
                )
                // Phase 3h: stickers and custom emoji (app.js stickerPicker, custom emoji first), where the cursor is.
                if (!conversation.savingEdit) {
                    if (chat.isSelf && !conversation.hasContent(field.text) && conversation.editing == null) {
                        IconButton({ store.conversation.showTool(TGMessageTool.Scheduled) }, Modifier.size(44.dp, 46.dp)) {
                            Icon(TGModernIcons.Calendar, store.t("Reminders"), tint = theme.muted, modifier = Modifier.size(22.dp))
                        }
                    }
                    IconButton({ store.conversation.showTool(TGMessageTool.Stickers(custom = true, at = field.selection.min)) },
                        Modifier.size(44.dp, 46.dp)) {
                        Icon(TGModernIcons.Smiley, store.t("Custom emoji") + " / " + store.t("Stickers"), tint = theme.muted,
                            modifier = Modifier.size(22.dp))
                    }
                }
            }
            Spacer(Modifier.width(6.dp))
            val hasContent = conversation.hasContent(field.text)
            val ready = conversation.composes && sender?.state?.busy != true && !conversation.savingEdit && conversation.uploading == 0 && hasContent
            val shown = animateFloatAsState(if (ready) 1f else 0.4f, theme.spring(), label = "send")
            val action = store.t(if (conversation.editing == null) "Enviar" else "Save")
            if (!hasContent && conversation.editing == null) {
                TGVideoButton(store, conversation, modern = true, secret = chat.kind == "secret") { recording = true }
            } else Box {
                // Holding it: its menu (without sound, for later, the messages for later; app.js sendOptions).
                val choices = remember(conversation, chat) { conversation.sendChoices(chat) }
                Box(Modifier.size(46.dp).graphicsLayer { alpha = shown.value }.clip(CircleShape).tgAccentFill(theme)
                    .combinedClickable(role = Role.Button, onClickLabel = action, onLongClickLabel = store.t("More options"),
                        onLongClick = {
                            if (store.conversation.prepareSendOptions(chat) && choices.isNotEmpty()) {
                                haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                                sendMenu = true
                            }
                        }) { if (ready) scope.launch { store.conversation.submit() } },
                    contentAlignment = Alignment.Center) {
                    Icon(if (conversation.editing != null) Icons.Filled.Check else Icons.AutoMirrored.Filled.Send, action,
                        tint = theme.accentInk, modifier = Modifier.size(22.dp))
                }
                TGChatPopup(sendMenu, { sendMenu = false }, rounded = true) {
                    choices.map { choice ->
                        TGSystemItem(choice.label(store), choice.icon) {
                            if (!choice.sendsAtOnce(store, scope)) sending = choice
                        }
                    }
                }
            }
        }
        if (theme.presentation.formatPosition == "below") TGFormatBar(store, formatting, modern = true)
    }
}
