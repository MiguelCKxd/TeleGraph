// 4.2 point 3: Telegram's «Chat folders» (Ajustes › Chats › Carpetas), as native/ios/App/TGFolderEditor.swift:
// create a folder, rename it (custom emoji included), give it an icon and a tag colour, choose the chats and chat
// types it shows and the ones it leaves out, order and delete the folders, add Telegram's recommended ones, «Show
// folder tags», and the shared folders («chat folder links»): their invite links, joining one from a t.me/addlist
// link, its new chats and leaving it. The core's FolderEditor (folder_editor.py) saves everything to Telegram.
package org.tgas.nativeui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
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
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.AccountBox
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Face
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject

/** A chat type of a folder: its key in Telegram, its label, its symbol and the colour of its square. */
internal class TGFolderKind(val key: String, val label: String, val symbol: ImageVector, val tint: Color)

internal val tgFolderIncludeKinds = listOf(
    TGFolderKind("contacts", "Contacts", Icons.Filled.Person, Color(0xFF2F8CF5)),
    TGFolderKind("non_contacts", "Non-contacts", Icons.Filled.Face, Color(0xFFF09A37)),
    TGFolderKind("groups", "Groups", Icons.Filled.AccountBox, Color(0xFF35C759)),
    TGFolderKind("broadcasts", "Channels", Icons.AutoMirrored.Filled.Send, Color(0xFFEB5545)),
    TGFolderKind("bots", "Bots", Icons.Filled.Build, Color(0xFFAF52DE)),
)
internal val tgFolderExcludeKinds = listOf(
    TGFolderKind("exclude_muted", "Exclude muted chats", Icons.Filled.Notifications, Color(0xFFEB5545)),
    TGFolderKind("exclude_read", "Exclude read chats", Icons.Filled.CheckCircle, Color(0xFF2F8CF5)),
    TGFolderKind("exclude_archived", "Exclude archived chats", Icons.AutoMirrored.Filled.List, Color(0xFF30B0C7)),
)

/** A chat a folder (or its link) lists. */
internal data class TGFolderPeer(val id: Long, val name: String, val kind: String, val photo: String?) {
    val chat: TGChat get() = TGChat(id = id, name = name, kind = kind, photo = photo)

    companion object {
        fun of(item: JSONObject) = TGFolderPeer(item.optLong("id"), item.optString("name"), item.optString("kind", "user"),
            if (item.isNull("photo")) null else item.optString("photo"))
        fun of(chat: TGChat) = TGFolderPeer(chat.id, chat.name, chat.kind, chat.photo)
        fun list(value: Any?): List<TGFolderPeer> {
            val items = value as? JSONArray ?: return emptyList()
            return (0 until items.length()).mapNotNull { items.optJSONObject(it)?.let(::of) }
        }
    }
}

/** A Telegram chat folder link (t.me/addlist/…, tg://addlist?slug=…), which the app opens itself. */
internal fun tgIsFolderLink(uri: String): Boolean {
    val link = runCatching { android.net.Uri.parse(uri) }.getOrNull() ?: return false
    if (link.scheme == "tg") return link.host == "addlist"
    val host = link.host?.lowercase() ?: return false
    return host in setOf("t.me", "telegram.me", "www.t.me") && (link.path ?: "").startsWith("/addlist/")
}

private fun JSONArray.ids(): List<Long> = (0 until length()).map { optLong(it) }

/** The «Chat folders» screen and every call it makes for the account it was opened for. */
internal class TGFolderManager(val store: TGStore) {
    private val owner = store.state.value.account
    var loaded by mutableStateOf(false)
        private set
    val folders = mutableStateListOf<TGFolder>()
    /** Where «All chats» goes among the folders. */
    var allChats by mutableIntStateOf(0)
        private set
    var tags by mutableStateOf(false)
        private set
    var suggested by mutableStateOf<List<JSONObject>>(emptyList())
        private set
    var busy by mutableStateOf(false)
        private set
    /** 5.1: the overview could not be loaded (offline): the screen offers to try again instead of turning for good. */
    var failed by mutableStateOf(false)
        private set
    /** 5.1: an action launched and not finished yet; see [once]. */
    private var acting = false

    val api get() = store.client.api

    /** 5.1: a second tap before the first call had started (a double tap on ✓ or «Save») sent it twice, and a new
     *  folder or invite link was made twice; until the first one is over, another tap does nothing. */
    fun once(scope: kotlinx.coroutines.CoroutineScope, work: suspend () -> Unit) {
        if (acting) return
        acting = true
        scope.launch { work() }.invokeOnCompletion { acting = false }
    }
    val account: Any? get() = owner ?: Unset
    val current get() = owner != null && store.state.value.let {
        it.account == owner && it.stage == TGStage.READY && !it.locked && !it.verifying
    }
    fun t(key: String) = store.t(key)

