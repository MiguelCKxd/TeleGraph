// 4.0 phase 3b: the contacts screen and the forms of TGContacts.kt in both designs, as
// native/ios/App/TGContacts.swift. «Clásico»: «< Contactos [+]», the selection bar, the search and the rows,
// with sheets of choices; «Moderno»: a rounded search, a context menu on each person and a bar at the bottom
// while choosing people for a group.
package org.tgas.nativeui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.scaleIn
import androidx.compose.animation.scaleOut
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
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
import androidx.compose.runtime.mutableIntStateOf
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
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** A choice of a sheet: it lets the sheet go first, then happens (two sheets cannot rise at once). */
internal class TGChoice(val text: String, val danger: Boolean = false, val action: () -> Unit)

/** «Clásico»'s sheet of choices, with a quiet [note] over them when there is one. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGChoices(title: String, onDismiss: () -> Unit, choices: List<TGChoice>, note: String? = null) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // 5.1: one choice per sheet. A second tap while it went down ran its action again (a contact deleted twice, a
    // chat opened twice).
    var chosen by remember { mutableStateOf(false) }
    TGSheet(onDismiss, sheet, title) {
        note?.let { Text(it, style = theme.small(0.9f, theme.muted), modifier = Modifier.padding(theme.emDp(0.6f))) }
        choices.forEach { choice ->
            TGSheetItem(choice.text, choice.danger) {
                if (chosen) return@TGSheetItem
                chosen = true
                scope.launch { sheet.hide() }.invokeOnCompletion {
                    onDismiss()
                    choice.action()
                }
            }
        }
    }
}

// ---- Clásico

/** `#contactlist`: «< Contactos [+]», the selection bar while choosing, the search and the rows. */
@OptIn(ExperimentalLayoutApi::class, ExperimentalMaterial3Api::class)
@Composable
internal fun TGContactsScreen(store: TGStore, chats: TGChatsState, open: (TGRoute) -> Unit, close: () -> Unit) {
    // 4.2: «Add with QR code».
    val scanPerson = rememberScanPerson(store)
    val theme = LocalTGTheme.current
    val model = store.contacts
    val contacts by model.state.collectAsState()
    // 5.1: only the connection (the whole shell recomposed the list on every toast or busy change).
    val connection by store.rememberShell { it.connection }
    val scope = rememberCoroutineScope()
    var adding by remember { mutableStateOf(false) }
    var menu by remember { mutableStateOf<TGContact?>(null) }
    var choosing by remember { mutableStateOf(false) }
    var deleting by remember { mutableStateOf<TGContact?>(null) }
    var refreshing by remember { mutableStateOf(false) }
    // 5.1: asked again for another account or after the lock: the model empties then (TGStore.followAccount), and a
    // tab that stayed on screen kept «Cargando...» for good.
    val account by store.rememberShell { it.account }
    val revision by store.rememberShell { it.revision }
    LaunchedEffect(account, revision) { model.load() }
    var refreshBirthdays by remember(account, revision) { mutableIntStateOf(0) }
    val birthdays = rememberContactBirthdays(store, account, revision, refreshBirthdays)
    val chatOf: (TGContact) -> TGChat = { chats.chat(it.id) ?: it.chat }

    Box(Modifier.fillMaxSize()) {
        TGBackdrop(store)
        Column(Modifier.fillMaxSize()) {
            TGBar {
                // 4.0.1: a bottom tab's base has no way back.
                if (!LocalTGTabRoot.current) TGSymbolButton("<", store.t("Volver"), close)
                TGBarTitle(store.t("Contactos"))
                TGConnectionStatus(store, connection) { scope.launch { store.chats.reconnect() } }
                TGSymbolButton("+", store.t("Actions"), { adding = true })
            }
            contacts.selection?.let { chosen ->
                // `.selection-bar`: how many, «Select all», «Desmarcar todos», «Actions» and «x».
                FlowRow(
                    Modifier.fillMaxWidth().tgPanel(theme).tgSeparator(theme, "solid", color = theme.line)
                        .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.4f)),
                    horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f)),
                ) {
                    Text(store.t("Selected") + ": ${chosen.size}", style = theme.small(0.9f),
                        modifier = Modifier.align(Alignment.CenterVertically))
                    if (!theme.presentation.menu(TGActionMenu.ContactSelection).hidden("select_all")) {
                        TGButton(store.t("Select all"), { model.selectAll() })
                    }
                    TGButton(store.t("Desmarcar todos"), { model.clearSelection() })
                    TGButton(store.t("Actions"), { choosing = true }, primary = true)
                    TGSymbolButton("x", store.t("Cancelar"), { model.clearSelection() })
                }
            }
            Box(
                Modifier.fillMaxWidth().tgPanel(theme).tgSeparator(theme, "solid", color = theme.line)
                    .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.5f)),
            ) {
                TGInput(contacts.query, { model.search(it) }, placeholder = store.t("Search contacts"), action = ImeAction.Search,
                    trailing = if (contacts.query.isEmpty()) null else {
                        {
                            Text("×", style = theme.small(1.2f, theme.muted), modifier = Modifier
                                .clickable(role = Role.Button, onClickLabel = store.t("Cerrar")) { model.search("") }
                                .padding(horizontal = 6.dp))
                        }
                    })
            }
            val pull = rememberPullToRefreshState()
            PullToRefreshBox(
                isRefreshing = refreshing,
                // 5.1: a failed or cancelled refresh left the pull spinner turning for good; it always stops now.
                onRefresh = { scope.launch { refreshing = true; refreshBirthdays++; try { model.load() } finally { refreshing = false } } },
                modifier = Modifier.fillMaxSize(),
                state = pull,
                indicator = {
                    PullToRefreshDefaults.Indicator(pull, refreshing, Modifier.align(Alignment.TopCenter),
                        containerColor = theme.panel, color = theme.strong)
                },
            ) {
                val rows = contacts.visible
                LazyColumn(Modifier.fillMaxSize()) {
                    if (contacts.query.isBlank() && contacts.selection == null) tgBirthdays(store, birthdays, chats,
                        modern = false, profile = { open(TGRoute.Profile(it)) }, chat = { open(TGRoute.Chat(it)) })
                    if (rows.isEmpty()) item("empty") {
                        Box(Modifier.fillMaxWidth().height(120.dp)) {
                            TGEmpty(contacts.failed ?: store.t(if (contacts.items == null) "Cargando..." else "Sin resultados."),
                                busy = contacts.items == null && contacts.failed == null)
                        }
                    }
                    items(rows, key = { it.id }) { contact ->
                        TGContactRow(store, contact, chatOf(contact), contacts.selection?.let { contact.id in it },
                            tap = { if (contacts.selection != null) model.toggle(contact.id) else open(TGRoute.Profile(chatOf(contact))) },  // 4.2: the card, not the chat
                            hold = { menu = contact })
                    }
                }
            }
        }
    }
    if (adding) {
        TGChoices(store.t("Contactos"), { adding = false }, listOf(
            TGChoice(store.t("Add contact")) { model.show(TGContactForm.Contact(null, "", "", "", adding = true)) },
            TGChoice(store.t("Add by username")) { model.show(TGContactForm.Username) },
            TGChoice(store.t("Add with QR code")) { scanPerson() },
            TGChoice(store.t("Nuevo grupo")) { model.newGroup() },
            TGChoice(store.t("Cancelar")) {},
        ))
    }
    menu?.let { contact ->
        TGChoices(contact.name, { menu = null }, listOf(
            TGChoice(store.t("Open chat")) { open(TGRoute.Chat(chatOf(contact))) },
            TGChoice(store.t("Contact card")) { open(TGRoute.Profile(chatOf(contact))) },
            TGChoice(store.t("Select")) { model.toggle(contact.id) },
            TGChoice(store.t("Share contact")) { store.sharing.show(TGShareRequest.Contacts(listOf(contact.id))) },
            TGChoice(store.t("Edit contact")) {
                model.show(TGContactForm.Contact(contact.id, contact.first, contact.last, contact.phone, adding = false))
            },
            TGChoice(store.t("Delete contact"), danger = true) { deleting = contact },
            TGChoice(store.t("Cancelar")) {},
        ))
    }
    if (choosing) {
        val only = contacts.selection?.singleOrNull()?.let { id -> contacts.items?.firstOrNull { it.id == id } }
        TGChoices(store.t("Selected") + ": ${contacts.selection?.size ?: 0}", { choosing = false }, theme.presentation.menu(TGActionMenu.ContactSelection).arrange(listOfNotNull(
            "select_all" to TGChoice(store.t("Select all")) { model.selectAll() },
            "share" to TGChoice(store.t("Share contact")) {
                store.sharing.show(TGShareRequest.Contacts(contacts.selection.orEmpty().sorted()))
                model.clearSelection()
            },
            "new_group" to TGChoice(store.t("Nuevo grupo con seleccionados")) { model.newGroup() },
            only?.let { "profile" to TGChoice(store.t("Contact card")) { open(TGRoute.Profile(chatOf(it))) } },
        )) + TGChoice(store.t("Cancelar")) {})
    }
    deleting?.let { contact ->
        TGChoices(store.t("Delete contact") + ": " + contact.name + "?", { deleting = null }, listOf(
            TGChoice(store.t("Confirm"), danger = true) { scope.launch { model.delete(contact.id) } },
            TGChoice(store.t("Cancelar")) {},
        ))
    }
}

