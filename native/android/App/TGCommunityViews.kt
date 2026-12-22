// 4.0 phase 3m: what TGCommunity.kt draws, in «Clásico» and «Moderno»: the members of a group or channel by
// tab, searched and in pages; «Ajustes» and its forms (title, description, username, default permissions,
// adding members); what an administrator may do with a member (their rights and title, restricting, removing
// or banning them for a while). As native/ios/App/TGCommunityViews.swift.
package org.tgas.nativeui

import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ScrollableTabRow
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRowDefaults
import androidx.compose.material3.TabRowDefaults.tabIndicatorOffset
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

/** One choice of a sheet of choices: its text, red when it cannot be undone, and its work once the sheet has gone. */
private class TGCommunityItem(val text: String, val danger: Boolean = false, val work: suspend () -> Unit)

/** The sheet [model] shows over the profile or the members, and where it goes ([open]) once it has gone. */
@Composable
internal fun TGCommunitySheets(store: TGStore, model: TGCommunity, modern: Boolean, open: (TGCommunityOpen) -> Unit) {
    val state by model.state.collectAsState()
    val clipboard = LocalClipboardManager.current
    LaunchedEffect(state.open) {
        state.open?.let {
            model.opened()
            open(it)
        }
    }
    val t = store::t
    val gone = { model.dismiss() }
    when (val sheet = state.sheet) {
        null -> {}
        is TGCommunitySheet.Manage -> key(sheet) {
            TGCommunityChoices(store, modern, model.info?.name.orEmpty(), sheet.actions.map { action ->
                TGCommunityItem(t(action.key), danger = action == TGCommunityAction.REMOVE_PHOTO) { model.choose(action) }
            }, gone)
        }
        is TGCommunitySheet.Choose -> key(sheet) {
            TGCommunityChoices(store, modern, sheet.title, sheet.choices.map { choice ->
                TGCommunityItem((if (choice.chosen) "✓ " else "") + choice.label) { model.set(sheet.field, choice.value) }
            }, gone)
        }
        is TGCommunitySheet.Link -> key(sheet) {
            TGCommunityChoices(store, modern, sheet.link, listOf(TGCommunityItem(t("Copy link")) { tgCopy(store, clipboard, sheet.link) }), gone)
        }
        is TGCommunitySheet.Discussion -> key(sheet) {
            val data = sheet.data
            TGCommunityChoices(store, modern, t("Link discussion group"), listOfNotNull(
                data.existing?.let { TGCommunityItem(t("Open linked group")) { model.openLinked(data) } },
                data.existing?.let { TGCommunityItem(t("Unlink discussion group"), danger = true) { model.askLink(data, null) } },
            ) + data.others.map { group -> TGCommunityItem(group.name) { model.askLink(data, group) } }, gone)
        }
        is TGCommunitySheet.Member -> key(sheet) {
            TGCommunityChoices(store, modern, sheet.member.name + " · " + t(sheet.details.role), sheet.actions.map { action ->
                TGCommunityItem(t(action.key), action.danger) { model.act(sheet.member, sheet.details, action) }
            }, gone)
        }
        is TGCommunitySheet.Confirm -> key(sheet) { TGCommunityQuestion(store, modern, sheet, gone) }
        is TGCommunitySheet.Text -> key(sheet) { TGCommunityTextForm(store, model, modern, sheet, gone) }
        is TGCommunitySheet.Permissions -> key(sheet) {
            TGCommunityRightsForm(store, modern, t("Permissions"), t("Guardar"), sheet.rights, onGone = gone) { chosen, _, _ ->
                model.savePermissions(sheet.rights, chosen)
            }
        }
        is TGCommunitySheet.Admin -> key(sheet) {
            TGCommunityRightsForm(store, modern, t("Administrator permissions"), t("Guardar"), sheet.details.adminRows(t),
                rank = if (sheet.details.basic) null else sheet.details.rank, onGone = gone) { chosen, rank, _ ->
                model.saveAdmin(sheet.member, sheet.details, chosen, rank.orEmpty())
            }
        }
        is TGCommunitySheet.Restrict -> key(sheet) {
            val title = if (sheet.action == "ban") t("Ban member") + ": " + sheet.member.name else t("Apply member permissions")
            TGCommunityRightsForm(store, modern, title, t("Confirm"), if (sheet.action == "restrict") sheet.details.permissions else emptyList(),
                durations = sheet.durations, onGone = gone) { chosen, _, duration ->
                model.saveRestriction(sheet.member, sheet, chosen, duration ?: "")
            }
        }
        is TGCommunitySheet.Invite -> key(sheet) { TGCommunityInviteForm(store, model, modern, sheet, gone) }
    }
}

