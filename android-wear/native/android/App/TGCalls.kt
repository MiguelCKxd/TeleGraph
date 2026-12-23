// 4.0 phase 3s: «Llamadas», as app.js: the call history (callsView), the call on now and its controls
// (drawNativeCall), a group's or channel's voice chat (groupCallSheet, drawGroupCall) with its participants, and a
// conference invitation (conferenceInvitation). The core keeps the call itself (the system's audio and its call
// service stay as they were); this follows its snapshots (`native_call`, `group_call` events) and asks for its
// pictures while there is video. No Compose here: the JVM test runs it; TGCallsViews.kt draws it in both designs.
// As native/ios/App/TGCalls.swift.
package org.tgas.nativeui

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

private fun JSONObject.callText(key: String): String = if (isNull(key)) "" else optString(key)
private fun JSONObject.callLong(key: String): Long? = (opt(key) as? Number)?.toLong()

/** A call that is on: a private one (`native_call`) or a group's (`group_call`), as app.js keeps them. */
data class TGCall(
    val token: String,
    val state: String,
    val peer: Long,
    val name: String = "",
    val video: Boolean = false,
    val remoteVideo: Boolean = false,
    val screen: Boolean = false,
    val muted: Boolean = false,
    val emojis: String = "",
    val canPip: Boolean = false,
    val canShareScreen: Boolean = false,
    /** A group call's own: a conference, whether you may manage it, and whether you only watch it. */
    val conference: Boolean = false,
    val canManage: Boolean = false,
    val viewOnly: Boolean = false,
) {
    val active: Boolean get() = state == "active"

    companion object {
        /** app.js CALL_STATUS: what the state says. */
        val STATUSES = mapOf("incoming" to "Incoming call", "preparing" to "Calling…", "ringing" to "Ringing…",
            "connecting" to "Connecting…", "active" to "Connected")

        /** A call that is on; null for none (no token, idle or over), as receiveCall. */
        fun from(value: Any?): TGCall? {
            val item = value as? JSONObject ?: return null
            val token = item.callText("token")
            val state = item.callText("state")
            if (token.isEmpty() || state.isEmpty() || state == "idle" || state == "ended") return null
            return TGCall(
                token = token, state = state, peer = item.callLong("peer") ?: 0L, name = item.callText("name"),
                video = item.optBoolean("video"), remoteVideo = item.optBoolean("remote_video"),
                screen = item.optBoolean("screen"), muted = item.optBoolean("muted"), emojis = item.callText("emojis"),
                canPip = item.optBoolean("can_pip"), canShareScreen = item.optBoolean("can_share_screen"),
                conference = item.optBoolean("conference"), canManage = item.optBoolean("can_manage"),
                viewOnly = item.optBoolean("view_only"),
            )
        }
    }
}

/** Someone in a group call, or invited to it (group_call_details). */
data class TGCallPerson(
    val id: Long,
    val name: String = "",
    val isSelf: Boolean = false,
    val invitation: Boolean = false,
    val raisedHand: Boolean = false,
    val video: Boolean = false,
    val screen: Boolean = false,
    val muted: Boolean = false,
    val canSetVolume: Boolean = false,
    val volume: Int = 100,
) {
    companion object {
        fun from(item: JSONObject?): TGCallPerson? {
            val id = item?.callLong("id") ?: return null
            return TGCallPerson(
                id = id, name = item.callText("name"), isSelf = item.optBoolean("is_self"),
                invitation = item.optBoolean("invitation"), raisedHand = item.optBoolean("raised_hand"),
                video = item.optBoolean("video"), screen = item.optBoolean("screen"), muted = item.optBoolean("muted"),
                canSetVolume = item.optBoolean("can_set_volume"),
                volume = (item.callLong("volume") ?: 100L).toInt().coerceIn(0, 200),
            )
        }
    }
}

/** A group call's participants and settings (group_call_details). */
data class TGGroupCallDetails(val people: List<TGCallPerson> = emptyList(), val title: String = "", val recording: Boolean = false) {
    val joined: Int get() = people.count { !it.invitation }

    companion object {
        fun from(value: JSONObject?): TGGroupCallDetails {
            val items = value?.optJSONArray("items")
            val control = value?.optJSONObject("control")
            return TGGroupCallDetails(
                people = (0 until (items?.length() ?: 0)).mapNotNull { TGCallPerson.from(items?.optJSONObject(it)) },
                title = control?.callText("title") ?: "",
                recording = control?.optBoolean("recording") ?: false,
            )
        }
    }
}

/** Whether a group or channel has a voice chat now, and what you may do there (group_call_info). */
data class TGGroupCallInfo(
    val callId: Long? = null,
    val active: Boolean = false,
    val admin: Boolean = false,
    val subscribed: Boolean = false,
    val rtmp: Boolean = false,
    /** Seconds since 1970 of a scheduled start. */
    val scheduled: Double? = null,
    val title: String = "",
    val participants: Int = 0,
) {
    companion object {
        fun from(value: JSONObject?): TGGroupCallInfo {
            if (value == null) return TGGroupCallInfo()
            return TGGroupCallInfo(
                callId = value.callLong("call_id"), active = value.optBoolean("active"), admin = value.optBoolean("admin"),
                subscribed = value.optBoolean("subscribed"), rtmp = value.optBoolean("rtmp"),
                scheduled = (value.opt("scheduled") as? Number)?.toDouble(), title = value.callText("title"),
                participants = (value.callLong("participants_count") ?: 0L).toInt(),
            )
        }
    }
}