    /** One call; null when it failed (Telegram's reason is shown) or the account changed meanwhile. */
    suspend fun run(work: suspend () -> Any?): Any? {
        if (!current) return null
        busy = true
        return try {
            val value = work()
            if (current) value ?: JSONObject.NULL else null
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current) {
                store.showToast((error as? TGClientError.Core)?.message ?: t("Error"))
                store.play(TGHaptic.ERROR)
            }
            null
        } finally {
            busy = false
        }
    }

    /** The folders as a call answered them, here and in the chat list. */
    fun adopt(value: Any?) {
        if (value !is JSONArray) return
        folders.clear()
        folders.addAll(TGFolder.list(value))
        allChats = folders.firstOrNull()?.allChats ?: 0
        store.chats.adoptFolders(value)
    }

    /** The chat list's folders, when Telegram sent them (a change made in another app); not during a call. */
    fun mirror(list: List<TGFolder>) {
        if (!loaded || busy || list == folders.toList()) return
        folders.clear()
        folders.addAll(list)
        allChats = list.firstOrNull()?.allChats ?: 0
    }

    suspend fun load() {
        failed = false
        val value = run { api.folderOverview(account = account) } as? JSONObject
        if (value == null) {
            failed = !loaded
            return
        }
        adopt(value.optJSONArray("folders"))
        allChats = value.optInt("all_chats")
        tags = value.optBoolean("tags")
        suggested = value.optJSONArray("suggested")?.let { array -> (0 until array.length()).mapNotNull { array.optJSONObject(it) } }.orEmpty()
        loaded = true
    }

    suspend fun setTags(on: Boolean) {
        tags = on
        if (run { api.setFolderTags(enabled = on, account = account) } == null) tags = !on
    }

    /** The order chosen by dragging, sent to Telegram (and so to its other apps). */
    suspend fun reorder(order: List<TGFolder>) {
        folders.clear()
        folders.addAll(order)
        adopt(run { api.reorderFolders(order = JSONArray(order.map { it.id }), account = account) })
    }

    suspend fun saveTabs(order: List<Long?>): Boolean {
        val state = store.state.value
        val list = store.chats.state.value
        val premium = state.accounts.firstOrNull { it.key == owner }?.premium == true
        val ids = list.orderForTelegram(order, premium)
        if (!current || owner != list.account || ids == null) {
            store.showToast(t("Folder changed. Refresh and try again."))
            return false
        }
        if (order != list.folderIds) {
            val result = run { api.reorderFolders(order = JSONArray(ids), account = account) } as? JSONArray ?: return false
            adopt(result)
        }
        return true
    }

    suspend fun bulk(folder: TGFolder, action: String) {
        val live = store.chats.state.value.folders.firstOrNull { it.id == folder.id }
        if (live == null || live.chats != folder.chats || (action != "read" && !live.canMuteAll)) {
            store.showToast(t("Folder changed. Refresh and try again."))
            return
        }
        val result = run { api.folderBulk(folder = live.id, action = action, account = account) } as? JSONObject ?: return
        adopt(result.optJSONArray("folders"))
        store.showToast(t(if (result.optInt("failed") > 0) "Some chats could not be updated." else "Saved."))
    }

    suspend fun delete(folder: TGFolder, leave: List<Long> = emptyList()) {
        adopt(run { api.deleteFolder(folder = folder.id, leave = JSONArray(leave), account = account) })
    }

    suspend fun leaveSuggestions(folder: TGFolder): List<TGFolderPeer> =
        TGFolderPeer.list(run { api.folderLeaveSuggestions(folder = folder.id, account = account) })

    /** A recommended folder, added as Telegram suggests it. */
    suspend fun add(suggestion: JSONObject) {
        val value = run {
            api.saveFolder(title = suggestion.optString("title"), include = suggestion.optJSONArray("include") ?: JSONArray(),
                exclude = suggestion.optJSONArray("exclude") ?: JSONArray(), rules = suggestion.optJSONObject("rules") ?: JSONObject(),
                icon = suggestion.optString("icon"), account = account)
        } as? JSONObject ?: return
        adopt(value.optJSONArray("folders"))
        store.play(TGHaptic.SUCCESS)
        suggested = suggested.filter { it.optString("title") != suggestion.optString("title") }
    }
}

/** The top bar of these screens: close or back, the title, and what the right side holds. */
@Composable
private fun TGFolderBar(store: TGStore, title: String, close: () -> Unit, back: Boolean, trailing: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().padding(horizontal = 6.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
        IconButton(close) {
            // 5.1: mirrored in right-to-left layouts (a turned «>» pointed the wrong way there).
            if (back) Icon(Icons.AutoMirrored.Filled.KeyboardArrowLeft, store.t("Back"), tint = theme.controlStrong)
            else Icon(Icons.Filled.Close, store.t("Cancelar"), tint = theme.controlStrong)
        }
        Text(title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), textAlign = theme.presentation.sheetAlign.orCentered,
            maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f).tgHeading())
        Box(Modifier.width(72.dp), contentAlignment = Alignment.CenterEnd) { trailing() }
    }
}

/** «Chat folders», as Telegram's: the picture and its note, «Create a folder», «All chats» and the folders («Edit»
 *  drags and deletes them), the recommended folders and «Show folder tags». */
@Composable
internal fun TGFoldersScreen(store: TGStore, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val manager = remember { TGFolderManager(store) }
    val scope = rememberCoroutineScope()
    val t = store::t
    var editing by remember { mutableStateOf(false) }
    // The folder being edited: null none, -1 a new one.
    var open by remember { mutableStateOf<Long?>(null) }
    var deleting by remember { mutableStateOf<TGFolder?>(null) }
    var leaving by remember { mutableStateOf<List<TGFolderPeer>>(emptyList()) }
    val chats by store.chats.state.collectAsState()
    var attempt by remember { mutableIntStateOf(0) }
    LaunchedEffect(manager, attempt) { manager.load() }
    // 4.2: folders changed in another Telegram app (or by this one) show here at once.
    LaunchedEffect(chats.folders) { manager.mirror(chats.folders) }
    val ask: (TGFolder) -> Unit = { folder ->
        leaving = emptyList()
        if (folder.shared) scope.launch { leaving = manager.leaveSuggestions(folder); deleting = folder } else deleting = folder
    }
    Dialog(onGone, DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.fillMaxSize().tgBackground(theme)) {
            TGFolderBar(store, t("Folders"), onGone, back = false) {
                TextButton({ editing = !editing }, enabled = manager.folders.isNotEmpty()) {
                    Text(if (editing) t("Done") else t("Edit"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                }
            }
            if (!manager.loaded) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    if (manager.failed) TextButton({ attempt++ }) {
                        Text(t("Reintentar"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush))
                    } else CircularProgressIndicator(color = theme.strong)
                }
                return@Column
            }
            Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).padding(bottom = 32.dp)) {
                Column(Modifier.fillMaxWidth().padding(vertical = 16.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("📁", style = theme.style(TGTextStyle.LARGE_TITLE).copy(fontSize = theme.style(TGTextStyle.LARGE_TITLE).fontSize * 1.6f))
                    Text(t("Create folders for different groups of chats and quickly switch between them."),
                        style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.muted), textAlign = TextAlign.Center,
                        modifier = Modifier.padding(top = 8.dp, start = 16.dp, end = 16.dp))
                }
                TGFolderHeader(t("Folders"))
                TGEditSection(modern, if (manager.folders.isEmpty()) null else t("Tap “Edit” to reorder or delete folders.")) {
                    if (!editing) {
                        TGFolderLinkRow(Icons.Filled.Add, t("Create a folder")) { open = -1L }
                        TGEditDivider(modern)
                    }
                    if (manager.allChats == 0) {
                        TGFolderPlainRow(t("Todos los chats"))
                        if (manager.folders.isNotEmpty()) TGEditDivider(modern)
                    }
                    TGFolderDragList(store, manager, modern, editing, open = { open = it.id }, delete = ask) { order ->
                        scope.launch { manager.reorder(order) }
                    }
                    if (manager.allChats > 0 && manager.allChats >= manager.folders.size) {
                        TGEditDivider(modern)
                        TGFolderPlainRow(t("Todos los chats"))
                    }
                }
                if (manager.suggested.isNotEmpty() && !editing) {
                    TGFolderHeader(t("Suggested folders"))
                    TGEditSection(modern, null) {
                        manager.suggested.forEachIndexed { index, suggestion ->
                            if (index > 0) TGEditDivider(modern)
                            Row(Modifier.fillMaxWidth().heightIn(min = 56.dp), verticalAlignment = Alignment.CenterVertically) {
                                Column(Modifier.weight(1f).padding(vertical = 6.dp)) {
                                    Text(suggestion.optString("title"), style = theme.style(TGTextStyle.BODY))
                                    Text(suggestion.optString("description"), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                                }
                                TextButton({ manager.once(scope) { manager.add(suggestion) } }, enabled = !manager.busy,
                                    modifier = Modifier.clip(RoundedCornerShape(50)).background(theme.controlStrong.copy(alpha = 0.18f))) {
                                    Text(t("Add").uppercase(), style = theme.style(TGTextStyle.FOOTNOTE, bold = true, color = theme.controlStrong, brush = theme.controlStrongBrush))
                                }
                            }
                        }
                    }
                }
                TGEditSection(modern, t("Display folder names for each chat in the chat list.")) {
                    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text(t("Show folder tags (Premium)"), style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                        Switch(manager.tags, { on -> scope.launch { manager.setTags(on) } },
                            colors = SwitchDefaults.colors(checkedTrackColor = theme.controlStrong))
                    }
                }
            }
        }
    }
    open?.let { id ->
        TGFolderForm(store, manager, id.takeIf { it >= 0 }, modern) { open = null }
    }
    deleting?.let { folder ->
        TGDeleteFolder(store, manager, folder, leaving, scope) { deleting = null }
    }
}

