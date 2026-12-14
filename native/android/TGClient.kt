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
}

/** One event from GET /events. [account] is the active account when emitted; null while locked. */
data class TGEvent(val type: String, val data: Any?, val account: String?)

/** The connection to the core's local server: 127.0.0.1, a random port and a per-launch token. */
class TGClient(private val port: Int, private val token: String, val windowAccount: String? = null) {
    val base = "http://127.0.0.1:$port"
    val api = TGApi(this)

    /** Bind requests and retries to the account that opened a screen. A window already bound keeps its owner. */
    fun forAccount(account: String): TGClient = if (windowAccount == null) TGClient(port, token, account) else this

    private fun open(path: String, method: String = "GET"): HttpURLConnection =
        (URI(base + path).toURL().openConnection() as HttpURLConnection).apply {
            requestMethod = method
            connectTimeout = 5_000
            readTimeout = 180_000  // the core bounds its own waits
            useCaches = false
            setRequestProperty("X-TG-Token", token)
            windowAccount?.let { setRequestProperty("X-TG-Window-Account", it) }
        }

    /** POST /api/<method>. Retries while the local server comes back, like the web interface did. */
    suspend fun call(method: String, params: Map<String, Any?>): Any? = request(method, params,
        retry = method != "sticker_create" && method != "mini_app_open" && method != "mini_app_session" &&
            method != "ai_write" && method != "ai_tone" && method != "news_update" && method != "news_action")

    /** Opening a task and sending a message must not be replayed after an ambiguous response. */
    suspend fun callOnce(method: String, params: Map<String, Any?>): Any? = request(method, params, retry = false)

    private suspend fun request(method: String, params: Map<String, Any?>, retry: Boolean): Any? = withContext(Dispatchers.IO) {
        val body = JSONObject().apply { params.forEach { (key, value) -> put(key, wrap(value)) } }
            .toString().toByteArray(Charsets.UTF_8)
        var attempt = 0
        while (true) {
            val connection = try {
                open("/api/$method", "POST").apply {
                    doOutput = true
                    setRequestProperty("Content-Type", "application/json")
                    setFixedLengthStreamingMode(body.size)
                    outputStream.use { it.write(body) }
                }
            } catch (error: IOException) {
                if (!retry || attempt >= 6) throw TGClientError.Reconnecting()
                attempt += 1
                delay(400L * attempt)
                continue
            }
            try {
                val status = connection.responseCode
                if (status != 200) throw TGClientError.Refused(status)
                val answer = JSONObject(connection.inputStream.bufferedReader(Charsets.UTF_8).use(BufferedReader::readText))
                if (!answer.optBoolean("ok")) throw TGClientError.Core(answer.optString("error", "Error"))
                return@withContext answer.opt("result").takeUnless { it == JSONObject.NULL }
            } catch (error: TGClientError) {
                throw error
            } catch (error: IOException) {
                if (!retry || attempt >= 6) throw TGClientError.Reconnecting()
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
        val items = query.toSortedMap().map { (key, value) -> "${encode(key)}=${encode(value)}" } +
            listOf("t=${encode(token)}") + listOfNotNull(windowAccount?.let { "window_account=${encode(it)}" })
        return "$base$path?${items.joinToString("&")}"
    }

    /** POST /upload: a file chosen in the interface, staged for sending. Returns the core's answer. */
    suspend fun upload(file: File, name: String): Any? = withContext(Dispatchers.IO) {
        val connection = open("/upload?name=${encode(name)}", "POST").apply {
            doOutput = true
            setFixedLengthStreamingMode(file.length())
            file.inputStream().use { input -> outputStream.use { input.copyTo(it) } }
        }
        try {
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
    fun events(): Flow<TGEvent> = callbackFlow {
        val job = launch {
            var first = true
            var lastRetry: Long? = null
            while (isActive) {
                try {
                    val connection = open("/events").apply { readTimeout = 0 }
                    try {
                        if (connection.responseCode != 200) throw TGClientError.Reconnecting()
                        if (!first) send(TGEvent("reconnected", null, null))
                        first = false
                        connection.inputStream.bufferedReader(Charsets.UTF_8).useLines { lines ->
                            for (line in lines) {
                                if (!isActive) break
                                if (!line.startsWith("data: ")) continue
                                val event = runCatching { JSONObject(line.substring(6)) }.getOrNull() ?: continue
                                // A busy UI can fill the flow. Backpressure keeps even the final lock or stage event.
                                send(TGEvent(event.optString("type"),
                                    event.opt("data").takeUnless { it == JSONObject.NULL },
                                    event.optString("account").takeUnless { event.isNull("account") }))
                            }
                        }
                    } finally {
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
        awaitClose { job.cancel() }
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
