package org.tgas.nativeui

import android.Manifest
import android.content.pm.PackageManager
import android.media.MediaMetadataRetriever
import android.os.Build
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.view.PreviewView
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.scale
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.key.*
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.findViewTreeLifecycleOwner
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.withContext

internal class TGVideoHub {
    var capture by mutableStateOf<TGVideoCapture?>(null)
    var audible by mutableStateOf<TGAudibleVideo?>(null)
    var foreground by mutableStateOf(true)
    var video by mutableStateOf(false)

    fun stopPlayback() {
        audible?.player?.release()
        audible = null
    }
    fun close() {
        capture?.cancel()
        stopPlayback()
    }
}

internal val LocalTGVideo = staticCompositionLocalOf<TGVideoHub> { error("Video outside chat") }

/** Keep the composer in the same window and in the pointer chain while revealing the camera.
 * A modal dialog would steal the finger, preventing both slide gestures. */
@Composable
internal fun TGVideoLayer(store: TGStore, conversation: TGConversationState?, content: @Composable () -> Unit) {
    val active = LocalTGChatActive.current
    val owner = LocalView.current.findViewTreeLifecycleOwner()
    val hub = remember(store, conversation?.account, conversation?.peer, conversation?.threadRoot) { TGVideoHub() }
    DisposableEffect(hub, owner) {
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_RESUME -> hub.foreground = true
                Lifecycle.Event.ON_PAUSE -> {
                    hub.foreground = false
                    hub.capture?.pause()
                    hub.stopPlayback()
                }
                else -> Unit
            }
        }
        owner?.lifecycle?.addObserver(observer)
        onDispose {
            owner?.lifecycle?.removeObserver(observer)
            hub.close()
        }
    }
    // 5.1: a call that starts ringing stops the recording (kept, to review) and the note playing, as in Telegram:
    // the camera and the microphone went on under the call.
    val calling by remember(store) { store.calls.state.map { it.call != null }.distinctUntilChanged() }
        .collectAsState(store.calls.state.value.call != null)
    LaunchedEffect(hub, calling) {
        if (calling) {
            hub.capture?.pause()
            hub.stopPlayback()
        }
    }
    val session = hub.capture
    LaunchedEffect(active, session, conversation?.canWrite) {
        if (!active || (session != null && (conversation == null || !session.matches(conversation)))) hub.close()
    }
    CompositionLocalProvider(LocalTGVideo provides hub) {
        Box(Modifier.fillMaxSize()) {
            Box(Modifier.fillMaxSize().then(if (session == null) Modifier else Modifier.blur(18.dp).clearAndSetSemantics {})) {
                content()
            }
            if (session != null) {
                BackHandler { if (session.phase != TGCameraPhase.SENDING) session.cancel() }
                TGVideoOverlay(store, session, hub.foreground)
            }
        }
    }
}

