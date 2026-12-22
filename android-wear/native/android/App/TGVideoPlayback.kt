package org.tgas.nativeui

import android.content.Context
import android.graphics.Matrix
import android.view.TextureView
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.systemGestureExclusion
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.AbsoluteAlignment
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.common.VideoSize
import androidx.media3.exoplayer.ExoPlayer
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

/** The active player belongs to the chat, not a row, so the top controls keep working when scrolled away.
 * Muted loops and the trim preview are discarded as soon as their own surfaces leave composition. */
internal class TGVideoPlayback(context: Context, items: List<MediaItem>, private val audible: Boolean, loop: Boolean,
                               initiallyMuted: Boolean = false, onStarted: (() -> Unit)? = null) {
    var playing by mutableStateOf(true)
        private set
    var loading by mutableStateOf(true)
        private set
    var failed by mutableStateOf(false)
        private set
    var ended by mutableStateOf(false)
        private set
    var speed by mutableFloatStateOf(1f)
        private set
    private var frame by mutableStateOf(VideoSize.UNKNOWN)
    private var index by mutableIntStateOf(0)
    private var released = false
    /** Whether the player holds the audio focus (declared before init, which mutes). */
    private var focused = audible
    private val player = ExoPlayer.Builder(context.applicationContext)
        .setAudioAttributes(AudioAttributes.DEFAULT, audible)
        .setHandleAudioBecomingNoisy(audible).build()

    init {
        player.addListener(object : Player.Listener {
            private var started = onStarted
            override fun onIsPlayingChanged(isPlaying: Boolean) {
                if (!isPlaying || !audible || released || player.volume <= 0f) return
                started?.invoke()
                started = null
            }
            override fun onVideoSizeChanged(videoSize: VideoSize) { frame = videoSize }
            override fun onMediaItemTransition(mediaItem: MediaItem?, reason: Int) { index = player.currentMediaItemIndex }
            override fun onPlaybackStateChanged(state: Int) {
                loading = state == Player.STATE_BUFFERING
                ended = state == Player.STATE_ENDED
                if (ended) player.pause()
            }
            override fun onPlayWhenReadyChanged(playWhenReady: Boolean, reason: Int) { playing = playWhenReady }
            override fun onPlayerError(error: PlaybackException) {
                failed = true
                loading = false
                playing = false
            }
        })
        player.repeatMode = if (loop) Player.REPEAT_MODE_ALL else Player.REPEAT_MODE_OFF
        // The muted loop never becomes the audible player. Avoid allocating an audio decoder for it.
        if (!audible) player.trackSelectionParameters = player.trackSelectionParameters.buildUpon()
            .setTrackTypeDisabled(C.TRACK_TYPE_AUDIO, true).build()
        mute(initiallyMuted)
        playItems(items)
    }

    fun playItems(items: List<MediaItem>, autoplay: Boolean = true) {
        if (released) return
        failed = false
        index = 0
        if (!autoplay) player.pause()
        player.setMediaItems(items)
        player.prepare()
        if (autoplay) player.play()
    }

    fun previewAt(clips: List<TGVideoClip>, timeMs: Long) {
        if (released) return
        val (item, offset) = clips.previewFrame(timeMs)
        player.seekTo(item, offset)
    }

    fun previewTime(clips: List<TGVideoClip>): Long {
        if (released) return 0
        var ms = player.currentPosition
        for (i in 0 until minOf(player.currentMediaItemIndex, clips.size)) ms += clips[i].length
        return ms
    }

    fun pause() { if (!released) player.pause() }
    fun play() { if (!released) player.play() }

    /** 5.1: muted, it gives the sound back to the system, so the user's music goes on under a silent preview (the
     *  trim editor's video started muted and still paused the music). */
    fun mute(muted: Boolean) {
        if (released) return
        player.volume = if (muted) 0f else 1f
        if (audible && focused != !muted) {
            focused = !muted
            player.setAudioAttributes(AudioAttributes.DEFAULT, !muted)
        }
    }

    fun toggle() {
        if (released) return
        if (playing) player.pause() else {
            if (failed) {
                failed = false
                player.prepare()
            }
            if (player.playbackState == Player.STATE_ENDED) player.seekTo(0L)
            player.play()
        }
    }

    fun faster() {
        if (released) return
        speed = when (speed) { 1f -> 1.5f; 1.5f -> 2f; 2f -> 0.5f; else -> 1f }
        player.setPlaybackSpeed(speed)
    }

    val progress: Float get() = if (released || player.duration <= 0L) 0f
        else (player.currentPosition.toFloat() / player.duration).coerceIn(0f, 1f)

    fun seek(fraction: Float) {
        if (!released && player.duration > 0) player.seekTo((player.duration * fraction.coerceIn(0f, 1f)).toLong())
    }

    fun release() {
        if (!released) {
            released = true
            player.release()
        }
    }

    /** TextureView participates in Compose clipping and scrolling. Restore the source aspect ratio
     * before the square centre crop, also for the portrait takes in the recorder. */
    @Composable
    fun Picture(clips: List<TGVideoClip> = emptyList()) {
        val aspect = if (frame.height > 0) frame.width * frame.pixelWidthHeightRatio / frame.height else 1f
        val mirror = clips.getOrNull(index)?.mirror == true
        val transform = remember { Matrix() }
        fun fit(view: TextureView) {
            if (view.width == 0 || view.height == 0 || aspect <= 0f) return
            val relative = aspect * view.height / view.width
            val sx = maxOf(1f, relative) * if (mirror) -1 else 1
            view.setTransform(transform.apply {
                setScale(sx, maxOf(1f, 1f / relative), view.width / 2f, view.height / 2f)
            })
        }
        val update by rememberUpdatedState<(TextureView) -> Unit> { fit(it) }
        key(this) {
            AndroidView(factory = { host ->
                TextureView(host).apply {
                    addOnLayoutChangeListener { _, _, _, _, _, _, _, _, _ -> update(this) }
                    if (!released) player.setVideoTextureView(this)
                }
            }, modifier = Modifier.fillMaxSize(), update = { fit(it) },
                onRelease = { if (!released) player.clearVideoTextureView(it) })
        }
    }
}

