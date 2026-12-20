// The picker and the editor share Telegram's account-bound sticker library.
// Only Telegram-backed changes use stickerManage. Display and suggestion settings
// use the existing per-device presentation editor.
package org.tgas.nativeui

import android.content.Intent
import android.icu.lang.UCharacter
import android.icu.lang.UProperty
import android.icu.text.BreakIterator
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGesturesAfterLongPress
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject

private data class LibraryPack(
    val pack: TGStickerPack,
    val installed: Boolean,
    val unread: Boolean,
    val previews: List<TGStickerDoc>,
) {
    companion object {
        fun list(result: JSONObject): List<LibraryPack> {
            val rows = result.optJSONArray("packs") ?: return emptyList()
            return (0 until rows.length()).mapNotNull { index ->
                val row = rows.optJSONObject(index) ?: return@mapNotNull null
                val pack = TGStickerPack.from(row) ?: return@mapNotNull null
                LibraryPack(pack, row.optBoolean("installed"), row.optBoolean("unread"),
                    TGStickerDoc.list(row.opt("previews")))
            }.distinctBy { it.pack.id }
        }
    }
}

private enum class LibraryPage(val title: String, val section: String, val custom: Boolean = false) {
    Main("Stickers and emojis", "installed"), Emoji("Emojis", "installed", true),
    Featured("Featured stickers", "featured"), Archived("Archived stickers", "archived"),
    ArchivedEmoji("Archived emojis", "archived", true), Reactions("Quick reaction", "settings"),
}

@Composable
internal fun TGStickerSettings(store: TGStore, featured: Boolean, close: () -> Unit) {
    val shell by store.state.collectAsState()
    val owner = remember { shell.account }
    val revision = remember { shell.revision }
    if (owner == null || shell.account != owner || shell.locked || shell.revision != revision) {
        LaunchedEffect(Unit) { close() }
        return
    }
    var path by remember { mutableStateOf(listOf(if (featured) LibraryPage.Featured else LibraryPage.Main)) }
    val page = path.last()
    val back = { if (path.size == 1) close() else path = path.dropLast(1) }
    Dialog(onDismissRequest = back, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        TGModernMaterial {
            val theme = LocalTGTheme.current
            Surface(Modifier.fillMaxSize(), color = theme.background, contentColor = theme.text) {
                key(page) {
                    BackHandler { back() }
                    LibraryContent(store, owner, revision, page, path.size > 1, back, { path = path + it })
                }
            }
        }
    }
}

