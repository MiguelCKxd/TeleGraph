// 4.0 phase 3o: «Dispositivos» of «Ajustes › Cuenta» (app.js devicesView, approveScanned, scanLogin and
// scanLoginPhoto): this device and the account's other Telegram sessions, what each accepts, ending one or all
// of them, how long an idle session lasts and signing another device in with a login QR code (the camera or a
// photo). No Compose here: the JVM test runs it; TGDevicesViews.kt draws it. As native/ios/App/TGDevices.swift.
package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import org.json.JSONArray
import org.json.JSONObject

/** A Telegram session of the account (devices.py session_info). */
data class TGSession(
    val id: String,
    val current: Boolean,
    val device: String,
    val app: String,
    val details: String,
    val active: Double?,
    val created: Double?,
    val calls: Boolean,
    val secretChats: Boolean,
) {
    /** What its card is headed with. */
    val name: String get() = device.ifEmpty { app }

    companion object {
        fun from(item: JSONObject): TGSession {
            fun text(key: String) = if (item.isNull(key)) "" else item.optString(key)
            fun stamp(key: String) = (item.opt(key) as? Number)?.toDouble()
            val app = text("app")
            val system = listOf(text("platform"), text("system")).filter { it.isNotEmpty() }.joinToString(" ")
            return TGSession(
                id = when (val hash = item.opt("hash")) {
                    is Number -> hash.toLong().toString()
                    is String -> hash
                    else -> ""
                },
                current = item.optBoolean("current"),
                device = text("device"),
                app = app,
                details = listOf(app, system, text("place"), text("ip")).filter { it.isNotEmpty() }.joinToString(" · "),
                active = stamp("active"),
                created = stamp("created"),
                calls = item.optBoolean("calls"),
                secretChats = item.optBoolean("secret_chats"),
            )
        }
    }
}

/** How long an idle session lasts, in days (devices_ttl). */
private val SESSION_DAYS = listOf(7, 30, 90, 183, 365)

/** «Dispositivos»: the sessions, the question before ending one and the scanner's answers. */
class TGDevices(private val store: TGStore) {
    data class State(
        /** null while the core answers. */
        val sessions: List<TGSession>? = null,
        val ttl: Int = 0,
        /** A question before something that cannot be undone, or before signing a device in. */
        val question: TGSettingsSheet.Confirm? = null,
        /** The system's photo picker is up. */
        val picking: Boolean = false,
        /** 5.1: why the list could not be read, while there is none (the screen offers to try again). */
        val failed: String? = null,
    ) {
        val mine: List<TGSession> get() = sessions?.filter { it.current }.orEmpty()
        val others: List<TGSession> get() = sessions?.filter { !it.current }.orEmpty()
    }

    private val mutable = MutableStateFlow(State())
    val state: StateFlow<State> = mutable.asStateFlow()
    private val api get() = store.client.api
    private val account = store.state.value.account
    private val t: (String) -> String = store::t

    private fun current(): Boolean = store.state.value.let { it.account == account && !it.locked }

