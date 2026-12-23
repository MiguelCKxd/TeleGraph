// 4.0: the Compose interface's client of the Python core's local server (see tools/api_schema.py).
// The typed calls are generated in generated/TGApi.kt; this file holds the transport.
// JSON values travel as org.json types (JSONObject, JSONArray, String, Number, Boolean, JSONObject.NULL),
// which Android ships with, so the client needs no extra library besides kotlinx.coroutines.
package org.tgas.nativeui

import java.io.BufferedReader
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URI
import java.net.URLEncoder
import java.util.concurrent.atomic.AtomicReference
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener

// A lost HTTP reply does not roll back a queued message, system action or incremental move.
// Never replay these automatically. Keep reconnect retries for reads and idempotent writes.
private val singleAttempt = setOf(
    "react", "call_action", "group_call_action", "bot_button", "secret_start",
    "open", "close", "forum_open", "delete_chat", "sticker_create",
    "send", "send_files", "window_send", "send_voice", "send_video_note", "send_sticker",
    "send_article", "send_checklist", "send_contact", "send_poll", "share_contacts",
    "forward", "forward_many", "story_reply", "story_share",
    "note_reminder", "date_reminder", "scheduled_action", "save_to_saved", "reply_to_notice",
    "download_open", "download_history_locate", "move_pin", "folder_pin", "report_peer",
)

/** A parameter left out of a call: the core then uses its own default. */
object Unset

/** Keyword arguments for a call, without the ones left at [Unset]. */
fun params(vararg pairs: Pair<String, Any?>): Map<String, Any?> =
    pairs.filter { it.second !== Unset }.toMap()

sealed class TGClientError(message: String?) : IOException(message) {
    /** The core answered {"ok": false, "error": ...}: the text is already translated. */
    class Core(message: String) : TGClientError(message)
    /** The local server refused the token (403) or does not know the method (404). */
    class Refused(val status: Int) : TGClientError("HTTP $status")
    /** The local server is restarting (the app came back from the background). */
    class Reconnecting : TGClientError(null)
    /** 5.1: the local server moved to another port while the request was on its way. It used to be a
     *  CancellationException thrown into coroutines that were not cancelled, so callers rethrew it and their
     *  «busy»/«refreshing» flags never reset; as an ordinary failure their own handling runs. */
    class ServerChanged : TGClientError("Local server changed")
}

/** One event from GET /events. [account] is the active account when emitted; null while locked. */
data class TGEvent(val type: String, val data: Any?, val account: String?)

/** The connection to the core's local server: 127.0.0.1, a random port and a per-launch token. */
class TGClient private constructor(private val server: AtomicReference<Endpoint>, val windowAccount: String?) {
    constructor(port: Int, token: String, windowAccount: String? = null) :
        this(AtomicReference(Endpoint(port, token)), windowAccount)

    // Account-bound clients can outlive a server restart. Publish the port and token together.
    private class Endpoint(val port: Int, val token: String, @Volatile var previousOwner: String? = null) {
        val base = "http://127.0.0.1:$port"
        val key = Any()
    }

    val base get() = server.get().base
    internal val connectionKey: Any get() = server.get().key
    internal val awaitingOwner: Boolean get() = server.get().previousOwner != null

    internal fun move(port: Int, token: String, previousOwner: String?): Boolean {
        val current = server.get()
        if (current.port == port && current.token == token) return false
        server.set(Endpoint(port, token, previousOwner))
        return true
    }

    internal fun confirmed() { server.get().previousOwner = null }

    val api = TGApi(this)

    /** Bind requests and retries to the account that opened a screen. A window already bound keeps its owner. */
    fun forAccount(account: String): TGClient = if (windowAccount == null) TGClient(server, account) else this

    private fun Endpoint.checkCurrent() {
        if (this !== server.get()) throw TGClientError.ServerChanged()
    }

