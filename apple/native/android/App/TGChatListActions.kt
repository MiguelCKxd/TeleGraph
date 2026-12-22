package org.tgas.nativeui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.foundation.clickable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch

/** Each visible list (including the archive) owns its selection and pending confirmations. */
internal class TGListSelection {
    var editing by mutableStateOf(false)
    val active: Boolean get() = editing || ids.isNotEmpty()
    var ids by mutableStateOf(setOf<Long>())
    var foldersFor by mutableStateOf<List<Long>?>(null)
    var actions by mutableStateOf(false)
    var deleting by mutableStateOf<List<Long>?>(null)
    fun toggle(peer: Long) {
        editing = false
        ids = if (peer in ids) ids - peer else ids + peer
    }
}

@Composable
internal fun TGSelectionBar(store: TGStore, selection: TGListSelection, visible: () -> List<TGChat>, account: String, modern: Boolean) {
    val scope = rememberCoroutineScope()
    val theme = LocalTGTheme.current
    var busy by remember { mutableStateOf(false) }
    val peers = selection.ids.toList()
    fun batch(ids: List<Long>, action: String, value: Any) {
        busy = true
        scope.launch {
            try {
                if (store.chats.batch(account, ids, action, value)) selection.ids -= ids.toSet()
            } finally { busy = false }
        }
    }
    if (peers.isNotEmpty()) {
        BackHandler(!busy) { selection.ids = emptySet() }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
            TextButton(enabled = !busy, onClick = { selection.ids = emptySet() }) { Text(store.t("Cancelar"), color = theme.text) }
            TextButton(enabled = !busy, onClick = { selection.actions = true }) {
                Text("${store.t("Actions")} · ${peers.size}", color = theme.strong)
            }
        }
    }
    if (selection.actions && peers.isNotEmpty()) {
        TGListDialog(store, modern, "${store.t("Selected")} · ${peers.size}", { selection.actions = false }) {
            personalize(theme.presentation.menu(TGActionMenu.ChatSelection)) {
                row("select_all").item(store.t("Select all")) { selection.ids = visible().map { it.id }.toSet(); selection.actions = false }
                row("deselect_all").item(store.t("Desmarcar todos")) { selection.ids = emptySet(); selection.actions = false }
                for ((action, yes, no) in listOf(
                    Triple("archive", "Archivar", "Desarchivar"), Triple("mute", "Silenciar", "Activar sonido"),
                    Triple("read", "Marcar como leido", "Marcar como no leido"), Triple("pin", "Fijar", "Desfijar"))) {
                    for ((label, value) in listOf(yes to true, no to false)) row(if (value) action else "un" + action).item(store.t(label)) {
                        selection.actions = false
                        batch(peers, action, value)
                    }
                }
                row("folder").item(store.t("Add to folder")) { selection.actions = false; selection.foldersFor = peers }
                row("delete").item(store.t("Delete chat"), danger = true) { selection.actions = false; selection.deleting = peers }
            }
        }
    }
    selection.deleting?.let { ids ->
        TGListDialog(store, modern, "${store.t("Delete chat")} (${ids.size})?", { selection.deleting = null }) {
            item(store.t("Delete chat"), danger = true) { selection.deleting = null; batch(ids, "delete", true) }
        }
    }
    selection.foldersFor?.let { ids ->
        var choices by remember(ids, account) { mutableStateOf<List<TGFolder>?>(null) }
        var failed by remember(ids, account) { mutableStateOf(false) }
        var saving by remember(ids, account) { mutableStateOf(false) }
        var attempt by remember { mutableIntStateOf(0) }
        LaunchedEffect(ids, account, attempt) {
            failed = false
            choices = store.chats.folderChoices(account)
            failed = choices == null
        }
        TGListDialog(store, modern, store.t("Add to folder"), { if (!saving) selection.foldersFor = null }) {
            when {
                failed -> item(store.t("Reintentar")) { attempt++ }
                choices == null || saving -> item(store.t("Cargando..."), enabled = false) {}
                choices!!.isEmpty() -> item(store.t("No folders yet. Create one in Folders."), enabled = false) {}
                else -> choices!!.forEach { folder ->
                    item(folder.title, checked = ids.singleOrNull() in folder.chats) {
                        if (!saving) {
                            saving = true
                            scope.launch {
                                try {
                                    if (store.chats.changeFolder(account, ids, folder)) {
                                        selection.foldersFor = null
                                        selection.ids -= ids.toSet()
                                    }
                                } finally { saving = false }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun TGListDialog(store: TGStore, modern: Boolean, title: String, close: () -> Unit,
                         content: TGMenuEntries.() -> Unit) {
    val theme = LocalTGTheme.current
    val items = TGMenuEntries().apply(content).items
    AlertDialog(onDismissRequest = close, containerColor = theme.panel, titleContentColor = theme.title,
        title = { Text(title) }, text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                items.forEach { option ->
                    if (!option.enabled) Text(option.text, color = theme.text)
                    else TGListOption(modern, (if (option.checked == true) "✓ " else "") + option.text,
                        option.danger, option.action)
                }
            }
        },
        confirmButton = { TextButton(close) { Text(store.t("Cancelar"), color = theme.strong) } })
}

@Composable
internal fun TGRecentChatSearch(store: TGStore, account: String, section: String, modern: Boolean, search: (String) -> Unit,
                                modifier: Modifier = Modifier, open: (TGChat) -> Unit) {
    var queries by remember(account) { mutableStateOf(emptyList<String>()) }
    var peers by remember(account) { mutableStateOf(emptyList<TGChat>()) }
    val scope = rememberCoroutineScope()
    LaunchedEffect(account, section) {
        queries = store.chats.recent(account, section)
        peers = if (section == "chats") store.chats.frequent(account) else emptyList()
    }
    if (queries.isEmpty() && peers.isEmpty()) return
    Column(modifier.fillMaxWidth().heightIn(max = 220.dp).verticalScroll(rememberScrollState())) {
        if (queries.isNotEmpty()) {
            TGListHeader(store.t("Búsquedas recientes"), modern)
            queries.forEach { query -> TGListOption(modern, query) { search(query); store.chats.rememberSearch(query, section) } }
            TGListOption(modern, store.t("Borrar búsquedas recientes")) { scope.launch { queries = store.chats.recent(account, section, clear = true) } }
        }
        if (peers.isNotEmpty()) TGListHeader(store.t("Chats frecuentes"), modern)
        peers.forEach { chat -> TGListOption(modern, chat.name) { open(chat) } }
    }
}

/** A choice of these lists: «> Text» in «Clásico», a plain row in the accent (red when it deletes) in «Moderno», as
 *  iOS's List buttons. */
@Composable
private fun TGListOption(modern: Boolean, text: String, danger: Boolean = false, action: () -> Unit) {
    if (!modern) return TGSheetItem(text, danger, action)
    val theme = LocalTGTheme.current
    Text(text, style = theme.style(TGTextStyle.BODY, color = if (danger) theme.danger else theme.controlStrong),
        modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(10.dp)).clickable(role = Role.Button, onClick = action)
            .padding(horizontal = 4.dp, vertical = 12.dp))
}

/** A section's name: «+-- Text --+» in «Clásico», a footnote in «Moderno». */
@Composable
private fun TGListHeader(text: String, modern: Boolean) {
    if (!modern) return TGSheetTitle(text)
    val theme = LocalTGTheme.current
    Text(text, style = theme.style(TGTextStyle.FOOTNOTE, color = theme.secondary, brush = theme.secondaryBrush),
        modifier = Modifier.padding(horizontal = 4.dp).padding(top = 8.dp, bottom = 2.dp))
}