internal class TGAudibleVideo(val message: TGMessage, val url: String, val player: TGVideoPlayback) {
    var inline by mutableStateOf(true)
        private set
    val visibility = TGVideoVisibility { inline = it }
}

/** The list area already excludes the composer and keyboard. Modern also deducts
 * the floating glass header before positioning the note or reporting visibility. */
@Composable
internal fun TGFloatingVideo(store: TGStore, modifier: Modifier) {
    val hub = LocalTGVideo.current
    val current = hub.audible ?: return
    val playback = current.player
    val scope = rememberCoroutineScope()
    Box(modifier.onGloballyPositioned {
        val area = it.boundsInWindow()
        current.visibility.viewport(area.top, area.bottom)
    }) {
        if (current.inline || playback.ended || playback.failed || !hub.foreground || hub.capture != null) return@Box
        BoxWithConstraints(Modifier.fillMaxSize().padding(10.dp)) {
            val side = minOf(126.dp, maxWidth, maxHeight)
            if (side < 64.dp) return@BoxWithConstraints
            val pixels = with(LocalDensity.current) { side.roundToPx() }
            val xmax = (constraints.maxWidth - pixels).coerceAtLeast(0).toFloat()
            val ymax = (constraints.maxHeight - pixels).coerceAtLeast(0).toFloat()
            var right by remember(current) { mutableStateOf(true) }
            var bottom by remember(current) { mutableStateOf(false) }
            var drag by remember(current, xmax, ymax) { mutableStateOf(Offset.Zero) }
            fun x() = ((if (right) xmax else 0f) + drag.x).coerceIn(0f, xmax)
            fun y() = ((if (bottom) ymax else 0f) + drag.y).coerceIn(0f, ymax)
            Box(Modifier.align(AbsoluteAlignment.TopLeft).absoluteOffset { IntOffset(x().roundToInt(), y().roundToInt()) }
                .size(side).pointerInput(current, xmax, ymax) {
                    detectDragGestures(onDragCancel = { drag = Offset.Zero }, onDragEnd = {
                        if (xmax > 0) right = x() >= xmax / 2
                        if (ymax > 0) bottom = y() >= ymax / 2
                        drag = Offset.Zero
                    }) { change, delta -> change.consume(); drag += delta }
                }) {
                val label = store.t("Video message")
                Box(Modifier.fillMaxSize().shadow(6.dp, CircleShape).clip(CircleShape).background(Color.Black)
                    .border(2.dp, Color.White.copy(alpha = 0.45f), CircleShape)
                    .semantics { contentDescription = label }
                    .clickable(role = Role.Button, onClickLabel = store.t(if (playback.playing) "Go to message" else "Play")) {
                        if (playback.playing) scope.launch { store.conversation.jump(current.message.id) }
                        else playback.toggle()
                    }, contentAlignment = Alignment.Center) {
                    playback.Picture()
                    if (!playback.playing) Icon(TGModernIcons.Play, null, Modifier.size(40.dp), tint = Color.White)
                    else if (playback.loading) CircularProgressIndicator(color = Color.White)
                    // This ring only paints progress. The whole surface remains draggable.
                    val progress = produceState(0f, playback, playback.playing) {
                        do {
                            value = playback.progress
                            delay(100)
                        } while (playback.playing)
                    }
                    Canvas(Modifier.fillMaxSize().padding(1.5.dp)) {
                        drawArc(Color.White, -90f, progress.value * 360f, false,
                            style = Stroke(3.dp.toPx(), cap = StrokeCap.Round))
                    }
                }
                IconButton(hub::stopPlayback, Modifier.align(Alignment.TopEnd)) {
                    Icon(Icons.Filled.Close, store.t("Cerrar"),
                        Modifier.size(26.dp).background(Color.Black.copy(alpha = 0.75f), CircleShape).padding(4.dp),
                        tint = Color.White)
                }
            }
        }
    }
}