    // Bind even a queued request to its original server. Check again on the caller's dispatcher,
    // since the application can resume after the response was read but before it is consumed.
    private suspend fun <T> onServer(work: suspend Endpoint.(String?) -> T): T {
        val endpoint = server.get()
        // Until state confirms the owner, the server must reject actions from a previous account.
        val owner = windowAccount ?: endpoint.previousOwner
        // 5.1: checked again after the answer only when it arrived; a real cancellation (or the request's own
        // error) is no longer replaced by the server check of a finally block.
        val result = withContext(Dispatchers.IO) {
            endpoint.checkCurrent()
            endpoint.work(owner)
        }
        endpoint.checkCurrent()
        return result
    }

    private fun Endpoint.open(path: String, method: String = "GET", owner: String? = windowAccount): HttpURLConnection =
        (URI(base + path).toURL().openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = 5_000
            readTimeout = 180_000  // the core bounds its own waits
            useCaches = false
            setRequestProperty("X-TG-Token", token)
            owner?.let { setRequestProperty("X-TG-Window-Account", it) }
        }

    /** POST /api/<method>. Retries while the local server comes back, like the web interface did. */
    suspend fun call(method: String, params: Map<String, Any?>): Any? = request(method, params,
        retry = method != "story_live" && method != "publish_story" && method != "folder_bulk" && method != "reorder_folders" && method != "call_link" && method != "call_history_delete" && method != "typing" &&
            method != "sticker_create" && method != "mini_app_open" && method != "mini_app_session" &&
            method != "ai_write" && method != "ai_tone" && method != "news_update" && method != "news_action" &&
            // A lost reply can follow an upload, a cursor advance or an accepted profile change.
            method != "tone_change" && method != "poll_votes" && method != "business_hours" && method != "business_location")

    /** Opening a task and sending a message must not be replayed after an ambiguous response. */
    suspend fun callOnce(method: String, params: Map<String, Any?>): Any? = request(method, params, retry = false)

    private suspend fun request(method: String, params: Map<String, Any?>, retry: Boolean): Any? = onServer { owner ->
        val body = JSONObject().apply { params.forEach { (key, value) -> put(key, wrap(value)) } }
            .toString().toByteArray(Charsets.UTF_8)
        // An accepted send already has its own outbox key. A second POST creates
        // another entry even when the first reply was lost only on loopback.
        val replayable = retry && method !in singleAttempt
        var attempt = 0
        while (true) {
            checkCurrent()
            var opened: HttpURLConnection? = null
            var writing = false
            val connection = try {
                open("/api/$method", "POST", if (method == "state") windowAccount else owner).also { opened = it }.apply {
                    if (method == "state" && previousOwner != null) readTimeout = 5_000
                    doOutput = true
                    setRequestProperty("Content-Type", "application/json")
                    setFixedLengthStreamingMode(body.size)
                    outputStream.use { stream ->
                        writing = true
                        stream.write(body)
                    }
                }
            } catch (error: IOException) {
                // 5.1: a request that failed while being sent kept its connection open until collected.
                opened?.disconnect()
                if (!retry || (writing && !replayable) || attempt >= 6) throw TGClientError.Reconnecting()
                attempt += 1
                delay(400L * attempt)
                continue
            }
            try {
                val status = connection.responseCode
                if (status != 200) throw TGClientError.Refused(status)
                val answer = JSONObject(connection.inputStream.bufferedReader(Charsets.UTF_8).use(BufferedReader::readText))
                if (!answer.optBoolean("ok")) throw TGClientError.Core(answer.optString("error", "Error"))
                return@onServer answer.opt("result").takeUnless { it == JSONObject.NULL }
            } catch (error: TGClientError) {
                throw error
            } catch (error: IOException) {
                if (!replayable || attempt >= 6) throw TGClientError.Reconnecting()
                attempt += 1
                delay(400L * attempt)
            } finally {
                connection.disconnect()
            }
        }
        @Suppress("UNREACHABLE_CODE")
        null
    }