@Composable
internal fun TGDeleteFolder(store: TGStore, manager: TGFolderManager, folder: TGFolder, leaving: List<TGFolderPeer>,
                            scope: kotlinx.coroutines.CoroutineScope, dismiss: () -> Unit) {
    val t = store::t
    val theme = LocalTGTheme.current
    val shared = folder.shared && leaving.isNotEmpty()
    fun remove(peers: List<Long>) {
        dismiss()
        manager.once(scope) { manager.delete(folder, peers) }
    }
    AlertDialog(dismiss,
        title = { Text((if (folder.shared) t("Leave folder") else t("Eliminar carpeta")) + "?") },
        text = {
            Column(Modifier.verticalScroll(rememberScrollState())) {
                Text(folder.title)
                Text(if (shared) leaving.joinToString(", ") { it.name } else t("Eliminar esta carpeta de Telegram? Los chats se conservan."))
            }
        },
        confirmButton = {
            TextButton({ remove(if (shared) leaving.map { it.id } else emptyList()) }) {
                Text(if (shared) t("Leave folder and its chats") else if (folder.shared) t("Leave folder") else t("Eliminar carpeta"), color = theme.danger)
            }
        },
        dismissButton = {
            Column(horizontalAlignment = Alignment.End) {
                if (shared) TextButton({ remove(emptyList()) }) { Text(t("Leave folder, keep the chats")) }
                TextButton(dismiss) { Text(t("Cancelar")) }
            }
        })
}

/** The folders of the list; with «Edit», a red button deletes one and its handle drags it to its new place. */
@Composable
private fun TGFolderDragList(store: TGStore, manager: TGFolderManager, modern: Boolean, editing: Boolean, open: (TGFolder) -> Unit,
                             delete: (TGFolder) -> Unit, moved: (List<TGFolder>) -> Unit) {
    val theme = LocalTGTheme.current
    val rowHeight = 52.dp
    // 5.1: rows grow with large text instead of cutting their names; a swap follows the row's measured height.
    var measuredStep by remember { mutableFloatStateOf(0f) }
    val fixedStep = with(LocalDensity.current) { rowHeight.toPx() }
    // While dragging: the order shown, the folder held and how far it moved from its slot.
    var order by remember { mutableStateOf<List<TGFolder>?>(null) }
    var held by remember { mutableStateOf<Long?>(null) }
    var offset by remember { mutableFloatStateOf(0f) }
    // 5.1: «Done» tapped while a folder was held took its handle away mid-drag, and the list stayed frozen in that
    // order, no longer following the folders.
    LaunchedEffect(editing) { if (!editing) { order = null; held = null; offset = 0f } }
    val shown = (if (editing) order else null) ?: manager.folders.toList()
    shown.forEachIndexed { index, folder ->
        if (index > 0) TGEditDivider(modern)
        if (index > 0 && index == manager.allChats) {
            TGFolderPlainRow(store.t("Todos los chats"))
            TGEditDivider(modern)
        }
        val lifted = held == folder.id
        Row(Modifier.fillMaxWidth().heightIn(min = rowHeight)
            .onSizeChanged { if (it.height > 0) measuredStep = it.height.toFloat() }
            .graphicsLayer { if (lifted) { translationY = offset; shadowElevation = 8f } }
            .then(if (lifted) Modifier.background(theme.fill(theme.panel)) else Modifier)
            .then(if (!editing) Modifier.clickable(role = Role.Button) { open(folder) } else Modifier),
            verticalAlignment = Alignment.CenterVertically) {
            if (editing) {
                Box(Modifier.padding(end = 12.dp).size(24.dp).clip(CircleShape).background(Color(0xFFEB5545))
                    .clickable(role = Role.Button) { delete(folder) }.semantics { contentDescription = store.t("Eliminar carpeta") },
                    contentAlignment = Alignment.Center) {
                    Box(Modifier.size(width = 11.dp, height = 2.dp).background(Color.White))
                }
            }
            if (folder.icon.isNotEmpty() && folder.emoji.isEmpty()) Text(folder.icon, modifier = Modifier.padding(end = 8.dp))
            TGInlineLabel(store, folder.title, folder.emoji, style = theme.style(TGTextStyle.BODY), maxLines = 1,
                overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
            if (folder.shared) Icon(Icons.Filled.Share, store.t("Share folder"), tint = theme.muted, modifier = Modifier.padding(start = 8.dp).size(18.dp))
            folder.color?.let { colour ->
                Box(Modifier.padding(start = 10.dp).size(20.dp).clip(CircleShape).background(Color(TGFolder.tagColors[colour])))
            }
            if (editing) {
                Icon(Icons.Filled.Menu, store.t("Reorder"), tint = theme.muted, modifier = Modifier.padding(start = 12.dp).size(24.dp)
                    .pointerInput(folder.id) {
                        detectDragGestures(
                            onDragStart = { order = manager.folders.toList(); held = folder.id; offset = 0f },
                            onDragEnd = { order?.let { if (it != manager.folders.toList()) moved(it) }; order = null; held = null; offset = 0f },
                            onDragCancel = { order = null; held = null; offset = 0f },
                        ) { change, drag ->
                            change.consume()
                            offset += drag.y
                            val step = if (measuredStep > 0f) measuredStep else fixedStep
                            val list = order?.toMutableList() ?: return@detectDragGestures
                            val at = list.indexOfFirst { it.id == folder.id }
                            // Past half a row: it swaps with its neighbour and its offset is measured from its new slot.
                            if (offset > step / 2 && at < list.lastIndex) {
                                list.add(at + 1, list.removeAt(at)); offset -= step; order = list
                            } else if (offset < -step / 2 && at > 0) {
                                list.add(at - 1, list.removeAt(at)); offset += step; order = list
                            }
                        }
                    })
            } else {
                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, tint = theme.muted, modifier = Modifier.padding(start = 6.dp))
            }
        }
    }
}

