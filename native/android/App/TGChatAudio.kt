package org.tgas.nativeui

import android.media.AudioAttributes
import android.media.MediaPlayer
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.Stable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.findViewTreeLifecycleOwner
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/** A conversation owns one player. Scrolling its rows does not discard it. */
@Stable
internal class TGChatAudio {
    data class Track(val peer: Long, val message: Long)

    var track by mutableStateOf<Track?>(null)
        private set
    var playing by mutableStateOf(false)
        private set
    var waiting by mutableStateOf(false)
        private set
    var failed by mutableStateOf(false)
        private set
    var elapsed by mutableFloatStateOf(0f)
        private set
    var duration by mutableFloatStateOf(0f)
        private set
    private var player: MediaPlayer? = null
    private var ready = false

    fun toggle(track: Track, url: String, message: TGMessage) {
        if (this.track != track || failed) {
            stop()
            this.track = track
            playing = true
            waiting = true
            duration = (message.duration ?: 0).toFloat()
            val fresh = MediaPlayer().also { player = it }
            try {
                fresh.setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
                    .setContentType(if (message.voice) AudioAttributes.CONTENT_TYPE_SPEECH else AudioAttributes.CONTENT_TYPE_MUSIC)
                    .build())
                fresh.setDataSource(url)
                fresh.setOnPreparedListener {
                    if (player !== it) return@setOnPreparedListener
                    ready = true
                    duration = (it.duration / 1000f).coerceAtLeast(0f)
                    waiting = false
                    if (playing) updatePlayer(it) { start() }
                }
                fresh.setOnCompletionListener {
                    if (player === it) {
                        elapsed = duration
                        playing = false
                        waiting = false
                    }
                }
                fresh.setOnInfoListener { source, info, _ ->
                    if (player === source) {
                        when (info) {
                            MediaPlayer.MEDIA_INFO_BUFFERING_START -> waiting = playing
                            MediaPlayer.MEDIA_INFO_BUFFERING_END -> waiting = false
                        }
                    }
                    false
                }
                fresh.setOnErrorListener { source, _, _ ->
                    if (player === source) fail()
                    true
                }
                fresh.prepareAsync()
            } catch (_: Exception) {
                fail()
            }
            return
        }
        playing = !playing
        waiting = playing && !ready
        val current = player ?: return
        if (!ready) return
        updatePlayer(current) {
            if (playing) {
                if (duration > 0 && elapsed >= duration) seekTo(0)
                start()
            } else pause()
        }
    }

    private inline fun updatePlayer(current: MediaPlayer, action: MediaPlayer.() -> Unit) {
        try {
            current.action()
        } catch (_: IllegalStateException) {
            fail()
        }
    }

    fun seek(seconds: Float) {
        val current = player ?: return
        if (!ready) return
        updatePlayer(current) {
            seekTo((seconds * 1000).toInt())
            elapsed = seconds
        }
    }

    suspend fun observe() {
        while (track != null) {
            val current = player
            if (current != null && ready && playing) {
                updatePlayer(current) { elapsed = currentPosition / 1000f }
            }
            delay(200)
        }
    }

    private fun release() {
        val old = player
        player = null
        old?.release()
        playing = false
        waiting = false
        ready = false
    }

    private fun fail() {
        release()
        failed = true
    }

    fun stop() {
        release()
        track = null
        failed = false
        elapsed = 0f
        duration = 0f
    }
}

internal val LocalTGChatAudio = staticCompositionLocalOf<TGChatAudio> { error("No chat audio scope") }

@Composable
internal fun TGChatAudioProvider(store: TGStore, content: @Composable () -> Unit) {
    val shell by store.state.collectAsState()
    val active = LocalTGChatActive.current
    val owner = LocalView.current.findViewTreeLifecycleOwner()
    val audio = remember(store, shell.revision) { TGChatAudio() }
    DisposableEffect(audio, owner) {
        val observer = LifecycleEventObserver { _, event -> if (event == Lifecycle.Event.ON_STOP) audio.stop() }
        owner?.lifecycle?.addObserver(observer)
        onDispose {
            owner?.lifecycle?.removeObserver(observer)
            audio.stop()
        }
    }
    LaunchedEffect(audio, active) { if (!active) audio.stop() }
    LaunchedEffect(audio, audio.track) { audio.observe() }
    CompositionLocalProvider(LocalTGChatAudio provides audio, content = content)
}