@Composable
private fun LibraryContent(
    store: TGStore, owner: String, revision: Int, page: LibraryPage, child: Boolean,
    back: () -> Unit, navigate: (LibraryPage) -> Unit,
) {
    val theme = LocalTGTheme.current
    val presentation = theme.presentation
    val context = LocalContext.current
    val uri = LocalUriHandler.current
    val scope = rememberCoroutineScope()
    val api = remember(store, owner) { store.client.forAccount(owner).api }
    val featured = page == LibraryPage.Featured
    val archived = page.section == "archived"
    val main = page == LibraryPage.Main
    val reactions = page == LibraryPage.Reactions
    var items by remember { mutableStateOf(emptyList<LibraryPack>()) }
    var choices by remember { mutableStateOf(emptyList<String>()) }
    var quick by remember { mutableStateOf("") }
    var counts by remember { mutableStateOf(emptyMap<LibraryPage, Int>()) }
    var query by remember { mutableStateOf("") }
    var epoch by remember { mutableIntStateOf(0) }
    var next by remember { mutableStateOf<String?>(null) }
    var selected by remember { mutableStateOf(emptySet<String>()) }
    var editing by remember { mutableStateOf(main) }
    var loading by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var notice by remember { mutableStateOf<String?>(null) }
    var prompt by remember { mutableStateOf<String?>(null) }
    var preview by remember { mutableStateOf<LibraryPack?>(null) }
    var order by remember { mutableStateOf<List<LibraryPack>?>(null) }
    val seen = remember { mutableSetOf<String>() }
    val list = rememberLazyListState()
    val valid = { store.state.value.let { it.account == owner && it.revision == revision && !it.locked } }

    fun fail(error: Exception) {
        if (error is CancellationException) throw error
        if (valid()) notice = (error as? TGClientError.Core)?.message ?: store.t("Error")
    }

    suspend fun load(after: String? = null) {
        val filter = query
        if (!valid()) return
        loading = true
        try {
            if (reactions) {
                val result = api.defaultReactionChoices() as JSONObject
                if (!valid()) return
                quick = result.optString("current")
                choices = listOf("standard", "custom").flatMap { key ->
                    val rows = result.optJSONArray(key) ?: return@flatMap emptyList()
                    (0 until rows.length()).map { rows.optString(it) }
                }.filter { it.isNotBlank() }.distinct()
                return
            }
            val result = api.stickerLibrary(owner, page.section, page.custom, filter, after.orEmpty()) as JSONObject
            if (!valid() || query != filter) return
            val rows = LibraryPack.list(result)
            items = if (after == null) rows else (items + rows).distinctBy { it.pack.id }
            next = (result.opt("next") as? String)?.takeIf { it.isNotBlank() && it != after }
        } catch (error: Exception) {
            fail(error)
        } finally {
            if (query == filter) loading = false
        }
    }

    LaunchedEffect(epoch, query) {
        if (featured && query.isNotEmpty()) delay(300)
        load()
        if (featured) list.scrollToItem(0)
    }
    LaunchedEffect(epoch) {
        if (page.section == "installed") {
            val links = if (main) listOf(LibraryPage.Archived, LibraryPage.Featured, LibraryPage.Emoji, LibraryPage.Reactions)
                else listOf(LibraryPage.ArchivedEmoji)
            for (link in links) launch {
                try {
                    val result = api.stickerLibrary(owner, link.section, link.custom) as JSONObject
                    if (!valid()) return@launch
                    if (link == LibraryPage.Reactions) quick = result.optString("current")
                    else counts = counts + (link to if (link == LibraryPage.Featured)
                        result.optInt("unread", result.optInt("count")) else result.optInt("count"))
                } catch (error: Exception) {
                    if (error is CancellationException) throw error
                    // A count is optional and must never block access to the page itself.
                }
            }
        }
    }
    fun perform(block: suspend () -> Unit) {
        if (busy || !valid()) return
        busy = true
        scope.launch {
            try { block() } catch (error: Exception) { fail(error) } finally { busy = false }
        }
    }
    fun save(key: String, value: Any) = perform {
        api.appearance(JSONObject().put("presentation_changes", JSONObject().put(key, value)), owner)
        if (valid()) store.refreshLook()
    }
    fun change(action: String, ids: List<String>) {
        if (ids.isEmpty() || loading) return
        perform {
            val result = api.stickerManage(action, owner, page.custom, JSONArray(ids)) as JSONObject
            check(result.optBoolean("ok"))
            if (!valid()) return@perform
            if (result.optBoolean("archived")) notice = store.t("Older packs were archived.")
            if (featured && action == "install") {
                items = items.map { if (it.pack.id in ids) it.copy(installed = true) else it }
            } else {
                selected = emptySet()
                epoch++
            }
        }
    }
    fun move(id: String, delta: Int) {
        if (busy || loading || archived || !editing) return
        val rows = order ?: items
        val index = rows.indexOfFirst { it.pack.id == id }
        if (index < 0 || index + delta !in rows.indices) return
        order = rows.toMutableList().apply { add(index + delta, removeAt(index)) }
    }
    fun finishMove() {
        val rows = order
        order = null
        if (rows != null && rows != items) change("reorder", rows.map { it.pack.id })
    }

    Column(Modifier.fillMaxSize().systemBarsPadding().imePadding().padding(horizontal = 12.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            IconButton(back) { Icon(if (child) Icons.AutoMirrored.Filled.ArrowBack else Icons.Filled.Close, store.t("Cerrar")) }
            Text(store.t(page.title), style = theme.style(TGTextStyle.HEADLINE, bold = true), maxLines = 1,
                overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
            if (!main && !featured && !reactions) TextButton({
                editing = !editing
                selected = emptySet()
            }, enabled = !busy) { Text(store.t(if (editing) "Done" else "Edit")) }
        }
        if (featured) OutlinedTextField(query, {
            query = it.take(100)
            items = emptyList()
            next = null
            loading = true
        }, Modifier.fillMaxWidth().padding(vertical = 6.dp), shape = CircleShape, singleLine = true,
            placeholder = { Text(store.t("Search stickers")) })
        if (loading || busy) LinearProgressIndicator(Modifier.fillMaxWidth())
        if (reactions) {
            LazyVerticalGrid(GridCells.Adaptive(50.dp), Modifier.weight(1f).fillMaxWidth()) {
                items(choices, key = { it }) { emoji ->
                    Box(Modifier.size(50.dp).clip(CircleShape)
                        .background(theme.strong.copy(alpha = if (quick == emoji) .22f else 0f))
                        .clickable(enabled = !busy) {
                            perform {
                                val result = api.setDefaultReaction(emoji, owner) as JSONObject
                                if (valid()) {
                                    quick = result.optString("current")
                                    if (!result.optBoolean("synced")) notice = store.t("Saved.") + " · " + store.t("This device")
                                    else back()
                                }
                            }
                        }, contentAlignment = Alignment.Center) {
                        TGReactionEmoji(store, emoji, theme.style(TGTextStyle.TITLE2), 34.dp)
                    }
                }
            }
        } else LazyColumn(Modifier.weight(1f), state = list, contentPadding = PaddingValues(bottom = 16.dp),
            verticalArrangement = Arrangement.spacedBy(3.dp)) {
            if (page.section == "installed") item("settings") {
                Column(verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    @Composable fun link(target: LibraryPage) {
                        LibraryRow(store.t(target.title), { navigate(target) }) {
                            if (target == LibraryPage.Reactions && quick.isNotEmpty())
                                TGReactionEmoji(store, quick, theme.style(TGTextStyle.TITLE2), 28.dp)
                            else counts[target]?.let { Text(it.toString(), color = theme.muted) }
                        }
                    }
                    if (main) {
                        link(LibraryPage.Featured)
                        link(LibraryPage.Emoji)
                        link(LibraryPage.Reactions)
                        if (counts[LibraryPage.Archived] != 0) link(LibraryPage.Archived)
                        Spacer(Modifier.height(12.dp))
                        var menu by remember { mutableStateOf(false) }
                        val options = listOf("all" to "All", "installed" to "Installed packs", "none" to "None")
                        LibraryRow(store.t("Suggest stickers by emoji"), { menu = true }) {
                            Text(store.t(options.firstOrNull { it.first == presentation.stickerSuggestions }?.second ?: "All"),
                                color = theme.muted, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            DropdownMenu(menu, { menu = false }) {
                                for ((key, name) in options) DropdownMenuItem({ Text(store.t(name)) }, {
                                    menu = false
                                    save("sticker_suggestions", key)
                                })
                            }
                        }
                        LibraryRow(store.t("Large emojis")) {
                            Switch(presentation.largeEmoji, { save("large_emoji", it) }, enabled = !busy)
                        }
                        LibraryRow(store.t("Dynamic pack order")) {
                            Switch(presentation.dynamicPackOrder, { save("dynamic_pack_order", it) }, enabled = !busy)
                        }
                    } else {
                        link(LibraryPage.ArchivedEmoji)
                        LibraryRow(store.t("Suggest animated emojis")) {
                            Switch(presentation.suggestAnimatedEmoji, { save("suggest_animated_emoji", it) }, enabled = !busy)
                        }
                    }
                    Text(store.t(if (main) "Recently used sticker packs appear above older ones."
                        else "When you type an emoji, you can replace it with an animated one."),
                        style = theme.small(.79f, theme.muted), modifier = Modifier.padding(12.dp))
                    if (main) Text(store.t("My sticker packs").uppercase(), style = theme.small(.82f, theme.muted),
                        modifier = Modifier.padding(10.dp))
                }
            }
            items(order ?: items, key = { it.pack.id }) { row ->
                val pack = row.pack
                val id = pack.id
                Column(Modifier.clip(RoundedCornerShape(14.dp)).background(theme.panel).padding(6.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (editing) Checkbox(id in selected, { selected = if (it) selected + id else selected - id }, enabled = !busy)
                        Row(Modifier.weight(1f).clickable { preview = row }.padding(vertical = 7.dp),
                            verticalAlignment = Alignment.CenterVertically) {
                            if (!featured) TGPackCover(store, pack, 38.dp)
                            Column(Modifier.padding(horizontal = 8.dp)) {
                                Text(pack.title, style = theme.style(TGTextStyle.BODY, bold = true), maxLines = 1, overflow = TextOverflow.Ellipsis)
                                Text("${pack.count} " + store.t(if (page.custom) "Emojis" else "Stickers"), style = theme.small(.8f, theme.muted))
                            }
                        }
                        if (featured || archived && !editing) {
                            val installed = featured && row.installed
                            FilledTonalButton({ change("install", listOf(id)) }, enabled = !installed && !busy && !loading) {
                                Text(store.t(if (installed) "Sticker pack added" else "Add"))
                            }
                        } else if (editing && !archived) {
                            val step = with(LocalDensity.current) { 64.dp.toPx() }
                            Icon(Icons.Filled.Menu, store.t("Edit"), tint = theme.muted,
                                modifier = Modifier.size(44.dp).semantics {
                                    customActions = listOf(-1 to "Move up", 1 to "Move down").map { (delta, text) ->
                                        CustomAccessibilityAction(store.t(text)) { move(id, delta); finishMove(); true }
                                    }
                                }.pointerInput(id, step) {
                                    var distance = 0f
                                    detectDragGesturesAfterLongPress(
                                        onDragStart = { distance = 0f },
                                        onDragCancel = { order = null },
                                        onDragEnd = { finishMove() },
                                    ) { change, amount ->
                                        change.consume()
                                        distance += amount.y
                                        while (kotlin.math.abs(distance) >= step) {
                                            val delta = if (distance > 0) 1 else -1
                                            move(id, delta)
                                            distance -= step * delta
                                        }
                                    }
                                }.padding(9.dp))
                        }
                    }
                    if (featured) {
                        if (row.unread) LaunchedEffect(id) {
                            if (seen.add(id)) {
                                try { api.stickerManage("read", owner, false, JSONArray(listOf(id))) }
                                catch (error: Exception) {
                                    seen.remove(id)
                                    if (error is CancellationException) throw error
                                }
                            }
                        }
                        Row(Modifier.fillMaxWidth().clickable { preview = row }, horizontalArrangement = Arrangement.SpaceEvenly) {
                            for (doc in row.previews.take(5)) doc.docId?.let { TGStickerImage(store, it, doc.emoji, 56.dp) }
                        }
                    }
                }
            }
            next?.let { cursor ->
                item("next") {
                    TextButton({ scope.launch { load(cursor) } }, Modifier.fillMaxWidth(), enabled = !busy && !loading) {
                        Text(store.t("More"))
                    }
                }
            }
            if (items.isEmpty() && !loading) item("empty") { Text(store.t("No results."), style = theme.small(.9f, theme.muted)) }
            if (page.section == "installed") item("help") {
                TextButton({ uri.openUri("https://t.me/stickers") }) { Text(store.t("Create your own packs with @stickers")) }
                Text(store.t("Tap a pack to preview it."), style = theme.small(.82f, theme.muted))
            }
        }
        if (editing) Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
            val ready = selected.isNotEmpty() && !busy && !loading
            TextButton({ prompt = "uninstall" }, enabled = ready) { Text(store.t("Delete")) }
            if (!archived) TextButton({ prompt = "archive" }, enabled = ready) { Text(store.t("Archive")) }
            val links = items.filter { it.pack.id in selected }.mapNotNull { it.pack.link }
            TextButton({
                try {
                    val intent = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, links.joinToString("\n"))
                    context.startActivity(Intent.createChooser(intent, store.t("Share")))
                } catch (error: Exception) { fail(error) }
            }, enabled = ready && links.size == selected.size) { Text(store.t("Share")) }
        }
    }

    prompt?.let { action ->
        val title = store.t(if (action == "archive") "Archive" else "Delete")
        AlertDialog(onDismissRequest = { prompt = null }, title = { Text("$title · ${selected.size}") },
            confirmButton = { TextButton({ prompt = null; change(action, selected.toList()) }) { Text(title) } },
            dismissButton = { TextButton({ prompt = null }) { Text(store.t("Cancelar")) } })
    }
    notice?.let { message ->
        AlertDialog(onDismissRequest = { notice = null }, text = { Text(message) },
            confirmButton = { TextButton({ notice = null }) { Text(store.t("Cerrar")) } },
            dismissButton = { TextButton({ notice = null; epoch++ }) { Text(store.t("Reintentar")) } })
    }
    preview?.let { row ->
        var docs by remember(row.pack.id) { mutableStateOf<List<TGStickerDoc>?>(null) }
        LaunchedEffect(row.pack.id) {
            try { docs = TGStickerDoc.list(api.stickerDocuments(row.pack.id)).distinct() }
            catch (error: Exception) { preview = null; fail(error) }
        }
        AlertDialog(onDismissRequest = { preview = null }, title = { Text(row.pack.title) },
            text = {
                if (docs == null) CircularProgressIndicator()
                else LazyVerticalGrid(GridCells.Adaptive(54.dp), Modifier.heightIn(max = 360.dp)) {
                    items(docs.orEmpty()) { doc -> doc.docId?.let { TGStickerImage(store, it, doc.emoji, 52.dp) } }
                }
            },
            confirmButton = {
                if (archived || featured && !row.installed)
                    TextButton({ preview = null; change("install", listOf(row.pack.id)) }) { Text(store.t("Add")) }
                else TextButton({ preview = null }) { Text(store.t("Cerrar")) }
            })
    }
}

