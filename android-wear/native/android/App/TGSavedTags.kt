// One set of account-scoped Saved Message tags for both Android layouts.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONObject

internal class TGSavedTagList {
    var data by mutableStateOf<TGSavedTags?>(null)
    var error by mutableStateOf<String?>(null)
    var attempt by mutableIntStateOf(0)
    fun retry() { attempt++ }
}

private val LocalSavedTagCatalog = compositionLocalOf<TGSavedTagList?> { null }

/** A single request for all visible bubbles, including their lifted copies. Never load a catalog in other chats. */
@Composable
internal fun TGSavedTagProvider(store: TGStore, self: Boolean, state: TGConversationState?, content: @Composable () -> Unit) {
    val session = if (self && remember(state?.messages) { state?.messages?.any { it.savedTags.isNotEmpty() } == true })
        rememberSavedSession(store) else null
    val catalog = if (session != null) rememberSavedTags(session, null) else null
    CompositionLocalProvider(LocalSavedTagCatalog provides catalog, content = content)
}

@Composable
internal fun TGReactionCaption(message: TGMessage, reaction: TGReaction, style: TextStyle) {
    val label = if (reaction.value in message.albumReactor.savedTags)
        LocalSavedTagCatalog.current?.data?.tags?.get(reaction.value)?.title.orEmpty() else reaction.count.toString()
    if (label.isNotBlank()) Text(label, style = style, maxLines = 1, overflow = TextOverflow.Ellipsis)
}

@Composable
internal fun rememberSavedTags(session: TGSavedSession, peer: Long?): TGSavedTagList {
    if (peer == null) LocalSavedTagCatalog.current?.let { return it }
    val result = remember(session, peer) { TGSavedTagList() }
    val version by session.store.savedRevision.collectAsState()
    val covered = LocalTGChatCovered.current
    LaunchedEffect(result, version, result.attempt, covered) {
        if (covered) return@LaunchedEffect
        if (result.data != null) delay(300)
        result.error = null
        session.read({ result.error = it }) {
            TGSavedTags.from(session.api.savedTags(session.owner, peer) as JSONObject)
        }?.let { result.data = it }
    }
    return result
}

@Composable
private fun SavedTagName(session: TGSavedSession, tag: TGSavedTag, modern: Boolean, gone: () -> Unit) {
    val store = session.store
    var text by remember(tag) { mutableStateOf(tag.title) }
    val clean = text.trim()
    TGComposeForm(store, store.t("Edit tag"), store.t("Guardar"), modern,
        ready = clean != tag.title && clean.codePointCount(0, clean.length) <= 12 && clean.none { it.code < 32 },
        submit = { session.change { session.api.savedTagTitle(session.owner, tag.value, clean) == true } },
        onGone = gone) {
        TGComposeField(store.t("Tag name"), text, { text = it }, modern)
        val theme = LocalTGTheme.current
        Text("${clean.codePointCount(0, clean.length)} / 12", Modifier.align(Alignment.End).padding(10.dp),
            style = theme.small(0.8f, theme.muted))
    }
}

