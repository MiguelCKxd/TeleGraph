// 4.0 phase 3d: a voice message being recorded by the core (voice_start, voice_level, voice_stop,
// voice_cancel, send_voice), as app.js's voiceRecorder and native/ios/App/TGAttach.swift's
// TGVoiceRecorder. The files attached to a message live in TGConversation. Plain Kotlin: it runs (and
// is tested) on a desktop JVM; TGAttachViews.kt draws it. Phase 3f: «Adjuntar» also makes a poll, a
// contact card, an article or a checklist (TGComposeViews.kt).
package org.tgas.nativeui

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

/** What «Adjuntar» offers (app.js attachMenu), by the name the core's picker knows it. */
enum class TGAttachKind(val wire: String) {
    GALLERY("gallery"), CAMERA("camera"), VOICE("voice"), AUDIO("audio"), ANY("any"),
    POLL("poll"), CONTACT("contact"), ARTICLE("article"), CHECKLIST("checklist");

    fun label(store: TGStore): String = when (this) {
        GALLERY -> store.t("Gallery")
        CAMERA -> store.t("Camera")
        VOICE -> store.t("Audio") + " · " + store.t("Voice message")
        AUDIO -> store.t("Archivo de audio")
        ANY -> store.t("Archivo")
        POLL -> store.t("Poll")
        CONTACT -> store.t("Contact")
        ARTICLE -> store.t("Article")
        CHECKLIST -> store.t("Checklist")
    }

    /** It is made in a sheet of its own, not picked as a file. */
    val composes: Boolean get() = this == POLL || this == CONTACT || this == ARTICLE || this == CHECKLIST

    companion object {
        /**
         * What [chat] offers (app.js attachMenu): polls outside private chats (Saved Messages has them) and
         * secret ones, contact cards, articles and checklists outside secret chats, unless Settings >
         * Advanced features turned them off.
         */
        fun offered(store: TGStore, chat: TGChat): List<TGAttachKind> {
            val secret = chat.kind == "secret"
            val off = store.state.value.featuresOff
            // 4.3: a message for later being edited takes the place of its photo, video or file only, as Telegram
            // allows: no voice message, poll, contact, article or checklist.
            val state = store.conversation.state.value
            return entries.filter { kind ->
                if (state.editing != null) return@filter when (state.replacement) {
                    "visual" -> kind == GALLERY || kind == CAMERA
                    "file" -> kind == ANY
                    "audio" -> kind == AUDIO
                    "all" -> kind in listOf(GALLERY, CAMERA, AUDIO, ANY)
                    else -> false
                }
                when (kind) {
                    POLL -> !secret && (chat.kind != "user" || chat.isSelf) && "polls" !in off
                    CONTACT -> !secret && "contacts" !in off
                    ARTICLE -> !secret && "articles" !in off
                    CHECKLIST -> !secret && "checklists" !in off
                    else -> true
                }
            }
        }
    }
}

enum class TGVoicePhase { PREPARING, RECORDING, SAVING, RECORDED, SENDING }

data class TGVoiceState(
    val phase: TGVoicePhase = TGVoicePhase.PREPARING,
    val seconds: Double = 0.0,
    /** 0…1, as the microphone hears it. */
    val level: Double = 0.0,
    /** Why it stopped: shown in the sheet. */
    val problem: String? = null,
    val preview: String? = null,
) {
    /** «0:07». */
    val clock: String get() = Math.round(seconds).coerceAtLeast(0).let { "${it / 60}:" + (it % 60).toString().padStart(2, '0') }
}