/** A conference invitation: whether it can still be joined (conference_invitation). */
data class TGConferenceInfo(
    val joinable: Boolean = false,
    val state: String = "",
    val title: String = "",
    val count: Int = 0,
    val participants: List<String> = emptyList(),
) {
    companion object {
        fun from(value: JSONObject?): TGConferenceInfo {
            if (value == null) return TGConferenceInfo()
            val names = value.optJSONArray("participants")
            return TGConferenceInfo(
                joinable = value.optBoolean("joinable"), state = value.callText("state"), title = value.callText("title"),
                count = (value.callLong("count") ?: 0L).toInt(),
                participants = (0 until (names?.length() ?: 0)).mapNotNull { names?.opt(it) as? String },
            )
        }
    }
}

/** One call of the history (calls). */
data class TGCallRecord(
    val peer: Long,
    val message: Long,
    val name: String = "",
    val date: Double = 0.0,
    val outgoing: Boolean = false,
    val video: Boolean = false,
    val missed: Boolean = false,
    val conference: Boolean = false,
    val duration: Int? = null,
    val outcome: String = "",
) {
    val id: String get() = "$peer:$message"

    companion object {
        fun from(item: JSONObject?): TGCallRecord? {
            val peer = item?.callLong("peer") ?: return null
            val message = item.callLong("id") ?: return null
            return TGCallRecord(
                peer = peer, message = message, name = item.callText("name"), date = item.optDouble("date", 0.0),
                outgoing = item.optBoolean("outgoing"), video = item.optBoolean("video"), missed = item.optBoolean("missed"),
                conference = item.optBoolean("conference"), duration = item.callLong("duration")?.toInt(),
                outcome = item.callText("outcome_label"),
            )
        }
    }
}

/** A contact to invite into a group call. */
data class TGCallContact(val id: Long, val name: String, val username: String)

/** The sheets of the calls, over any screen. */
sealed class TGCallSheet {
    /** A group's or channel's voice chat: join it, start it, its reminder, end it (groupCallSheet). */
    data class Group(val chat: TGChat, val info: TGGroupCallInfo) : TGCallSheet()
    /** Someone in the call (groupParticipantMenu). */
    data class Person(val person: TGCallPerson) : TGCallSheet()
    /** «Volume (%)» of someone in the call. */
    data class Volume(val person: TGCallPerson) : TGCallSheet()
    /** «Add members»: the contacts to invite. */
    data class Invite(val people: List<TGCallContact>) : TGCallSheet()
    /** A conference invitation (conferenceInvitation). */
    data class Conference(val peer: Long, val message: Long, val info: TGConferenceInfo) : TGCallSheet()
}

/** One camera of a call: its latest JPEG or PNG bytes, replaced in place several times a second.
 *  5.1: the whole call screen collected the frames and recomposed at frame rate; now only the picture that
 *  collects [bytes] does, and [TGCallFrames] changes only when a camera appears, goes or moves. */
class TGCallPicture(bytes: ByteArray) {
    private val latest = MutableStateFlow(bytes)
    val bytes: StateFlow<ByteArray> = latest.asStateFlow()
    internal fun show(value: ByteArray) { latest.value = value }
    /** The last frame the views decoded (a bitmap), so a picture composed again shows it at once. */
    @Volatile var decoded: Any? = null
}

/** The pictures of the calls: the other person's (or the shown participant's), your camera's, and a group call's
 *  cameras in Telegram's order. The views decode them. Kept apart from [TGCalls.State], as they change several
 *  times a second. */
class TGCallFrames(val remote: TGCallPicture? = null, val local: TGCallPicture? = null,
                   val tiles: List<Pair<String, TGCallPicture>> = emptyList())

/** «m:ss» or «h:mm:ss» (app.js clockTime). */
fun tgClockTime(seconds: Int): String {
    val value = seconds.coerceAtLeast(0)
    val (hours, minutes, rest) = Triple(value / 3600, value / 60 % 60, value % 60)
    return if (hours > 0) "%d:%02d:%02d".format(hours, minutes, rest) else "%d:%02d".format(minutes, rest)
}

/** A picture the core sends as base64 (the platform's own decoder needs a newer Android than the app's). */
private val BASE64_VALUES = IntArray(128) { -1 }.also { table ->
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/".forEachIndexed { index, char -> table[char.code] = index }
}

internal fun tgBase64(text: String): ByteArray? {
    // 5.1: a table instead of a search of the alphabet per character (it ran for every frame on the main thread).
    val out = java.io.ByteArrayOutputStream(text.length * 3 / 4)
    var buffer = 0
    var bits = 0
    for (char in text) {
        if (char == '=' || char.isWhitespace()) continue
        val value = BASE64_VALUES.getOrElse(char.code) { -1 }.takeIf { it >= 0 } ?: return null
        buffer = (buffer shl 6) or value
        bits += 6
        if (bits >= 8) {
            bits -= 8
            out.write((buffer shr bits) and 0xFF)
        }
    }
    return out.toByteArray().takeIf { it.isNotEmpty() }
}

/** The calls of the account: the one on now, a group's, their pictures and their sheets. */
class TGCalls(private val store: TGStore) {
    data class State(
        /** Calls can be made from this device (call_state `available`), and group calls (group_call_state). */
        val available: Boolean = false,
        val groupAvailable: Boolean = false,
        val call: TGCall? = null,
        val group: TGCall? = null,
        val details: TGGroupCallDetails? = null,
        /** «Minimize»: the group call goes into a bubble. */
        val minimised: Boolean = false,
        val sheet: TGCallSheet? = null,
        val question: TGSettingsSheet.Confirm? = null,
    )