    private suspend fun <T> call(work: suspend () -> T): Result<T>? {
        if (!current()) return null
        return try {
            val result = work()
            if (current()) Result.success(result) else null
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current()) {
                store.showToast(tgFailure(store, error))
                store.play(TGHaptic.ERROR)
            }
            null
        }
    }

    suspend fun load() {
        // 5.1: before, a first read that failed left «Cargando...» turning for good; now it says so and can be tried again.
        if (mutable.value.sessions == null) {
            if (!current()) return
            mutable.update { it.copy(failed = null) }
            val data = try {
                api.devices() as? JSONObject
            } catch (error: Exception) {
                if (error is CancellationException) throw error
                if (current() && mutable.value.sessions == null) mutable.update { it.copy(failed = tgFailure(store, error)) }
                return
            }
            if (!current()) return
            val list = data?.optJSONArray("sessions")
            if (data == null || list == null) {
                if (mutable.value.sessions == null) mutable.update { it.copy(failed = store.t("Error")) }
                return
            }
            return adopt(data, list)
        }
        val data = call { api.devices() as? JSONObject }?.getOrNull() ?: return
        val list = data.optJSONArray("sessions") ?: return
        adopt(data, list)
    }

    private fun adopt(data: JSONObject, list: JSONArray) = mutable.update {
        it.copy(sessions = (0 until list.length()).mapNotNull { index -> list.optJSONObject(index)?.let(TGSession::from) },
            ttl = data.optInt("ttl_days"), failed = null)
    }

    /** «Last active» and «Signed in», as the system writes a date and time in the app's language. */
    fun whenText(stamp: Double?): String {
        if (stamp == null || stamp <= 0) return "—"
        val format = java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.SHORT, java.text.DateFormat.SHORT,
            tgLocale(store.state.value.language))
        return format.format(java.util.Date((stamp * 1000).toLong()))
    }

    fun times(session: TGSession): String =
        t("Last active: {time}").replace("{time}", whenText(session.active)) + " · " +
            t("Signed in: {time}").replace("{time}", whenText(session.created))

    fun daysLabel(days: Int): String = t("{days} days").replace("{days}", days.toString())

    val dayChoices: List<Int>
        get() = mutable.value.ttl.let { ttl -> if (ttl in SESSION_DAYS || ttl == 0) SESSION_DAYS else (SESSION_DAYS + ttl).sorted() }

    /** «Accept calls» or «Accept secret chats»: shown at once, put back if Telegram says no. */
    suspend fun flag(session: TGSession, calls: Boolean? = null, secretChats: Boolean? = null) {
        call { api.deviceFlags(hash = session.id, calls = calls ?: Unset, secretChats = secretChats ?: Unset) } ?: return
        mutable.update { state ->
            state.copy(sessions = state.sessions?.map { item ->
                if (item.id != session.id) item
                else item.copy(calls = calls ?: item.calls, secretChats = secretChats ?: item.secretChats)
            })
        }
    }

    fun end(session: TGSession) = ask(session.name + " — " + t("Sign this device out of Telegram?"), danger = true) {
        call { api.deviceEnd(hash = session.id) } ?: return@ask
        store.showToast(t("Session ended."))
        load()
    }

    fun endOthers() = ask(t("Sign out every other device? Only this one stays signed in."), danger = true) {
        call { api.devicesEndOthers() } ?: return@ask
        store.showToast(t("Session ended."))
        load()
    }

    private fun ask(text: String, danger: Boolean, action: suspend () -> Unit) =
        mutable.update { it.copy(question = TGSettingsSheet.Confirm(text, danger, action)) }

    fun answered() = mutable.update { it.copy(question = null) }

    suspend fun setTtl(days: Int) {
        if (days == mutable.value.ttl) return
        call { api.devicesTtl(days = days) } ?: return
        mutable.update { it.copy(ttl = days) }
    }

    /** «Scan QR code»: the system's scanner (the core raises it), then the question. */
    suspend fun scan() {
        val result = call { api.scanQr() as? JSONObject }?.getOrNull() ?: return
        tgApproveScanned(store, result, { text, action -> ask(text, danger = false, action) }) { load() }
    }

    /** «From a photo»: one picture from the system's picker, staged by the core and read there. */
    suspend fun photo() {
        mutable.update { it.copy(picking = true) }
        val keys = try {
            call { TGAttachment.list(api.pickFiles(kind = "gallery")).map { it.key } }?.getOrNull()
        } finally {
            mutable.update { it.copy(picking = false) }
        }
        val key = keys?.firstOrNull() ?: return
        val extra = keys.drop(1)
        if (extra.isNotEmpty()) runCatching { api.discardFiles(keys = JSONArray(extra)) }
        if (!current()) {
            runCatching { api.discardFiles(keys = JSONArray(listOf(key))) }
            return
        }
        val result = call { api.scanQrPhoto(key = key) as? JSONObject }?.getOrNull() ?: return
        if (result.isNull("text") || result.optString("text").isEmpty()) {
            store.showToast(t("No QR code found in this photo."))
            store.play(TGHaptic.ERROR)
            return
        }
        tgApproveScanned(store, result, { text, action -> ask(text, danger = false, action) }) { load() }
    }
}