@Composable
private fun TGFolderHeader(text: String, trailing: (@Composable () -> Unit)? = null) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().padding(start = 14.dp, end = 14.dp, top = 18.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(text.uppercase(), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted), modifier = Modifier.tgHeading())
        Spacer(Modifier.weight(1f))
        trailing?.invoke()
    }
}

@Composable
private fun TGFolderPlainRow(text: String) {
    Box(Modifier.fillMaxWidth().heightIn(min = 52.dp), contentAlignment = Alignment.CenterStart) {
        Text(text, style = LocalTGTheme.current.style(TGTextStyle.BODY))
    }
}

/** A row in the controls' colour: «Create a folder», «Add chats», «Create an invite link». */
@Composable
private fun TGFolderLinkRow(symbol: ImageVector, text: String, enabled: Boolean = true, action: () -> Unit) {
    val theme = LocalTGTheme.current
    val colour = if (enabled) theme.controlStrong else theme.muted
    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).clickable(enabled = enabled, role = Role.Button, onClick = action),
        verticalAlignment = Alignment.CenterVertically) {
        Icon(symbol, null, tint = colour, modifier = Modifier.padding(end = 14.dp).size(24.dp))
        Text(text, style = theme.style(TGTextStyle.BODY, color = colour))
    }
}

/** A chat type as Telegram draws it: its symbol in white on a rounded square of its own colour. */
@Composable
private fun TGFolderKindTile(kind: TGFolderKind) {
    Box(Modifier.padding(end = 12.dp).size(30.dp).clip(RoundedCornerShape(8.dp)).background(kind.tint), contentAlignment = Alignment.Center) {
        Icon(kind.symbol, null, tint = Color.White, modifier = Modifier.size(18.dp))
    }
}

@Composable
private fun TGFolderPeerRow(store: TGStore, peer: TGFolderPeer, trailing: (@Composable () -> Unit)? = null, action: (() -> Unit)? = null) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).then(if (action != null) Modifier.clickable(role = Role.Button, onClick = action) else Modifier),
        verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.padding(end = 12.dp)) { TGModernChatAvatar(store, peer.chat, 30.dp) }
        Text(peer.name, style = theme.style(TGTextStyle.BODY), maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
        trailing?.invoke()
    }
}

/** Telegram's order of the tag colours in the picker (its indexes 0-6). */
private val tgFolderColourOrder = listOf(5, 3, 1, 0, 2, 4, 6)
/** Rows a chat list shows before «Show N more chats», as Telegram's. */
private const val TG_FOLDER_FOLDED = 5

