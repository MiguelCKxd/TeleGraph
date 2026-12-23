// 4.0 «Diseños», design «Moderno»: the profile and the shared media with Material's pieces.
// The data (TGProfileModel, TGSharedModel) is TGProfile.kt's, shared with «Clásico».
package org.tgas.nativeui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.itemsIndexed
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ExitToApp
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.ScrollableTabRow
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRowDefaults
import androidx.compose.material3.TabRowDefaults.tabIndicatorOffset
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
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
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

private val CardShape = RoundedCornerShape(16.dp)

/** Each kind's icon, in the profile's list and on the rows of its tab. */
private fun sharedIcon(kind: String): ImageVector = when (kind) {
    "files" -> TGModernIcons.File
    "audio" -> TGModernIcons.Music
    "voice" -> TGModernIcons.Mic
    "links" -> TGModernIcons.Link
    "gifs" -> TGModernIcons.Gif
    "polls" -> TGModernIcons.Poll
    "saved" -> TGModernIcons.Bookmark
    else -> TGModernIcons.Photos
}

/** The profile in «Moderno»: the photo, name and status centred over the profile's colour, round
 *  actions under them, then cards of details, shared media and leave or block. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGModernProfileScreen(store: TGStore, chats: TGChatsState, seed: TGChat, open: (TGModernRoute) -> Unit, close: () -> Unit,
                                    fromChat: Boolean = false) {
    val theme = LocalTGTheme.current
    val chat = chats.chat(seed.id) ?: seed
    val shell by store.state.collectAsState()
    val model = remember(seed.id, shell.revision) { TGProfileModel(store, seed.id) }
    val tools = remember(model) { TGProfileTools(model) }
    var selected by remember(model) { mutableStateOf("info") }
    // Phase 3m: the group's or channel's «Ajustes»; the profile again after each change.
    // 5.1: the callback kept the first model; after a lock and unlock (a new model) it reloaded the old one.
    val latestModel by rememberUpdatedState(model)
    val community = remember(seed.id) { TGCommunity(store, seed.id) { latestModel.load() } }
    val scope = rememberCoroutineScope()
    val clipboard = LocalClipboardManager.current
    val haptic = LocalHapticFeedback.current
    var muting by remember { mutableStateOf(false) }
    var refreshing by remember { mutableStateOf(false) }
    /** «leave», «block» or «delete» (the contact) while its confirmation is up. */
    var question by remember { mutableStateOf<String?>(null) }
    /** The groups in common, while their sheet is up. */
    var common by remember { mutableStateOf<List<TGChat>?>(null) }
    // Again when a contact is saved or deleted (here or in its form).
    val contactsRevision = store.contacts.state.collectAsState().value.revision
    LaunchedEffect(model, contactsRevision) { model.load() }
    val profile = model.profile
    val sections = profile?.sections(shell.featuresOff).orEmpty()
    val section = selected.takeIf { k -> sections.any { it.first == k } } ?: sections.firstOrNull { (key, _) -> TGSharedModel.KINDS.none { it.first == key } }?.first ?: "info"
    val width = (profile?.card?.optInt("contact_card_width", 620) ?: 620).coerceIn(320, 1200).dp
    val name = if (chat.isSelf) store.t("Saved Messages") else profile?.name ?: chat.name
    val copy: (String) -> Unit = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); tgCopy(store, clipboard, it) }
    val band = profileBand(profile, chat, shell.peerPalette, theme.dark)
    val colors = band.colors
    val ink = band.ink

    TGModernMaterial {
        Box(Modifier.fillMaxSize().tgBackground(theme)) {
            AnimatedVisibility(colors.isNotEmpty(), Modifier.align(Alignment.TopCenter),
                enter = fadeIn(theme.spring()), exit = fadeOut(theme.spring())) {
                val avatar = profile?.card?.optInt("contact_avatar_size", 96) ?: 96
                Box(Modifier.fillMaxWidth().height((264 + avatar.coerceIn(96, 192)).dp)
                    .tgBrush(band.gradient ?: Brush.linearGradient(colors.ifEmpty { listOf(theme.background, theme.background) }))
                    .background(Brush.verticalGradient(0.45f to Color.Transparent, 1f to theme.background)))
            }
            Column(Modifier.fillMaxSize()) {
                Row(Modifier.fillMaxWidth().height(56.dp).padding(horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    IconButton(close) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = ink ?: theme.controlStrong) }
                }
                // 5.1: a failed or cancelled refresh left the pull spinner turning for good; it always stops now.
                PullToRefreshBox(refreshing, { scope.launch { refreshing = true; try { model.load() } finally { refreshing = false } } }, Modifier.fillMaxSize()) {
                    LazyColumn(Modifier.align(Alignment.TopCenter).widthIn(max = width).fillMaxSize(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 32.dp),
                        verticalArrangement = Arrangement.spacedBy(16.dp)) {
                        item("head") { TGCardHead(store, chat, profile, name, true, tools, copy, band) }
                        if (profile != null) {
                            item("actions") {
                                TGProfileActions(store, model, profile, tools, true, !fromChat && !chat.isSelf,
                                    message = { open(TGModernRoute.Chat(chat)) }, settings = { open(TGModernRoute.Settings(it)) },
                                    manage = { selected = "settings" }) {
                                    if (chat.kind != "secret") ProfileButton(store, "Story albums", true) {
                                        store.openPanel(if (chat.isSelf) "stories" else "albums", if (chat.isSelf) 0L else chat.id)
                                    }
                                    chat.managementItems().forEach { (page, label) ->
                                        ProfileButton(store, label, true) { store.openManagement(chat, page) }
                                    }
                                    if (profile.manage?.canViewStats == true) ProfileButton(store, "Statistics", true) {
                                        store.openPanel("stats", chat.id)
                                    }
                                    ProfileButton(store, if (chat.muted) "Activar sonido" else "Silenciar", true) {
                                        if (chat.muted) scope.launch { store.chats.mute(chat, false) } else muting = true
                                    }
                                    (profile.links.firstOrNull() ?: profile.shareLink.takeIf { it.isNotEmpty() })?.let { link ->
                                        ProfileButton(store, "Link", true) { copy(link) }
                                    }
                                }
                            }
                            item("sections") {
                                val currentIndex = sections.indexOfFirst { it.first == section }
                                if (currentIndex >= 0) ScrollableTabRow(currentIndex, edgePadding = 0.dp,
                                    containerColor = theme.panel, contentColor = theme.strong) {
                                    sections.forEach { (key, label) -> Tab(section == key, {
                                        if (TGSharedModel.KINDS.any { it.first == key }) open(TGModernRoute.Shared(chat, key, TGSharedModel.tabs(sections))) else selected = key
                                    }, text = { Text(store.t(label)) }) }
                                }
                            }
                            if (section == "info") item("info") {
                                Column {
                                    TGModernProfileInfo(store, profile, copy)
                                    if (profile.person && profile.contact) TGProfileNote(store, profile, tools, true)
                                    TGProfileChannel(store, model, profile, true) { open(TGModernRoute.Profile(it)) }
                                }
                            }
                            if (section !in setOf("info", "settings")) item("tab-$section") {
                                TGProfileTab(store, model, section, true) { open(TGModernRoute.Profile(it)) }
                            }
                            if (section == "settings" || section == "info") {
                                // Phase 3n: Telegram's notification settings of this chat (app.js chatNotifications).
                                item("notifications") {
                                    Column(Modifier.fillMaxWidth().clip(CardShape).background(theme.panel)) {
                                        TGModernProfileRow(store.t(if (chat.muted) "Activar sonido" else "Silenciar"),
                                            if (chat.muted) TGModernIcons.Sound else TGModernIcons.Muted) {
                                            if (chat.muted) scope.launch { store.chats.mute(chat, false) } else muting = true
                                        }
                                        if (section == "settings") TGModernProfileRow(store.t("Notifications"), Icons.Filled.Notifications, chevron = true) {
                                            scope.launch { store.notifications.chat(chat.id, name) }
                                        }
                                    }
                                }
                                // Phase 3m: the members and «Ajustes» of a group or channel.
                                profile.manage?.takeIf { it.viewMembers || it.manages }?.let { manage ->
                                    item("community") {
                                        Column(Modifier.fillMaxWidth().clip(CardShape).background(theme.panel)) {
                                            if (manage.viewMembers) {
                                                TGModernProfileRow(store.t("Members"), TGModernIcons.Group, chevron = true,
                                                    value = profile.members?.takeIf { it > 0 }?.let { "%,d".format(it) }) {
                                                    open(TGModernRoute.Members(chat, manage))
                                                }
                                            }
                                            if (manage.viewMembers && manage.manages) TGModernDivider()
                                            if (manage.manages) {
                                                TGModernProfileRow(store.t("Ajustes"), Icons.Filled.Settings, chevron = true) { community.manage(manage) }
                                            }
                                        }
                                    }
                                }
                                // Phase 3k: a secret chat with this person, or this secret chat's key.
                                if (profile.startsSecret || profile.secret) item("secret") {
                                    Column(Modifier.fillMaxWidth().clip(CardShape).background(theme.panel)) {
                                        if (profile.startsSecret) TGModernProfileRow(store.t("Iniciar chat secreto"), Icons.Filled.Lock) {
                                            scope.launch { store.secrets.start(chat)?.let { open(TGModernRoute.Chat(it)) } }
                                        }
                                        if (profile.secret) TGModernProfileRow(store.t("Clave de cifrado y autodestrucción"), Icons.Filled.Lock) {
                                            scope.launch { store.secrets.show(profile.secretChat) }
                                        }
                                    }
                                }
                                if (profile.person && profile.common > 0) item("common") {
                                    Column(Modifier.fillMaxWidth().clip(CardShape).background(theme.panel)) {
                                        TGModernProfileRow(store.t("Groups in common"), TGModernIcons.Group, chevron = true,
                                            value = profile.common.toString()) {
                                            scope.launch { model.commonChats()?.let { common = it } }
                                        }
                                    }
                                }
                                val leaves = profile.community && profile.canLeave && profile.member
                                if (leaves || profile.person) item("lasting") {
                                    Column(Modifier.fillMaxWidth().clip(CardShape).background(theme.panel)) {
                                        TGProfileMoreTools(store, profile, tools, true)
                                        if (profile.person && profile.contact) {
                                            TGModernProfileRow(store.t("Delete contact"), TGModernIcons.PersonRemove, danger = true) {
                                                question = "delete"
                                            }
                                        }
                                        if (leaves) TGModernProfileRow(store.t("Leave"), Icons.AutoMirrored.Filled.ExitToApp, danger = true) {
                                            question = "leave"
                                        }
                                        if (profile.person) {
                                            TGModernProfileRow(store.t(if (profile.blocked) "Unblock" else "Block"), TGModernIcons.Block,
                                                danger = !profile.blocked) {
                                                if (profile.blocked) scope.launch { model.block(false) } else question = "block"
                                            }
                                        }
                                    }
                                }
                            }
                        } else model.failed?.let { failed ->
                            item("failed") {
                                Text(failed, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush),
                                    modifier = Modifier.fillMaxWidth().clip(CardShape).background(theme.panel).padding(16.dp))
                            }
                        }
                    }
                }
            }
        }
        if (profile != null) TGProfileToolSheets(store, tools, profile, true)
        if (muting) TGModernMuteSheet(store, chat, name) { muting = false }
        TGCommunitySheets(store, community, modern = true) { place ->
            when (place) {
                is TGCommunityOpen.Chat -> open(TGModernRoute.Chat(chats.chat(place.chat.id) ?: place.chat))
                is TGCommunityOpen.Profile -> open(TGModernRoute.Profile(chats.chat(place.chat.id) ?: place.chat))
            }
        }
        common?.let { list ->
            TGModernCommonSheet(store, chats, list, onDismiss = { common = null }) { group ->
                open(TGModernRoute.Chat(chats.chat(group.id) ?: group))
            }
        }
        question?.let { asked ->
            val verb = when (asked) {
                "leave" -> "Leave"
                "delete" -> "Delete contact"
                else -> "Block"
            }
            val confirm = {
                scope.launch {
                    when (asked) {
                        "leave" -> model.leave()
                        "delete" -> store.contacts.delete(model.peer)
                        else -> model.block(true)
                    }
                }
                Unit
            }
            AlertDialog(
                onDismissRequest = { question = null },
                containerColor = theme.panel,
                title = { Text(store.t(verb) + ": " + (profile?.name ?: name) + "?",
                    style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush)) },
                confirmButton = {
                    TextButton({
                        question = null
                        confirm()
                    }) { Text(store.t("Confirm"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.danger)) }
                },
                dismissButton = { TextButton({ question = null }) { Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) } },
            )
        }
    }
}