/** A list of choices in a sheet; a choice closes it, then starts its work. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun TGCommunityChoices(store: TGStore, modern: Boolean, title: String, items: List<TGCommunityItem>, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    // 5.1: a second tap while the sheet slid away ran the choice twice (two pickers, two changes).
    var picked by remember { mutableStateOf(false) }
    val then: (TGCommunityItem?) -> Unit = then@{ item ->
        if (picked) return@then
        picked = true
        scope.launch { sheet.hide() }.invokeOnCompletion {
            onGone()
            if (item != null) store.launch(item.work)
        }
    }
    if (!modern) {
        TGSheet(onGone, sheet, title) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.55f).verticalScroll(rememberScrollState())) {
                items.forEach { item -> TGSheetItem(item.text, item.danger) { then(item) } }
            }
            TGSheetItem(store.t("Cancelar")) { then(null) }
        }
    } else {
        TGToolModernSheet(sheet, title, store.t("Cancelar"), { then(null) }, onGone) {
            Column(Modifier.weight(1f, fill = false).tgSheetCap(0.7f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)
                .padding(bottom = 24.dp)) {
                items.forEach { item ->
                    Text(item.text, style = theme.style(TGTextStyle.BODY, color = if (item.danger) theme.danger else theme.text),
                        modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp))
                            .clickable(role = Role.Button) { then(item) }.padding(horizontal = 8.dp, vertical = 13.dp))
                }
            }
        }
    }
}

/** A question before something that cannot be undone at once (confirmThen). */
@Composable
private fun TGCommunityQuestion(store: TGStore, modern: Boolean, question: TGCommunitySheet.Confirm, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    if (!modern) {
        TGChoices(question.text, onGone, listOf(
            TGChoice(store.t("Confirm"), danger = question.danger) { store.launch(question.action) },
            TGChoice(store.t("Cancelar")) {},
        ))
    } else {
        TGModernMaterial {
            AlertDialog(
                onDismissRequest = onGone,
                containerColor = theme.panel,
                title = { Text(question.text, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush)) },
                confirmButton = {
                    TextButton({
                        onGone()
                        store.launch(question.action)
                    }) {
                        Text(store.t("Confirm"), style = theme.style(TGTextStyle.BODY, bold = true,
                            color = if (question.danger) theme.danger else theme.controlStrong))
                    }
                },
                dismissButton = {
                    TextButton(onGone) { Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                },
            )
        }
    }
}

/** The title, the description (three lines) or the username, with «Guardar». */
@Composable
private fun TGCommunityTextForm(store: TGStore, model: TGCommunity, modern: Boolean, sheet: TGCommunitySheet.Text, onGone: () -> Unit) {
    var text by remember { mutableStateOf(sheet.value) }
    val ready = sheet.field != "title" || text.isNotBlank()
    TGComposeForm(store, sheet.title, store.t("Guardar"), modern, ready, { model.save(sheet.field, text) }, onGone) {
        TGComposeField(sheet.title, text, { text = it.take(sheet.limit) }, modern, lines = if (sheet.field == "about") 3 else 1,
            capitalize = sheet.field != "username")
    }
}

