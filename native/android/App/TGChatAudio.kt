package org.tgas.nativeui

import android.Manifest
import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.graphics.drawable.Icon
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.media.MediaMetadata
import android.media.MediaPlayer
import android.media.session.MediaSession
import android.media.session.PlaybackState
import android.os.Build
import android.os.Handler
import android.os.Looper
import androidx.core.content.ContextCompat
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
import androidx.compose.material3.TextButton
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

/** A conversation owns one player. Scrolling its rows does not discard it.
 *  5.1: it asks for the sound (audio focus: others pause for a voice message and go on after it, and a call or another
 *  player pauses it), pauses when headphones are unplugged, keeps playing with the screen off, and is on the lock
 *  screen and under the headphones' buttons through a media session and its notification, as Telegram. */
@Stable
internal class TGChatAudio(private val context: Context? = null, private val words: (String) -> String = { it }) : TGAudioControls {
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
    private var message: TGMessage? = null
    /** Paused by the system (a call, another player for a moment): it goes on when the sound comes back. */
    private var lent = false
    private val audioManager get() = context?.getSystemService(Context.AUDIO_SERVICE) as? AudioManager
    private var focus: Any? = null
    private var noisy: BroadcastReceiver? = null
    private var session: MediaSession? = null

    private val focusListener = AudioManager.OnAudioFocusChangeListener { change ->
        Handler(Looper.getMainLooper()).post {
            when (change) {
                AudioManager.AUDIOFOCUS_LOSS -> if (playing) { pauseNow(); release(focusToo = true) }
                AudioManager.AUDIOFOCUS_LOSS_TRANSIENT, AudioManager.AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK ->
                    if (playing) { pauseNow(); lent = true }
                AudioManager.AUDIOFOCUS_GAIN -> if (lent) { lent = false; if (!playing) resume() }
            }
        }
    }

    /** Others stop for it: for a moment for a voice message (they go on after it), for good for a song. */
    private fun takeFocus(): Boolean {
        val manager = audioManager ?: return true
        val voice = message?.voice == true || message?.round == true
        if (Build.VERSION.SDK_INT < 26) {
            @Suppress("DEPRECATION")
            return manager.requestAudioFocus(focusListener, AudioManager.STREAM_MUSIC,
                if (voice) AudioManager.AUDIOFOCUS_GAIN_TRANSIENT else AudioManager.AUDIOFOCUS_GAIN) != AudioManager.AUDIOFOCUS_REQUEST_FAILED
        }
        val request = (focus as? AudioFocusRequest) ?: AudioFocusRequest.Builder(if (voice) AudioManager.AUDIOFOCUS_GAIN_TRANSIENT else AudioManager.AUDIOFOCUS_GAIN)
            .setAudioAttributes(attributes(voice))
            .setOnAudioFocusChangeListener(focusListener)
            .setWillPauseWhenDucked(voice)
            .build().also { focus = it }
        return manager.requestAudioFocus(request) != AudioManager.AUDIOFOCUS_REQUEST_FAILED
    }

    private fun release(focusToo: Boolean) {
        if (!focusToo) return
        if (Build.VERSION.SDK_INT >= 26) (focus as? AudioFocusRequest)?.let { audioManager?.abandonAudioFocusRequest(it) }
        else @Suppress("DEPRECATION") audioManager?.abandonAudioFocus(focusListener)
        focus = null
    }

    private fun attributes(voice: Boolean) = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
        .setContentType(if (voice) AudioAttributes.CONTENT_TYPE_SPEECH else AudioAttributes.CONTENT_TYPE_MUSIC).build()