@Composable
private fun LibraryRow(label: String, action: (() -> Unit)? = null, trailing: @Composable () -> Unit) {
    val theme = LocalTGTheme.current
    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(13.dp)).background(theme.panel)
        .then(if (action != null) Modifier.clickable(onClick = action) else Modifier)
        .heightIn(min = 52.dp).padding(horizontal = 12.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(label, style = theme.style(TGTextStyle.BODY), modifier = Modifier.weight(1f).padding(end = 8.dp))
        trailing()
    }
}

private data class EmojiTrigger(val start: Int, val text: String)

private fun emojiTrigger(field: TextFieldValue): EmojiTrigger? {
    val end = field.selection.end
    if (!field.selection.collapsed || end <= 0 || field.composition != null) return null
    val clusters = BreakIterator.getCharacterInstance(java.util.Locale.ROOT).apply { setText(field.text) }
    if (!clusters.isBoundary(end)) return null
    val start = clusters.preceding(end)
    if (start < 0 || end - start > 32) return null
    val code = field.text.codePointAt(start)
    val part = field.text.substring(start, end)
    if (!UCharacter.hasBinaryProperty(code, UProperty.EMOJI) || code < 128 && !part.contains('\u20e3') ||
        part.contains('\ufe0e')) return null
    return EmojiTrigger(start, part)
}

