// 5.2.1: optional actions at the sides of the chat list. Both layouts keep their
// existing title, primary action and menu when no extra buttons have been chosen.
package org.tgas.nativeui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.sync.withLock
import org.json.JSONObject

// Only adaptive emoji use the current accent. Keep the original frames in the shared
// sticker cache so themes, accounts and ordinary inline emoji cannot recolor each other.
private val statusStyleCache = android.util.LruCache<Pair<String, String>, Boolean>(384)
private val statusStyleRequests = kotlinx.coroutines.sync.Semaphore(3)
private val statusStyleLocks = mutableMapOf<Pair<String, String>, kotlinx.coroutines.sync.Mutex>()

@Composable
internal fun tgStatusColor(store: TGStore, client: TGClient, id: String, header: Boolean = false): androidx.compose.ui.graphics.Color? {
    val owner = client.windowAccount ?: store.state.value.account ?: return null
    val token = owner to id
    val adaptive by key(token) {
        produceState(statusStyleCache.get(token) == true, token) {
            if (statusStyleCache.get(token) != null) return@produceState
            // The account badge is stationary. Fetch its style in parallel with its first frame,
            // keeping the scrolling delay for transient statuses in a long list.
            if (!header) kotlinx.coroutines.delay(240)
            val gate = statusStyleLocks.getOrPut(token) { kotlinx.coroutines.sync.Mutex() }
            gate.withLock {
                try {
                    statusStyleCache.get(token)?.let { value = it; return@withLock }
                    statusStyleRequests.withPermit {
                        if (store.state.value.locked) return@withPermit
                        val result = client.forAccount(owner).callOnce("telegram_panel",
                            mapOf("page" to "status_style", "account" to owner, "peer" to 0L,
                                "args" to JSONObject().put("document_id", id))) as? JSONObject
                        val tint = result?.opt("tint") as? Boolean ?: return@withPermit
                        statusStyleCache.put(token, tint)
                        value = tint
                    }
                } catch (error: Exception) {
                    if (error is kotlinx.coroutines.CancellationException) throw error
                } finally {
                    if (statusStyleLocks[token] === gate) statusStyleLocks.remove(token)
                }
            }
        }
    }
    return if (adaptive) LocalTGTheme.current.controlStrong else null
}

private val TGState.headingAccount: TGAccount?
    get() = if (locked) null else accounts.firstOrNull { it.current && it.key == account }

internal fun TGState.listHeading(store: TGStore, theme: TGTheme): String =
    when (theme.presentation.listTitleMode) {
        "chats" -> store.t("Chats")
        "account" -> headingAccount?.takeIf { it.alias.isNotEmpty() || it.label.isNotEmpty() }?.title ?: theme.name
        "custom" -> theme.presentation.listTitle.ifEmpty { theme.name }
        else -> theme.name
    }

internal fun TGState.listHeadingStatus(theme: TGTheme): TGEmojiStatus? =
    if (theme.presentation.listStatus) headingAccount?.emojiStatus else null

// Measure status before title. Long names truncate without consuming the account's status.
@Composable
internal fun TGListHeadingLabel(
    store: TGStore, text: String, status: TGEmojiStatus?, account: String?,
    style: TextStyle, modifier: Modifier = Modifier,
) {
    val density = LocalDensity.current
    val badge by produceState(status?.active(), status, account) {
        value = status?.active()
        status?.until?.let { until ->
            kotlinx.coroutines.delay((until * 1000 - System.currentTimeMillis()).coerceAtLeast(0))
            value = null
        }
    }
    val lines = if (density.fontScale >= 1.3f && (!style.fontSize.isSp || style.fontSize.value <= 28f)) 2 else 1
    Row(modifier, verticalAlignment = Alignment.CenterVertically) {
        TGCompactStoryFaces(store)
        Text(text, style = style, modifier = Modifier.weight(1f, fill = false),
            maxLines = lines, overflow = TextOverflow.Ellipsis)
        val active = badge?.takeIf { it == status && !store.state.value.asciiText }
        if (active != null) {
            val client = remember(store.client, account) { account?.let { store.client.forAccount(it) } ?: store.client }
            val side = if (style.fontSize.isSp) with(density) { style.fontSize.toDp().coerceIn(12.dp, 40.dp) } else 20.dp
            TGStickerImage(store, active.id, "★", side, Modifier.padding(start = 4.dp), client = client,
                tint = tgStatusColor(store, client, active.id, header = true))
        }
    }
}