@Composable
internal fun TGVideoBar(store: TGStore, chat: TGChat) {
    val hub = LocalTGVideo.current
    val current = hub.audible ?: return
    val playback = current.player
    val theme = LocalTGTheme.current
    val scope = rememberCoroutineScope()
    Row(Modifier.fillMaxWidth().background(theme.fill(theme.panel)).heightIn(min = 46.dp),
        verticalAlignment = Alignment.CenterVertically) {
        IconButton(playback::toggle) {
            Icon(if (playback.playing) TGModernIcons.Pause else TGModernIcons.Play,
                store.t(if (playback.playing) "Pause" else "Play"), tint = theme.controlStrong)
        }
        Text(store.t(if (playback.failed) "Media unavailable." else "Video message"), Modifier.weight(1f),
            style = theme.small(0.9f, theme.text, bold = true, brush = theme.textBrush), maxLines = 1, overflow = TextOverflow.Ellipsis)
        if (chat.kind != "secret") {
            IconButton({ scope.launch { store.conversation.transcribe(current.message) } }) {
                Icon(TGModernIcons.Waveform, store.t("Transcribe audio"), tint = theme.controlStrong)
            }
        }
        val label = store.t("Playback speed")
        TextButton(playback::faster, Modifier.semantics { contentDescription = label }) {
            Text(playback.speed.toString().removeSuffix(".0") + "×", color = theme.controlStrong)
        }
        IconButton(hub::stopPlayback) { Icon(Icons.Filled.Close, store.t("Cerrar"), tint = theme.controlStrong) }
    }
}