/**
 * A form of rights that are on or off (the default permissions, an administrator's rights, a member's
 * permissions) with «Select all» and «Desmarcar todos», maybe a title ([rank]) and how long ([durations]).
 * [submit] gets what each right is now, the title and the chosen duration.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGCommunityRightsForm(
    store: TGStore, modern: Boolean, title: String, action: String, rows: List<TGRight>, rank: String? = null,
    durations: List<TGCommunityChoice> = emptyList(), onGone: () -> Unit,
    submit: suspend (Map<String, Boolean>, String?, Any?) -> Boolean,
) {
    val theme = LocalTGTheme.current
    val chosen = remember { mutableStateMapOf<String, Boolean>().apply { rows.forEach { put(it.key, it.on) } } }
    var title2 by remember { mutableStateOf(rank.orEmpty()) }
    var duration by remember { mutableStateOf(durations.firstOrNull { it.chosen }?.value) }
    // What the account may not give stays as it is (a right it lacks and the member does not have).
    val free = rows.filter { it.grantable || it.on }
    TGComposeForm(store, title, action, modern, true, { submit(chosen.toMap(), if (rank == null) null else title2, duration) }, onGone) {
        if (free.size >= 2) {
            TGCommunityBulk(store, modern, { free.forEach { chosen[it.key] = true } }, { free.forEach { chosen[it.key] = false } })
        }
        rows.forEach { row ->
            TGComposeToggle(row.label, chosen[row.key] == true, { chosen[row.key] = it }, modern, enabled = row.grantable || row.on)
        }
        if (rank != null) {
            TGComposeField(store.t("Administrator title"), title2, { title2 = it.take(16) }, modern, capitalize = false)
        }
        if (durations.isNotEmpty()) {
            Text(store.t("Duration"), style = if (modern) theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.9f, theme.muted))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(if (modern) 8.dp else theme.emDp(0.3f)),
                verticalArrangement = Arrangement.spacedBy(if (modern) 8.dp else theme.emDp(0.3f))) {
                durations.forEach { choice -> TGCommunityChip(choice.label, duration == choice.value, modern) { duration = choice.value } }
            }
        }
    }
}

/** «Select all» and «Desmarcar todos» (bulkButtons). */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGCommunityBulk(store: TGStore, modern: Boolean, all: () -> Unit, none: () -> Unit) {
    val theme = LocalTGTheme.current
    if (modern) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TGCommunityChip(store.t("Select all"), false, true, all)
            TGCommunityChip(store.t("Desmarcar todos"), false, true, none)
        }
    } else {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.3f))) {
            TGButton(store.t("Select all"), all)
            TGButton(store.t("Desmarcar todos"), none)
        }
    }
}

/** One of several choices: TeleGraph's button («✓» when chosen) or a capsule in «Moderno». */
@Composable
private fun TGCommunityChip(text: String, selected: Boolean, modern: Boolean, action: () -> Unit) {
    val theme = LocalTGTheme.current
    if (modern) {
        Text(text, style = theme.style(TGTextStyle.SUBHEADLINE, bold = selected, color = if (selected) theme.background else theme.controlStrong),
            modifier = Modifier.clip(CircleShape).background(if (selected) theme.controlStrong else theme.controlStrong.copy(alpha = 0.1f))
                .clickable(role = Role.RadioButton, onClick = action).padding(horizontal = 12.dp, vertical = 7.dp)
                .semantics { this.selected = selected })
    } else {
        TGButton((if (selected) "✓ " else "") + text, action, primary = selected)
    }
}