@Composable
internal fun TGSavedTagFilter(
    session: TGSavedSession, available: TGSavedTags?, filters: List<String>, modern: Boolean, change: (List<String>) -> Unit,
) {
    val store = session.store
    val theme = LocalTGTheme.current
    val tags = available?.tags.orEmpty()
    if (tags.isEmpty() && filters.isEmpty()) return
    var editing by remember(session) { mutableStateOf<TGSavedTag?>(null) }
    LazyRow(Modifier.fillMaxWidth(), contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
        items((listOf("") + tags.keys + filters).distinct(), key = { it }) { value ->
            val active = if (value.isEmpty()) filters.isEmpty() else value in filters
            val tag = tags[value]
            Row(Modifier.clip(RoundedCornerShape(if (modern) 22.dp else 5.dp))
                .background(if (active) theme.controlStrong.copy(alpha = 0.22f) else theme.fill(theme.panel))
                .semantics { selected = active }
                .combinedClickable(role = Role.Button, onClick = {
                    change(when {
                        value.isEmpty() -> emptyList()
                        active -> filters - value
                        else -> filters + value
                    })
                }, onLongClickLabel = store.t("Edit tag"), onLongClick = if (tag != null) ({ editing = tag }) else null)
                .defaultMinSize(minHeight = 40.dp).padding(horizontal = 12.dp, vertical = 5.dp),
                horizontalArrangement = Arrangement.spacedBy(5.dp), verticalAlignment = Alignment.CenterVertically) {
                if (active) Icon(Icons.Default.Check, null, Modifier.size(16.dp), tint = theme.controlStrong)
                if (value.isNotEmpty()) TGReactionEmoji(store, value, theme.style(TGTextStyle.BODY), 22.dp, session.client)
                val label = if (value.isEmpty()) store.t("All Messages") else tag?.title.orEmpty()
                if (label.isNotBlank()) Text(label, style = theme.style(TGTextStyle.SUBHEADLINE, bold = active))
                if (tag != null) Text(tag.count.toString(), style = theme.small(0.8f, theme.secondary, brush = theme.secondaryBrush))
            }
        }
    }
    editing?.let { SavedTagName(session, it, modern) { editing = null } }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGSavedTagEditor(store: TGStore, me: Long, message: TGMessage, modern: Boolean, gone: () -> Unit) {
    val session = rememberSavedSession(store) ?: return
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val catalog = rememberSavedTags(session, null)
    val available = catalog.data
    // Only the server can distinguish genuine tags from historical ordinary reactions.
    var chosen by remember(message.id, session) { mutableStateOf(message.savedTags) }
    var changing by remember { mutableStateOf(false) }
    var picking by remember { mutableStateOf(false) }
    var editing by remember { mutableStateOf<TGSavedTag?>(null) }
    fun toggle(value: String) {
        if (changing || value.isBlank() || available?.premium != true || message.legacyReactions || !session.current()) return
        val enabled = value !in chosen
        changing = true
        scope.launch {
            try {
                session.change {
                    val answer = session.api.savedTag(session.owner, message.id, value, enabled) as JSONObject
                    val fresh = tgSavedValues(answer.getJSONArray("saved_tags"))
                    if (session.current()) {
                        chosen = fresh
                        store.conversation.savedTagsChanged(session.owner, me, message.id, fresh)
                    }
                    true
                }
            } finally { changing = false }
        }
    }
    if (picking) {
        val picker = rememberModalBottomSheetState(skipPartiallyExpanded = true)
        val then: (() -> Unit) -> Unit = { after ->
            scope.launch { picker.hide(); picking = false; after() }
        }
        TGStickerSheet(store, picker, modern, TGMessageTool.Stickers(custom = true), then, { work -> scope.launch { work() } },
            { picking = false }, pickTitle = store.t("Add tag"), pickEmoji = { id, alt -> toggle(id.ifBlank { alt }) })
        return
    }
    editing?.let { tag ->
        SavedTagName(session, tag, modern) { editing = null }
        return
    }
    val title = store.t("Saved Tags")
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true, confirmValueChange = { !changing })
    val close = { if (!changing) gone() }
    val content: @Composable ColumnScope.() -> Unit = {
        val warning = when {
            available == null -> catalog.error
            !available.premium -> store.t("Saved message tags require Telegram Premium.")
            message.legacyReactions -> store.t("Remove the old reactions from this message before adding tags.")
            else -> null
        }
        if (warning != null) {
            Text(warning, Modifier.padding(16.dp), style = theme.style(TGTextStyle.BODY))
            if (available == null) TGButton(store.t("Reintentar"), { catalog.retry() })
        } else if (available == null) {
            Box(Modifier.fillMaxWidth().padding(20.dp), contentAlignment = Alignment.Center) { TGSpinner(theme.secondary) }
        } else {
            val values = (available.tags.keys.toList() + available.defaults + chosen).distinct()
            LazyColumn(Modifier.weight(1f, fill = false).tgSheetCap(0.65f).fillMaxWidth()) {
                item {
                    Row(Modifier.fillMaxWidth().clickable(enabled = !changing, role = Role.Button) { picking = true }
                        .padding(horizontal = 16.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                        Icon(TGModernIcons.AddCircle, null, tint = theme.controlStrong)
                        Spacer(Modifier.width(14.dp))
                        Text(store.t("Add tag"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    }
                }
                items(values, key = { it }) { value ->
                    val tag = available.tags[value]
                    val active = value in chosen
                    Row(Modifier.fillMaxWidth().semantics { selected = active }
                        .clickable(enabled = !changing, role = Role.Checkbox) { toggle(value) }
                        .defaultMinSize(minHeight = 50.dp).padding(start = 16.dp, end = 6.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        TGReactionEmoji(store, value, theme.style(TGTextStyle.BODY), 26.dp, session.client)
                        Spacer(Modifier.width(14.dp))
                        Text(tag?.title.orEmpty(), Modifier.weight(1f), style = theme.style(TGTextStyle.BODY),
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                        if (tag != null) Text(tag.count.toString(), style = theme.small(0.85f, theme.secondary, brush = theme.secondaryBrush))
                        Box(Modifier.size(42.dp), contentAlignment = Alignment.Center) {
                            if (active) Icon(Icons.Default.Check, null, tint = theme.controlStrong)
                        }
                        if (tag != null) IconButton({ editing = tag }, enabled = !changing) {
                            Icon(Icons.Default.Edit, store.t("Edit tag"), tint = theme.secondary)
                        } else Spacer(Modifier.width(48.dp))
                    }
                }
            }
        }
        if (!modern) TGSheetItem(store.t("Cerrar"), onClick = close)
    }
    if (modern) TGToolModernSheet(sheet, title, store.t("Cerrar"), close, close, content = content)
    else TGSheet(close, sheet, title, content)
}