internal enum class TGHeaderAction(val label: String, val icon: ImageVector) {
    Edit("Editar", TGModernIcons.Checklist),
    Stories("Stories", TGModernIcons.Stories),
    Compose("Nuevo chat", Icons.Filled.Create),
    Search("Buscar", Icons.Filled.Search),
    Saved("Saved Messages", TGModernIcons.Bookmark),
    Archive("Archivados", TGModernIcons.Archive),
    Contacts("Contactos", Icons.Filled.Person),
    Calls("Calls", TGModernIcons.Call),
    News("Noticias", TGModernIcons.News),
    Downloads("Descargas", TGModernIcons.Download),
    Settings("Ajustes", Icons.Filled.Settings),
    Camera("Publish story", TGModernIcons.Camera);

    fun enabled(store: TGStore) = when (this) {
        Camera, Stories -> "stories" !in store.state.value.featuresOff
        Calls -> store.calls.historyOn
        else -> true
    }

    companion object {
        fun parse(keys: String): List<TGHeaderAction> = if (keys.isBlank()) emptyList() else
            keys.split(',').mapNotNull { name -> entries.firstOrNull { it.name.equals(name, ignoreCase = true) } }.distinct()
    }
}

internal class TGHeaderControls(
    val left: List<TGHeaderAction>, val right: List<TGHeaderAction>,
    val run: (TGHeaderAction) -> Unit,
) {
    fun contains(item: TGHeaderAction): Boolean = item in left || item in right
}

/** Use the same story review as the Stories screen. Scoping it to the account also
 * prevents a late picker result from opening a form after switching accounts. */
@Composable
internal fun tgHeaderControls(
    store: TGStore, selection: TGListSelection, search: () -> Unit, compose: () -> Unit,
    openChat: (TGChat) -> Unit, navigate: (TGHeaderAction) -> Unit,
): TGHeaderControls {
    val theme = LocalTGTheme.current
    val look = theme.presentation
    val account = store.state.value.account
    val left = remember(look.headerLeft) { TGHeaderAction.parse(look.headerLeft) }.filter { it.enabled(store) }
    val right = remember(look.headerRight, left) { TGHeaderAction.parse(look.headerRight) - left.toSet() }
        .filter { it.enabled(store) }
    val stories = if (TGHeaderAction.Camera in left || TGHeaderAction.Camera in right) {
        val model = remember(store, account) { TGStories(store) }
        val state by model.state.collectAsState()
        TGStorySheets(store, model, state, theme.modern, openChat)
        model
    } else null
    BackHandler(selection.editing) { selection.editing = false }
    return TGHeaderControls(left, right) { item ->
        when (item) {
            TGHeaderAction.Edit -> { selection.ids = emptySet(); selection.editing = !selection.editing }
            TGHeaderAction.Camera -> stories?.create()
            TGHeaderAction.Compose -> compose()
            TGHeaderAction.Search -> search()
            TGHeaderAction.Downloads -> store.downloads.show()
            TGHeaderAction.Saved -> store.launch {
                val me = store.chats.savedMessages()
                if (me != null && account == store.state.value.account && !store.state.value.locked) openChat(me)
            }
            else -> navigate(item)
        }
    }
}

/** Additional actions stay reachable in narrow windows and at large font sizes. */
@Composable
internal fun TGHeaderButtons(store: TGStore, controls: TGHeaderControls, leading: Boolean, limit: Int = 1) {
    val theme = LocalTGTheme.current
    val items = if (leading) controls.left else controls.right
    if (items.size <= limit) {
        items.forEach { action ->
            IconButton({ controls.run(action) }) { Icon(action.icon, store.t(action.label), tint = theme.controlStrong) }
        }
    } else {
        var open by remember { mutableStateOf(false) }
        Box {
            IconButton({ open = true }) {
                Icon(Icons.Filled.KeyboardArrowDown, store.t("Chat list header buttons"), tint = theme.controlStrong)
            }
            TGPlainDropdown(open, { open = false }) {
                items.forEach { action ->
                    item(store.t(action.label), action.icon) { open = false; controls.run(action) }
                }
            }
        }
    }
}