    private val mutable = MutableStateFlow(State())
    val state: StateFlow<State> = mutable.asStateFlow()
    private val pictures = MutableStateFlow(TGCallFrames())
    val frames: StateFlow<TGCallFrames> = pictures.asStateFlow()
    private val api get() = store.client.api
    private val t: (String) -> String = store::t
    private var owner: String? = null
    private var callFrames: Job? = null
    private var groupFrames: Job? = null
    private var refresher: Job? = null
    /** The private call whose pictures are shown. */
    private var watched: String? = null

    private val account: String? get() = store.state.value.account
    private fun current(account: String?) = store.state.value.let { it.account == account && !it.locked && it.stage == TGStage.READY }

    /** Calls in Settings > Advanced features. */
    val featureOn: Boolean get() = "calls" !in store.state.value.featuresOff
    /** «Calls» in the list's menu (call_history). */
    val historyOn: Boolean get() = "call_history" !in store.state.value.featuresOff

    /** «Call» and «Video call» in a chat's menu: someone else, not a secret chat (chatTools `dial`). */
    fun dials(chat: TGChat): Boolean = state.value.available && featureOn && chat.kind == "user" && !chat.isSelf
    /** «Group call» in a group's or channel's menu (chatTools `community`). */
    fun gathers(chat: TGChat): Boolean =
        state.value.groupAvailable && featureOn && (chat.kind == "group" || chat.kind == "channel")

    // ---- following the account

    /** The stage, the lock or the account changed: what belonged to another goes, and the core is asked again. */
    fun follow() {
        val shell = store.state.value
        val now = if (shell.stage == TGStage.READY && !shell.locked) shell.account else null
        if (now != owner || now == null) clear()
        owner = now
        if (now != null) store.launch { refresh() }
    }

    private var privateRevision = 0L
    private var groupRevision = 0L

    private fun clear() {
        privateRevision++
        groupRevision++
        callFrames?.cancel()
        groupFrames?.cancel()
        refresher?.cancel()
        mutable.value = State()
        pictures.value = TGCallFrames()
        watched = null
    }

    /** refreshCallState: whether calls work here, and the calls on now. */
    suspend fun refresh() {
        val account = account ?: return
        if (!current(account)) return
        val expectedCall = ++privateRevision
        val expectedGroup = ++groupRevision
        val state = quietly { api.callState() as? JSONObject }
        if (!current(account)) return
        if (state != null && expectedCall == privateRevision) {
            mutable.update { it.copy(available = state.optBoolean("available")) }
            receiveCall(state.opt("call"))
        }
        if (expectedGroup != groupRevision) return
        val group = quietly { api.groupCallState() as? JSONObject } ?: return
        if (!current(account) || expectedGroup != groupRevision) return
        mutable.update { it.copy(groupAvailable = group.optBoolean("available")) }
        receiveGroup(group.opt("call"))
    }

    /** The core's events about calls; false for the others. */
    fun receive(event: TGEvent): Boolean {
        val mine = owner != null && !store.state.value.locked && (event.account == null || event.account == owner)
        when (event.type) {
            "native_call" -> if (mine) receiveCall(event.data)
            "group_call" -> if (mine) receiveGroup(event.data)
            else -> return false
        }
        return true
    }

    // ---- a private call

    fun receiveCall(snapshot: Any?) {
        privateRevision++
        val was = mutable.value.call
        val now = TGCall.from(snapshot)
        mutable.update { it.copy(call = now) }
        if (was != null && now == null) (snapshot as? JSONObject)?.callText("error")?.takeIf { it.isNotEmpty() }?.let(store::showToast)
        if (now?.token != was?.token || now?.active != was?.active || now?.video != was?.video || now?.remoteVideo != was?.remoteVideo) {
            watchFrames()
        }
    }

    /** «Call» or «Video call» to someone. */
    suspend fun start(peer: Long, video: Boolean) {
        val account = account
        try {
            val result = api.callAction(action = "start", peer = peer, video = video)
            if (current(account)) receiveCall(result)
        } catch (error: Exception) {
            fail(error, account)
        }
    }

    /** 5.1: the actions still waiting for the core. A second tap on «Accept» or «Hang up» before the first was
     *  answered was sent again and failed with an «Error» toast while the call connected or ended. */
    private val acting = mutableSetOf<String>()

    /** The call's buttons (nativeCallAction): accept, end, mute, camera, screen. */
    suspend fun act(action: String, video: Boolean? = null, value: Boolean? = null) {
        val account = account
        val before = mutable.value.call ?: return
        if (!synchronized(acting) { acting.add(action) }) return
        try {
            val result = api.callAction(action = action, token = before.token, video = video ?: Unset, value = value ?: Unset)
            if (current(account) && mutable.value.call?.token == before.token) receiveCall(result)
        } catch (error: Exception) {
            fail(error, account)
        } finally {
            synchronized(acting) { acting.remove(action) }
        }
    }

    /** «Picture in Picture» (callPipButton): the system's floating window, when there is one. */
    suspend fun pip(group: Boolean) {
        val token = (if (group) mutable.value.group else mutable.value.call)?.token ?: return
        val account = account
        try {
            val opened = api.callPip(token = token, group = group)
            if (current(account) && opened == false) store.showToast(t("Picture in Picture is unavailable."))
        } catch (error: Exception) {
            fail(error, account)
        }
    }