@Composable
private fun TGVideoProgress(playback: TGVideoPlayback) {
    var played by remember(playback) { mutableFloatStateOf(0f) }
    var seeking by remember(playback) { mutableStateOf<Float?>(null) }
    val dragging by remember(playback) { derivedStateOf { seeking != null } }
    LaunchedEffect(playback, playback.playing, playback.loading, dragging) {
        if (playback.loading || dragging) return@LaunchedEffect
        played = playback.progress
        while (playback.playing) {
            delay(40)
            played = playback.progress
        }
    }
    val accent = LocalTGTheme.current.controlStrong
    // Only the middle of the expanded ring reaches the screen edges. Leave Back available
    // above and below it, even on a narrow phone with the keyboard open.
    val protectedRadius = with(LocalDensity.current) { 66.dp.toPx() }
    Canvas(Modifier.fillMaxSize().systemGestureExclusion { layout ->
        val centre = layout.size.height / 2f
        val radius = minOf(centre, protectedRadius)
        Rect(0f, centre - radius, layout.size.width.toFloat(), centre + radius)
    }.semantics {
        progressBarRangeInfo = ProgressBarRangeInfo(seeking ?: played, 0f..1f)
        setProgress { value -> playback.seek(value); played = value; true }
    }.pointerInput(playback) {
        awaitEachGesture {
            val down = awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
            val centre = Offset(size.width / 2f, size.height / 2f)
            if ((down.position - centre).getDistance() !in (centre.x - 22.dp.toPx())..centre.x) return@awaitEachGesture
            down.consume()
            var last = videoAngle(down.position.x - centre.x, down.position.y - centre.y)
            seeking = last
            try {
                while (true) {
                    val point = awaitPointerEvent(PointerEventPass.Initial).changes.firstOrNull { it.id == down.id } ?: break
                    val delta = point.position - centre
                    point.consume()
                    last = videoAngle(delta.x, delta.y)
                    seeking = last
                    // Coalesce decoder seeks while the finger moves. Commit the exact position on release.
                    if (!point.pressed) {
                        playback.seek(last)
                        played = last
                        break
                    }
                }
            } finally { seeking = null }
        }
    }) {
        val shown = seeking ?: played
        val width = 4.dp.toPx()
        val path = Stroke(width, cap = StrokeCap.Round)
        val r = size.minDimension / 2f - width
        drawCircle(Color.White.copy(alpha = 0.45f), r, style = path)
        drawArc(accent, -90f, shown * 360f, false, topLeft = Offset(width, width),
            size = androidx.compose.ui.geometry.Size(r * 2, r * 2), style = path)
        val angle = shown * (Math.PI * 2)
        drawCircle(Color.White, width * 1.6f, center + Offset(kotlin.math.sin(angle).toFloat() * r, -kotlin.math.cos(angle).toFloat() * r))
    }
}

/** 5.1: which round video loops muted in a chat: the one most in view. Before, each note on screen built and ran
 *  its own player (decoders are few and heavy: frames dropped while scrolling past several of them). */
private class TGNoteLoops {
    private val shares = mutableStateMapOf<Any, Int>()
    val chosen: Any? by derivedStateOf { shares.entries.maxWithOrNull(compareBy({ it.value }, { System.identityHashCode(it.key) }))?.key }
    fun place(token: Any, share: Int) {
        if (share <= 0) shares.remove(token) else if (shares[token] != share) shares[token] = share
    }
}

private val noteLoops = java.util.WeakHashMap<TGVideoHub, TGNoteLoops>()

/** 5.1: the three fields of the store a round video depends on (it was composed again on any change of the state). */
private data class TGNoteShell(val resourceKey: Any?, val account: String?, val inlineMedia: Boolean)