/** A person of the list: ☐ or ☑ while choosing, the photo, the name and «@username · status». */
@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun TGContactRow(store: TGStore, contact: TGContact, chat: TGChat, chosen: Boolean?, tap: () -> Unit, hold: () -> Unit) {
    val theme = LocalTGTheme.current
    val haptic = LocalHapticFeedback.current
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    Row(
        Modifier
            .fillMaxWidth()
            .background(if (chosen == true || pressed) theme.selected else Color.Transparent)
            .tgSeparator(theme)
            .combinedClickable(interaction, indication = null, role = Role.Button, onLongClickLabel = store.t("Actions"),
                onLongClick = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); hold() }, onClick = tap)
            .then(if (chosen != null) Modifier.semantics { selected = chosen } else Modifier)
            .padding(theme.emDp(0.7f)),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f)),
    ) {
        // 5.1: TalkBack says «selected» from the row; the box drawn in text was read out as a symbol.
        if (chosen != null) Text(if (chosen) "☑" else "☐", style = theme.small(1.1f, if (chosen) theme.strong else theme.muted),
            modifier = Modifier.clearAndSetSemantics {})
        if (theme.presentation.listAvatars) TGChatAvatar(store, chat, theme.emDp(2.4f))
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.15f))) {
            TGInlineLabel(store, contact.name, contact.nameEmoji, contact.emojiStatus, style = theme.style(TGTextStyle.BODY, color = theme.peer(store.peerPalette.apply(contact.peerStyle)).nameColor(theme.dark) ?: theme.title).copy(fontWeight = theme.titleWeight),
                maxLines = 1, overflow = TextOverflow.Ellipsis)
            if (contact.detail.isNotEmpty()) {
                Text(contact.detail, style = theme.small(0.9f, theme.secondary, brush = theme.secondaryBrush), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
    }
}

// ---- Moderno

/** The contacts in «Moderno»: a rounded search, «+» with the ways to add, a context menu on each person,
 *  and a bar at the bottom while choosing people for a group. */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalFoundationApi::class)