/** «Add members»: the contacts, searched, one or up to fifty of them (inviteCommunityMembers). */
@Composable
private fun TGCommunityInviteForm(store: TGStore, model: TGCommunity, modern: Boolean, sheet: TGCommunitySheet.Invite, onGone: () -> Unit) {
    var query by remember { mutableStateOf("") }
    val chosen = remember { mutableStateMapOf<Long, Boolean>() }
    // 5.1: each contact's words were normalised again (two regexes each) on every letter and every tick.
    val haystacks = remember(sheet.contacts) {
        sheet.contacts.associate { it.id to searchWords(it.name + " " + it.username).joinToString(" ") }
    }
    val shown = remember(sheet.contacts, query) {
        val words = searchWords(query)
        sheet.contacts.filter { contact -> words.all { it in haystacks[contact.id].orEmpty() } }
    }
    val selected = chosen.filterValues { it }.keys
    TGComposeForm(store, store.t("Add members"), store.t("Confirm"), modern, selected.isNotEmpty(),
        { model.addMembers(sheet.contacts.map { it.id }.filter { it in selected }) }, onGone) {
        TGComposeField(store.t("Search contacts"), query, { query = it }, modern, capitalize = false)
        if (sheet.limit > 1) {
            TGCommunityBulk(store, modern, {
                shown.forEach { if (chosen.count { it.value } < sheet.limit) chosen[it.id] = true }
            }, { chosen.clear() })
        }
        if (shown.isEmpty()) Text(store.t("Sin resultados."), style = LocalTGTheme.current.small(0.9f, LocalTGTheme.current.muted))
        shown.take(100).forEach { contact ->
            TGComposeToggle(contact.name, chosen[contact.id] == true, { on ->
                when {
                    !on -> chosen.remove(contact.id)
                    sheet.limit == 1 -> { chosen.clear(); chosen[contact.id] = true }
                    chosen.count { it.value } < sheet.limit -> chosen[contact.id] = true
                }
            }, modern)
        }
    }
}

private val SEARCH_MARKS = Regex("\\p{M}+")
private val SEARCH_SPACES = Regex("\\s+")

/** The words of a search, without case or accents (app.js searchText). */
private fun searchWords(text: String): List<String> =
    java.text.Normalizer.normalize(text.lowercase(), java.text.Normalizer.Form.NFD).replace(SEARCH_MARKS, "")
        .split(SEARCH_SPACES).filter { it.isNotEmpty() }

// ---- the members (communityMembers)

/** The members in «Clásico»: «< name», the tabs, the search, the rows and «Más» (app.js's sheet, as a screen). */
@OptIn(ExperimentalFoundationApi::class)
@Composable
internal fun TGMembersScreen(store: TGStore, chats: TGChatsState, chat: TGChat, info: TGCommunityInfo, open: (TGRoute) -> Unit,
                             close: () -> Unit) {
    val theme = LocalTGTheme.current
    // A row or a tab lets the search go, so the keyboard does not come back when a sheet closes.
    val focus = LocalFocusManager.current
    val members = remember(chat.id) { TGMembers(store, chat.id, info.memberTabs) }
    // 5.1: after a change the list comes again without first emptying into «Cargando...».
    val community = remember(chat.id) { TGCommunity(store, chat.id) { members.reload(0, keep = true) } }
    community.info = info
    val state by members.state.collectAsState()
    LaunchedEffect(members) { if (state.items == null) members.reload(0) }
    val name = chats.chat(chat.id)?.name ?: chat.name
    Box(Modifier.fillMaxSize()) {
        TGBackdrop(store)
        Column(Modifier.fillMaxSize()) {
            TGBar {
                TGSymbolButton("<", store.t("Volver"), close)
                TGBarTitle(store.t("Members"), sub = name)
            }
            TGTabs(store, info.memberTabs, on = { it == state.mode }, select = { focus.clearFocus(); members.select(it) })
            if (state.searches) {
                Box(Modifier.fillMaxWidth().tgPanel(theme).tgSeparator(theme, "solid", color = theme.line)
                    .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.5f))) {
                    TGInput(state.query, { members.search(it) }, placeholder = store.t("Buscar"), action = ImeAction.Search)
                }
            }
            LazyColumn(Modifier.fillMaxSize()) {
                val rows = state.items
                if (rows == null || rows.isEmpty() && state.failed == null) item("empty") {
                    Box(Modifier.fillMaxWidth().height(120.dp)) {
                        TGEmpty(store.t(if (rows == null) "Cargando..." else "Sin resultados."), busy = rows == null)
                    }
                }
                items(rows.orEmpty(), key = { it.id }) { member ->
                    TGMemberRow(store, member, chats.chat(member.id) ?: member.chat, false) {
                        focus.clearFocus()
                        store.launch { community.member(member, info.managesMembers) }
                    }
                }
                state.failed?.let { failed ->
                    item("failed") {
                        Column(Modifier.fillMaxWidth().padding(theme.emDp(0.8f)), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.4f))) {
                            Text(failed, style = theme.small(0.9f, theme.danger))
                            TGButton(store.t("Reintentar"), { members.retry() })
                        }
                    }
                }
                if (state.more && state.failed == null) item("more") {
                    Box(Modifier.fillMaxWidth().padding(theme.emDp(0.6f)), contentAlignment = Alignment.Center) {
                        if (state.loading) TGSpinner(theme.strong) else TGButton(store.t("Más"), { members.more() })
                    }
                }
            }
        }
    }
    TGCommunitySheets(store, community, modern = false) { place ->
        when (place) {
            is TGCommunityOpen.Chat -> open(TGRoute.Chat(chats.chat(place.chat.id) ?: place.chat))
            is TGCommunityOpen.Profile -> open(TGRoute.Profile(chats.chat(place.chat.id) ?: place.chat))
        }
    }
}