    private fun watchFrames() {
        callFrames?.cancel()
        val now = mutable.value.call
        // 5.1: turning either camera on or off wiped both pictures, so the other person's video went black until
        // its next frame. Only the side that turned off goes; a new or finished call clears both.
        val same = now != null && now.active && now.token == watched
        watched = now?.takeIf { it.active }?.token
        pictures.update {
            TGCallFrames(it.remote.takeIf { _ -> same && now?.remoteVideo == true },
                it.local.takeIf { _ -> same && now?.video == true }, it.tiles)
        }
        if (now == null || !now.active || !(now.video || now.remoteVideo)) return
        callFrames = store.launchJob {
            while (true) {
                if (mutable.value.call?.token != now.token || store.state.value.locked) return@launchJob
                val value = quietly { api.callFrames(token = now.token) as? JSONObject }
                val remote = image(value?.opt("remote"))
                val local = image(value?.opt("local"))
                if (value != null && mutable.value.call?.token == now.token && !store.state.value.locked) show(remote, local, null)
                delay(160)
            }
        }
    }

    /** 5.1: the base64 of a frame was decoded on the main thread, several times a second. */
    private suspend fun image(value: Any?): ByteArray? {
        val text = (value as? String)?.takeIf { it.isNotEmpty() } ?: return null
        return withContext(Dispatchers.Default) { tgBase64(text) }
    }

    /** New bytes go into the pictures already shown; [frames] changes only when a camera appears or goes. */
    private fun show(remote: ByteArray?, local: ByteArray?, tiles: List<Pair<String, ByteArray?>>?) {
        val old = pictures.value
        fun slot(picture: TGCallPicture?, bytes: ByteArray?): TGCallPicture? =
            if (bytes == null) picture else picture?.also { it.show(bytes) } ?: TGCallPicture(bytes)
        val kept = old.tiles.toMap()
        val cameras = tiles?.mapNotNull { (ssrc, bytes) -> slot(kept[ssrc], bytes)?.let { ssrc to it } } ?: old.tiles
        val fresh = TGCallFrames(slot(old.remote, remote), slot(old.local, local), cameras)
        val moved = fresh.remote !== old.remote || fresh.local !== old.local || cameras.size != old.tiles.size ||
            cameras.indices.any { cameras[it].first != old.tiles[it].first || cameras[it].second !== old.tiles[it].second }
        if (moved) pictures.value = fresh
    }

    // ---- a group call

    fun receiveGroup(snapshot: Any?) {
        groupRevision++
        val was = mutable.value.group
        val now = TGCall.from(snapshot)
        mutable.update {
            it.copy(group = now, details = if (now == null || now.token != was?.token) null else it.details,
                minimised = if (now == null) false else it.minimised)
        }
        if (was != null && now == null) (snapshot as? JSONObject)?.callText("error")?.takeIf { it.isNotEmpty() }?.let(store::showToast)
        if (now?.token != was?.token || now?.active != was?.active) followGroup()
        else if (now?.video != was?.video || now?.remoteVideo != was?.remoteVideo) watchGroupFrames()
    }

