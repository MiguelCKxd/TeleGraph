package org.tgas.nativeui

import android.Manifest
import android.content.Intent
import android.view.TextureView
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.view.PreviewView
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.unit.IntOffset
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.compose.ui.window.SecureFlagPolicy
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.findViewTreeLifecycleOwner
import java.io.File
import kotlinx.coroutines.*

@Composable
internal fun TGStoryCreator(store: TGStore, stories: TGStories, modern: Boolean, gone: () -> Unit) {
    TGModernMaterial { TGStoryWindow(store, stories, modern, gone) }
}

@Composable
private fun TGStoryWindow(store: TGStore, stories: TGStories, modern: Boolean, gone: () -> Unit) {
    val shell by store.state.collectAsState()
    val owner = shell.account ?: return
    val scope = rememberCoroutineScope()
    val studio = remember(stories, owner) { TGStoryStudio(store, stories, owner, scope, modern, gone) }
    val theme = LocalTGTheme.current
    val lifecycle = LocalView.current.findViewTreeLifecycleOwner()?.lifecycle
    var visible by remember { mutableStateOf(lifecycle?.currentState?.isAtLeast(Lifecycle.State.RESUMED) == true) }
    DisposableEffect(studio, lifecycle) {
        val observer = LifecycleEventObserver { _, _ ->
            visible = lifecycle?.currentState?.isAtLeast(Lifecycle.State.RESUMED) == true
        }
        lifecycle?.addObserver(observer)
        onDispose { lifecycle?.removeObserver(observer); studio.release() }
    }
    if (!studio.current()) {
        LaunchedEffect(studio) { gone() }
        return
    }
    LaunchedEffect(studio, studio.plan.peer, studio.retry) { studio.load(studio.plan.peer) }
    LaunchedEffect(studio.streamToken, visible) { if (visible) studio.status(studio.streamToken) }
    val camera = !studio.stream && studio.media == null
    Dialog(studio::back, DialogProperties(usePlatformDefaultWidth = false, dismissOnClickOutside = false,
        securePolicy = if (studio.stream) SecureFlagPolicy.SecureOn else SecureFlagPolicy.Inherit)) {
        Box(Modifier.fillMaxSize().background(if (camera) Color.Black else theme.background).imePadding()) {
            when {
                camera -> TGStoryShoot(studio, visible)
                else -> TGStoryReview(studio, visible)
            }
            if (studio.busy) Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = .4f))
                .clickable(interactionSource = null, indication = null) {}, contentAlignment = Alignment.Center) {
                CircularProgressIndicator(color = theme.strong)
            }
        }
        if (studio.error.isNotEmpty()) AlertDialog({ studio.error = "" }, text = { Text(studio.error) },
            confirmButton = { TextButton({ studio.error = "" }) { Text(store.t("Cerrar")) } })
    }
}