@Composable
internal fun TGModernContactsScreen(store: TGStore, chats: TGChatsState, open: (TGModernRoute) -> Unit, close: () -> Unit) {
    // 4.2: «Add with QR code».
    val scanPerson = rememberScanPerson(store)
    val theme = LocalTGTheme.current
    val hero = LocalTGHero.current
    val model = store.contacts
    val contacts by model.state.collectAsState()
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    var adding by remember { mutableStateOf(false) }
    var menu by remember { mutableStateOf<Long?>(null) }
    var deleting by remember { mutableStateOf<TGContact?>(null) }
    var refreshing by remember { mutableStateOf(false) }
    /** 5.1: the height of the bar while choosing people, so the last rows can scroll above it at any font size. */
    var chooserHeight by remember { mutableIntStateOf(0) }
    // 5.1: asked again for another account or after the lock (see TGContactsScreen).
    val account by store.rememberShell { it.account }
    val revision by store.rememberShell { it.revision }
    LaunchedEffect(account, revision) { model.load() }
    var refreshBirthdays by remember(account, revision) { mutableIntStateOf(0) }
    val birthdays = rememberContactBirthdays(store, account, revision, refreshBirthdays)
    val chatOf: (TGContact) -> TGChat = { chats.chat(it.id) ?: it.chat }

    TGModernMaterial {
        Box(Modifier.fillMaxSize().tgBackground(theme)) {
            Column(Modifier.fillMaxSize()) {
                Row(Modifier.fillMaxWidth().heightIn(min = 56.dp).tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 4.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    // 4.0.1: a bottom tab's base has no way back.
                    if (!LocalTGTabRoot.current) IconButton(close) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong) }
                    else androidx.compose.foundation.layout.Spacer(Modifier.padding(start = 12.dp))
                    Text(store.t("Contactos"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush),
                        maxLines = tgReadableLines(), overflow = TextOverflow.Ellipsis, modifier = Modifier.tgHeading().weight(1f))
                    Box {
                        IconButton({ adding = true }) { Icon(Icons.Filled.Add, store.t("Actions"), tint = theme.controlStrong) }
                        TGActionDropdown(adding, { adding = false }, containerColor = theme.fill(theme.panel), shape = theme.modernFieldShape,
                            modifier = Modifier.tgPanelEffects(theme, theme.modernFieldShape)) {
                            item(store.t("Add contact"), TGModernIcons.PersonAdd) {
                                adding = false
                                model.show(TGContactForm.Contact(null, "", "", "", adding = true))
                            }
                            item(store.t("Add by username"), TGModernIcons.At) { adding = false; model.show(TGContactForm.Username) }
                            item(store.t("Add with QR code"), TGModernIcons.QrScan) { adding = false; scanPerson() }
                            item(store.t("Nuevo grupo"), TGModernIcons.Group) { adding = false; model.newGroup() }
                        }
                    }
                }
                Row(
                    Modifier.padding(horizontal = 16.dp, vertical = 8.dp).fillMaxWidth().height(44.dp).clip(theme.modernFieldShape)
                        .background(theme.panel).padding(horizontal = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(Icons.Filled.Search, null, tint = theme.muted, modifier = Modifier.size(20.dp))
                    Spacer(Modifier.size(8.dp))
                    // 5.1: the field keeps its own text: the query comes back a frame late through the model's state, and
                    // fast typing lost letters and the keyboard's composition.
                    val (query, edit) = tgEchoField(contacts.query) { model.search(it) }
                    BasicTextField(
                        value = query,
                        onValueChange = edit,
                        singleLine = true,
                        textStyle = theme.style(TGTextStyle.BODY),
                        cursorBrush = SolidColor(theme.strong),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search, autoCorrectEnabled = false),
                        modifier = Modifier.weight(1f).semantics { contentDescription = store.t("Search contacts") },
                        decorationBox = { field ->
                            Box {
                                if (query.text.isEmpty()) Text(store.t("Search contacts"), style = theme.style(TGTextStyle.BODY, color = theme.muted))
                                field()
                            }
                        },
                    )
                    if (contacts.query.isNotEmpty()) {
                        Icon(Icons.Filled.Close, store.t("Cerrar"), tint = theme.muted, modifier = Modifier.size(20.dp)
                            .clip(CircleShape).clickable(role = Role.Button) { model.search("") })
                    }
                }
                // 5.1: a failed or cancelled refresh left the pull spinner turning for good; it always stops now.
                PullToRefreshBox(refreshing, { scope.launch { refreshing = true; refreshBirthdays++; try { model.load() } finally { refreshing = false } } },
                    Modifier.fillMaxSize()) {
                    val rows = contacts.visible
                    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = when {
                        contacts.selection == null -> 16.dp
                        chooserHeight > 0 -> with(LocalDensity.current) { chooserHeight.toDp() } + 16.dp
                        else -> 150.dp
                    })) {
                        if (contacts.query.isBlank() && contacts.selection == null) tgBirthdays(store, birthdays, chats,
                            modern = true, profile = { open(TGModernRoute.Profile(it)) }, chat = { open(TGModernRoute.Chat(it)) })
                        if (rows.isEmpty()) item("empty") {
                            Row(Modifier.fillMaxWidth().height(120.dp), horizontalArrangement = Arrangement.Center,
                                verticalAlignment = Alignment.CenterVertically) {
                                if (contacts.items == null && contacts.failed == null) {
                                    CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                                    Spacer(Modifier.size(10.dp))
                                }
                                Text(contacts.failed ?: store.t(if (contacts.items == null) "Cargando..." else "Sin resultados."),
                                    style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                            }
                        }
                        items(rows, key = { it.id }) { contact ->
                            val chosen = contacts.selection?.let { contact.id in it }
                            Box {
                                Row(
                                    Modifier.fillMaxWidth()
                                        .background(if (chosen == true) theme.selected else Color.Transparent)
                                        .combinedClickable(role = Role.Button, onLongClickLabel = store.t("Actions"),
                                            onLongClick = { haptic.performHapticFeedback(HapticFeedbackType.LongPress); menu = contact.id }) {
                                            if (contacts.selection != null) {
                                                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                                model.toggle(contact.id)
                                            } else {
                                                // 4.2: the card, growing from the photo (Miguel: «que se abra su tarjeta de contacto, no el chat»).
                                                hero?.mark(contact.id)
                                                open(TGModernRoute.Profile(chatOf(contact)))
                                            }
                                        }
                                        .then(if (chosen != null) Modifier.semantics { selected = chosen } else Modifier)
                                        .padding(horizontal = 16.dp, vertical = 9.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                                ) {
                                    AnimatedVisibility(chosen != null, enter = scaleIn(theme.spring()) + fadeIn(theme.spring()),
                                        exit = scaleOut(theme.spring()) + fadeOut(theme.spring())) {
                                        if (chosen == true) Icon(Icons.Filled.CheckCircle, null, tint = theme.controlStrong, modifier = Modifier.size(24.dp))
                                        else Box(Modifier.size(24.dp).padding(2.dp).border(2.dp, theme.secondary, CircleShape))
                                    }
                                    // 4.2: the card grows from the photo (Miguel: «que la tarjeta de contacto se abra desde donde está la foto»).
                                    Box(Modifier.tgHeroSource(hero, contact.id)) { TGModernChatAvatar(store, chatOf(contact), 42.dp) }
                                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                        TGInlineLabel(store, contact.name, contact.nameEmoji, contact.emojiStatus, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.peer(store.peerPalette.apply(contact.peerStyle)).nameColor(theme.dark) ?: theme.title),
                                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                                        if (contact.detail.isNotEmpty()) {
                                            Text(contact.detail, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush),
                                                maxLines = 1, overflow = TextOverflow.Ellipsis)
                                        }
                                    }
                                }
                                TGActionDropdown(menu == contact.id, { menu = null }, containerColor = theme.fill(theme.panel),
                                    shape = theme.modernFieldShape, modifier = Modifier.tgPanelEffects(theme, theme.modernFieldShape)) {
                                    item(store.t("Open chat"), TGModernIcons.Chat) { menu = null; open(TGModernRoute.Chat(chatOf(contact))) }
                                    item(store.t("Share contact"), TGModernIcons.Forwarded) {
                                        menu = null
                                        store.sharing.show(TGShareRequest.Contacts(listOf(contact.id)))
                                    }
                                    item(store.t("Contact card"), Icons.Filled.AccountCircle) {
                                        menu = null
                                        hero?.mark(contact.id)
                                        open(TGModernRoute.Profile(chatOf(contact)))
                                    }
                                    item(store.t("Select"), Icons.Filled.CheckCircle) { menu = null; model.toggle(contact.id) }
                                    item(store.t("Edit contact"), Icons.Filled.Edit) {
                                        menu = null
                                        model.show(TGContactForm.Contact(contact.id, contact.first, contact.last, contact.phone, adding = false))
                                    }
                                    item(store.t("Delete contact"), Icons.Filled.Delete, danger = true) { menu = null; deleting = contact }
                                }
                            }
                            Box(Modifier.padding(start = 70.dp).fillMaxWidth().height(0.5.dp).background(theme.line))
                        }
                    }
                }
            }
            // While choosing: how many, select all and cancel, and the group with them.
            AnimatedVisibility(contacts.selection != null, Modifier.align(Alignment.BottomCenter),
                enter = slideInVertically(theme.spring()) { it } + fadeIn(theme.spring()),
                exit = slideOutVertically(theme.spring()) { it } + fadeOut(theme.spring())) {
                val chosen = contacts.selection.orEmpty()
                val order = theme.presentation.menu(TGActionMenu.ContactSelection)
                Column(
                    Modifier.fillMaxWidth().onSizeChanged { chooserHeight = it.height }.tgPanelEffects(theme, theme.modernSheetShape).clip(theme.modernSheetShape)
                        .background(theme.fill(theme.panel)).navigationBarsPadding().padding(horizontal = 16.dp, vertical = 12.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(store.t("Selected") + ": ${chosen.size}", style = theme.style(TGTextStyle.SUBHEADLINE, bold = true),
                            modifier = Modifier.weight(1f))
                        if (!order.customized) TextButton({ model.selectAll() }) {
                            Text(store.t("Select all"), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.controlStrong, brush = theme.controlStrongBrush))
                        }
                        TextButton({ model.clearSelection() }) {
                            Text(store.t("Cancelar"), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.controlStrong, brush = theme.controlStrongBrush))
                        }
                    }
                    val buttons = buildList {
                        if (order.customized) add("select_all" to "Select all")
                        add("new_group" to "Nuevo grupo con seleccionados")
                        add("share" to "Share contact")
                    }
                    order.arrange(buttons).forEach { label ->
                        when (label) {
                            "Nuevo grupo con seleccionados" -> TGModernPrimaryButton({ model.newGroup() }, Modifier.fillMaxWidth(), enabled = chosen.isNotEmpty()) {
                                Text(store.t(label), style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
                            }
                            "Select all" -> TextButton({ model.selectAll() }, Modifier.align(Alignment.CenterHorizontally)) {
                                Text(store.t(label), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.controlStrong, brush = theme.controlStrongBrush))
                            }
                            else -> TextButton({
                                store.sharing.show(TGShareRequest.Contacts(chosen.sorted()))
                                model.clearSelection()
                            }, Modifier.align(Alignment.CenterHorizontally), enabled = chosen.isNotEmpty()) {
                                Text(store.t(label), style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.controlStrong, brush = theme.controlStrongBrush))
                            }
                        }
                    }
                }
            }
        }
        deleting?.let { contact ->
            AlertDialog(
                onDismissRequest = { deleting = null },
                containerColor = theme.panel,
                title = { Text(store.t("Delete contact") + ": " + contact.name + "?", style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush)) },
                confirmButton = {
                    TextButton({
                        deleting = null
                        scope.launch { model.delete(contact.id) }
                    }) { Text(store.t("Delete contact"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.danger)) }
                },
                dismissButton = {
                    TextButton({ deleting = null }) { Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                },
            )
        }
    }
}