/** A voice message for the chat it started in ([peer], answering [replyTo]). */
class TGVoiceRecorder(
    private val store: TGStore,
    private val scope: CoroutineScope,
    val peer: Long,
    private val account: String?,
    private val replyTo: Long?,
    /** The forum topic it goes to; null in an ordinary chat. */
    private val topic: Long? = null,
) {
    private val mutable = MutableStateFlow(TGVoiceState())
    val state: StateFlow<TGVoiceState> = mutable.asStateFlow()
    private val api get() = store.client.api
    private var capture = UUID.randomUUID().toString()
    private var recorded: Triple<String, String?, Double>? = null
    private var meter: Job? = null
    @Volatile private var finished = false

    private fun message(error: Exception): String = (error as? TGClientError.Core)?.message ?: store.t("Error")

    /** Asks the core for the microphone and follows the clock and the level four times a second. */
    suspend fun start() {
        val base = recorded?.third ?: 0.0
        mutable.value = TGVoiceState(seconds = base)
        try {
            api.voiceStart(capture = capture, account = account)
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            if (!finished) restored(message(error))
            return
        }
        if (finished) {
            runCatching { api.voiceCancel(capture = capture) }
            return
        }
        mutable.update { it.copy(phase = TGVoicePhase.RECORDING) }
        meter?.cancel()
        meter = scope.launch {
            while (isActive) {
                delay(250)
                if (mutable.value.phase != TGVoicePhase.RECORDING) return@launch
                val info = runCatching { api.voiceLevel(capture = capture) as? JSONObject }.getOrNull() ?: continue
                if (info.optBoolean("recording") && mutable.value.phase == TGVoicePhase.RECORDING) {
                    mutable.update { it.copy(seconds = base + info.optDouble("seconds", 0.0), level = info.optDouble("level", 0.0).coerceIn(0.0, 1.0)) }
                }
            }
        }
    }

    private fun restored(error: String? = null) {
        val take = recorded
        mutable.value = if (take == null) TGVoiceState(problem = error)
            else TGVoiceState(phase = TGVoicePhase.RECORDED, seconds = take.third, preview = take.first, problem = error)
    }

    suspend fun resume() {
        if (finished || mutable.value.phase != TGVoicePhase.RECORDED) return
        capture = UUID.randomUUID().toString()
        start()
    }

    /** Stops recording; with [send], the message goes at once. True when it went. */
    suspend fun stop(send: Boolean): Boolean {
        if (mutable.value.phase != TGVoicePhase.RECORDING) return false
        meter?.cancel()
        mutable.update { it.copy(phase = TGVoicePhase.SAVING) }
        try {
            val previous = recorded
            val result = api.voiceStop(capture = capture, previous = previous?.first ?: Unset) as? JSONObject
            val key = result?.optString("key").orEmpty()
            if (key.isEmpty()) throw TGClientError.Core(store.t("Error"))
            val duration = result!!.optDouble("duration", mutable.value.seconds)
            recorded = Triple(key, if (result.isNull("preview")) null else result.optString("preview").takeIf { it.isNotEmpty() }, duration)
            if (previous != null) store.launch {
                runCatching { api.discardFiles(JSONArray(listOfNotNull(previous.first, previous.second).distinct())) }
            }
            mutable.update { it.copy(seconds = duration, level = 0.0, preview = key) }
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            if (!finished) restored(message(error))
            return false
        }
        if (finished) {
            discard()
            return false
        }
        mutable.update { it.copy(phase = TGVoicePhase.RECORDED) }
        return if (send) send() else false
    }

    /** Sends what was recorded. True when it went (the sheet then closes). */
    suspend fun send(): Boolean {
        val voice = recorded ?: return false
        if (mutable.value.phase != TGVoicePhase.RECORDED) return false
        val open = store.conversation.state.value
        if (open.peer != peer || open.topic?.id != topic || store.state.value.account != account) {
            cancel()
            return true
        }
        mutable.update { it.copy(phase = TGVoicePhase.SENDING, problem = null) }
        try {
            api.sendVoice(peer = peer, key = voice.first, duration = voice.third, preview = voice.second ?: JSONObject.NULL,
                replyTo = replyTo ?: JSONObject.NULL, account = account, threadRoot = topic ?: Unset, topicId = topic ?: Unset)
        } catch (error: Exception) {
            if (error is kotlinx.coroutines.CancellationException) throw error
            mutable.update { it.copy(phase = TGVoicePhase.RECORDED, problem = message(error)) }
            store.play(TGHaptic.ERROR)
            return false
        }
        finished = true
        recorded = null
        // The message it answered has been answered.
        val talk = store.conversation.state.value
        if (replyTo != null && talk.peer == peer && talk.replyTo == replyTo) store.conversation.reply(null)
        store.play(TGHaptic.SUCCESS)
        return true
    }

    /** «Record again»: what was recorded is thrown away and the microphone opens once more. */
    suspend fun again() {
        discard()
        capture = UUID.randomUUID().toString()
        start()
    }

    /** Closing the sheet any other way: nothing is kept. */
    fun cancel() {
        if (finished) return
        finished = true
        meter?.cancel()
        discard()
    }

    private fun discard() {
        val keys = listOfNotNull(recorded?.first, recorded?.second)
        recorded = null
        val capture = capture
        // In the store's own scope: the sheet's ends as it closes.
        store.launch { runCatching { api.voiceCancel(keys = JSONArray(keys), capture = capture) } }
    }
}