@Composable
private fun TGStoryShoot(s: TGStoryStudio, visible: Boolean) {
    val t = s.t
    val context = LocalContext.current
    val owner = LocalView.current.findViewTreeLifecycleOwner()
    val calls by s.store.calls.state.collectAsState()
    var video by remember { mutableStateOf(false) }
    var selfie by remember { mutableStateOf(false) }
    var dual by remember { mutableStateOf(false) }
    val positions = remember(context) { context.getSharedPreferences("tg.story.inset", 0) }
    var layout by remember(positions) {
        mutableStateOf(runCatching {
            val shape = TGInsetShape.entries.firstOrNull { it.key == positions.getString("shape", null) }
            TGStoryInset(shape ?: TGInsetShape.Rectangle, positions.getFloat("x", .8f), positions.getFloat("y", .81f)).bounded()
        }.getOrDefault(TGStoryInset()))
    }
    fun saveLayout(value: TGStoryInset) {
        layout = value.bounded()
        positions.edit().putString("shape", layout.shape.key).putFloat("x", layout.x).putFloat("y", layout.y).apply()
    }
    var fixedVideo by remember { mutableStateOf(false) }
    val adjustableVideo = video && dual && !fixedVideo
    val adjustable = dual && (!video || !fixedVideo)
    val refusedDual = remember { mutableStateListOf<Boolean>() }
    var failed by remember { mutableStateOf(false) }
    var ask by remember { mutableStateOf(false) }
    fun has(permission: String) = context.checkSelfPermission(permission) == PackageManager.PERMISSION_GRANTED
    var cameraGranted by remember { mutableStateOf(has(Manifest.permission.CAMERA)) }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        ask = true
        cameraGranted = has(Manifest.permission.CAMERA)
        if (!granted && cameraGranted) s.error = t("Allow microphone access in Settings.")
    }
    LaunchedEffect(visible) {
        if (visible) {
            cameraGranted = has(Manifest.permission.CAMERA)
            if (!cameraGranted && !ask) {
                ask = true
                permission.launch(Manifest.permission.CAMERA)
            }
        }
    }
    val result: (Uri?) -> Unit = { uri ->
        if (uri != null) s.run {
            val item = withContext(NonCancellable + Dispatchers.IO) { tgStoryImport(context, uri) }
            s.receive(context, item)
        }
    }
    val gallery = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia(), result)
    val files = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument(), result)
    val allowed = visible && cameraGranted && owner != null && !failed && calls.call == null && calls.group == null
    val camera = remember(allowed, owner, selfie, dual, video, adjustableVideo) {
        TGStoryCamera(context, { shots, duration ->
            if (s.busy || !s.current()) shots.forEach { it.delete() }
            else s.run {
                if (duration > 0) s.receive(context, TGStorySource(shots.single(), duration))
                else {
                    val snapshot = layout.takeIf { shots.size > 1 }
                    val photo = try {
                        withContext(NonCancellable + Dispatchers.IO) { tgStoryEncode(context, shots, 1, snapshot) }
                    } finally { shots.forEach { it.delete() } }
                    s.receive(context, TGStorySource(photo))
                }
            }
        }, { concurrent ->
            if (concurrent && adjustableVideo) {
                fixedVideo = true
                s.error = t("Unavailable on this device.")
            } else if (concurrent) {
                refusedDual.add(video)
                dual = false
                s.error = t("Unavailable on this device.")
            } else failed = true
        })
    }
    val primary = remember(camera) { PreviewView(context).also { it.implementationMode = PreviewView.ImplementationMode.COMPATIBLE } }
    val inset = remember(camera) { if (dual && !video) PreviewView(context).also { it.implementationMode = PreviewView.ImplementationMode.COMPATIBLE } else null }
    val movie = remember(camera) { if (adjustableVideo) TextureView(context) else null }
    SideEffect { camera.move(layout) }
    DisposableEffect(camera) {
        if (allowed) camera.bind(owner, primary, inset, video, selfie, dual, movie, layout)
        onDispose { camera.release() }
    }
    val busy = camera.recording || s.busy
    val theme = LocalTGTheme.current
    val latest by rememberUpdatedState(s.media)
    val shot: () -> Unit = {
        if (camera.recording) camera.finish()
        else if (!video) camera.snap()
        else if (has(Manifest.permission.RECORD_AUDIO)) camera.start()
        else permission.launch(Manifest.permission.RECORD_AUDIO)
    }
    val actions: @Composable () -> Unit = {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.SpaceEvenly) {
            IconButton({
                try {
                    gallery.launch(PickVisualMediaRequest(if (s.layout == 1) ActivityResultContracts.PickVisualMedia.ImageAndVideo
                        else ActivityResultContracts.PickVisualMedia.ImageOnly))
                } catch (_: Exception) { s.error = t("Unavailable on this device.") }
            }, enabled = !busy) { Icon(TGModernIcons.Photos, t("Photo library"), tint = Color.White) }
            IconButton({
                try { files.launch(if (s.layout == 1) arrayOf("image/*", "video/*") else arrayOf("image/*")) }
                catch (_: Exception) { s.error = t("Unavailable on this device.") }
            }, enabled = !busy) { Icon(TGModernIcons.File, t("Files"), tint = Color.White) }
            val label = when {
                camera.recording -> "Stop recording"
                video -> "Start recording"
                else -> "Take photo"
            }
            Box(Modifier.size(66.dp).clip(CircleShape).border(3.dp, Color.White, CircleShape)
                .clickable(enabled = camera.ready && !s.busy && latest == null, role = Role.Button, onClickLabel = t(label), onClick = shot),
                contentAlignment = Alignment.Center) {
                Box(Modifier.size(if (camera.recording) 26.dp else 54.dp)
                    .background(if (!camera.ready) Color.DarkGray else if (video) Color(0xfff34b4b) else Color.White,
                        if (camera.recording) RoundedCornerShape(6.dp) else CircleShape))
            }
            IconButton({ selfie = !selfie }, enabled = camera.switchable && !busy) {
                Icon(Icons.Filled.Refresh, t("Switch camera"), tint = if (camera.switchable && !busy) Color.White else Color.Gray)
            }
            IconButton({ camera.toggleFlash() }, enabled = camera.hasFlash) {
                Text("⚡", color = if (camera.flash) Color.Yellow else if (camera.hasFlash) Color.White else Color.Gray,
                    modifier = Modifier.semantics { contentDescription = t("Flash") + " · " + t(if (camera.flash) "Activado" else "Desactivado") })
            }
        }
        Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.Center) {
            if (camera.recording) Text(t("Video") + " · " + camera.elapsed / 1000 + " s", color = Color.White)
            else listOf("Photo", "Video", "Live").forEach { mode ->
                val selected = if (video) "Video" else "Photo"
                TextButton({
                    if (mode == "Live") s.openLive()
                    else {
                        video = mode == "Video"
                        if (video) s.layout = 1
                        if (video in refusedDual) dual = false
                    }
                }, enabled = s.cells.isEmpty() || mode == "Photo") {
                    Text(t(mode), color = if (selected == mode) theme.controlStrong else if (s.cells.isEmpty()) Color.White else Color.Gray)
                }
            }
        }
    }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val short = maxHeight < 410.dp && maxWidth > maxHeight
        Column(Modifier.fillMaxSize().then(if (short) Modifier.padding(end = 258.dp) else Modifier)) {
            Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), verticalAlignment = Alignment.CenterVertically) {
                IconButton({ if (camera.recording) camera.finish() else s.back() }) {
                    Icon(Icons.Filled.Close, t("Cerrar"), tint = Color.White)
                }
                if (!video) {
                    var grids by remember { mutableStateOf(false) }
                    Box {
                        TextButton({ grids = true }, enabled = !busy && s.cells.isEmpty()) {
                            Text(t("Collage") + if (s.layout > 1) " · ${s.cells.size}/${s.layout}" else "",
                                color = if (s.layout > 1) theme.controlStrong else Color.White)
                        }
                        TGPlainDropdown(grids, { grids = false }) {
                            listOf(1, 2, 3, 4, 6).forEach { n ->
                                val columns = if (n > 3) 2 else 1
                                item(if (n == 1) t("None") else "$columns × ${n / columns}", checked = s.layout == n) { s.layout = n }
                            }
                        }
                    }
                }
                if (camera.dual && video !in refusedDual) TextButton({ dual = !dual }, enabled = !busy) {
                    Text(t("Dual camera"), color = if (dual) theme.controlStrong else Color.White)
                }
                if (adjustable) {
                    var shapes by remember { mutableStateOf(false) }
                    Box {
                        val shapeLabel = t("Dual camera") + " · " + t(layout.shape.label)
                        IconButton({ shapes = true }, enabled = camera.ready && !s.busy,
                            modifier = Modifier.semantics { contentDescription = shapeLabel }) {
                            val shape = layout.shape
                            val w = if (shape.square) 22.dp else 15.dp
                            Box(Modifier.size(w, if (shape.square) w else 26.dp)
                                .border(1.75.dp, Color.White, RoundedCornerShape(w * shape.rounding)))
                        }
                        TGPlainDropdown(shapes, { shapes = false }) {
                            TGInsetShape.entries.forEach { shape ->
                                item(t(shape.label) + if (shape.square) " · 1:1" else " · 9:16", checked = shape == layout.shape) {
                                    saveLayout(layout.copy(shape = shape))
                                }
                            }
                            divider()
                            item(t("Restablecer")) { saveLayout(TGStoryInset()) }
                        }
                    }
                }
                if (s.draft.media != null) TextButton({ s.resumeDraft() }, enabled = !busy) { Text(t("Resume draft"), color = Color.White) }
            }
            Box(Modifier.fillMaxWidth().weight(1f), contentAlignment = Alignment.Center) {
                Box(Modifier.aspectRatio(9f / 16f).clip(RoundedCornerShape(20.dp)).background(Color(0xff16161a))) {
                    if (allowed) {
                        key(camera) {
                            if (movie != null) AndroidView({ movie }, Modifier.fillMaxSize())
                            else AndroidView({ primary }, Modifier.fillMaxSize())
                            if (adjustable) TGStoryWindowInset(s, inset, layout, camera.ready && !s.busy,
                                move = { layout = it }, save = ::saveLayout)
                        }
                        if (!camera.ready) CircularProgressIndicator(Modifier.align(Alignment.Center), color = Color.White)
                    } else Column(Modifier.align(Alignment.Center).padding(10.dp).verticalScroll(rememberScrollState()),
                        horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(t(if (!cameraGranted) "Allow camera access in Settings." else "Camera is unavailable."),
                            textAlign = TextAlign.Center, color = Color.White)
                        TextButton({
                            if (cameraGranted) failed = false
                            else runCatching { context.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                                Uri.fromParts("package", context.packageName, null))) }
                        }) { Text(t(if (!cameraGranted) "Ajustes" else "Reintentar"), color = theme.controlStrong) }
                    }
                    if (s.layout > 1) TGStoryGrid(s.layout, s.cells.toList())
                }
            }
            if (!short) Column(Modifier.fillMaxWidth().padding(vertical = 8.dp)) { actions() }
        }
        if (short) Column(Modifier.width(258.dp).align(Alignment.CenterEnd).verticalScroll(rememberScrollState())) { actions() }
    }
}

