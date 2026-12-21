// Saved Messages 2.0. Shared by Clásico and Moderno. Requests never follow the user into a new account.
package org.tgas.nativeui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.*
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

internal class TGSavedSession(val store: TGStore, val owner: String, val revision: Int) {
    val client = store.client.forAccount(owner)
    val api = client.api

    fun current(): Boolean = with(store.state.value) {
        stage == TGStage.READY && !locked && account == owner && revision == this@TGSavedSession.revision
    }

    /** A cancellation is not a request error. Old responses cannot update the new owner's visible state. */
    suspend fun <T> read(failure: (String) -> Unit, request: suspend () -> T): T? {
        if (!current()) return null
        return try {
            request().takeIf { current() }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            if (current()) failure((e as? TGClientError.Core)?.message ?: store.t("Error"))
            null
        }
    }

    suspend fun change(request: suspend () -> Boolean): Boolean {
        val ok = read(store::showToast) { check(request()); true } ?: return false
        store.savedChanged(owner)
        store.play(TGHaptic.SUCCESS)
        return ok
    }
}

@Composable
internal fun rememberSavedSession(store: TGStore): TGSavedSession? {
    val shell by store.state.collectAsState()
    val owner = shell.account ?: return null
    if (shell.stage != TGStage.READY || shell.locked) return null
    return remember(store, owner, shell.revision) { TGSavedSession(store, owner, shell.revision) }
}

internal data class TGSavedPage<T>(val items: List<T>, val next: String, val me: Long, val premium: Boolean)

/** One cursor at a time. Never append a late page from an earlier query or a pre-edit cursor. */
internal class TGSavedFeed<T>(
    val session: TGSavedSession,
    private val id: (T) -> Long,
    private val get: suspend (String) -> TGSavedPage<T>,
) {
    var page by mutableStateOf<TGSavedPage<T>?>(null)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var busy by mutableStateOf(false)
        private set
    var version by mutableLongStateOf(-1L)
        private set
    private var ticket = 0
    private var failedReset = true

    suspend fun retry() {
        if (!busy && error != null) load(reset = failedReset)
    }

    suspend fun load(reset: Boolean) {
        val offset = if (reset) "" else page?.next?.takeIf { it.isNotBlank() && !busy } ?: return
        val before = session.store.savedRevision.value
        if (!reset && version != before) return
        val serial = ++ticket
        failedReset = reset
        busy = true
        error = null
        try {
            val result = session.read({ if (serial == ticket) error = it }) {
                val answer = get(offset)
                check(answer.me != 0L && (offset.isEmpty() || answer.next != offset))
                answer
            }
            if (serial != ticket || before != session.store.savedRevision.value) return
            version = before
            if (result != null) {
                val previous = if (reset) emptyList() else page?.items.orEmpty()
                page = result.copy(items = (previous + result.items).distinctBy(id))
            }
        } finally {
            if (serial == ticket) busy = false
        }
    }
}

/** Loading is owned by a visible pane. Bursts of pin/tag events result in a single reload. */
@Composable
internal fun <T> TGSavedFeed<T>.follow(typing: Boolean = false) {
    val covered = LocalTGChatCovered.current
    val change by session.store.savedRevision.collectAsState()
    LaunchedEffect(this, covered, change) {
        if (covered || version == change) return@LaunchedEffect
        if (version >= 0L || typing) delay(300)
        load(reset = true)
    }
}

internal fun TGSavedSession.dialogs() = TGSavedFeed(this, TGSavedOrigin::id) { offset ->
    val answer = api.savedDialogs(owner, offset) as JSONObject
    val dialogs = answer.getJSONArray("dialogs")
    val rows = (0 until dialogs.length()).map { TGSavedOrigin.from(dialogs.getJSONObject(it)) }
    TGSavedPage(rows, answer.optString("next"), answer.getLong("me"), answer.optBoolean("premium"))
}

internal fun TGSavedSession.history(peer: Long?, query: String, tags: List<String>) =
    TGSavedFeed(this, TGMessage::id) { offset ->
        val answer = api.savedHistory(owner, peer, offset.toLongOrNull() ?: 0L, query, JSONArray(tags)) as JSONObject
        val rows = withContext(Dispatchers.Default) { TGMessage.list(answer.getJSONArray("messages")) }
        TGSavedPage(rows, answer.optLong("next").takeIf { it > 0L }?.toString().orEmpty(),
            answer.getLong("me"), answer.optBoolean("premium"))
    }

internal class TGSavedNavigation(val session: TGSavedSession, val scope: CoroutineScope) {
    val dialogs = session.dialogs()
    val list = LazyListState()
    var chats by mutableStateOf(false)
        private set
    var history by mutableStateOf(false)
        private set
    var source by mutableStateOf<TGSavedOrigin?>(null)
        private set
    private var preferred by mutableStateOf(false)
    private var touched = false
    var saving by mutableStateOf(false)
        private set
    val shown get() = chats || history
    val choice get() = if (chats) "View as Messages" else "View as Chats"

    suspend fun restore() {
        val saved = session.read(session.store::showToast) { session.api.savedView(session.owner) as Boolean } ?: return
        if (!touched) chats = saved
        if (!saving && !persisted) preferred = saved
    }

    fun messages() {
        touched = true
        history = false
        chats = false
        source = null
    }

    /** Title switches this visit. Only the menu changes the preference for the next visit. */
    fun menuLabel(value: Boolean): String {
        val label = session.store.t(if (value) "View as Chats" else "View as Messages")
        return if (value == preferred) "✓ $label" else label
    }

    private var persisted = false

    fun display(newValue: Boolean, persist: Boolean = true) {
        if (saving || !session.current()) return
        touched = true
        if (!persist) {
            messages()
            chats = newValue
            return
        }
        saving = true
        scope.launch {
            try {
                val actual = session.read(session.store::showToast) {
                    session.api.savedView(session.owner, newValue) as Boolean
                } ?: return@launch
                messages()
                persisted = true
                preferred = actual
                chats = actual
            } finally { saving = false }
        }
    }

    fun browse(item: TGSavedOrigin?) {
        touched = true
        source = item
        history = true
    }

    fun back() {
        history = false
        source = null
    }
}

@Composable
internal fun rememberSavedNavigation(store: TGStore, enabled: Boolean, focus: Long?, focusRevision: Int): TGSavedNavigation? {
    if (!enabled) return null
    val session = rememberSavedSession(store) ?: return null
    val scope = rememberCoroutineScope()
    val navigation = remember(session) { TGSavedNavigation(session, scope) }
    LaunchedEffect(navigation) { navigation.restore() }
    // A profile result, a notification or a deep link always lands on the actual message.
    LaunchedEffect(navigation, focusRevision) { if (focus != null) navigation.messages() }
    BackHandler(enabled = !LocalTGChatCovered.current && navigation.history) { navigation.back() }
    return navigation
}