    /** Headphones unplugged or a Bluetooth headset gone: it stops instead of going on out loud. */
    private fun listenNoisy(on: Boolean) {
        val context = context ?: return
        if (on && noisy == null) {
            val receiver = object : BroadcastReceiver() {
                override fun onReceive(c: Context?, intent: Intent?) { if (playing) { pauseNow(); release(focusToo = true) } }
            }
            ContextCompat.registerReceiver(context.applicationContext, receiver,
                IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY), ContextCompat.RECEIVER_NOT_EXPORTED)
            noisy = receiver
        } else if (!on) {
            noisy?.let { runCatching { context.applicationContext.unregisterReceiver(it) } }
            noisy = null
        }
    }

    private fun pauseNow() {
        playing = false
        waiting = false
        player?.let { current -> if (ready) updatePlayer(current) { pause() } }
        publish()
    }

    private fun resume() {
        val current = player ?: return
        if (!takeFocus()) return
        playing = true
        waiting = !ready
        if (ready) updatePlayer(current) {
            if (duration > 0 && elapsed >= duration) seekTo(0)
            start()
        }
        publish()
    }

    /** What the lock screen, the notification shade and the headphones' buttons show and control. */
    private fun publish() {
        val context = context ?: return
        val message = message
        if (track == null || message == null || failed) { closeSession(); return }
        val media = session ?: MediaSession(context.applicationContext, "TeleGraph voice").also { created ->
            created.setCallback(object : MediaSession.Callback() {
                override fun onPlay() = play()
                override fun onPause() = pause()
                override fun onStop() { stop() }
                override fun onSeekTo(pos: Long) { seek(pos / 1000f); publish() }
            })
            session = created
        }
        val title = when {
            message.voice -> words("Voice message")
            message.round -> words("Video message")
            else -> message.title?.takeIf { it.isNotBlank() } ?: message.filename ?: words("Audio")
        }
        val artist = message.performer?.takeIf { it.isNotBlank() } ?: message.sender
        media.setMetadata(MediaMetadata.Builder()
            .putString(MediaMetadata.METADATA_KEY_TITLE, title)
            .putString(MediaMetadata.METADATA_KEY_ARTIST, artist)
            .putLong(MediaMetadata.METADATA_KEY_DURATION, (duration * 1000).toLong())
            .build())
        media.setPlaybackState(PlaybackState.Builder()
            .setActions(PlaybackState.ACTION_PLAY or PlaybackState.ACTION_PAUSE or PlaybackState.ACTION_PLAY_PAUSE or
                PlaybackState.ACTION_SEEK_TO or PlaybackState.ACTION_STOP)
            .setState(if (waiting) PlaybackState.STATE_BUFFERING else if (playing) PlaybackState.STATE_PLAYING else PlaybackState.STATE_PAUSED,
                (elapsed * 1000).toLong(), if (playing) 1f else 0f)
            .build())
        media.isActive = true
        TGAudioNotice.show(context, media, title, artist, playing, !playing && duration > 0 && elapsed >= duration, this, words)
    }

    private fun closeSession() {
        context?.let { TGAudioNotice.hide(it, this) }
        session?.let { it.isActive = false; it.release() }
        session = null
    }

    /** 5.1: whether it goes on while the app is not shown (TGAudioService): a voice message or a song that plays. */
    fun keepsPlaying(): Boolean = playing && track != null && message?.round != true

    /** The notification's and the headphones' ▶. */
    override fun play() { if (!playing && track != null) resume() }

    /** The notification's and the headphones' ⏸: the music that stopped for it goes on. */
    override fun pause() { if (playing) { pauseNow(); release(focusToo = true) } }

    fun toggle(track: Track, url: String, message: TGMessage, completed: (() -> Unit)? = null) {
        if (this.track != track || failed) {
            stop()
            this.track = track
            this.message = message
            if (!takeFocus()) { this.track = null; this.message = null; return }
            listenNoisy(true)
            playing = true
            waiting = true
            duration = (message.duration ?: 0).toFloat()
            val fresh = MediaPlayer().also { player = it }
            try {
                fresh.setAudioAttributes(attributes(message.voice || message.round))
                fresh.setDataSource(url)
                fresh.setOnPreparedListener {
                    if (player !== it) return@setOnPreparedListener
                    ready = true
                    duration = (it.duration / 1000f).coerceAtLeast(0f)
                    waiting = false
                    if (playing) updatePlayer(it) { start() }
                    publish()
                }
                fresh.setOnCompletionListener {
                    if (player === it) {
                        elapsed = duration
                        playing = false
                        waiting = false
                        release(focusToo = true)
                        publish()
                        completed?.invoke()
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
            publish()
            return
        }
        lent = false
        // Paused by the user: the music that stopped for it goes on.
        if (playing) { pauseNow(); release(focusToo = true) } else resume()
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
        publish()
    }

    suspend fun observe(onStarted: (Track) -> Unit = {}) {
        var reported: Track? = null
        while (track != null) {
            val current = player
            if (current != null && ready && playing) {
                updatePlayer(current) {
                    elapsed = currentPosition / 1000f
                    val item = track
                    if (item != null && item != reported && message?.voice == true && message?.mediaUnread == true &&
                        !waiting && isPlaying && elapsed > 0) {
                        reported = item
                        onStarted(item)
                    }
                }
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
        lent = false
        listenNoisy(false)
        release(focusToo = true)
    }

    private fun fail() {
        release()
        failed = true
        closeSession()
    }

    override fun stop() {
        release()
        track = null
        message = null
        failed = false
        elapsed = 0f
        duration = 0f
        closeSession()
    }
}

/** 5.1: the notification of the voice message or song playing, bound to its media session, with play/pause; it is
 *  the foreground notification of TGAudioService while it plays. */
internal object TGAudioNotice {
    fun show(context: Context, session: MediaSession, title: String, artist: String, playing: Boolean, over: Boolean,
             player: TGAudioControls, words: (String) -> String) {
        TGAudioService.channel(context, words("Audio"))
        val icon = context.resources.getIdentifier("ic_telegraph_notification", "drawable", context.packageName)
            .takeIf { it != 0 } ?: android.R.drawable.ic_media_play
        val open = context.packageManager.getLaunchIntentForPackage(context.packageName)?.let {
            PendingIntent.getActivity(context, TGAudioService.NOTICE, it, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        }
        // Its own button: before Android 13 the system draws only the notification's actions, not the session's.
        val toggle = Notification.Action.Builder(
            Icon.createWithResource(context, if (playing) android.R.drawable.ic_media_pause else android.R.drawable.ic_media_play),
            words(if (playing) "Pausar" else "Play"), TGAudioService.action(context, play = !playing)).build()
        val builder = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(context, TGAudioService.CHANNEL)
            else @Suppress("DEPRECATION") Notification.Builder(context)
        val notification = builder
            .setSmallIcon(icon)
            .setContentTitle(title)
            .setContentText(artist)
            .setContentIntent(open)
            .setDeleteIntent(TGAudioService.dismissed(context))
            .setOngoing(playing)
            .setOnlyAlertOnce(true)
            .setShowWhen(false)
            .setVisibility(Notification.VISIBILITY_PUBLIC)
            .addAction(toggle)
            .setStyle(Notification.MediaStyle().setMediaSession(session.sessionToken).setShowActionsInCompactView(0))
            .build()
        if (playing) TGAudioService.playing(context, notification, player) else TGAudioService.paused(context, notification, player, over)
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager ?: return
        if (Build.VERSION.SDK_INT >= 33 && ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED) return
        runCatching { manager.notify(TGAudioService.NOTICE, notification) }
    }

    fun hide(context: Context, player: TGAudioControls) = TGAudioService.ended(context, player)
}

internal val LocalTGChatAudio = staticCompositionLocalOf<TGChatAudio> { error("No chat audio scope") }

@Composable
internal fun TGChatAudioProvider(store: TGStore, content: @Composable () -> Unit) {
    val shell by store.state.collectAsState()
    val active = LocalTGChatActive.current
    val owner = LocalView.current.findViewTreeLifecycleOwner()
    val context = androidx.compose.ui.platform.LocalContext.current
    val audio = remember(store, shell.revision) { TGChatAudio(context.applicationContext, store::t) }
    DisposableEffect(audio, owner) {
        // 5.1: a voice message or a song that plays goes on when the screen goes off or the app is left
        // (TGAudioService); a round video, or one paused, still stops.
        val observer = LifecycleEventObserver { _, event -> if (event == Lifecycle.Event.ON_STOP && !audio.keepsPlaying()) audio.stop() }
        owner?.lifecycle?.addObserver(observer)
        onDispose {
            owner?.lifecycle?.removeObserver(observer)
            audio.stop()
        }
    }
    LaunchedEffect(audio, active) { if (!active) audio.stop() }
    LaunchedEffect(audio, audio.track) {
        val account = shell.account
        audio.observe { item -> store.conversation.played(item.peer, item.message, account) }
    }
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
        Text(text + if (message.voice && message.mediaUnread) " •" else "",
            style = theme.small(0.85f, ink).copy(fontFamily = FontFamily.Monospace))
        if (message.voice || message.round) {
            if (!(active && !failed && duration > 0)) Spacer(Modifier.weight(1f))
            TGTranscribeButton(store, message, ink, modern)
        }
    }
    if (active && message.profileSong && store.chats.state.value.chat(peer)?.kind != "secret") {
        val scope = androidx.compose.runtime.rememberCoroutineScope()
        var saving by remember(track) { mutableStateOf(false) }
        TextButton({
            if (!saving) {
                saving = true
                scope.launch { try { store.saveProfileSong(peer, message) } finally { saving = false } }
            }
        }, enabled = !saving) { Text(store.t("Add to profile"), style = theme.small(.9f, ink)) }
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
    // 5.1: an answer with no words (a silent message) spun for ever; it now says there is nothing.
    if (text.isEmpty() && message.transcript != null && !message.transcriptPending) {
        Text(store.t("Sin resultados."), style = theme.small(0.9f, ink.copy(alpha = 0.7f)), modifier = Modifier.padding(top = 2.dp))
    } else if (text.isEmpty()) {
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