@Composable
private fun TGStoryGrid(total: Int, files: List<File>) {
    val columns = if (total > 3) 2 else 1
    val rows = total / columns
    Column(Modifier.fillMaxSize()) {
        repeat(rows) { row ->
            Row(Modifier.weight(1f)) {
                repeat(columns) { col ->
                    val index = row * columns + col
                    val file = files.getOrNull(index)
                    Box(Modifier.weight(1f).fillMaxHeight().border(1.dp, if (index == files.size) Color.White else Color.Gray),
                        contentAlignment = Alignment.Center) {
                        if (file != null) {
                            val image by produceState<android.graphics.Bitmap?>(null, file) {
                                value = withContext(Dispatchers.IO) { runCatching { decodePhoto(file, 392) }.getOrNull() }
                            }
                            image?.let { Image(it.asImageBitmap(), null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop) }
                        }
                    }
                }
            }
        }
    }
}

/** In video the encoder draws the inset too, so this is just a transparent gesture surface. */
@Composable
private fun TGStoryWindowInset(s: TGStoryStudio, photo: PreviewView?, layout: TGStoryInset, enabled: Boolean,
                               move: (TGStoryInset) -> Unit, save: (TGStoryInset) -> Unit) {
    val latest by rememberUpdatedState(layout)
    val set by rememberUpdatedState(move)
    val commit by rememberUpdatedState(save)
    val density = LocalDensity.current
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val width = constraints.maxWidth.coerceAtLeast(1)
        val height = constraints.maxHeight.coerceAtLeast(1)
        val bounds = layout.rect(width, height)
        val shape = if (layout.shape == TGInsetShape.Circle) CircleShape else
            RoundedCornerShape(with(density) { bounds.radius.toDp() })
        Box(Modifier.absoluteOffset { IntOffset(bounds.left, bounds.top) }
            .requiredSize(with(density) { bounds.width.toDp() }, with(density) { bounds.height.toDp() })
            .clip(shape)) {
            if (photo != null) AndroidView({ photo }, Modifier.fillMaxSize())
            if (enabled) Box(Modifier.fillMaxSize()
                .semantics {
                    contentDescription = s.t("Dual camera") + " · " + s.t(layout.shape.label)
                    customActions = listOf(CustomAccessibilityAction(s.t("Move to next corner")) {
                        val (x, y) = when {
                            layout.y < .5f && layout.x < .5f -> 1f to 0f
                            layout.y < .5f -> 1f to 1f
                            layout.x >= .5f -> 0f to 1f
                            else -> 0f to 0f
                        }
                        commit(layout.copy(x = x, y = y))
                        true
                    })
                }
                .pointerInput(width, height, layout.shape) {
                    var start = latest
                    var position = latest
                    detectDragGestures(onDragStart = { start = latest; position = start },
                        onDragCancel = { set(start) }, onDragEnd = { commit(position) }) { change, distance ->
                        change.consume()
                        position = position.copy(x = position.x + distance.x / width,
                            y = position.y + distance.y / height).bounded()
                        set(position)
                    }
                })
        }
    }
}