@OptIn(ExperimentalFoundationApi::class)
@Composable
internal fun TGVideoNote(store: TGStore, chat: TGChat, message: TGMessage, menu: (() -> Unit)?, quickReact: () -> Unit) {
    val theme = LocalTGTheme.current
    val context = LocalContext.current
    val hub = LocalTGVideo.current
    val audio = LocalTGChatAudio.current
    val shell by remember(store) {
        store.state.map { TGNoteShell(it.resourceKey, it.account, it.inlineMedia) }.distinctUntilChanged()
    }.collectAsState(store.state.value.let { TGNoteShell(it.resourceKey, it.account, it.inlineMedia) })
    val loops = remember(hub) { noteLoops.getOrPut(hub) { TGNoteLoops() } }
    val url = remember(shell.resourceKey, shell.account, chat.id, message.id) {
        store.client.resource("/media", mapOf("peer" to chat.id.toString(), "id" to message.id.toString(),
            "thumb" to "0", "window_account" to shell.account.orEmpty()))
    }
    val current = hub.audible?.takeIf { it.url == url && menu != null }
    val active = current?.player
    val token = remember(url) { Any() }
    DisposableEffect(current, token) { onDispose { current?.visibility?.leave(token) } }
    DisposableEffect(loops, token) { onDispose { loops.place(token, 0) } }
    val size by animateDpAsState(if (active != null) 292.dp else 196.dp, theme.spring(), label = "video-note")
    var visible by remember(url) { mutableStateOf(false) }
    var loop by remember(url) { mutableStateOf<TGVideoPlayback?>(null) }
    // 5.1: no silent loops with reduced motion, Battery Saver or Data Saver on (the still picture with ▶ stays).
    val saving = rememberTGSaving()
    val autoplay = visible && loops.chosen === token && active == null && hub.foreground && hub.capture == null &&
        shell.inlineMedia && LocalTGChatActive.current && !theme.reduceMotion && !saving.battery && !saving.data
    LaunchedEffect(url, autoplay) {
        if (autoplay) {
            delay(160) // Skip prefetched rows and those moving quickly past the viewport.
            val idle = TGVideoPlayback(context, listOf(MediaItem.fromUri(url)), audible = false, loop = true)
            loop = idle
            try { kotlinx.coroutines.awaitCancellation() } finally { loop = null; idle.release() }
        }
    }
    val playback = active ?: loop
    val toggle = {
        if (active == null) {
            audio.stop()
            hub.stopPlayback()
            val account = shell.account
            hub.audible = TGAudibleVideo(message, url,
                TGVideoPlayback(context, listOf(MediaItem.fromUri(url)), audible = true, loop = false) {
                    store.conversation.played(chat.id, message.id, account)
                })
        } else active.toggle()
    }
    Box(Modifier.widthIn(max = size).fillMaxWidth().aspectRatio(1f)
        .onGloballyPositioned {
            val rect = it.boundsInWindow()
            visible = rect.height >= it.size.height * 0.35f
            // In steps of a tenth, so scrolling does not change the choice on every frame.
            loops.place(token, if (visible && it.size.height > 0) (rect.height * 10 / it.size.height).roundToInt() else 0)
            current?.visibility?.place(token, rect.top, rect.bottom, it.size.height.toFloat())
        }
        .then(if (menu == null) Modifier else Modifier.combinedClickable(role = Role.Button, onClick = toggle,
            onLongClick = menu, onDoubleClick = quickReact, onLongClickLabel = store.t("More options"),
            onClickLabel = store.t(if (active?.playing == true) "Pause" else "Play")))) {
        Box(Modifier.fillMaxSize().padding(4.dp).clip(CircleShape).background(Color.Black.copy(alpha = 0.65f)),
            contentAlignment = Alignment.Center) {
            if (playback != null && !playback.failed && current?.inline != false) playback.Picture()
            if (active != null && playback?.loading == true) CircularProgressIndicator(color = Color.White)
            else if (active?.playing == false || playback == null || playback.failed) {
                Icon(TGModernIcons.Play, store.t("Play"), Modifier.size(44.dp), tint = Color.White)
            }
        }
        if (active != null && menu != null) TGVideoProgress(active)
        Row(Modifier.align(Alignment.BottomStart).background(Color.Black.copy(alpha = 0.64f), CircleShape)
            .padding(horizontal = 8.dp, vertical = 3.dp).semantics { contentDescription = store.t("Video message") },
            verticalAlignment = Alignment.CenterVertically) {
            if (active == null) Icon(TGModernIcons.Muted, null, Modifier.size(15.dp), tint = Color.White)
            val duration = remember(message.duration) { videoClock((message.duration ?: 0) * 1000L, precise = false) }
            Text(duration + if (message.mediaUnread) " •" else "", style = theme.small(0.78f, Color.White))
        }
    }
}