// ---- forms

/** One field of a form: its label, its text and its keyboard. */
private class TGFormField(val label: String, val text: String, val change: (String) -> Unit, val keyboard: KeyboardType)

/**
 * The forms of this phase in both designs: «+-- Add contact --+» with labelled fields and «[Save]» in
 * Clásico; a rounded sheet with the system's fields in Moderno. What failed shows in the form (a short
 * message of the app would stay under the sheet). [onGone] runs once it has gone, by its button or a swipe.
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
internal fun TGContactFormSheet(store: TGStore, form: TGContactForm, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val model = store.contacts
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val seed = form as? TGContactForm.Contact
    var first by remember { mutableStateOf(seed?.first.orEmpty()) }
    var last by remember { mutableStateOf(seed?.last.orEmpty()) }
    var phone by remember { mutableStateOf(seed?.phone?.takeIf { it.isNotEmpty() }?.let { "+" + it.trimStart('+') }.orEmpty()) }
    var title by remember { mutableStateOf("") }
    var about by remember { mutableStateOf("") }
    var forum by remember { mutableStateOf(false) }
    var username by remember { mutableStateOf("@") }
    var busy by remember { mutableStateOf(false) }
    /** Why the last try failed. */
    var problem by remember { mutableStateOf<String?>(null) }

    val heading = store.t(when (form) {
        is TGContactForm.Contact -> if (form.adding) "Add contact" else "Edit contact"
        TGContactForm.Username -> "Add by username"
        is TGContactForm.Community -> if (form.channel) "New channel" else "Nuevo grupo"
        is TGContactForm.Group -> "Nuevo grupo"
    })
    val action = store.t(when (form) {
        is TGContactForm.Contact -> "Save"
        TGContactForm.Username -> "Continuar"
        else -> "Create"
    })
    val ready = !busy && when (form) {
        is TGContactForm.Contact -> (first + last).isNotBlank() && (form.peer != null || phone.count { it.isDigit() } >= 5)
        TGContactForm.Username -> username.trim().length >= 2 && username != "@"
        else -> title.isNotBlank()
    }
    fun edit(set: (String) -> Unit): (String) -> Unit = { set(it); problem = null }
    val fields = when (form) {
        is TGContactForm.Contact -> listOf(
            TGFormField(store.t("First name"), first, edit { first = it }, KeyboardType.Text),
            TGFormField(store.t("Last name"), last, edit { last = it }, KeyboardType.Text),
            TGFormField(store.t("Phone number"), phone, edit { phone = it }, KeyboardType.Phone))
        TGContactForm.Username -> listOf(TGFormField("@username", username, edit { username = it }, KeyboardType.Uri))
        is TGContactForm.Community -> listOf(
            TGFormField(store.t(if (form.channel) "Title" else "Nombre del grupo:"), title, edit { title = it }, KeyboardType.Text),
            TGFormField(store.t("Description"), about, edit { about = it }, KeyboardType.Text))
        is TGContactForm.Group -> listOf(TGFormField(store.t("Nombre del grupo:"), title, edit { title = it }, KeyboardType.Text))
    }
    val forumOption = form is TGContactForm.Community && !form.channel
    val requesters = remember(fields.size) { List(fields.size) { FocusRequester() } }
    val leave: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    val submit: () -> Unit = submit@{
        // 5.1: [ready] is read as composed; a second tap (or «Done» on the keyboard) before the next frame created
        // the group or the channel twice. [busy] is the live value.
        if (!ready || busy) return@submit
        busy = true
        problem = null
        store.dismissToast()
        scope.launch {
            val done = when (form) {
                is TGContactForm.Contact -> model.save(form.peer, first.trim(), last.trim(), phone)
                TGContactForm.Username -> model.addByUsername(username)
                is TGContactForm.Community -> model.createCommunity(title.trim(), about, form.channel, forum)
                is TGContactForm.Group -> model.createGroup(title.trim(), form.people)
            }
            // 5.1: done, it stays busy while it goes down (its button came back for a moment); a failure without a
            // message of its own still says so in the form.
            if (done) leave() else {
                busy = false
                val text = store.state.value.toast
                problem = text ?: store.t("Error")
                if (text != null) store.dismissToast(text)
            }
        }
    }
    val next: (Int) -> Unit = { index -> if (index == fields.lastIndex) submit() else runCatching { requesters[index + 1].requestFocus() } }
    val imeAction: (Int) -> ImeAction = { index -> if (index == fields.lastIndex) ImeAction.Done else ImeAction.Next }

    if (!modern) {
        TGSheet(onGone, sheet, heading) {
            // After the sheet has risen: focusing during its animation may leave the keyboard down.
            LaunchedEffect(Unit) { delay(300); runCatching { requesters[0].requestFocus() } }
            Column(Modifier.padding(horizontal = theme.emDp(0.4f)).imePadding(), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.6f))) {
                fields.forEachIndexed { index, field ->
                    TGLabeledField(field.label, null) {
                        TGInput(field.text, field.change, Modifier.focusRequester(requesters[index]), label = field.label,
                            keyboard = field.keyboard, action = imeAction(index), onAction = { next(index) }, readOnly = busy)
                    }
                }
                if (forumOption) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.5f))) {
                        TGToggle(forum, store.t("Organizar el grupo por temas")) { forum = it }
                        Text(store.t("Organizar el grupo por temas"), style = theme.small(0.9f),
                            modifier = Modifier.clickable(role = Role.Switch) { forum = !forum })
                    }
                }
                problem?.let { Text(it, style = theme.small(0.9f, theme.danger)) }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.4f), Alignment.CenterHorizontally),
                    verticalAlignment = Alignment.CenterVertically) {
                    if (busy) TGSpinner(theme.strong)
                    TGButton(action, submit, primary = true, enabled = ready)
                    TGButton(store.t("Cancelar"), leave)
                }
            }
        }
    } else {
        TGModernMaterial {
            ModalBottomSheet(onDismissRequest = onGone, sheetState = sheet, containerColor = theme.fill(theme.panel),
                shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
                LaunchedEffect(Unit) { delay(300); runCatching { requesters[0].requestFocus() } }
                Column(Modifier.padding(horizontal = 20.dp).padding(bottom = 20.dp).imePadding(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(heading, style = theme.style(TGTextStyle.TITLE3, bold = true, color = theme.title, brush = theme.titleBrush), modifier = Modifier.tgHeading().weight(1f))
                        TextButton(leave) { Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                    }
                    fields.forEachIndexed { index, field ->
                        TGModernFormField(field, Modifier.focusRequester(requesters[index]), imeAction(index), busy) { next(index) }
                    }
                    if (forumOption) {
                        Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(role = Role.Switch) { forum = !forum },
                            verticalAlignment = Alignment.CenterVertically) {
                            Text(store.t("Organizar el grupo por temas"), style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                            Switch(forum, { forum = it }, colors = SwitchDefaults.colors(checkedTrackColor = theme.controlStrong,
                                checkedThumbColor = Color.White, uncheckedTrackColor = theme.secondary, uncheckedThumbColor = Color.White,
                                uncheckedBorderColor = theme.secondary))
                        }
                    }
                    problem?.let { Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger)) }
                    TGModernPrimaryButton(submit, Modifier.fillMaxWidth(), enabled = ready) {
                        if (busy) CircularProgressIndicator(color = theme.accentInk, strokeWidth = 2.dp, modifier = Modifier.size(20.dp))
                        else Text(action, style = theme.style(TGTextStyle.HEADLINE, color = theme.accentInk))
                    }
                }
            }
        }
    }
}