@Composable
internal fun TGVideoButton(store: TGStore, conversation: TGConversationState, modern: Boolean, secret: Boolean, voice: () -> Unit) {
    val theme = LocalTGTheme.current
    val hub = LocalTGVideo.current
    val audio = LocalTGChatAudio.current
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    val keyboard = LocalSoftwareKeyboardController.current
    val permissions = remember { arrayOf(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO) }
    val request = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        val granted = permissions.all { context.checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }
        store.showToast(store.t(if (granted) "Hold to record" else "Allow camera and microphone access"))
    }
    val enabled = conversation.uploading == 0 && !conversation.awaitingThread
    val video = hub.video && !secret
    val tap: () -> Unit = { if (secret) voice() else hub.video = !hub.video }
    val begin: (Boolean) -> TGVideoCapture? = { lock ->
        keyboard?.hide()
        audio.stop()
        hub.stopPlayback()
        haptic.performHapticFeedback(HapticFeedbackType.LongPress)
        when {
            !video -> { voice(); null }
            permissions.any { context.checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED } -> {
                request.launch(permissions)
                null
            }
            else -> TGVideoCapture(context.applicationContext, store, scope, conversation) { hub.capture = null }.also {
                it.locked = lock
                hub.capture = it
            }
        }
    }
    val currentTap by rememberUpdatedState(tap)
    val currentBegin by rememberUpdatedState(begin)
    val label = store.t(if (video) "Video message" else "Voice message")
    val hint = store.t("Hold to record")
    var origin by remember { mutableStateOf(Offset.Zero) }
    val gestures = Modifier.systemGestureExclusion().onGloballyPositioned { origin = it.positionInRoot() }
        .semantics {
            role = Role.Button
            contentDescription = label
            onClick { currentTap(); true }
            onLongClick(hint) { currentBegin(true); true }
        }
        .onKeyEvent {
            if (it.type == KeyEventType.KeyUp && (it.key == Key.Enter || it.key == Key.Spacebar)) {
                if (it.isShiftPressed) currentBegin(true) else currentTap()
                true
            } else false
        }.focusable()
        .pointerInput(hub, video) {
            awaitEachGesture {
                val down = awaitFirstDown()
                val initial = down.position + origin
                down.consume()
                // Keep following the initial finger outside the button. Crossing its edge on
                // the way up to the lock must not make a short hold look like a cancelled tap.
                val ended = withTimeoutOrNull(280L) {
                    var tap = false
                    while (true) {
                        val change = awaitPointerEvent().changes.firstOrNull { it.id == down.id } ?: break
                        if (change.isConsumed) break
                        change.consume()
                        if (!change.pressed) {
                            tap = (change.position - down.position).getDistance() <= viewConfiguration.touchSlop
                            break
                        }
                    }
                    tap
                }
                if (ended != null) {
                    if (ended) currentTap()
                    return@awaitEachGesture
                }
                val recording = currentBegin(false) ?: return@awaitEachGesture
                var resolved = false
                try {
                    while (true) {
                        val change = awaitPointerEvent().changes.firstOrNull { it.id == down.id } ?: break
                        if (change.isConsumed) break
                        val delta = change.position + origin - initial
                        recording.slide = Offset(delta.x / density, delta.y / density)
                        change.consume()
                        when (videoDrag(delta.x / density, delta.y / density)) {
                            TGVideoDrag.CANCEL -> {
                                resolved = true
                                recording.cancel()
                                break
                            }
                            TGVideoDrag.LOCK -> {
                                resolved = true
                                recording.locked = true
                                haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                                break
                            }
                            TGVideoDrag.HOLD -> if (!change.pressed) {
                                resolved = true
                                recording.releaseFinger()
                                break
                            }
                        }
                    }
                } finally {
                    if (!resolved && !recording.locked) recording.cancel()
                }
            }
        }
    Box(Modifier.size(if (modern) 46.dp else 42.dp).clip(if (modern) CircleShape else theme.buttonShape)
        .background(if (modern) theme.strong else theme.panel).then(if (enabled) gestures else Modifier.semantics { disabled() }),
        contentAlignment = Alignment.Center) {
        Icon(if (video) TGModernIcons.Videocam else TGModernIcons.Mic, null, Modifier.size(23.dp),
            tint = if (modern) theme.background else theme.strong)
    }
}

private val noteBlue = Color(0xff248be8)
private val glass = Color.Black.copy(alpha = 0.62f)
private val sendVideoIcon by lazy {
    ImageVector.Builder("Send", 24.dp, 24.dp, 24f, 24f)
        .addPath(addPathNodes("M11,21V7L5,13L3.5,11.5L12,3L20.5,11.5L19,13L13,7V21Z"), fill = SolidColor(Color.Black)).build()
}
private val flashIcon by lazy {
    ImageVector.Builder("Flash", 24.dp, 24.dp, 24f, 24f)
        .addPath(addPathNodes("M7,2h11l-5,8h5L7,23l2,-10H5z"), fill = SolidColor(Color.Black)).build()
}