    /** groupCallAction: joining one (a placeholder shows until the core answers), or the call's buttons. True when
     *  the core did it. */
    suspend fun groupAct(action: String, peer: Long? = null, video: Boolean = false, value: Any? = Unset, user: Long? = null,
                         message: Long? = null): Boolean {
        val account = account
        val before = mutable.value.group
        if (action in JOINS && peer != null) {
            mutable.update { it.copy(group = TGCall(token = "", state = "preparing", peer = peer), minimised = false) }
        }
        return try {
            val result = api.groupCallAction(action = action, peer = peer ?: Unset, token = before?.token ?: Unset,
                video = if (video) true else Unset, value = value, user = user ?: Unset, message = message ?: Unset)
            if (!current(account)) return false
            receiveGroup(result)
            true
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current(account) && mutable.value.group?.token?.isEmpty() == true) mutable.update { it.copy(group = null) }
            fail(error, account)
            false
        }
    }

    /** The «Cancelar» of a call still joining does nothing until the core answers; «Hang up» leaves. */
    suspend fun leave() {
        val now = mutable.value.group ?: return
        if (now.token.isEmpty()) return
        // Refused (the call had already ended elsewhere): what the core has now, so a call that is gone does not
        // stay on screen, and one still on is not hidden.
        if (!groupAct("leave")) refresh()
    }

    fun minimise(value: Boolean) = mutable.update { it.copy(minimised = value) }

    private fun followGroup() {
        refresher?.cancel()
        watchGroupFrames()
        val now = mutable.value.group ?: return
        if (!now.active) return
        refresher = store.launchJob {
            while (true) {
                refreshDetails()
                delay(4000)
                if (mutable.value.group?.token != now.token) return@launchJob
            }
        }
    }

    /** refreshGroupDetails: who is in the call, and its settings. */
    suspend fun refreshDetails() {
        val now = mutable.value.group ?: return
        if (!now.active || now.token.isEmpty()) return
        val account = account
        val value = quietly { api.groupCallDetails(token = now.token) as? JSONObject } ?: return
        if (!current(account) || mutable.value.group?.token != now.token) return
        val fresh = TGGroupCallDetails.from(value)
        val hadVideo = mutable.value.details?.people?.any { it.video || it.screen } ?: false
        mutable.update { it.copy(details = fresh) }
        if (fresh.people.any { it.video || it.screen } != hadVideo) watchGroupFrames()
    }

    private fun watchGroupFrames() {
        groupFrames?.cancel()
        val now = mutable.value.group
        val cameras = mutable.value.details?.people?.any { it.video || it.screen } ?: false
        // 5.1: a frame stays until the next one comes, so turning your camera off left its last picture frozen in the
        // corner, and the cameras of people who turned theirs off stayed on screen. What is off now goes.
        if (now != null && now.active && mutable.value.call == null) {
            val seen = cameras || now.remoteVideo
            pictures.update {
                TGCallFrames(it.remote.takeIf { _ -> seen }, it.local.takeIf { _ -> now.video || now.screen },
                    if (seen) it.tiles else emptyList())
            }
        }
        if (now == null || !now.active || !(now.video || now.remoteVideo || cameras)) {
            // 5.1: a group call that ended kept its last pictures, shown for a moment when joining the next one.
            if (now?.active != true) pictures.update { if (mutable.value.call == null) TGCallFrames() else TGCallFrames(it.remote, it.local) }
            return
        }
        groupFrames = store.launchJob {
            while (true) {
                if (mutable.value.group?.token != now.token || store.state.value.locked) return@launchJob
                val value = quietly { api.groupCallFrames(token = now.token) as? JSONObject }
                if (value != null) {
                    val order = value.optJSONArray("tiles")
                    val shots = value.optJSONObject("cameras")
                    val tiles = order?.let { (0 until it.length()).mapNotNull { index ->
                        val ssrc = it.opt(index) as? String ?: return@mapNotNull null
                        ssrc to image(shots?.opt(ssrc))
                    } }
                    val remote = image(value.opt("remote"))
                    // 5.1: a last frame of your camera, taken just before it was turned off, does not bring it back.
                    val local = image(value.opt("local"))?.takeIf { _ -> mutable.value.group?.let { group -> group.video || group.screen } == true }
                    if (mutable.value.group?.token == now.token && !store.state.value.locked) show(remote, local, tiles)
                }
                delay(200)
            }
        }
    }

    /** «Group call» of a chat's menu: its voice chat's sheet, or the call itself when you are in it. */
    suspend fun openGroup(chat: TGChat) {
        mutable.value.group?.let { now ->
            if (now.token.isNotEmpty() && now.peer == chat.id) {
                minimise(false)
                return
            }
        }
        val account = account
        try {
            val info = TGGroupCallInfo.from(api.groupCallInfo(peer = chat.id) as? JSONObject)
            if (current(account)) show(TGCallSheet.Group(chat, info))
        } catch (error: Exception) {
            fail(error, account)
        }
    }

    /** The sheet's choices, in groupCallSheet's order. */
    fun groupChoices(chat: TGChat, info: TGGroupCallInfo): List<TGSettingItem> {
        val items = mutableListOf<TGSettingItem>()
        if (info.active && info.scheduled != null) {
            if (info.admin) {
                items += TGSettingItem(t("Start now")) { manage(chat, info, "start", null) }
                items += TGSettingItem(t("Cancelar"), danger = true) { manage(chat, info, "cancel", null) }
            } else {
                items += TGSettingItem(t(if (info.subscribed) "Disable reminder" else "Remind me")) {
                    manage(chat, info, "subscribe", !info.subscribed)
                }
            }
        } else if (info.active && !info.rtmp) {
            items += TGSettingItem(t("Join call")) { groupAct("join", peer = chat.id) }
            items += TGSettingItem(t("Video call")) { groupAct("join", peer = chat.id, video = true) }
        } else if (!info.active && info.admin) {
            items += TGSettingItem(t("Start now")) { groupAct("create", peer = chat.id) }
        }
        if (info.active && info.admin && info.scheduled == null) {
            items += TGSettingItem(t("End call for everyone"), danger = true) { askEnd(chat, info) }
        }
        return items
    }

    /** The sheet's title: the call's name (groupCallSheet's first line). */
    fun groupTitle(chat: TGChat, info: TGGroupCallInfo): String = info.title.ifEmpty { chat.name }

    /** Under it: its participants, «No active call» or when it is scheduled. */
    fun groupNote(info: TGGroupCallInfo): String {
        val lines = mutableListOf<String>()
        if (info.active) lines += t("Participants") + ": ${info.participants}"
        else if (!info.admin) lines += t("No active call")
        info.scheduled?.let { seconds ->
            val format = java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.MEDIUM,
                if (store.state.value.showSeconds) java.text.DateFormat.MEDIUM else java.text.DateFormat.SHORT,
                tgLocale(store.state.value.language))
            lines += format.format(java.util.Date((seconds * 1000).toLong()))
        }
        return lines.joinToString(" · ")
    }

    private suspend fun manage(chat: TGChat, info: TGGroupCallInfo, action: String, value: Boolean?) {
        val id = info.callId ?: return
        val account = account
        try {
            api.groupCallManage(peer = chat.id, callId = id, action = action, value = value ?: Unset)
            if (current(account)) store.showToast(t("Saved."))
        } catch (error: Exception) {
            fail(error, account)
        }
    }

    private fun askEnd(chat: TGChat, info: TGGroupCallInfo) = mutable.update {
        it.copy(question = TGSettingsSheet.Confirm(t("End call for everyone?"), true) { manage(chat, info, "end", null) })
    }

    /** «End call for everyone» from inside the call. */
    fun askEndAll() = mutable.update {
        it.copy(question = TGSettingsSheet.Confirm(t("End call for everyone?"), true) { groupAct("end_all") })
    }

    /** «Raise hand» or «Lower hand» for yourself. */
    suspend fun raiseHand(up: Boolean) {
        if (groupAct("raise_hand", value = up)) refreshDetails()
    }

    /** groupParticipantMenu's choices; [profile] opens someone's profile. */
    fun personChoices(person: TGCallPerson, profile: (TGChat) -> Unit): List<TGSettingItem> {
        val now = mutable.value.group ?: return emptyList()
        val items = mutableListOf<TGSettingItem>()
        if (person.video) items += TGSettingItem(t("Show")) { groupAct("view", user = person.id) }
        if (person.screen) items += TGSettingItem(t("View screen")) { groupAct("view", value = true, user = person.id) }
        if (person.canSetVolume && !person.isSelf && !person.invitation) {
            items += TGSettingItem(t("Volume (%)")) { show(TGCallSheet.Volume(person)) }
        }
        if (now.canManage && !person.isSelf && !person.invitation) {
            items += TGSettingItem(t(if (person.muted) "Unmute microphone" else "Mute microphone")) {
                if (groupAct("mute_participant", value = !person.muted, user = person.id)) refreshDetails()
            }
        }
        if (now.canManage && person.raisedHand && !person.isSelf) {
            items += TGSettingItem(t("Lower hand")) {
                if (groupAct("mute_participant", value = false, user = person.id)) refreshDetails()
            }
        }
        if (person.invitation) items += TGSettingItem(t("Send invitation again")) { groupAct("invite", user = person.id) }
        items += TGSettingItem(t("Profile")) {
            profile(store.chats.state.value.chat(person.id)
                ?: TGChat(id = person.id, name = person.name.ifEmpty { person.id.toString() }, kind = "user"))
        }
        return items
    }

    /** «Volume (%)» saved for someone (0 to 200). */
    suspend fun setVolume(person: TGCallPerson, value: Int) {
        if (groupAct("participant_volume", value = value.coerceIn(0, 200), user = person.id)) refreshDetails()
    }

    /** «Add members»: the contacts, to pick one. */
    suspend fun askInvite() {
        val account = account
        try {
            val value = api.contacts()
            if (!current(account)) return
            val items = value as? JSONArray ?: (value as? JSONObject)?.optJSONArray("items") ?: JSONArray()
            val people = (0 until items.length()).mapNotNull { index ->
                val item = items.optJSONObject(index) ?: return@mapNotNull null
                val id = item.callLong("id") ?: return@mapNotNull null
                TGCallContact(id, item.callText("name").ifEmpty { id.toString() }, item.callText("username"))
            }
            show(TGCallSheet.Invite(people))
        } catch (error: Exception) {
            fail(error, account)
        }
    }

    suspend fun invite(person: TGCallContact) {
        if (groupAct("invite", user = person.id)) {
            store.showToast(t("Invited") + ": " + person.name)
            refreshDetails()
        }
    }

    // ---- a conference invitation

    /** A conference invitation of a chat, or of the history: join it while it can be. */
    suspend fun openConference(peer: Long, message: Long) {
        val account = account
        try {
            val info = TGConferenceInfo.from(api.conferenceInvitation(peer = peer, message = message) as? JSONObject)
            if (current(account)) show(TGCallSheet.Conference(peer, message, info))
        } catch (error: Exception) {
            fail(error, account)
        }
    }

    /** The invitation's title: the call's own, or «Conference call». */
    fun conferenceTitle(info: TGConferenceInfo): String =
        if (info.joinable && info.title.isNotEmpty()) info.title else t("Conference call")

    /** Under it: who is in it, or why it cannot be joined. */
    fun conferenceNote(info: TGConferenceInfo): String {
        if (!info.joinable) return t(if (info.state == "missed") "Perdida" else "This invitation is no longer available.")
        return t("Participants") + ": ${info.count}" +
            (if (info.participants.isEmpty()) "" else " (" + info.participants.joinToString(", ") + ")")
    }

    fun conferenceChoices(peer: Long, message: Long, info: TGConferenceInfo): List<TGSettingItem> {
        if (!info.joinable) return emptyList()
        return listOf(
            TGSettingItem(t("Join call")) { groupAct("invitation", peer = peer, message = message) },
            TGSettingItem(t("Video call")) { groupAct("invitation", peer = peer, video = true, message = message) },
        )
    }

    // ---- the sheets

    fun show(sheet: TGCallSheet) = mutable.update { it.copy(sheet = sheet) }

    fun dismiss() = mutable.update { it.copy(sheet = null) }

    fun answered() = mutable.update { it.copy(question = null) }

    private suspend fun <T> quietly(work: suspend () -> T): T? = try {
        work()
    } catch (error: Exception) {
        if (error is CancellationException) throw error
        null
    }

    private fun fail(error: Exception, account: String?) {
        if (error is CancellationException) throw error
        if (!current(account)) return
        store.showToast(when (error) {
            is TGClientError.Core -> error.message
            is TGClientError.Reconnecting -> t("Conectando...")
            else -> null
        } ?: t("Error"))
        store.play(TGHaptic.ERROR)
    }

    /** The state in words, under the name (app.js CALL_STATUS). */
    fun status(now: TGCall, group: Boolean): String = t(TGCall.STATUSES[now.state] ?: if (group) "Group call" else "Call")

    /** Who is called: the chat's name, as the list knows it. */
    fun name(now: TGCall): String = now.name.ifEmpty { store.chats.state.value.chat(now.peer)?.name ?: now.peer.toString() }

    companion object {
        /** The actions that join a call: a placeholder shows until the core answers. */
        val JOINS = setOf("join", "create", "conference", "invitation")
    }
}

