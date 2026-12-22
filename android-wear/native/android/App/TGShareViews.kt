// 4.0 phase 3c: the sheet of TGShare.kt in both designs, as native/ios/App/TGShare.swift's
// TGShareSheet: «Reenviar a…» / «Share contact», the search and the chats; a forum then shows its
// topics. «+-- Title --+» with rows in Clásico; a rounded sheet with photos in Moderno.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsPressedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * The chat that receives what [request] holds. What failed shows in the sheet (a short message of the
 * app would stay under it). [onGone] runs once it has gone: by a choice, its button or a swipe.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGShareSheet(store: TGStore, chats: TGChatsState, request: TGShareRequest, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val model = store.sharing
    val sharing by model.state.collectAsState()
    val scope = rememberCoroutineScope()
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val tall = (LocalConfiguration.current.screenHeightDp * 0.5f).dp
    val heading = store.t(when {
        sharing.forum != null -> "Elegir tema"
        request is TGShareRequest.Contacts -> "Share contact"
        request is TGShareRequest.Story -> "Share"
        else -> "Reenviar a..."
    })
    val prompt = store.t(if (sharing.forum == null) "Buscar" else "Buscar temas")
    val leave: () -> Unit = { scope.launch { sheet.hide() }.invokeOnCompletion { onGone() } }
    fun name(chat: TGChat) = if (chat.isSelf) store.t("Saved Messages") else chat.name
    var searchFocused by remember { mutableStateOf(false) }
    val submit = { if (sharing.forum == null) store.chats.rememberSearch(sharing.query, "forward") }
    val focusSearch = Modifier.onFocusChanged {
        if (searchFocused && !it.isFocused) submit()
        searchFocused = it.isFocused
    }
    val pick: (TGChat) -> Unit = { chat -> submit(); scope.launch { if (model.choose(chat)) leave() } }
    val pickTopic: (TGForumTopic) -> Unit = { topic -> scope.launch { if (model.choose(topic)) leave() } }
    val rows = remember(sharing.query, chats.chats, chats.archived) { sharing.candidates(chats, store.t("Saved Messages")) }

    // The topics follow the search after a pause, so each letter does not ask Telegram.
    LaunchedEffect(sharing.query, sharing.forum?.id) {
        if (sharing.forum == null) return@LaunchedEffect
        delay(400)
        model.searchTopics()
    }

    if (!modern) {
        TGSheet(onGone, sheet, heading) {
            Column(Modifier.imePadding()) {
                TGInput(sharing.query, model::search, focusSearch.fillMaxWidth().padding(horizontal = theme.emDp(0.4f)).padding(bottom = theme.emDp(0.4f)),
                    placeholder = prompt, action = ImeAction.Search, onAction = submit,
                    trailing = if (sharing.busy) ({ TGSpinner(theme.strong) }) else null)
                if (searchFocused && sharing.forum == null && sharing.query.isEmpty()) chats.account?.let {
                    TGRecentChatSearch(store, it, "forward", false, model::search, open = pick)
                }
                sharing.problem?.let {
                    Text(it, style = theme.small(0.9f, theme.danger),
                        modifier = Modifier.padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.3f)))
                }
                LazyColumn(Modifier.fillMaxWidth().height(tall)) {
                    val topics = sharing.topics
                    if (sharing.forum != null) {
                        if (topics == null) item("wait") { TGShareNote(store.t("Cargando..."), busy = true) }
                        else {
                            if (topics.isEmpty()) item("none") { TGShareNote(store.t("Sin resultados.")) }
                            items(topics, key = { "t" + it.id }) { topic ->
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    if (topic.iconEmoji != null) TGTopicIcon(store, topic, 26.dp, square = true)
                                    TGSheetItem(topic.title) { if (!sharing.busy) pickTopic(topic) }
                                }
                            }
                            if (sharing.moreTopics) item("more") {
                                TGSheetItem(store.t("Cargar más")) { if (!sharing.busy) scope.launch { model.loadTopics() } }
                            }
                        }
                    } else {
                        if (rows.isEmpty()) item("none") {
                            TGShareNote(store.t(if (chats.loaded) "Sin resultados." else "Cargando..."), busy = !chats.loaded)
                        }
                        items(rows, key = { it.id }) { chat -> TGShareRow(store, chat, name(chat)) { if (!sharing.busy) pick(chat) } }
                    }
                }
                if (sharing.forum != null) TGSheetItem(store.t("Volver")) { model.leaveForum() }
                TGSheetItem(store.t("Cancelar"), onClick = leave)
            }
        }
    } else {
        TGModernMaterial {
            ModalBottomSheet(onDismissRequest = onGone, sheetState = sheet, containerColor = theme.fill(theme.panel),
                shape = theme.modernSheetShape, dragHandle = { BottomSheetDefaults.DragHandle(color = theme.muted) }) {
                Column(Modifier.fillMaxHeight(0.92f).padding(horizontal = 20.dp).imePadding(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (sharing.forum != null) {
                            IconButton({ model.leaveForum() }) {
                                Icon(Icons.AutoMirrored.Filled.ArrowBack, store.t("Volver"), tint = theme.controlStrong)
                            }
                        }
                        Text(heading, style = theme.style(TGTextStyle.TITLE3, bold = true, color = theme.title, brush = theme.titleBrush), maxLines = tgReadableLines(),
                            overflow = TextOverflow.Ellipsis, modifier = Modifier.tgHeading().weight(1f))
                        if (sharing.busy) {
                            CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                            Spacer(Modifier.size(8.dp))
                        }
                        TextButton(leave) { Text(store.t("Cancelar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
                    }
                    Row(Modifier.fillMaxWidth().tgPanelEffects(theme, theme.modernFieldShape).clip(theme.modernFieldShape)
                        .tgBackground(theme).padding(horizontal = 12.dp, vertical = 11.dp),
                        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Icon(Icons.Filled.Search, null, tint = theme.secondary, modifier = Modifier.size(20.dp))
                        // 5.1: the field keeps its own text (as TGInput); the sheet's comes back a frame later and could drop letters.
                        val (query, typed) = tgEchoField(sharing.query, model::search)
                        BasicTextField(query, typed, singleLine = true, textStyle = theme.style(TGTextStyle.BODY),
                            cursorBrush = SolidColor(theme.strong),
                            keyboardActions = androidx.compose.foundation.text.KeyboardActions(onSearch = { submit(); defaultKeyboardAction(ImeAction.Search) }),
                            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search, autoCorrectEnabled = false),
                            modifier = focusSearch.weight(1f).semantics { contentDescription = prompt },
                            decorationBox = { inner ->
                                Box {
                                    if (query.text.isEmpty()) Text(prompt, style = theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush))
                                    inner()
                                }
                            })
                    }
                    if (searchFocused && sharing.forum == null && sharing.query.isEmpty()) chats.account?.let {
                        TGRecentChatSearch(store, it, "forward", true, model::search, open = pick)
                    }
                    sharing.problem?.let { Text(it, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.danger)) }
                    LazyColumn(Modifier.fillMaxWidth().weight(1f)) {
                        val topics = sharing.topics
                        if (sharing.forum != null) {
                            if (topics == null) item("wait") { TGShareNote(store.t("Cargando..."), busy = true, modern = true) }
                            else {
                                if (topics.isEmpty()) item("none") { TGShareNote(store.t("Sin resultados."), modern = true) }
                                items(topics, key = { "t" + it.id }) { topic ->
                                    TGModernShareRow(topic.title, { if (!sharing.busy) pickTopic(topic) }) {
                                        Box(Modifier.size(38.dp), contentAlignment = Alignment.Center) {
                                            TGTopicIcon(store, topic, 38.dp)
                                        }
                                    }
                                }
                                if (sharing.moreTopics) item("more") {
                                    TextButton({ if (!sharing.busy) scope.launch { model.loadTopics() } }) {
                                        Text(store.t("Cargar más"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                                    }
                                }
                            }
                        } else {
                            if (rows.isEmpty()) item("none") {
                                TGShareNote(store.t(if (chats.loaded) "Sin resultados." else "Cargando..."), busy = !chats.loaded, modern = true)
                            }
                            items(rows, key = { it.id }) { chat ->
                                TGModernShareRow(name(chat), { if (!sharing.busy) pick(chat) }, store, chat) { TGModernChatAvatar(store, chat, 38.dp) }
                            }
                        }
                    }
                }
            }
        }
    }
}

/** «Cargando...» or «Sin resultados.» where the rows would be. */
@Composable
private fun TGShareNote(text: String, busy: Boolean = false, modern: Boolean = false) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().height(100.dp), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
        if (busy) {
            if (modern) CircularProgressIndicator(color = theme.secondary, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
            else TGSpinner(theme.muted)
            Spacer(Modifier.size(10.dp))
        }
        Text(text, style = if (modern) theme.style(TGTextStyle.BODY, color = theme.secondary, brush = theme.secondaryBrush) else theme.small(0.95f, theme.muted))
    }
}