/** Playback of the local takes is independent of whether Send will include their audio. */
private class TGReviewHead {
    var listening by mutableStateOf(false)
    var running by mutableStateOf(true)
    var scrub by mutableStateOf<Long?>(null)
    var elapsed by mutableLongStateOf(0L)
    var stoppedAt = 0L

    fun position(session: TGVideoCapture): Long =
        (scrub ?: (session.start + elapsed)).coerceIn(session.start, session.end)
}

@Composable
private fun TGVideoOverlay(store: TGStore, session: TGVideoCapture, foreground: Boolean) {
    val owner = LocalView.current.findViewTreeLifecycleOwner() ?: return
    val review = session.phase == TGCameraPhase.REVIEW
    val sending = session.phase == TGCameraPhase.SENDING
    val finishing = session.phase == TGCameraPhase.FINISHING
    val head = remember(session, review, foreground) { TGReviewHead() }
    val textColor = if (session.screenLight) Color.Black else Color.White
    val shade = if (session.screenLight) Color.White else Color.Black.copy(alpha = 0.60f)
    val selector = remember { MutableInteractionSource() }
    // A single clock for the ring and the hundredths. The camera and controls do not read it.
    val ticking = foreground && !review && !sending && session.ready
    val time = produceState(0L, session, ticking) {
        value = session.currentMs
        var previous = 0L
        while (ticking) withFrameMillis { frame ->
            if (frame - previous >= 30L) {
                value = session.currentMs
                previous = frame
            }
        }
    }
    Column(Modifier.fillMaxSize().background(shade)
        .clickable(interactionSource = selector, indication = null, onClick = {})
        .padding(12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        BoxWithConstraints(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
            val diameter = minOf(maxWidth, maxHeight, 420.dp)
            Box(Modifier.size(diameter), contentAlignment = Alignment.Center) {
                Box(Modifier.fillMaxSize().padding(8.dp).clip(CircleShape).background(Color.Black), contentAlignment = Alignment.Center) {
                    when {
                        sending -> Text(store.t("Enviando..."), color = Color.White)
                        review -> if (foreground) TGVideoReview(session, store, head)
                        else -> key(session.clips.size) {
                            AndroidView(factory = { host ->
                                PreviewView(host).apply {
                                    implementationMode = PreviewView.ImplementationMode.COMPATIBLE
                                    scaleType = PreviewView.ScaleType.FILL_CENTER
                                    session.open(owner, this)
                                }
                            }, modifier = Modifier.fillMaxSize())
                        }
                    }
                    if ((!review && !session.ready && !sending) || finishing) CircularProgressIndicator(color = Color.White)
                }
                if (sending) CircularProgressIndicator(Modifier.fillMaxSize(), color = noteBlue)
                else CircularProgressIndicator(progress = {
                    if (review) (head.position(session) - session.start).toFloat() / session.currentMs.coerceAtLeast(1)
                    else time.value.toFloat() / VIDEO_NOTE_MAX_MS
                }, Modifier.fillMaxSize().padding(2.dp), color = noteBlue, strokeWidth = 5.dp, trackColor = Color.White.copy(alpha = 0.28f))
            }
        }
        if (review) {
            CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Ltr) {
                TGVideoTrim(store, session, head)
            }
            Spacer(Modifier.height(12.dp))
        }
        if (!sending) {
            Box(Modifier.fillMaxWidth().height(56.dp)) {
                if (!review) {
                    IconButton(session::light, Modifier.align(Alignment.CenterStart).background(glass, CircleShape),
                        enabled = session.ready && !finishing) {
                        Icon(flashIcon, store.t("Flash"), tint = if (session.flash) Color.Yellow else Color.White)
                    }
                }
                if (!review && session.locked) {
                    IconButton(session::pause, Modifier.align(Alignment.CenterEnd).background(glass, CircleShape),
                        enabled = session.ready && !finishing) {
                        Icon(TGModernIcons.Pause, store.t("Pause"), tint = Color.White)
                    }
                } else if (!review) {
                    Column(Modifier.align(Alignment.CenterEnd).offset {
                        IntOffset(0, session.slide.y.coerceIn(-68f, 0f).dp.roundToPx())
                    }.background(glass, CircleShape).padding(10.dp),
                        horizontalAlignment = Alignment.CenterHorizontally) {
                        Icon(Icons.Filled.KeyboardArrowUp, null, Modifier.size(16.dp), tint = Color.White)
                        Icon(Icons.Filled.Lock, store.t("Lock recording"), Modifier.size(20.dp), tint = Color.White)
                    }
                }
                TGVideoClock(session, time, Modifier.align(Alignment.Center))
            }
            Spacer(Modifier.height(6.dp))
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                if (review) {
                    IconButton(session::cancel, Modifier.background(glass, CircleShape)) {
                        Icon(Icons.Filled.Delete, store.t("Delete"), tint = Color(0xffff6666))
                    }
                    IconButton({
                        session.muted = !session.muted
                        head.listening = !session.muted
                    }, Modifier.background(glass, CircleShape)) {
                        Icon(if (session.muted) TGModernIcons.Muted else TGModernIcons.Sound,
                            store.t(if (session.muted) "Unmute" else "Mute"), tint = Color.White)
                    }
                    Spacer(Modifier.weight(1f))
                    IconButton(session::resume, Modifier.background(glass, CircleShape),
                        enabled = session.currentMs + VIDEO_NOTE_MIN_MS <= VIDEO_NOTE_MAX_MS) {
                        Icon(TGModernIcons.Videocam, store.t("Continue recording"),
                            tint = if (session.currentMs + VIDEO_NOTE_MIN_MS <= VIDEO_NOTE_MAX_MS) Color.White else Color.Gray)
                    }
                } else {
                    IconButton(session::switchLens, Modifier.background(glass, CircleShape),
                        enabled = !finishing && session.canSwitch && session.ready) {
                        Icon(Icons.Filled.Refresh, store.t("Switch camera"), tint = if (session.canSwitch) Color.White else Color.Gray)
                    }
                    if (session.locked) {
                        TextButton(session::cancel, Modifier.weight(1f)) {
                            Text(store.t("Cancelar"), color = textColor, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                    } else Box(Modifier.weight(1f).clipToBounds(), contentAlignment = Alignment.Center) {
                        Text("‹ " + store.t("Slide to cancel"),
                            Modifier.offset { IntOffset(session.slide.x.coerceIn(-45f, 0f).dp.roundToPx(), 0) },
                            color = textColor, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
                if (session.locked || review) {
                    IconButton(session::send, Modifier.size(52.dp).background(noteBlue, CircleShape),
                        enabled = !finishing && (review || session.ready)) {
                        Icon(sendVideoIcon, store.t("Send"), Modifier.size(34.dp), tint = Color.White)
                    }
                } else {
                    Box(Modifier.size(52.dp).background(noteBlue, CircleShape), contentAlignment = Alignment.Center) {
                        Icon(TGModernIcons.Videocam, null, tint = Color.White)
                    }
                }
            }
        }
    }
}

@Composable
private fun TGVideoClock(session: TGVideoCapture, time: State<Long>, modifier: Modifier) {
    val reviewing = session.phase == TGCameraPhase.REVIEW
    Row(modifier.background(glass, CircleShape).padding(horizontal = 14.dp, vertical = 7.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (!reviewing) Box(Modifier.size(10.dp).background(Color.Red, CircleShape))
        Text(videoClock(if (reviewing) session.currentMs else time.value), color = Color.White, fontFamily = FontFamily.Monospace, fontSize = 17.sp)
    }
}

@Composable
private fun TGVideoReview(session: TGVideoCapture, store: TGStore, head: TGReviewHead) {
    val context = LocalContext.current
    val source = session.clips
    var playback by remember(source) { mutableStateOf<TGVideoPlayback?>(null) }
    var selected by remember(source) { mutableStateOf(source) }
    LaunchedEffect(source, head) {
        try {
            // A drag needs the full timeline, even frames outside the old cut. Rebuild the
            // clipped playlist once on release so each loop respects the exact audio bounds.
            snapshotFlow { Triple(session.start, session.end, head.scrub) }.collectLatest { (start, end, scrub) ->
                val next = if (scrub == null) source.trimmed(start, end) else source
                val player = playback
                if (player == null) {
                    playback = TGVideoPlayback(context, next.map { it.item() }, audible = true, loop = true,
                        initiallyMuted = !head.listening)
                } else if (selected != next) {
                    player.playItems(next.map { it.item() }, autoplay = false)
                }
                selected = next
                val engine = playback ?: return@collectLatest
                if (scrub != null) {
                    engine.pause()
                    engine.previewAt(source, scrub)
                } else {
                    head.elapsed = if (head.running) 0L else (head.stoppedAt - start).coerceIn(0L, end - start)
                    engine.previewAt(next, head.elapsed)
                    if (head.running) engine.play()
                }
            }
        } finally {
            playback?.release()
            playback = null // 5.1: never drawn or driven again once released.
        }
    }
    val player = playback
    val listen = !head.listening && !session.muted && player?.failed != true
    val action = if (listen) "Unmute" else if (head.running) "Pause" else "Play"
    Box(Modifier.fillMaxSize().clickable(enabled = player != null && head.scrub == null,
        role = Role.Button, onClickLabel = store.t(action)) {
        if (listen) {
            head.listening = true
            head.running = true
            player?.previewAt(selected, 0)
            player?.play()
        } else {
            player?.toggle()
            head.running = player?.playing == true
        }
    }, contentAlignment = Alignment.Center) {
        if (player == null) CircularProgressIndicator(color = Color.White)
        else {
            LaunchedEffect(player, head.listening) { player.mute(!head.listening) }
            LaunchedEffect(player, selected, player.playing, head.scrub != null) {
                while (player.playing && head.scrub == null) {
                    head.elapsed = player.previewTime(selected)
                    delay(33)
                }
            }
            player.Picture(selected)
            if (!player.playing && head.scrub == null)
                Icon(TGModernIcons.Play, store.t("Play"), Modifier.size(44.dp), tint = Color.White)
            if (!head.listening) Icon(TGModernIcons.Muted, null, Modifier.align(Alignment.BottomCenter)
                .padding(bottom = 16.dp).size(28.dp).background(glass, CircleShape).padding(6.dp), tint = Color.White)
        }
    }
}

private suspend fun timelineFrames(clips: List<TGVideoClip>): List<ImageBitmap?> = withContext(Dispatchers.IO) {
    // Frames are requested in order. Release each decoder before moving to the next take.
    var reader: MediaMetadataRetriever? = null
    var source = 0
    var base = 0L
    val total = clips.durationMs()
    try {
        List(9) { index ->
            currentCoroutineContext().ensureActive()
            runCatching {
                val time = (2 * index + 1) * total / 18
                while (time >= base + clips[source].length) {
                    base += clips[source++].length
                    runCatching { reader?.release() }
                    reader = null
                }
                val clip = clips[source]
                val decoder = reader ?: MediaMetadataRetriever().also {
                    try {
                        it.setDataSource(clip.file.absolutePath)
                        reader = it
                    } catch (error: Exception) {
                        it.release()
                        throw error
                    }
                }
                val at = (clip.from + time - base) * 1000
                val bitmap = if (Build.VERSION.SDK_INT >= 27)
                    decoder.getScaledFrameAtTime(at, MediaMetadataRetriever.OPTION_CLOSEST, 128, 128)
                else decoder.getFrameAtTime(at, MediaMetadataRetriever.OPTION_CLOSEST)?.let { frame ->
                    val scale = 128f / maxOf(frame.width, frame.height)
                    android.graphics.Bitmap.createScaledBitmap(frame, (frame.width * scale).toInt().coerceAtLeast(1),
                        (frame.height * scale).toInt().coerceAtLeast(1), true).also { if (frame !== it) frame.recycle() }
                }
                bitmap?.asImageBitmap()
            }.getOrNull()
        }
    } finally { runCatching { reader?.release() } }
}

@Composable
private fun TGVideoTrim(store: TGStore, session: TGVideoCapture, head: TGReviewHead) {
    val clips = session.clips
    val duration = session.clipsMs
    val frames by produceState<List<ImageBitmap?>>(emptyList(), clips) { value = timelineFrames(clips) }
    val first = session.start.toFloat() / duration
    val last = session.end.toFloat() / duration
    BoxWithConstraints(Modifier.fillMaxWidth().height(56.dp).clip(RoundedCornerShape(9.dp)).background(glass)) {
        Row(Modifier.fillMaxSize().padding(horizontal = 12.dp)) {
            frames.forEachIndexed { index, frame ->
                Box(Modifier.weight(1f).fillMaxHeight()) {
                    val clip = clips.previewFrame((2 * index + 1) * duration / 18).first
                    if (frame != null) Image(frame, null, Modifier.fillMaxSize()
                        .scale(if (clips[clip].mirror) -1f else 1f, 1f), contentScale = ContentScale.Crop)
                }
            }
        }
        Canvas(Modifier.fillMaxSize().systemGestureExclusion().pointerInput(clips, head) {
            awaitEachGesture {
                val down = awaitFirstDown()
                val width = (size.width - 24.dp.toPx()).coerceAtLeast(1f)
                val drag = TGVideoTrimDrag(session.start, session.end, duration, down.position.x / density - 12, width / density)
                down.consume()
                try {
                    while (true) {
                        val change = awaitPointerEvent().changes.firstOrNull { it.id == down.id } ?: break
                        val range = drag.moved(((change.position.x - down.position.x) / width * duration).toLong())
                        session.trim(range.first, range.last)
                        head.stoppedAt = if (drag.trailing) maxOf(range.first, range.last - 33) else range.first
                        head.scrub = head.stoppedAt
                        change.consume()
                        if (!change.pressed) break
                    }
                } finally { head.scrub = null }
            }
        }) {
            val w = size.width
            val h = size.height
            val handle = 12.dp.toPx()
            val span = (w - handle * 2).coerceAtLeast(0f)
            val low = handle + first * span
            val high = handle + last * span
            drawRect(glass, size = size.copy(width = low))
            drawRect(glass, Offset(high, 0f), size.copy(width = w - high))
            drawRect(noteBlue, Offset(low, 0f), size.copy(width = high - low), style = androidx.compose.ui.graphics.drawscope.Stroke(5.dp.toPx()))
            val cursor = handle + head.position(session).toFloat() / duration * span
            drawLine(Color.White, Offset(cursor, 0f), Offset(cursor, h), 2.dp.toPx())
            listOf(low - handle, high).forEach { at ->
                val x = at.coerceIn(0f, maxOf(0f, w - handle))
                drawRect(noteBlue, Offset(x, 0f), size.copy(width = handle))
                drawLine(Color.White, Offset(x + handle / 2, h * 0.3f), Offset(x + handle / 2, h * 0.7f), 2.dp.toPx())
            }
        }
        val width = maxWidth
        listOf(true, false).forEach { left ->
            val position = if (left) first else last
            Box(Modifier.offset(x = (width - 24.dp) * position).size(24.dp, 56.dp).semantics {
                contentDescription = store.t(if (left) "Trim start" else "Trim end")
                progressBarRangeInfo = ProgressBarRangeInfo(position, 0f..1f)
                setProgress { value ->
                    val time = (duration * value).toLong()
                    if (left) session.trim(minOf(time, session.end - VIDEO_NOTE_MIN_MS), session.end)
                    else session.trim(session.start, time)
                    true
                }
            })
        }
    }
}