/** A conference is its own invitation. Only adjacent calls to one person on one local day
 * with the same missed status collapse, including across page boundaries. */
internal class TGCallGroup(val rows: List<TGCallRecord>) {
    val first = rows.first()
    val key = first.id

    companion object {
        fun from(rows: List<TGCallRecord>, zone: java.util.TimeZone = java.util.TimeZone.getDefault()): List<TGCallGroup> {
            val groups = ArrayList<TGCallGroup>()
            var start = 0
            var previousDay: Long? = null
            for ((index, row) in rows.withIndex()) {
                val previous = rows.getOrNull(index - 1)
                val milliseconds = (row.date * 1000).toLong()
                val day = if (milliseconds > 0) (milliseconds + zone.getOffset(milliseconds)).floorDiv(86_400_000L) else null
                if (previous != null && (previous.peer != row.peer || row.conference || previous.conference ||
                        row.missed != previous.missed || day == null || previousDay != day)) {
                    groups.add(TGCallGroup(rows.subList(start, index)))
                    start = index
                }
                previousDay = day
            }
            if (start < rows.size) groups.add(TGCallGroup(rows.subList(start, rows.size)))
            return groups
        }
    }
}

/** Scope the revocation token to this unlocked model. It must not be shared with the public URL. */
internal class TGCreatedCallLink(val url: String, val token: String, val data: JSONObject) {
    companion object {
        fun from(data: JSONObject): TGCreatedCallLink? {
            val url = data.callText("link")
            val token = data.callText("token")
            val uri = runCatching { java.net.URI(url) }.getOrNull() ?: return null
            if (uri.scheme != "https" || uri.rawAuthority != "t.me" || uri.rawQuery != null || uri.rawFragment != null ||
                !uri.rawPath.orEmpty().matches(Regex("/call/[A-Za-z0-9_-]+")) ||
                token.isBlank()) return null
            return TGCreatedCallLink(url, token, data)
        }
    }
}