/** Replacing a grapheme with an animated document leaves the draft unchanged.
 * Only a draft consisting of exactly that one emoji can suggest sending a sticker. */
@Composable
internal fun TGStickerSuggestions(store: TGStore, conversation: TGConversationState, field: TextFieldValue) {
    val shell by store.state.collectAsState()
    val owner = shell.account ?: return
    if (shell.locked || owner != conversation.account || conversation.peer == null || conversation.tool != null ||
        conversation.savingEdit || field.text.isEmpty()) return
    val trigger = remember(field) { emojiTrigger(field) } ?: return
    if (conversation.composerEmoji.any { it.at == trigger.start }) return
    val theme = LocalTGTheme.current
    val preferences = theme.presentation
    val animated = preferences.suggestAnimatedEmoji
    val stickers = if (field.text == trigger.text && conversation.editing == null && conversation.attachments.isEmpty())
        preferences.stickerSuggestions else "none"
    if (!animated && stickers == "none") return
    key(owner, shell.revision, conversation.peer, trigger, stickers, animated) {
        var emoji by remember { mutableStateOf(emptyList<TGStickerDoc>()) }
        var docs by remember { mutableStateOf(emptyList<TGStickerDoc>()) }
        var sending by remember { mutableStateOf(false) }
        LaunchedEffect(Unit) {
            delay(260)
            for (custom in listOf(true, false)) {
                if (custom && !animated || !custom && stickers == "none") continue
                launch {
                    try {
                        val response = store.client.forAccount(owner).api.stickerSuggestions(owner, trigger.text, custom,
                            installed = !custom && stickers == "installed")
                        val values = TGStickerDoc.list(response).filter { it.docId != null }.distinctBy { it.docId }
                        if (custom) emoji = values.take(6) else docs = values.take(24)
                    } catch (error: Exception) {
                        if (error is CancellationException) throw error
                        // Suggestions are optional. A failed search must not interrupt typing.
                    }
                }
            }
        }
        if (emoji.isNotEmpty() || docs.isNotEmpty()) LazyRow(
            Modifier.fillMaxWidth().padding(horizontal = 8.dp).clip(RoundedCornerShape(18.dp))
                .background(theme.fill(theme.panel)),
            contentPadding = PaddingValues(4.dp), horizontalArrangement = Arrangement.spacedBy(4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            for ((custom, rows) in listOf(true to emoji, false to docs)) {
                items(rows, key = { "$custom-${it.docId}" }) { doc ->
                    val id = doc.docId ?: return@items
                    Box(Modifier.size(if (custom) 46.dp else 60.dp).clip(RoundedCornerShape(12.dp))
                        .clickable(enabled = !sending, onClickLabel = store.t(if (custom) "Custom emoji" else "Sticker")) {
                            val current = store.conversation.state.value
                            if (current.account != owner || current.peer != conversation.peer || store.state.value.locked ||
                                current.threadRoot != conversation.threadRoot || current.topic?.id != conversation.topic?.id) return@clickable
                            if (custom) store.conversation.applyEmojiSuggestion(field.text, trigger.start, field.selection.end, id)
                            else {
                                sending = true
                                store.launch {
                                    try { store.conversation.sendSuggestedSticker(current, field.text, id) }
                                    finally { sending = false }
                                }
                            }
                        }, contentAlignment = Alignment.Center) {
                        TGStickerImage(store, id, doc.emoji, if (custom) 36.dp else 56.dp)
                    }
                }
            }
        }
    }
}