    /** The URL of a GET resource (/media, /avatar...), with the token in the query as the web interface sends it. */
    fun resource(path: String, query: Map<String, String>): String {
        val endpoint = server.get()
        val owner = windowAccount ?: endpoint.previousOwner
        val items = query.toSortedMap().map { (key, value) -> "${encode(key)}=${encode(value)}" } +
            listOf("t=${encode(endpoint.token)}") + listOfNotNull(owner?.let { "window_account=${encode(it)}" })
        return "${endpoint.base}$path?${items.joinToString("&")}"
    }

    /** POST /upload: a file chosen in the interface, staged for sending. Returns the core's answer. */
    suspend fun upload(file: File, name: String): Any? = onServer { owner ->
        val connection = open("/upload?name=${encode(name)}", "POST", owner)
        // 5.1: also released when sending the file fails (the server restarting, a file that went away).
        try {
            connection.doOutput = true
            connection.setFixedLengthStreamingMode(file.length())
            file.inputStream().use { input -> connection.outputStream.use { input.copyTo(it) } }
            val status = connection.responseCode
            if (status != 200) throw TGClientError.Refused(status)
            JSONTokener(connection.inputStream.bufferedReader(Charsets.UTF_8).use(BufferedReader::readText)).nextValue()
        } finally {
            connection.disconnect()
        }
    }

    /**
     * GET /events as an endless flow. It reconnects by itself; after each reconnection the flow
     * emits a synthetic "reconnected" event so screens resynchronize (as app.js does).
     */
    fun events(reconnecting: Boolean = false): Flow<TGEvent> = callbackFlow {
        val endpoint = server.get()
        val active = AtomicReference<HttpURLConnection?>()
        val job = launch {
            var first = !reconnecting
            var lastRetry: Long? = null
            while (isActive && endpoint === server.get()) {
                try {
                    // The server pings every 15 s. Bound the read even on platforms where
                    // disconnect cannot interrupt a blocked socket immediately.
                    val connection = endpoint.open("/events").apply { readTimeout = 45_000 }
                    active.set(connection)
                    try {
                        if (!isActive) break
                        if (connection.responseCode != 200) throw TGClientError.Reconnecting()
                        if (!first) send(TGEvent("reconnected", null, null))
                        first = false
                        connection.inputStream.bufferedReader(Charsets.UTF_8).useLines { lines ->
                            for (line in lines) {
                                if (!isActive || endpoint !== server.get()) break
                                if (!line.startsWith("data: ")) continue
                                val event = runCatching { JSONObject(line.substring(6)) }.getOrNull() ?: continue
                                // A busy UI can fill the flow. Backpressure keeps even the final lock or stage event.
                                send(TGEvent(event.optString("type"),
                                    event.opt("data").takeUnless { it == JSONObject.NULL },
                                    event.optString("account").takeUnless { event.isNull("account") }))
                            }
                        }
                    } finally {
                        active.compareAndSet(connection, null)
                        connection.disconnect()
                    }
                } catch (error: IOException) {
                }
                // On resume, replace a lost stream immediately. If the server stays down or closes
                // repeatedly, keep its one-second retry interval between consecutive attempts.
                val elapsed = lastRetry?.let { (System.nanoTime() - it) / 1_000_000L }
                if (elapsed != null) delay(1_000L - elapsed)
                else if (first) delay(1_000L)
                lastRetry = System.nanoTime()
            }
        }
        awaitClose {
            job.cancel()
            active.getAndSet(null)?.disconnect()
        }
    }.flowOn(Dispatchers.IO)

    private fun encode(text: String) = URLEncoder.encode(text, "UTF-8").replace("+", "%20")

    private fun wrap(value: Any?): Any? = when (value) {
        null -> JSONObject.NULL
        is Map<*, *> -> JSONObject().apply { value.forEach { (key, item) -> put(key.toString(), wrap(item)) } }
        is Iterable<*> -> JSONArray().apply { value.forEach { put(wrap(it)) } }
        is Array<*> -> JSONArray().apply { value.forEach { put(wrap(it)) } }
        else -> value
    }
}