/** The history of calls (callsView): every call or only the missed ones, in pages. */
class TGCallHistory(private val store: TGStore) {
    data class State(
        val missed: Boolean = false,
        val busy: Boolean = false,
        val picking: Boolean = false,
        val items: List<TGCallRecord> = emptyList(),
        val loading: Boolean = false,
        val more: Boolean = false,
        val tried: Boolean = false,
        val status: String = "",
    )

    private val mutable = MutableStateFlow(State())
    val state: StateFlow<State> = mutable.asStateFlow()
    private val account = store.state.value.account
    private val t: (String) -> String = store::t
    private var next: Any? = null
    private var serial = 0

    private val revision = store.state.value.revision
    internal fun current(): Boolean = store.state.value.let {
        it.account == account && it.revision == revision && it.stage == TGStage.READY && !it.locked
    }

    suspend fun appear() {
        if (!mutable.value.tried) load()
    }

    /** «All» or «Missed»: that list from its newest call. */
    suspend fun choose(missed: Boolean) {
        if (missed == mutable.value.missed || mutable.value.busy || !current()) return
        next = null
        mutable.value = State(missed = missed)
        load()
    }

    /** The first page, or with [page] the next one («More»). */
    suspend fun load(page: Boolean = false) {
        val before = mutable.value
        if (!current() || account == null || before.busy || before.loading || (page && !before.more)) return
        val asked = ++serial
        mutable.update { it.copy(tried = true, loading = true, status = "") }
        try {
            val value = store.client.forAccount(account).api.calls(offset = if (page && next != null) next else Unset,
                missed = before.missed, account = account) as? JSONObject
                ?: JSONObject()
            if (!current() || asked != serial) return
            val rows = value.optJSONArray("items")
            val seen = LinkedHashMap<String, TGCallRecord>()
            if (page) mutable.value.items.forEach { seen[it.id] = it }
            (0 until (rows?.length() ?: 0)).mapNotNull { TGCallRecord.from(rows?.optJSONObject(it)) }.forEach { seen[it.id] = it }
            next = value.opt("next")?.takeIf { it != JSONObject.NULL }
            mutable.update { it.copy(items = seen.values.toList(), more = value.optBoolean("more"), loading = false) }
        } catch (error: Exception) {
            if (error is CancellationException) {
                // 5.1: leaving the tab while it loaded kept «Cargando…» for good: the kept model refused every later
                // load (and «More», and pull to refresh) as already loading.
                if (asked == serial) mutable.update { it.copy(loading = false) }
                throw error
            }
            if (!current() || asked != serial) return
            val text = when (error) {
                is TGClientError.Core -> error.message
                is TGClientError.Reconnecting -> t("Conectando...")
                else -> null
            } ?: t("Error")
            // 5.1: a failed pull-to-refresh emptied the history; the calls already shown stay, with the error below.
            mutable.update { it.copy(loading = false, status = text) }
        }
    }

    /** When it was, short, in the app's language (app.js toLocaleString with short date and time). */
    fun date(record: TGCallRecord, seconds: Boolean = store.state.value.showSeconds): String {
        if (record.date <= 0) return ""
        val language = store.state.value.language
        val style = if (seconds) java.text.DateFormat.MEDIUM else java.text.DateFormat.SHORT
        val key = language to style
        val format = dateFormat?.takeIf { it.first == key }?.second
            ?: java.text.DateFormat.getDateTimeInstance(java.text.DateFormat.SHORT, style, tgLocale(language))
                .also { dateFormat = key to it }
        return format.format(java.util.Date((record.date * 1000).toLong()))
    }

    private var dateFormat: Pair<Any?, java.text.DateFormat>? = null

    /** «Outgoing call · Video call · Missed · 1:23». */
    fun detail(record: TGCallRecord): String = listOf(
        t(if (record.outgoing) "Outgoing call" else "Incoming call"),
        t(if (record.conference) "Conference call" else if (record.video) "Video call" else "Call"),
        record.outcome.ifEmpty { if (record.missed) t("Missed") else "" },
        record.duration?.let { if (it > 0) tgClockTime(it) else "" } ?: "",
    ).filter { it.isNotEmpty() }.joinToString(" · ")

    internal fun summary(group: TGCallGroup): String {
        if (group.first.conference) return t("Conference call")
        if (group.first.missed) return t("Perdida")
        return group.rows.map { it.outgoing }.distinct().joinToString(", ") { t(if (it) "Outgoing" else "Incoming") }
    }