/** A field of «Moderno»'s forms: its name inside while it is empty; the cursor starts at the end. */
@Composable
private fun TGModernFormField(field: TGFormField, modifier: Modifier, action: ImeAction, busy: Boolean, onAction: () -> Unit) {
    val theme = LocalTGTheme.current
    var value by remember { mutableStateOf(TextFieldValue(field.text, TextRange(field.text.length))) }
    if (value.text != field.text) value = TextFieldValue(field.text, TextRange(field.text.length))
    BasicTextField(
        value = value,
        onValueChange = { value = it; if (it.text != field.text) field.change(it.text) },
        singleLine = true,
        readOnly = busy,
        textStyle = theme.style(TGTextStyle.BODY),
        cursorBrush = SolidColor(theme.strong),
        keyboardOptions = KeyboardOptions(keyboardType = field.keyboard, imeAction = action, autoCorrectEnabled = false),
        keyboardActions = KeyboardActions(onAny = { onAction() }),
        modifier = modifier.fillMaxWidth().tgPanelEffects(theme, theme.modernFieldShape).clip(theme.modernFieldShape)
            .tgBackground(theme).padding(14.dp).semantics { contentDescription = field.label },
        decorationBox = { inner ->
            Box {
                if (value.text.isEmpty()) Text(field.label, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                inner()
            }
        },
    )
}