/** The details in a card: each value over its name, small; a tap copies those that are worth copying. */
@Composable
private fun TGModernProfileInfo(store: TGStore, profile: TGProfile, copy: (String) -> Unit) {
    val theme = LocalTGTheme.current
    val rows = buildList<Triple<String, String, Boolean>> {
        profile.usernames.forEach { add(Triple(store.t("Nombre de usuario"), "@$it", true)) }
        if (profile.phone.isNotEmpty()) add(Triple(store.t("Telefono internacional"), "+" + profile.phone.trimStart('+'), true))
        if (profile.about.isNotEmpty()) add(Triple(store.t(if (profile.kind == "user") "Biografia" else "Description"), profile.about, true))
        if (profile.birthday.isNotEmpty()) add(Triple(store.t("Birthday"), profile.birthday, true))
        profile.savedContactAt?.let { add(Triple(store.t("Saved in your contacts"), TGProfile.dateText(it, store.state.value.language), false)) }
        profile.firstMessageAt?.let { add(Triple(store.t("First retained message"), TGProfile.dateText(it, store.state.value.language), false)) }
        profile.mutualContactKey?.let { add(Triple(store.t("Contactos"), store.t(it), false)) }
        if (profile.person) profile.joined?.let { add(Triple(store.t("Joined Telegram"), it.text(store.state.value.language), false)) }
        profile.members?.takeIf { it > 0 }?.let { members ->
            add(Triple(store.t("Members"), "%,d".format(members) + if (profile.online > 0) " · ${profile.online} " + store.t("Online") else "", false))
        }
        if (profile.admins > 0) add(Triple(store.t("Administrators"), profile.admins.toString(), false))
        profile.links.forEach { add(Triple(store.t("Link"), it, true)) }
        if (profile.shareLink.isNotEmpty() && profile.shareLink !in profile.links) add(Triple(store.t("Link"), profile.shareLink, true))
        profile.telegramId?.let { add(Triple("Telegram ID", it.toString(), true)) }
    }
    if (rows.isEmpty()) return
    Column(Modifier.fillMaxWidth().clip(CardShape).background(theme.panel)) {
        rows.forEachIndexed { index, (label, value, copies) ->
            Column(
                Modifier.fillMaxWidth()
                    .then(if (copies) Modifier.clickable(role = Role.Button, onClickLabel = store.t("Copy")) { copy(value) } else Modifier)
                    .padding(horizontal = 16.dp, vertical = 10.dp),
                verticalArrangement = Arrangement.spacedBy(2.dp),
            ) {
                TGInlineLabel(store, value, if (value == profile.about) profile.aboutEmoji else emptyList(), style = theme.style(TGTextStyle.BODY, color = if (copies) theme.controlStrong else theme.text))
                Text(label, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush))
            }
            if (index < rows.lastIndex) TGModernDivider()
        }
    }
}