@Composable
internal fun TGHeaderEditor(store: TGStore, settings: TGSettings, gone: () -> Unit) {
    val theme = LocalTGTheme.current
    val look = theme.presentation
    var left by remember(settings) { mutableStateOf(TGHeaderAction.parse(look.headerLeft)) }
    var right by remember(settings) { mutableStateOf(TGHeaderAction.parse(look.headerRight) - left.toSet()) }
    var applying by remember(settings) { mutableStateOf(false) }
    val close = { if (!applying) gone() }
    val available = TGHeaderAction.entries.filter { it.enabled(store) && it !in left && it !in right }

    TGModernMaterial {
        AlertDialog(onDismissRequest = close, containerColor = theme.panel,
            title = { Text(store.t("Chat list header buttons"), style = theme.style(TGTextStyle.HEADLINE, bold = true)) },
            text = {
                Column(Modifier.verticalScroll(rememberScrollState())) {
                    TGHeaderSide(store, "Izquierda", left, available, !applying) { left = it }
                    TGHeaderSide(store, "Derecha", right, available, !applying) { right = it }
                    TextButton({
                        left = listOf(TGHeaderAction.Edit)
                        right = listOf(TGHeaderAction.Camera, TGHeaderAction.Compose).filter { it.enabled(store) }
                    }, enabled = !applying) { Text("Telegram") }
                    TextButton({ left = emptyList(); right = emptyList() }, enabled = !applying) { Text(store.t("Restablecer")) }
                    Text(store.t("The main menu stays available. Extra buttons are grouped when space is limited."),
                        style = theme.style(TGTextStyle.FOOTNOTE, color = theme.muted))
                }
            },
            dismissButton = { TextButton(close, enabled = !applying) { Text(store.t("Cancelar")) } },
            confirmButton = {
                TextButton({
                    applying = true
                    val changes = JSONObject().put("header_left", left.joinToString(",") { it.name.lowercase() })
                        .put("header_right", right.joinToString(",") { it.name.lowercase() })
                    store.launch {
                        try {
                            if (settings.saveLook(JSONObject().put("presentation_changes", changes)) && settings.current()) gone()
                        } finally { applying = false }
                    }
                }, enabled = !applying) { Text(store.t("Apply")) }
            })
    }
}

@Composable
private fun TGHeaderSide(store: TGStore, title: String, items: List<TGHeaderAction>, available: List<TGHeaderAction>,
                         enabled: Boolean, set: (List<TGHeaderAction>) -> Unit) {
    val theme = LocalTGTheme.current
    Text(store.t(title), style = theme.style(TGTextStyle.SUBHEADLINE, bold = true))
    items.forEachIndexed { index, action ->
        val label = store.t(action.label)
        fun move(to: Int) = set(items.toMutableList().apply { add(to, removeAt(index)) })
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f))
            IconButton({ move(index - 1) }, enabled = enabled && index > 0) {
                Icon(Icons.Filled.KeyboardArrowUp, store.t("Move up") + " " + label)
            }
            IconButton({ move(index + 1) }, enabled = enabled && index < items.lastIndex) {
                Icon(Icons.Filled.KeyboardArrowDown, store.t("Move down") + " " + label)
            }
            IconButton({ set(items - action) }, enabled = enabled) {
                Icon(Icons.Filled.Close, store.t("Eliminar") + " " + label)
            }
        }
    }
    if (available.isNotEmpty()) {
        var open by remember { mutableStateOf(false) }
        Box {
            TextButton({ open = true }, enabled = enabled) { Text(store.t("Add")) }
            TGPlainDropdown(open, { open = false }) {
                available.forEach { action -> item(store.t(action.label), action.icon) { open = false; set(items + action) } }
            }
        }
    }
}