/** One folder, as Telegram's «Edit folder»: its name (custom emoji included, with «Disable animations») and icon, the
 *  chats and chat types it includes and excludes, its tag colour with the tag as it will look, «Share folder» with its
 *  invite links, and «Delete folder». The ✓ sends it all to Telegram. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
internal fun TGFolderForm(store: TGStore, manager: TGFolderManager, folder: Long?, modern: Boolean,
                          addChats: Boolean = false, share: Boolean = false, close: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val t = store::t
    var details by remember { mutableStateOf<JSONObject?>(null) }
    var title by remember { mutableStateOf("") }
    var emoji by remember { mutableStateOf<List<TGDraftEmoji>>(emptyList()) }
    var still by remember { mutableStateOf(false) }
    var icon by remember { mutableStateOf("") }
    var colour by remember { mutableStateOf<Int?>(null) }
    val rules = remember { mutableStateOf<Map<String, Boolean>>(emptyMap()) }
    val include = remember { mutableStateOf<List<TGFolderPeer>>(emptyList()) }
    val exclude = remember { mutableStateOf<List<TGFolderPeer>>(emptyList()) }
    var picking by remember { mutableStateOf<Boolean?>(null) }
    val formScroll = rememberScrollState()
    var focusLinks by remember { mutableStateOf(false) }
    LaunchedEffect(focusLinks, formScroll.maxValue) {
        if (focusLinks && formScroll.maxValue != Int.MAX_VALUE && formScroll.maxValue > 0) {
            formScroll.scrollTo(formScroll.maxValue)
            focusLinks = false
        }
    }
    var choosingIcon by remember { mutableStateOf(false) }
    var choosingEmoji by remember { mutableStateOf(false) }
    var unfolded by remember { mutableStateOf(setOf<Boolean>()) }
    var links by remember { mutableStateOf<List<JSONObject>>(emptyList()) }
    var shareable by remember { mutableStateOf<List<TGFolderPeer>>(emptyList()) }
    var link by remember { mutableStateOf<JSONObject?>(null) }
    var updates by remember { mutableStateOf<List<TGFolderPeer>>(emptyList()) }
    var deleting by remember { mutableStateOf(false) }
    val limit = details?.optInt("title_limit", 12) ?: 12
    val shared = details?.optBoolean("shared") == true || links.isNotEmpty()
    val canSave = title.isNotBlank() && (include.value.isNotEmpty() || tgFolderIncludeKinds.any { rules.value[it.key] == true })

    fun adoptLinks(value: Any?) {
        val record = value as? JSONObject ?: return
        val first = links.isEmpty()
        links = record.optJSONArray("links")?.let { array -> (0 until array.length()).mapNotNull { array.optJSONObject(it) } }.orEmpty()
        shareable = TGFolderPeer.list(record.optJSONArray("shareable"))
        // The first link makes it a shared folder in Telegram: the list shows its link icon.
        if (first && links.isNotEmpty() && details?.optBoolean("shared") != true) scope.launch { manager.load() }
    }

    LaunchedEffect(folder) {
        val value = manager.run { manager.api.folderDetails(folder = folder ?: JSONObject.NULL, account = manager.account) } as? JSONObject
            ?: return@LaunchedEffect close()
        details = value
        title = value.optString("title")
        emoji = TGDraftEmoji.placed(value.optJSONArray("emojis"), title)
        still = value.optBoolean("still")
        icon = value.optString("icon")
        colour = if (value.isNull("color")) null else value.optInt("color")
        rules.value = value.optJSONObject("rules")?.let { record -> record.keys().asSequence().associateWith { record.optBoolean(it) } }.orEmpty()
        include.value = TGFolderPeer.list(value.optJSONArray("include"))
        exclude.value = TGFolderPeer.list(value.optJSONArray("exclude"))
        if (folder != null) {
            if (addChats) picking = true
            adoptLinks(manager.run { manager.api.folderLinks(folder = folder, account = manager.account) })
            if (share) focusLinks = true
            if (value.optBoolean("shared")) updates = TGFolderPeer.list(manager.run { manager.api.folderUpdates(folder = folder, account = manager.account) })
        }
    }

    fun rename(value: String) {
        var text = value
        while (text.length > limit) text = text.dropLast(1)
        emoji = TGDraftEmoji.follow(emoji, title, text)
        title = text
    }

    fun save() = manager.once(scope) {
        val name = title.trim()
        val lead = title.length - title.trimStart().length
        val pairs = JSONArray(emoji.filter { it.at >= lead }.sortedBy { it.at }.map { JSONArray(listOf(it.id, it.alt)) })
        val value = manager.run {
            manager.api.saveFolder(title = name, include = JSONArray(include.value.map { it.id }), exclude = JSONArray(exclude.value.map { it.id }),
                rules = JSONObject(rules.value), icon = icon, color = colour ?: JSONObject.NULL, folder = folder ?: JSONObject.NULL,
                emojis = pairs, still = still, account = manager.account)
        } as? JSONObject ?: return@once
        manager.adopt(value.optJSONArray("folders"))
        store.play(TGHaptic.SUCCESS)
        close()
    }

    Dialog(close, DialogProperties(usePlatformDefaultWidth = false, dismissOnClickOutside = false)) {
        Column(Modifier.fillMaxSize().tgBackground(theme).imePadding()) {
            TGFolderBar(store, if (folder == null) t("Nueva carpeta") else t("Edit folder"), close, back = true) {
                if (manager.busy) CircularProgressIndicator(color = theme.strong, strokeWidth = 2.dp, modifier = Modifier.padding(14.dp).size(20.dp))
                else IconButton({ save() }, enabled = details != null && canSave) { Icon(Icons.Filled.Check, t("Save"), tint = theme.controlStrong) }
            }
            if (details == null) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = theme.strong) }
                return@Column
            }
            Column(Modifier.weight(1f).verticalScroll(formScroll).padding(horizontal = 16.dp).padding(bottom = 32.dp)) {
                TGFolderHeader(t("Folder name")) {
                    if (emoji.isNotEmpty()) {
                        Text(if (still) t("Enable animations") else t("Disable animations"),
                            style = theme.style(TGTextStyle.FOOTNOTE, color = theme.controlStrong, brush = theme.controlStrongBrush),
                            modifier = Modifier.clickable(role = Role.Button) { still = !still })
                    }
                }
                TGEditSection(modern, null) {
                    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp), verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.padding(end = 12.dp).size(34.dp).clip(RoundedCornerShape(8.dp)).background(theme.muted.copy(alpha = 0.18f))
                            .clickable(role = Role.Button) { choosingIcon = true }.semantics { contentDescription = t("Folder icon") },
                            contentAlignment = Alignment.Center) { Text(icon.ifEmpty { "📁" }) }
                        Box(Modifier.weight(1f), contentAlignment = Alignment.CenterStart) {
                            if (title.isEmpty()) Text(t("Folder name"), style = theme.style(TGTextStyle.BODY, color = theme.muted))
                            BasicTextField(title, ::rename, singleLine = true, textStyle = theme.style(TGTextStyle.BODY),
                                cursorBrush = SolidColor(theme.strong), modifier = Modifier.fillMaxWidth().semantics { contentDescription = t("Folder name") })
                        }
                        IconButton({ choosingEmoji = true }) { Icon(Icons.Filled.Face, t("Custom emoji"), tint = theme.muted) }
                    }
                }
                if (updates.isNotEmpty()) {
                    TGFolderHeader(t("New chats in this folder"))
                    TGEditSection(modern, null) {
                        updates.forEach { TGFolderPeerRow(store, it) }
                        TGFolderLinkRow(Icons.Filled.Add, t("Join chats")) {
                            scope.launch {
                                manager.adopt(manager.run { manager.api.answerFolderUpdates(folder = folder, peers = JSONArray(updates.map { it.id }), account = manager.account) })
                                updates = emptyList()
                            }
                        }
                        TextButton({ scope.launch { manager.run { manager.api.answerFolderUpdates(folder = folder, account = manager.account) }; updates = emptyList() } }) {
                            Text(t("Not now"), color = theme.muted)
                        }
                    }
                }
                for (included in if (shared) listOf(true) else listOf(true, false)) {
                    val kinds = (if (included) tgFolderIncludeKinds else tgFolderExcludeKinds).filter { rules.value[it.key] == true }
                    val chats = if (included) include.value else exclude.value
                    val total = kinds.size + chats.size
                    val all = included in unfolded || total <= TG_FOLDER_FOLDED + 1
                    val shownKinds = if (all) kinds else kinds.take(TG_FOLDER_FOLDED)
                    val shownChats = if (all) chats else chats.take((TG_FOLDER_FOLDED - shownKinds.size).coerceAtLeast(0))
                    TGFolderHeader(if (included) t("Included chats") else t("Excluded chats"))
                    TGEditSection(modern, if (included) t("Choose chats or types of chats that will appear in this folder.")
                                          else t("Choose chats or types of chats that will never appear in this folder.")) {
                        TGFolderLinkRow(Icons.Filled.Add, if (included) t("Add chats") else t("Add chats to exclude"), enabled = !(included && shared)) { picking = included }
                        shownKinds.forEach { kind ->
                            TGEditDivider(modern)
                            Row(Modifier.fillMaxWidth().heightIn(min = 52.dp), verticalAlignment = Alignment.CenterVertically) {
                                TGFolderKindTile(kind)
                                Text(t(kind.label), style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                                IconButton({ rules.value = rules.value + (kind.key to false) }) { Icon(Icons.Filled.Close, t("Remove"), tint = theme.muted) }
                            }
                        }
                        shownChats.forEach { peer ->
                            TGEditDivider(modern)
                            TGFolderPeerRow(store, peer, trailing = {
                                IconButton({
                                    if (included) include.value = include.value.filter { it.id != peer.id } else exclude.value = exclude.value.filter { it.id != peer.id }
                                }) { Icon(Icons.Filled.Close, t("Remove"), tint = theme.muted) }
                            })
                        }
                        if (!all) {
                            TGEditDivider(modern)
                            TGFolderLinkRow(Icons.Filled.KeyboardArrowDown,
                                String.format(t("Show %d more chats"), total - shownKinds.size - shownChats.size)) { unfolded = unfolded + included }
                        }
                    }
                }
                TGFolderHeader(t("Folder color")) {
                    // 5.1: a colour this app does not know (a newer Telegram's) closed the screen; no preview then.
                    colour?.takeIf { it in TGFolder.tagColors.indices && title.isNotBlank() }?.let { index ->
                        val tint = Color(TGFolder.tagColors[index])
                        TGInlineLabel(store, title.uppercase(), emoji, style = theme.style(TGTextStyle.CAPTION, bold = true, color = tint), maxLines = 1,
                            modifier = Modifier.clip(RoundedCornerShape(5.dp)).background(tint.copy(alpha = 0.18f)).padding(horizontal = 6.dp, vertical = 2.dp))
                    }
                }
                TGEditSection(modern, t("This color will be used for the folder's tag in the chat list.")) {
                    Row(Modifier.fillMaxWidth().padding(vertical = 10.dp), horizontalArrangement = Arrangement.SpaceBetween) {
                        (tgFolderColourOrder + listOf(-1)).forEach { index ->
                            val chosen = if (index < 0) colour == null || colour == -1 else colour == index
                            Box(Modifier.size(32.dp).clip(CircleShape)
                                .background(if (index < 0) Color.Gray.copy(alpha = 0.55f) else Color(TGFolder.tagColors[index]))
                                .then(if (chosen) Modifier.border(3.dp, theme.background, CircleShape) else Modifier)
                                .clickable(role = Role.RadioButton) { colour = index }
                                .semantics { selected = chosen; contentDescription = if (index < 0) t("No color") else t("Color") + " ${index + 1}" },
                                contentAlignment = Alignment.Center) {
                                if (index < 0) Icon(Icons.Filled.Close, null, tint = Color.White, modifier = Modifier.size(16.dp))
                            }
                        }
                    }
                }
                if (folder != null) {
                    TGFolderHeader(t("Share folder"))
                    TGEditSection(modern, if (shareable.isEmpty()) t("Only groups and channels you can invite others to can be shared.")
                                          else t("Share access to some of this folder's groups and channels with others.")) {
                        TGFolderLinkRow(Icons.Filled.Share, t("Create an invite link"), enabled = shareable.isNotEmpty()) {
                            link = JSONObject().put("peers", JSONArray(shareable.map { it.id }))
                        }
                        links.forEach { item ->
                            TGEditDivider(modern)
                            val count = item.optJSONArray("peers")?.length() ?: 0
                            Row(Modifier.fillMaxWidth().heightIn(min = 56.dp).clickable { link = item }, verticalAlignment = Alignment.CenterVertically) {
                                Box(Modifier.padding(end = 12.dp).size(30.dp).clip(CircleShape).background(theme.controlStrong), contentAlignment = Alignment.Center) {
                                    Icon(Icons.Filled.Share, null, tint = theme.background, modifier = Modifier.size(16.dp))
                                }
                                Column(Modifier.weight(1f)) {
                                    Text(item.optString("title").ifEmpty { item.optString("url") }, style = theme.style(TGTextStyle.BODY), maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    Text(if (count == 1) t("1 chat") else String.format(t("%d chats"), count), style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                                }
                            }
                        }
                    }
                    TGEditSection(modern, null) {
                        TextButton({ deleting = true }, Modifier.fillMaxWidth()) {
                            Text(if (shared) t("Leave folder") else t("Eliminar carpeta"), color = theme.danger)
                        }
                    }
                }
            }
        }
    }
    picking?.let { included ->
        TGFolderChatPicker(store, included, rules, if (included) include else exclude,
            (if (included) exclude.value else include.value).map { it.id }.toSet()) { picking = null }
    }
    if (choosingIcon) {
        TGFolderIconPicker(details?.optJSONArray("icons")?.let { a -> (0 until a.length()).map { a.optString(it) } }.orEmpty(), icon, t("Folder icon")) {
            it?.let { chosen -> icon = chosen }; choosingIcon = false
        }
    }
    if (choosingEmoji) {
        val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = !modern)
        val then: (() -> Unit) -> Unit = { after -> scope.launch { sheet.hide() }.invokeOnCompletion { choosingEmoji = false; after() } }
        TGStickerSheet(store, sheet, modern, TGMessageTool.Stickers(custom = true), then, { work -> store.launch(work) }, { choosingEmoji = false },
            pickTitle = t("Folder name"), pickEmoji = { id, alt ->
                if (alt.isEmpty() || title.length + alt.length > limit) store.showToast(t("The folder name must have 1 to 12 characters."))
                else {
                    if (id.isNotEmpty()) emoji = emoji + TGDraftEmoji(id, alt, title.length)
                    title += alt
                }
            })
    }
    link?.let { draft ->
        TGFolderLinkSheet(store, manager, folder ?: 0L, draft, shareable, modern, { adoptLinks(it) }) { link = null }
    }
    if (deleting) {
        val label = if (shared) t("Leave folder") else t("Eliminar carpeta")
        val remove = {
            scope.launch {
                val existing = store.chats.state.value.folders.firstOrNull { it.id == folder }
                if (existing != null) manager.delete(existing)
                close()
            }
            Unit
        }
        AlertDialog({ deleting = false }, title = { Text("$label?") },
            text = { Text(t("Eliminar esta carpeta de Telegram? Los chats se conservan.")) },
            confirmButton = {
                TextButton({
                    deleting = false
                    remove()
                }) { Text(label, color = theme.danger) }
            },
            dismissButton = { TextButton({ deleting = false }) { Text(t("Cancelar")) } })
    }
}

/** «Add chats» / «Add chats to exclude»: the chat types, then every chat of the list with a search, ticked when chosen. */
@Composable
private fun TGFolderChatPicker(store: TGStore, included: Boolean, rules: androidx.compose.runtime.MutableState<Map<String, Boolean>>,
                               chosen: androidx.compose.runtime.MutableState<List<TGFolderPeer>>, other: Set<Long>, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val t = store::t
    var query by remember { mutableStateOf("") }
    val list by store.chats.state.collectAsState()
    // 5.1: filtered once per list or query (it was on every tick), and shown in a lazy list: every chat of the account
    // was composed at once, each asking for its photo, and opening «Add chats» stalled with a long list.
    val chats = remember(list.chats, query) { list.chats.filter { query.isBlank() || it.name.contains(query.trim(), ignoreCase = true) } }
    val chosenIds = remember(chosen.value) { chosen.value.mapTo(HashSet()) { it.id } }
    Dialog(onGone, DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.fillMaxSize().tgBackground(theme).imePadding()) {
            TGFolderBar(store, if (included) t("Included chats") else t("Excluded chats"), onGone, back = false) {
                TextButton(onGone) { Text(t("Done"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
            }
            Box(Modifier.padding(horizontal = 16.dp).fillMaxWidth().clip(RoundedCornerShape(10.dp)).background(theme.fill(theme.panel))
                .padding(horizontal = 12.dp, vertical = 10.dp)) {
                if (query.isEmpty()) Text(t("Search"), style = theme.style(TGTextStyle.BODY, color = theme.muted))
                BasicTextField(query, { query = it }, singleLine = true, textStyle = theme.style(TGTextStyle.BODY), cursorBrush = SolidColor(theme.strong),
                    modifier = Modifier.fillMaxWidth().semantics { contentDescription = t("Search") })
            }
            val tick: @Composable (Boolean) -> Unit = { on ->
                Box(Modifier.size(24.dp).clip(CircleShape).then(if (on) Modifier.background(theme.controlStrong) else Modifier.border(2.dp, theme.muted, CircleShape)),
                    contentAlignment = Alignment.Center) { if (on) Icon(Icons.Filled.Check, null, tint = theme.background, modifier = Modifier.size(16.dp)) }
            }
            LazyColumn(Modifier.weight(1f).fillMaxWidth(), contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 24.dp)) {
                if (query.isEmpty()) item("types") {
                    Column {
                        TGFolderHeader(t("Chat types"))
                        TGEditSection(true, null) {
                            (if (included) tgFolderIncludeKinds else tgFolderExcludeKinds).forEach { kind ->
                                val on = rules.value[kind.key] == true
                                Row(Modifier.fillMaxWidth().heightIn(min = 52.dp)
                                    .toggleable(on, role = Role.Checkbox) { rules.value = rules.value + (kind.key to !on) },
                                    verticalAlignment = Alignment.CenterVertically) {
                                    TGFolderKindTile(kind)
                                    Text(t(kind.label), style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
                                    tick(on)
                                }
                            }
                        }
                    }
                }
                item("chats-title") {
                    Column {
                        TGFolderHeader(t("Chats"))
                        Spacer(Modifier.height(10.dp))
                    }
                }
                // The section's rounded panel, drawn row by row: its corners on the first and the last chat.
                itemsIndexed(chats, key = { _, chat -> chat.id }, contentType = { _, _ -> "chat" }) { index, chat ->
                    val on = chat.id in chosenIds
                    val blocked = chat.id in other
                    val top = if (index == 0) 12.dp else 0.dp
                    val bottom = if (index == chats.lastIndex) 12.dp else 0.dp
                    Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(top, top, bottom, bottom)).background(theme.fill(theme.panel))
                        .padding(horizontal = 14.dp)) {
                        if (index > 0) TGEditDivider(true)
                        Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).graphicsLayer { alpha = if (blocked && !on) 0.4f else 1f }
                            .toggleable(on, enabled = on || !blocked, role = Role.Checkbox) {
                                if (on) chosen.value = chosen.value.filter { it.id != chat.id }
                                else if (!blocked) chosen.value = chosen.value + TGFolderPeer.of(chat)
                            }, verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.padding(end = 12.dp)) { TGModernChatAvatar(store, chat, 36.dp) }
                            TGInlineLabel(store, if (chat.isSelf) t("Saved Messages") else chat.name, chat.nameEmoji, style = theme.style(TGTextStyle.BODY),
                                maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                            tick(on)
                        }
                    }
                }
            }
        }
    }
}

