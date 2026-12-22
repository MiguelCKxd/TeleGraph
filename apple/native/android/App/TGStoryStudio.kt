package org.tgas.nativeui

import android.content.Context
import androidx.compose.runtime.*
import kotlinx.coroutines.*
import org.json.JSONArray
import org.json.JSONObject
import java.io.File

/** The sole unpublished draft held by this account/window. No live token or stream key is saved. */
internal class TGStoryDraft {
    var media by mutableStateOf<TGStorySource?>(null)
    var plan = TGStoryPlan()
    var published = 0

    fun clear() {
        media?.file?.delete()
        media = null
        plan = TGStoryPlan()
        published = 0
    }
}

internal class TGStoryStudio(val store: TGStore, val stories: TGStories, val owner: String, val scope: CoroutineScope,
                             val modern: Boolean, val close: () -> Unit) {
    val draft = store.tabModel("story_draft") { TGStoryDraft() }
    val t = store::t
    val revision = store.state.value.revision
    val client = store.client.forAccount(owner)
    private var released = false
    var media by mutableStateOf<TGStorySource?>(null)
    var plan by mutableStateOf(TGStoryPlan())
    var policy by mutableStateOf<TGStoryPolicy?>(null)
    var loadFailed by mutableStateOf(false)
    var retry by mutableIntStateOf(0)
    var published by mutableIntStateOf(0)
    var busy by mutableStateOf(false)
    var error by mutableStateOf("")
    var modal by mutableStateOf("")
    var stream by mutableStateOf(false)
    var external by mutableStateOf(false)
    var streamToken by mutableStateOf("")
    var groupToken by mutableStateOf("")
    var streamKey by mutableStateOf<JSONObject?>(null)
    var streamStatus by mutableStateOf<JSONObject?>(null)
    var selectedComment by mutableLongStateOf(0L)
    var layout by mutableIntStateOf(1)
    val cells = mutableStateListOf<File>()
    val active get() = streamToken.isNotBlank()

    fun current() = !released && store.state.value.let { it.account == owner && it.revision == revision &&
        !it.locked && it.stage == TGStage.READY && !it.verifying && "stories" !in it.featuresOff }

    fun run(work: suspend () -> Unit) {
        if (busy || !current()) return
        busy = true
        error = ""
        scope.launch {
            try { work() }
            catch (e: CancellationException) { throw e }
            catch (e: Exception) { if (current()) error = tgFailure(store, e) }
            catch (_: OutOfMemoryError) { if (current()) error = t("Image is too large") }
            finally { busy = false }
        }
    }

    suspend fun load(peer: Long) {
        loadFailed = false
        policy = null
        try {
            val value = client.api.storyOptions(owner, peer) as JSONObject
            if (current() && peer == plan.peer) {
                val fresh = TGStoryPolicy(peer, value)
                if (plan.period !in fresh.periods) plan = plan.copy(period = fresh.periods.first())
                policy = fresh
                if (stream) resumeRelay(fresh)
            }
        } catch (e: CancellationException) { throw e }
        catch (_: Exception) { if (current() && peer == plan.peer) loadFailed = true }
    }

    /** Enter the broadcast controls only from the Live tab. Loading a camera or a
     * photo preview never polls a stream, reveals its key, or starts a new one. */
    fun openLive() {
        if (busy || !current() || active || media != null || cells.isNotEmpty()) return
        stream = true
        policy?.let(::resumeRelay)
    }

    private fun resumeRelay(options: TGStoryPolicy) {
        if (!stream || active || !current()) return
        val token = options.activeRelay ?: return
        external = true
        streamKey = null
        streamStatus = null
        modal = ""
        groupToken = ""
        streamToken = token
    }

    fun clearCells() {
        cells.forEach { it.delete() }
        cells.clear()
    }

    suspend fun receive(context: Context, source: TGStorySource) {
        var incoming: TGStorySource? = source
        try {
            if (!current()) return
            if (layout > 1) {
                require(!source.video)
                if (cells.size < layout - 1) {
                    cells.add(source.file)
                    incoming = null
                    return
                }
                val collage = cells.toList() + source.file
                val output = withContext(NonCancellable + Dispatchers.IO) {
                    tgStoryEncode(context, collage, if (layout <= 3) 1 else 2)
                }
                source.file.delete()
                incoming = TGStorySource(output)
                clearCells()
                layout = 1
            }
            if (!current()) return
            media?.file?.delete()
            media = incoming
            incoming = null
            published = 0
        } finally { incoming?.file?.delete() }
    }

    fun saveDraft() {
        draft.clear()
        draft.media = media
        draft.plan = plan
        draft.published = published
        media = null
        close()
    }

    fun resumeDraft() {
        if (draft.media?.file?.isFile == true) {
            media = draft.media
            plan = draft.plan
            published = draft.published
            draft.media = null
            clearCells()
            layout = 1
        } else error = t("El archivo ya no está disponible.")
        draft.clear()
    }

    fun back() {
        if (busy) return
        when {
            modal.isNotEmpty() -> modal = ""
            active && external -> close() // The encoder stays connected. Stop is a separate, confirmed action.
            active -> modal = "stop"
            stream -> { stream = false; external = false; streamKey = null }
            media != null -> modal = "discard"
            cells.isNotEmpty() -> cells.removeAt(cells.lastIndex).delete()
            else -> close()
        }
    }

    fun release() {
        released = true
        clearCells()
        media?.file?.delete()
        media = null
        streamKey = null
        streamStatus = null
        // Release in-app camera/mic when the window is removed. External encoders own their streams.
        if (active && !external) stopAbandoned(streamToken)
    }

    fun send(context: Context) = run {
        val source = media ?: return@run
        val review = plan
        val parts = source.pieces
        val currentPolicy = TGStoryPolicy(review.peer, client.api.storyOptions(owner, review.peer) as JSONObject)
        if (!current()) return@run
        policy = currentPolicy
        if (!currentPolicy.accepts(parts.size - published)) {
            error = currentPolicy.record.optString("error").ifBlank { t("Story limit reached.") }
            return@run
        }
        check(review.validAudience && review.period in currentPolicy.periods)
        for (index in published until parts.size) {
            val range = parts[index]
            val local = if (source.video) tgStoryVideoPart(context, source, range, review.muted) else source.file
            var staged: String? = null
            try {
                if (!current()) return@run
                val name = if (source.video) "story.mp4" else if (local.extension == "png") "story.png" else "story.jpg"
                val key = withContext(NonCancellable) {
                    (client.upload(local, name) as? JSONObject)?.optJSONObject("result")?.optString("key")
                        ?.takeIf { it.isNotBlank() } ?: throw IllegalStateException()
                }
                staged = key
                if (!current()) return@run
                val ok = stories.publish(key, review.caption, review.audienceKey, review.media(range, source.video),
                    last = index == parts.lastIndex)
                if (!ok) {
                    error = store.state.value.toast ?: t("Story unavailable.")
                    return@run
                }
                staged = null
                published = index + 1
            } finally {
                if (local != source.file) local.delete()
                staged?.let { key -> store.launch { runCatching { client.api.discardFiles(JSONArray(listOf(key))) } } }
            }
        }
        close()
    }

    private fun stopAbandoned(token: String) {
        store.launch { runCatching { client.api.storyLive(owner, "stop", token = token) } }
    }

    fun live(action: String, id: Long? = null) = run {
        val token = streamToken
        val options = when (action) {
            "start" -> plan.stream(external)
            "settings" -> JSONObject().put("messages_enabled", plan.comments).put("stars", if (plan.comments) plan.stars else 0)
            "rtmp", "reset_rtmp" -> JSONObject().put("peer", plan.peer)
            "delete_comment" -> JSONObject().put("id", id)
            else -> JSONObject()
        }
        if (action == "start" && (active || policy?.activeRelay != null || !plan.validAudience)) return@run
        val result = withContext(NonCancellable) {
            client.api.storyLive(owner, action, options, token.takeIf { it.isNotBlank() } ?: Unset)
        }
        if (!current()) {
            if (action == "start" && !external) (result as? JSONObject)?.optString("token")?.takeIf { it.isNotBlank() }?.let(::stopAbandoned)
            return@run
        }
        when (action) {
            "rtmp", "reset_rtmp" -> streamKey = result as JSONObject
            "start" -> {
                val value = result as JSONObject
                streamToken = value.getString("token")
                streamKey = null
                value.optJSONObject("group")?.let {
                    groupToken = it.optString("token")
                    store.calls.receiveGroup(it)
                    store.calls.minimise(true)
                }
            }
            "stop" -> {
                check(result == true)
                streamToken = ""
                close()
            }
            "delete_comment", "settings" -> {
                check(result == true)
                store.showToast(t("Saved."))
            }
        }
    }

    suspend fun status(token: String) {
        while (current() && token == streamToken && token.isNotEmpty()) {
            try {
                val result = client.api.storyLive(owner, "status", token = token) as? JSONObject
                if (current() && token == streamToken && result != null) {
                    // Hydrate the controls once. Later refreshes must not overwrite edits while typing.
                    if (streamStatus == null && external) plan = plan.copy(
                        comments = result.optBoolean("messages_enabled", plan.comments),
                        stars = result.optInt("stars", plan.stars).coerceIn(0, 1_000_000))
                    streamStatus = result
                }
            } catch (e: CancellationException) { throw e }
            catch (e: Exception) {
                if (current() && token == streamToken) {
                    val message = tgFailure(store, e)
                    if (message == t("Stream ended.") || message == "Stream ended.") {
                        streamToken = ""
                        store.showToast(t("Stream ended."))
                        close()
                        return
                    }
                    if (error.isBlank()) error = message
                }
                delay(8000)
            }
            delay(4000)
        }
    }
}