/** A chat of «Clásico»'s sheet: its photo (or «> ») and its name over a dashed line; «#» marks a forum. */
@Composable
private fun TGShareRow(store: TGStore, chat: TGChat, name: String, onClick: () -> Unit) {
    val theme = LocalTGTheme.current
    val interaction = remember { MutableInteractionSource() }
    val pressed by interaction.collectIsPressedAsState()
    Row(
        Modifier.fillMaxWidth().heightIn(min = maxOf(theme.presentation.buttonHeight, 48).dp)
            .background(if (pressed) theme.selected else Color.Transparent)
            .tgSeparator(theme, "dashed", color = theme.line)
            .clickable(interaction, indication = null, role = Role.Button, onClick = onClick)
            .padding(horizontal = theme.emDp(0.6f), vertical = theme.emDp(0.3f)),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(theme.emDp(0.6f)),
    ) {
        if (theme.presentation.listAvatars) TGChatAvatar(store, chat, theme.emDp(2f))
        TGInlineLabel(store, buildAnnotatedString {
            if (theme.decorated && !theme.presentation.listAvatars) withStyle(SpanStyle(color = theme.muted)) { append("> ") }
            append(name)
        }, chat.nameEmoji, chat.emojiStatus, style = theme.style(TGTextStyle.BODY, color = theme.control, brush = theme.controlBrush), maxLines = 1, overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f))
        if (chat.forum) Text("#", style = theme.small(0.9f, theme.muted))
    }
}

/** A row of «Moderno»'s sheet: what leads it and its name over a hairline. */
@Composable
private fun TGModernShareRow(text: String, onClick: () -> Unit, store: TGStore? = null, chat: TGChat? = null, lead: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick).tgSeparator(theme, "solid", color = theme.line)
        .padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        lead()
        TGInlineLabel(store, text, chat?.nameEmoji.orEmpty(), chat?.emojiStatus, style = theme.style(TGTextStyle.BODY, color = theme.title, brush = theme.titleBrush), maxLines = 1, overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f))
    }
}