/** The icons Telegram offers for a folder; null: none chosen. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TGFolderIconPicker(icons: List<String>, chosen: String, title: String, done: (String?) -> Unit) {
    val theme = LocalTGTheme.current
    @Composable fun grid() {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            icons.forEach { icon ->
                Box(Modifier.size(44.dp).clip(CircleShape).background(if (icon == chosen) theme.controlStrong.copy(alpha = 0.25f) else Color.Transparent)
                    .clickable(role = Role.RadioButton) { done(icon) }.semantics { selected = icon == chosen }, contentAlignment = Alignment.Center) {
                    Text(icon, style = theme.style(TGTextStyle.TITLE2))
                }
            }
        }
    }
    Dialog({ done(null) }) {
        Column(Modifier.clip(RoundedCornerShape(16.dp)).tgBackground(theme).padding(16.dp)) {
            Text(title, style = theme.style(TGTextStyle.HEADLINE, bold = true, color = theme.title, brush = theme.titleBrush), modifier = Modifier.padding(bottom = 12.dp).tgHeading())
            grid()
        }
    }
}

/** One invite link of a shared folder: its name, the chats it shares, «Copy link», «Share» and «Delete link». */
@Composable
private fun TGFolderLinkSheet(store: TGStore, manager: TGFolderManager, folder: Long, draft: JSONObject, shareable: List<TGFolderPeer>,
                              modern: Boolean, saved: (Any?) -> Unit, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    val t = store::t
    val url = draft.optString("url").takeIf { it.isNotEmpty() }
    var name by remember { mutableStateOf(draft.optString("title")) }
    var peers by remember { mutableStateOf(draft.optJSONArray("peers")?.ids()?.toSet().orEmpty()) }
    val clipboard = LocalClipboardManager.current
    val context = LocalContext.current
    Dialog(onGone, DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.fillMaxSize().tgBackground(theme).imePadding()) {
            TGFolderBar(store, if (url == null) t("Create an invite link") else t("Invite link"), onGone, back = false) {
                TextButton({
                    manager.once(scope) {
                        val value = manager.run {
                            manager.api.saveFolderLink(folder = folder, peers = JSONArray(peers.toList()), title = name, url = url ?: JSONObject.NULL, account = manager.account)
                        } ?: return@once
                        saved(value); onGone()
                    }
                }, enabled = peers.isNotEmpty() && !manager.busy) { Text(t("Save"), style = theme.style(TGTextStyle.BODY, color = theme.controlStrong, brush = theme.controlStrongBrush)) }
            }
            Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).padding(bottom = 24.dp)) {
                if (url != null) {
                    TGEditSection(modern, null) {
                        Text(url, style = theme.style(TGTextStyle.BODY), maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(vertical = 12.dp))
                        Row {
                            TextButton({ clipboard.setText(AnnotatedString(url)); store.showToast(t("Copied")) }) { Text(t("Copy link")) }
                            TextButton({
                                val send = android.content.Intent(android.content.Intent.ACTION_SEND).setType("text/plain").putExtra(android.content.Intent.EXTRA_TEXT, url)
                                store.expectExternal()
                                context.startActivity(android.content.Intent.createChooser(send, null))
                            }) { Text(t("Share")) }
                        }
                    }
                }
                TGFolderHeader(t("Link name"))
                TGEditSection(modern, null) { TGEditField(name, { name = it.take(32) }, t("Link name")) }
                TGFolderHeader(t("Chats"))
                TGEditSection(modern, t("Anyone with this link can add the folder and join the chats you choose.")) {
                    shareable.forEach { peer ->
                        val on = peer.id in peers
                        TGFolderPeerRow(store, peer, trailing = {
                            Icon(if (on) Icons.Filled.CheckCircle else Icons.Filled.Add, null, tint = if (on) theme.controlStrong else theme.muted)
                        }) { peers = if (on) peers - peer.id else peers + peer.id }
                    }
                }
                if (url != null) {
                    TGEditSection(modern, null) {
                        TextButton({
                            scope.launch {
                                saved(manager.run { manager.api.deleteFolderLink(folder = folder, url = url, account = manager.account) })
                                onGone()
                            }
                        }, Modifier.fillMaxWidth()) { Text(t("Delete link"), color = theme.danger) }
                    }
                }
            }
        }
    }
}