@Composable
internal fun TGChatAudioControls(store: TGStore, peer: Long, message: TGMessage, ink: Color, modern: Boolean) {
    val theme = LocalTGTheme.current
    val audio = LocalTGChatAudio.current
    val video = LocalTGVideo.current
    val track = TGChatAudio.Track(peer, message.id)
    val active = audio.track == track
    val failed = active && audio.failed
    val playing = active && audio.playing
    val duration = if (active) audio.duration else (message.duration ?: 0).toFloat()
    var seeking by remember(active) { mutableStateOf<Float?>(null) }
    val elapsed = if (active) seeking ?: audio.elapsed else 0f
    val label = store.t(if (playing) "Pausar" else "Play")
    val toggle = {
        val account = store.state.value.account
        if (account != null) {
            val url = store.client.resource("/media", mapOf(
                "peer" to "$peer", "id" to "${message.id}", "thumb" to "0", "window_account" to account,
            ))
            video.stopPlayback()
            audio.toggle(track, url, message)
        }
    }
    Column {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        if (modern) {
            IconButton(toggle) { Icon(if (playing) pauseIcon else Icons.Filled.PlayArrow, label, tint = ink) }
        } else {
            TGSymbolButton(if (playing) "Ⅱ" else "▶", label, toggle)
        }
        if (active && audio.waiting) {
            val loading = store.t("Cargando...")
            CircularProgressIndicator(Modifier.size(18.dp).semantics { contentDescription = loading }, strokeWidth = 2.dp, color = ink)
        } else if (active && !failed && duration > 0) {
            val audioLabel = store.t("Audio")
            Slider(elapsed.coerceIn(0f, duration), { seeking = it },
                modifier = Modifier.weight(1f).semantics { contentDescription = audioLabel },
                valueRange = 0f..duration,
                onValueChangeFinished = { seeking?.let(audio::seek); seeking = null },
                colors = SliderDefaults.colors(thumbColor = ink, activeTrackColor = ink, inactiveTrackColor = ink.copy(alpha = 0.3f)))
        }
        val text = if (failed) store.t("Media unavailable.")
            else audioTime(elapsed) + if (duration > 0) " / " + audioTime(duration) else ""
        Text(text, style = theme.small(0.85f, ink).copy(fontFamily = FontFamily.Monospace))
        if (message.voice || message.round) {
            if (!(active && !failed && duration > 0)) Spacer(Modifier.weight(1f))
            TGTranscribeButton(store, message, ink, modern)
        }
    }
    AnimatedVisibility(message.transcriptOpen) { TGTranscript(store, message, ink) }
    }
}

/** 4.3: Telegram's «→A»: the transcription opens under the player, and a second tap closes it. */
@Composable
internal fun TGTranscribeButton(store: TGStore, message: TGMessage, ink: Color, modern: Boolean) {
    val theme = LocalTGTheme.current
    val label = store.t("Transcribe audio")
    val scope = androidx.compose.runtime.rememberCoroutineScope()
    Box(Modifier.defaultMinSize(48.dp, 48.dp)
        .clickable(role = Role.Button) { scope.launch { store.conversation.transcribe(message) } }
        .semantics { contentDescription = label; selected = message.transcriptOpen },
        contentAlignment = Alignment.Center) {
        Text("→A", style = theme.small(0.9f, ink).copy(fontWeight = FontWeight.Bold),
            modifier = Modifier
                .background(ink.copy(alpha = if (message.transcriptOpen) 0.24f else 0.12f),
                    RoundedCornerShape(if (modern) 16.dp else 4.dp))
                .padding(horizontal = 10.dp, vertical = 5.dp))
    }
}

/** 4.3: the transcription of a voice or round video message, under its player. */
@Composable
internal fun TGTranscript(store: TGStore, message: TGMessage, ink: Color) {
    val theme = LocalTGTheme.current
    val text = message.transcript.orEmpty()
    if (text.isEmpty()) {
        val loading = store.t("Cargando...")
        CircularProgressIndicator(Modifier.padding(top = 4.dp).size(16.dp).semantics { contentDescription = loading },
            strokeWidth = 2.dp, color = ink)
    } else {
        SelectionContainer {
            Text(text + if (message.transcriptPending) " …" else "", style = theme.small(1f, ink),
                modifier = Modifier.padding(top = 2.dp))
        }
    }
}

private fun audioTime(seconds: Float): String {
    val total = seconds.toInt().coerceAtLeast(0)
    return "%d:%02d".format(total / 60, total % 60)
}

private val pauseIcon = ImageVector.Builder("Pause", 24.dp, 24.dp, 24f, 24f)
    .addPath(addPathNodes("M6,5h4v14H6zM14,5h4v14h-4z"), fill = SolidColor(Color.Black))
    .build()