/** A row of a card: its icon, its name and, when it leads somewhere, a chevron. */
@Composable
private fun TGModernProfileRow(text: String, icon: ImageVector, danger: Boolean = false, chevron: Boolean = false, value: String? = null,
                               action: () -> Unit) {
    val theme = LocalTGTheme.current
    Row(
        Modifier.fillMaxWidth().heightIn(min = 52.dp).clickable(role = Role.Button, onClick = action).padding(horizontal = 16.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, null, tint = if (danger) theme.danger else theme.controlStrong, modifier = Modifier.size(22.dp))
        Spacer(Modifier.size(16.dp))
        Text(text, style = theme.style(TGTextStyle.BODY, color = if (danger) theme.danger else theme.text), modifier = Modifier.weight(1f))
        if (value != null) Text(value, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush), modifier = Modifier.padding(end = 4.dp))
        if (chevron) Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = theme.muted, modifier = Modifier.size(20.dp))
    }
}

@Composable
private fun TGModernDivider() {
    val theme = LocalTGTheme.current
    Box(Modifier.padding(start = 16.dp).fillMaxWidth().height(0.5.dp).background(theme.line))
}

/** The groups this person shares with the account; a choice opens its chat once the sheet has gone. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGModernCommonSheet(store: TGStore, chats: TGChatsState, list: List<TGChat>, onDismiss: () -> Unit, choose: (TGChat) -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // 5.1: a second tap while the sheet slid away opened the chat twice.
    var chosen by remember { mutableStateOf(false) }
    val finish: (() -> Unit) -> Unit = finish@{ then ->
        if (chosen) return@finish
        chosen = true
        scope.launch { sheet.hide() }.invokeOnCompletion { onDismiss(); then() }
    }
    @Composable fun groups() {
        if (list.isEmpty()) {
            Text(store.t("Sin resultados."), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush), modifier = Modifier.padding(8.dp))
        }
        list.forEach { group ->
            Row(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).clickable(role = Role.Button) { finish { choose(group) } }
                    .padding(horizontal = 8.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                TGModernChatAvatar(store, chats.chat(group.id) ?: group, 40.dp)
                Text(group.name, style = theme.style(TGTextStyle.BODY, color = theme.title, brush = theme.titleBrush), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
    }
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheet, containerColor = theme.fill(theme.panel),
        shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
        Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(start = 8.dp, bottom = 6.dp)) {
                Text(store.t("Groups in common"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush),
                    modifier = Modifier.tgHeading().weight(1f))
                TextButton({ finish {} }) { Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
            }
            groups()
        }
    }
}

/** How long to mute it, in a sheet. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGModernMuteSheet(store: TGStore, chat: TGChat, name: String, onDismiss: () -> Unit) {
    val theme = LocalTGTheme.current
    val durations = listOf("For 1 hour" to 3600L, "For 8 hours" to 8 * 3600L, "For 1 day" to 86400L,
        "For 7 days" to 7 * 86400L, "Forever" to null)
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // 5.1: a second tap while the sheet slid away muted twice (and the second duration won).
    var chosen by remember { mutableStateOf(false) }
    val finish: (suspend () -> Unit) -> Unit = finish@{ work ->
        if (chosen) return@finish
        chosen = true
        scope.launch { sheet.hide() }.invokeOnCompletion { onDismiss() }
        scope.launch { work() }
    }
    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = sheet, containerColor = theme.fill(theme.panel),
        shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
        Column(Modifier.padding(horizontal = 16.dp).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(store.t("Silenciar") + ": " + name, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush),
                maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(start = 8.dp, bottom = 8.dp))
            durations.forEach { (label, seconds) ->
                TGModernSheetAction(store.t(label), TGModernIcons.Muted) { finish { store.chats.mute(chat, true, seconds) } }
            }
            TGModernSheetAction(store.t("Cancelar"), Icons.Filled.Close) { finish {} }
        }
    }
}

/** Shared media in «Moderno»: Material's tabs, a segmented filter of photos and videos, a grid of three
 *  thumbnails a row as Telegram's, or a list of files, songs and links. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGModernSharedScreen(store: TGStore, chat: TGChat, kind: String, tabs: List<Pair<String, String>>, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val model = remember(chat.id) { TGSharedModel(store, chat.id, kind) }
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    var viewer by remember { mutableStateOf<TGViewerRequest?>(null) }
    val name = if (chat.isSelf) store.t("Saved Messages") else chat.name
    LaunchedEffect(model) { if (model.items == null) model.select(model.kind) }
    // The last item's effect won't run again while it stays on screen after a failed page.
    @Composable fun nextPage() {
        Box(Modifier.fillMaxWidth().padding(12.dp), Alignment.Center) {
            if (model.loading) CircularProgressIndicator(color = theme.muted, modifier = Modifier.size(28.dp))
            else TextButton({ scope.launch { model.more() } }) {
                Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong))
            }
        }
    }
    viewer?.let { request -> TGViewer(store, request, modern = true) { viewer = null } }
    val selected = tabs.indexOfFirst { (it.first == model.kind) || (it.first == "photos" && model.visual) }.coerceAtLeast(0)
    TGModernMaterial {
        Column(Modifier.fillMaxSize().tgBackground(theme)) {
            Row(Modifier.fillMaxWidth().heightIn(min = 60.dp).tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 4.dp),
                verticalAlignment = Alignment.CenterVertically) {
                IconButton(close) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong) }
                Column(Modifier.weight(1f)) {
                    Text(store.t("Shared media"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = tgReadableLines(), modifier = Modifier.tgHeading())
                    Text(if (chat.isSelf) store.t("Saved Messages") else chat.name, style = theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush),
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                if (chat.kind != "secret") IconButton({ store.openPanel("calendar", chat.id) }) {
                    Icon(TGModernIcons.Calendar, store.t("Media calendar"), tint = theme.controlStrong)
                }
            }
            ScrollableTabRow(selected, containerColor = theme.fill(theme.bar), contentColor = theme.strong, edgePadding = 8.dp,
                indicator = { positions ->
                    if (selected < positions.size) TabRowDefaults.PrimaryIndicator(Modifier.tabIndicatorOffset(positions[selected]),
                        width = 36.dp, color = theme.strong)
                },
                divider = { Box(Modifier.fillMaxWidth().height(0.5.dp).background(theme.line)) }) {
                tabs.forEachIndexed { index, (kind, label) ->
                    val on = index == selected
                    Tab(on, {
                        if (!on) {
                            haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                            scope.launch { model.select(kind) }
                        }
                    }, text = {
                        Text(store.t(label), style = theme.style(TGTextStyle.SUBHEADLINE, bold = on, color = if (on) theme.title else theme.secondary, brush = if (on) theme.titleBrush else theme.secondaryBrush))
                    })
                }
            }
            if (model.visual) {
                SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp)) {
                    TGSharedModel.FILTERS.forEachIndexed { index, (kind, label) ->
                        SegmentedButton(model.kind == kind, { scope.launch { model.select(kind) } },
                            SegmentedButtonDefaults.itemShape(index, TGSharedModel.FILTERS.size),
                            colors = SegmentedButtonDefaults.colors(activeContainerColor = theme.strong.copy(alpha = 0.18f),
                                activeContentColor = theme.title, inactiveContainerColor = Color.Transparent,
                                inactiveContentColor = theme.secondary, activeBorderColor = theme.line, inactiveBorderColor = theme.line),
                            icon = {}) {
                            Text(store.t(label), style = theme.style(TGTextStyle.SUBHEADLINE))
                        }
                    }
                }
            }
            Box(Modifier.weight(1f).fillMaxWidth()) {
                val items = model.items
                when {
                    model.kind == "saved" -> TGSavedProfileHistory(store, chat.id, modern = true)
                    items == null -> CircularProgressIndicator(color = theme.muted, modifier = Modifier.align(Alignment.Center).size(36.dp))
                    items.isEmpty() && model.failed -> TextButton({ scope.launch { model.select(model.kind) } }, Modifier.align(Alignment.Center)) {
                        Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    }
                    items.isEmpty() -> Column(Modifier.align(Alignment.Center), horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Icon(sharedIcon(model.kind), null, tint = theme.secondary, modifier = Modifier.size(48.dp))
                        Text(store.t("Sin resultados."), style = theme.style(TGTextStyle.TITLE3, bold = true, color = theme.secondary, brush = theme.secondaryBrush))
                    }
                    model.grid -> LazyVerticalGrid(GridCells.Fixed(3), Modifier.fillMaxSize(),
                        horizontalArrangement = Arrangement.spacedBy(2.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        itemsIndexed(items, key = { _, item -> item.id }) { index, item ->
                            if (index == items.lastIndex && !model.failed) LaunchedEffect(item.id) { model.more() }
                            TGSharedCell(store, chat.id, item, modern = true,
                                Modifier.clickable(enabled = item.viewable, role = Role.Button) { viewer = model.viewer(item, name) })
                        }
                        if (model.loading || model.failed) item(span = { GridItemSpan(maxLineSpan) }) { nextPage() }
                    }
                    else -> LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(vertical = 6.dp)) {
                        itemsIndexed(items, key = { _, item -> item.id }) { index, item ->
                            if (index == items.lastIndex && !model.failed) LaunchedEffect(item.id) { model.more() }
                            TGModernSharedRow(model.kind, item, open = if (item.fileBox) { { scope.launch { model.open(item) } } } else null)
                        }
                        if (model.loading || model.failed) item { nextPage() }
                    }
                }
            }
        }
    }
}

/** A file, song, voice message or link: a rounded icon, two lines and the date; a link opens. */
@Composable
private fun TGModernSharedRow(kind: String, item: TGMessage, open: (() -> Unit)? = null) {
    val theme = LocalTGTheme.current
    val uri = LocalUriHandler.current
    val link = if (kind == "links") item.firstLink else null
    val detail = item.sharedDetail()
    Row(
        Modifier.fillMaxWidth()
            .then(when {
                link != null -> Modifier.clickable(role = Role.Button) { runCatching { uri.openUri(link) } }
                open != null -> Modifier.clickable(role = Role.Button, onClick = open)
                else -> Modifier
            })
            .padding(horizontal = 16.dp, vertical = 8.dp)
            .semantics(mergeDescendants = true) {},
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(44.dp).background(theme.modernBadge, RoundedCornerShape(10.dp)), contentAlignment = Alignment.Center) {
            Icon(if (item.voice) TGModernIcons.Mic else sharedIcon(kind), null, tint = theme.background, modifier = Modifier.size(22.dp))
        }
        Spacer(Modifier.size(12.dp))
        Column(Modifier.weight(1f)) {
            Text(link?.let { runCatching { java.net.URI(it).host }.getOrNull() ?: it } ?: item.sharedTitle, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.text, brush = theme.textBrush),
                maxLines = 1, overflow = TextOverflow.Ellipsis)
            val second = if (link != null) item.sharedTitle else detail
            if (second.isNotEmpty()) Text(second, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush), maxLines = 1,
                overflow = TextOverflow.Ellipsis)
        }
        Spacer(Modifier.size(8.dp))
        Text(TGChatTime.short(item.date), style = theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush))
    }
}