    /** Explicitly distinguish clear-all from an empty selection. Check every ID against the
     * account's current history before making any request, and only remove confirmed batches. */
    internal suspend fun delete(rows: List<TGCallRecord>, everyone: Boolean, clear: Boolean = false): Boolean {
        val before = mutable.value
        if (!current() || before.busy || before.loading || !store.calls.historyOn || account == null ||
            clear != rows.isEmpty()) return false
        val ids = rows.mapTo(LinkedHashSet()) { it.id }
        val visible = before.items.filter { it.id in ids }
        if (visible.size != ids.size || visible.any { it.peer == 0L || it.message <= 0L }) return false
        val api = store.client.forAccount(account).api
        mutable.update { it.copy(busy = true) }
        var done = false
        try {
            if (clear) {
                check(api.callHistoryDelete(account, clear = true, everyone = everyone) == true)
                if (!current()) return false
                next = null
                mutable.update { it.copy(items = emptyList(), more = false, status = "") }
            } else {
                for (group in TGCallGroup.from(visible)) for (batch in group.rows.chunked(100)) {
                    if (!current()) return false
                    val messages = JSONArray(batch.map { it.message })
                    check(api.callHistoryDelete(account, group.first.peer, messages, everyone = everyone) == true)
                    if (!current()) return false
                    val removed = batch.mapTo(HashSet()) { it.id }
                    mutable.update { it.copy(items = it.items.filterNot { row -> row.id in removed }) }
                }
            }
            done = true
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current()) store.showToast((error as? TGClientError.Core)?.message ?: t("Error"))
        } finally {
            mutable.update { it.copy(busy = false) }
        }
        // A partial failure or changed cursor must reload from the server, never replay a deletion.
        if (current() && (!done || (!clear && before.more))) load()
        return done
    }

    internal fun picking(value: Boolean) {
        if (current()) mutable.update { it.copy(picking = value) }
    }

    internal var link: TGCreatedCallLink? = null
        private set

    /** New invitations are created only after a tap, never from recomposition or a tab refresh. */
    internal suspend fun changeLink(revoke: TGCreatedCallLink? = null): Boolean {
        if (!current() || account == null || mutable.value.busy || !store.calls.featureOn ||
            (revoke != null && revoke !== link)) return false
        if (revoke == null && link != null) return true
        mutable.update { it.copy(busy = true) }
        try {
            val api = store.client.forAccount(account).api
            if (revoke == null) {
                val data = api.callLink(account, "create") as? JSONObject ?: error("link")
                if (!current()) return false
                link = checkNotNull(TGCreatedCallLink.from(data))
            } else {
                check(api.callLink(account, "revoke", token = revoke.token) == true)
                if (!current()) return false
                link = null
            }
            return true
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current()) store.showToast((error as? TGClientError.Core)?.message ?: t("Error"))
            return false
        } finally {
            mutable.update { it.copy(busy = false) }
        }
    }

    /** Open the generated conference in the call engine. Do not send the link to an external
     * handler and never replace a second call that started while the request was in flight. */
    internal suspend fun joinLink(entry: TGCreatedCallLink): Boolean {
        val calls = store.calls
        val before = calls.state.value
        if (!current() || account == null || mutable.value.busy || entry !== link) return false
        if (!calls.featureOn || !before.groupAvailable || before.call != null || before.group != null) {
            store.showToast(t("Calls are unavailable on this device."))
            return false
        }
        mutable.update { it.copy(busy = true) }
        try {
            val result = store.client.forAccount(account).api.callLink(account, "join", token = entry.token)
            if (!current()) return false
            val joined = TGCall.from(result) ?: error("call")
            val now = calls.state.value
            if (now.call != null || (now.group != null && now.group.token != joined.token)) return false
            if (now.group?.active != true) calls.receiveGroup(result)
            return true
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            if (current()) store.showToast((error as? TGClientError.Core)?.message ?: t("Error"))
            return false
        } finally {
            mutable.update { it.copy(busy = false) }
        }
    }

    /** Check capability and ownership again on each command, particularly after waiting for the
     * first participant. Never invite someone to a replacement call or to a later account. */
    internal suspend fun dial(people: List<TGChat>, video: Boolean) {
        val calls = store.calls
        val selected = people.distinctBy { it.id }
        val state = calls.state.value
        if (!current() || mutable.value.busy || !calls.featureOn || selected.isEmpty() ||
            state.call != null || state.group != null || selected.any { it.kind != "user" || it.isSelf || it.id <= 0L }) return
        if (selected.size == 1 && !state.available || selected.size > 1 && !state.groupAvailable) return
        mutable.update { it.copy(busy = true, picking = false) }
        try {
            if (selected.size == 1) {
                calls.start(selected.first().id, video)
                return
            }
            if (!calls.groupAct("conference", peer = selected.first().id, video = video)) return
            val joined = calls.state.value.group ?: return
            if (!joined.conference || joined.token.isEmpty()) return
            if (!joined.active) {
                val live = kotlinx.coroutines.withTimeoutOrNull(45_000L) {
                    calls.state.first { it.group?.token != joined.token || it.group.active }
                }
                if (live == null && current()) store.showToast(t("Error"))
            }
            for (person in selected.drop(1)) {
                val active = calls.state.value.group
                if (!current() || active?.token != joined.token || !active.active || !calls.featureOn) break
                calls.groupAct("invite", user = person.id)
            }
        } finally {
            mutable.update { it.copy(busy = false) }
        }
    }

    /** The chat a call opens: the list's, or one made from the call. */
    fun chat(record: TGCallRecord): TGChat = store.chats.state.value.chat(record.peer)
        ?: TGChat(id = record.peer, name = record.name.ifEmpty { record.peer.toString() }, kind = "user")
}