/** A t.me/addlist link: the folder it adds (or the chats new to one already added) and «Add folder». */
@Composable
internal fun TGFolderJoinSheet(store: TGStore, url: String, modern: Boolean, onGone: () -> Unit) {
    val theme = LocalTGTheme.current
    val manager = remember { TGFolderManager(store) }
    val scope = rememberCoroutineScope()
    val t = store::t
    var preview by remember { mutableStateOf<JSONObject?>(null) }
    var chosen by remember { mutableStateOf(setOf<Long>()) }
    LaunchedEffect(url) {
        preview = manager.run { manager.api.folderLinkPreview(url = url, account = manager.account) } as? JSONObject
        if (preview == null) onGone() else chosen = TGFolderPeer.list(preview?.optJSONArray("peers")).map { it.id }.toSet()
    }
    // 5.1: read once per answer, not on every tick of a chat.
    val peers = remember(preview) { TGFolderPeer.list(preview?.optJSONArray("peers")) }
    val already = preview?.isNull("folder") == false
    Dialog(onGone, DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.fillMaxSize().tgBackground(theme)) {
            TGFolderBar(store, t("Join folder link"), onGone, back = false) {}
            if (preview == null) {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator(color = theme.strong) }
                return@Column
            }
            Column(Modifier.weight(1f).verticalScroll(rememberScrollState()).padding(horizontal = 16.dp)) {
                Column(Modifier.fillMaxWidth().padding(vertical = 16.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(preview?.optString("icon").orEmpty().ifEmpty { "📁" }, style = theme.style(TGTextStyle.LARGE_TITLE))
                    Text(if (already) t("Add chats to folder") else preview?.optString("title").orEmpty(), style = theme.style(TGTextStyle.TITLE3, bold = true))
                    Text(if (already) t("Join the checked chats and add them to the folder?") else t("Add this folder and join the checked chats?"),
                        style = theme.style(TGTextStyle.SUBHEADLINE, color = theme.muted), textAlign = TextAlign.Center)
                }
                TGFolderHeader(t("Chats"))
                TGEditSection(modern, if (peers.isEmpty()) t("No new accessible chats in this folder.") else null) {
                    peers.forEach { peer ->
                        val on = peer.id in chosen
                        TGFolderPeerRow(store, peer, trailing = {
                            Icon(if (on) Icons.Filled.CheckCircle else Icons.Filled.Add, null, tint = if (on) theme.controlStrong else theme.muted)
                        }) { chosen = if (on) chosen - peer.id else chosen + peer.id }
                    }
                }
            }
            TextButton({
                manager.once(scope) {
                    val value = manager.run { manager.api.joinFolderLink(url = url, peers = JSONArray(chosen.toList()), account = manager.account) } ?: return@once
                    manager.adopt(value)
                    store.play(TGHaptic.SUCCESS)
                    onGone()
                }
            }, enabled = chosen.isNotEmpty() && !manager.busy,
                modifier = Modifier.fillMaxWidth().padding(16.dp).clip(RoundedCornerShape(12.dp)).background(theme.controlStrong)) {
                Text(if (already) t("Join chats") else t("Add folder"), style = theme.style(TGTextStyle.BODY, bold = true, color = theme.background))
            }
        }
    }
}