/** The members in «Moderno»: Material's tabs, a rounded search and rows with their photo; the next page comes
 *  when the end shows. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGModernMembersScreen(store: TGStore, chats: TGChatsState, chat: TGChat, info: TGCommunityInfo,
                                   open: (TGModernRoute) -> Unit, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val haptic = LocalHapticFeedback.current
    val focus = LocalFocusManager.current
    val members = remember(chat.id) { TGMembers(store, chat.id, info.memberTabs) }
    // 5.1: after a change the list comes again without first emptying into «Cargando...».
    val community = remember(chat.id) { TGCommunity(store, chat.id) { members.reload(0, keep = true) } }
    community.info = info
    val state by members.state.collectAsState()
    LaunchedEffect(members) { if (state.items == null) members.reload(0) }
    val tabs = info.memberTabs
    val selected = tabs.indexOfFirst { it.first == state.mode }.coerceAtLeast(0)
    TGModernMaterial {
        Column(Modifier.fillMaxSize().tgBackground(theme)) {
            Row(Modifier.fillMaxWidth().heightIn(min = 60.dp).tgPanel(theme, theme.fill(theme.bar)).padding(horizontal = 4.dp),
                verticalAlignment = Alignment.CenterVertically) {
                IconButton(close) { Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong) }
                Column(Modifier.weight(1f)) {
                    Text(store.t("Members"), style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = tgReadableLines(), modifier = Modifier.tgHeading())
                    Text(chats.chat(chat.id)?.name ?: chat.name, style = theme.style(TGTextStyle.CAPTION, color = theme.secondary, brush = theme.secondaryBrush),
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
            ScrollableTabRow(selected, containerColor = theme.fill(theme.bar), contentColor = theme.strong, edgePadding = 8.dp,
                indicator = { positions ->
                    if (selected < positions.size) TabRowDefaults.PrimaryIndicator(Modifier.tabIndicatorOffset(positions[selected]),
                        width = 36.dp, color = theme.strong)
                },
                divider = { Box(Modifier.fillMaxWidth().height(0.5.dp).background(theme.line)) }) {
                tabs.forEachIndexed { index, (mode, label) ->
                    val on = index == selected
                    Tab(on, {
                        if (!on) {
                            haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                            focus.clearFocus()
                            members.select(mode)
                        }
                    }, text = {
                        Text(store.t(label), style = theme.style(TGTextStyle.SUBHEADLINE, bold = on, color = if (on) theme.title else theme.secondary, brush = if (on) theme.titleBrush else theme.secondaryBrush))
                    })
                }
            }
            if (state.searches) {
                Row(
                    Modifier.padding(horizontal = 16.dp, vertical = 8.dp).fillMaxWidth().height(44.dp).clip(theme.modernFieldShape)
                        .background(theme.panel).padding(horizontal = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(Icons.Filled.Search, null, tint = theme.muted, modifier = Modifier.size(20.dp))
                    Spacer(Modifier.size(8.dp))
                    BasicTextField(
                        value = state.query,
                        onValueChange = { members.search(it) },
                        singleLine = true,
                        textStyle = theme.style(TGTextStyle.BODY),
                        cursorBrush = SolidColor(theme.strong),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search, autoCorrectEnabled = false),
                        modifier = Modifier.weight(1f).semantics { contentDescription = store.t("Buscar") },
                        decorationBox = { field ->
                            Box {
                                if (state.query.isEmpty()) Text(store.t("Buscar"), style = theme.style(TGTextStyle.BODY, color = theme.muted))
                                field()
                            }
                        },
                    )
                    if (state.query.isNotEmpty()) {
                        Icon(Icons.Filled.Close, store.t("Cerrar"), tint = theme.muted, modifier = Modifier.size(20.dp)
                            .clip(CircleShape).clickable(role = Role.Button) { members.search("") })
                    }
                }
            }
            val rows = state.items
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 24.dp)) {
                if (rows == null || rows.isEmpty() && state.failed == null) item("empty") {
                    Row(Modifier.fillMaxWidth().height(120.dp), horizontalArrangement = Arrangement.Center,
                        verticalAlignment = Alignment.CenterVertically) {
                        if (rows == null) {
                            CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.size(10.dp))
                        }
                        Text(store.t(if (rows == null) "Cargando..." else "Sin resultados."), style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                    }
                }
                items(rows.orEmpty(), key = { it.id }) { member ->
                    TGMemberRow(store, member, chats.chat(member.id) ?: member.chat, true) {
                        haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                        focus.clearFocus()
                        store.launch { community.member(member, info.managesMembers) }
                    }
                    if (member == rows?.lastOrNull() && state.more) LaunchedEffect(state.next) { members.more() }
                }
                state.failed?.let { failed ->
                    item("failed") {
                        Column(Modifier.fillMaxWidth().padding(16.dp), horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Text(failed, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger))
                            TextButton({ members.retry() }) {
                                Text(store.t("Reintentar"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush))
                            }
                        }
                    }
                }
                if (state.more && state.loading) item("more") {
                    Box(Modifier.fillMaxWidth().padding(12.dp), contentAlignment = Alignment.Center) {
                        CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                    }
                }
            }
        }
        TGCommunitySheets(store, community, modern = true) { place ->
            when (place) {
                is TGCommunityOpen.Chat -> open(TGModernRoute.Chat(chats.chat(place.chat.id) ?: place.chat))
                is TGCommunityOpen.Profile -> open(TGModernRoute.Profile(chats.chat(place.chat.id) ?: place.chat))
            }
        }
    }
}

/** A member: the photo, the name and «role · title · status». */
@Composable
private fun TGMemberRow(store: TGStore, member: TGMember, chat: TGChat, modern: Boolean, tap: () -> Unit) {
    val theme = LocalTGTheme.current
    val line = member.line(store::t)
    if (modern) {
        Column {
            Row(
                Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = tap).padding(horizontal = 16.dp, vertical = 9.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                TGModernChatAvatar(store, chat, 42.dp)
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(member.name, style = theme.style(TGTextStyle.BODY, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = 1,
                        overflow = TextOverflow.Ellipsis)
                    if (line.isNotEmpty()) Text(line, style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.secondary, brush = theme.secondaryBrush), maxLines = 1,
                        overflow = TextOverflow.Ellipsis)
                }
            }
            Box(Modifier.padding(start = 70.dp).fillMaxWidth().height(0.5.dp).background(theme.line))
        }
    } else {
        val interaction = remember { MutableInteractionSource() }
        val pressed by interaction.collectIsPressedAsState()
        Row(
            Modifier.fillMaxWidth().background(if (pressed) theme.selected else Color.Transparent).tgSeparator(theme)
                .clickable(interaction, indication = null, role = Role.Button, onClick = tap).padding(theme.emDp(0.7f)),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f)),
        ) {
            if (theme.presentation.listAvatars) TGChatAvatar(store, chat, theme.emDp(2.4f))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(theme.emDp(0.15f))) {
                Text(member.name, style = theme.style(TGTextStyle.BODY, color = theme.title, brush = theme.titleBrush).copy(fontWeight = theme.titleWeight),
                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                if (line.isNotEmpty()) Text(line, style = theme.small(0.9f, theme.secondary, brush = theme.secondaryBrush), maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
    }
}
